"""Fair multi-algorithm benchmark experiments with reproducible seeds."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np
import pandas as pd

from .benchmark import available_benchmarks, benchmark_entry, load_benchmark
from .cases import get_case
from .exceptions import DataFormatError, ScheduleValidationError
from .models import Instance, Objective
from .scheduling.registry import ALGORITHM_SPECS, create_algorithm
from .validator import validate_result

ProgressCallback = Callable[[int, int, str], None]


def resolve_dataset(name: str) -> Instance:
    if name in {"case1", "case2", "case3_base"}:
        return get_case(name)
    for entry in available_benchmarks():
        if entry["name"].lower() == name.lower():
            return load_benchmark(entry["name"])
    raise DataFormatError(f"未知数据集 {name!r}。")


def _package_version(package: str) -> str | None:
    try:
        return version(package)
    except PackageNotFoundError:
        return None


def collect_environment() -> dict[str, Any]:
    project_root = Path(__file__).resolve().parent.parent
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=project_root,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        ).strip()
    except Exception:
        commit = None
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "python": sys.version,
        "packages": {
            name: _package_version(name)
            for name in ("numpy", "pandas", "ortools", "plotly", "streamlit", "openpyxl")
        },
        "git_commit": commit,
        "note": "CPU 型号、内存和实际负载由运行者环境决定；性能数据不能脱离硬件比较。",
    }


@dataclass
class ExperimentOutput:
    runs: pd.DataFrame
    summary: pd.DataFrame
    metadata: dict[str, Any]
    config: dict[str, Any]


def _spawn_params(
    algorithm: str,
    base: Mapping[str, Any],
    config: Mapping[str, Any],
) -> dict[str, Any]:
    params = dict(base.get(algorithm, {}))
    # Accept convenient top-level parameters for the common metaheuristics.
    for key in (
        "population_size",
        "generations",
        "iterations",
        "tenure",
        "ga_share",
        "cooling_rate",
    ):
        if key in config and key not in params:
            params[key] = config[key]
    return params


def _known_reference(
    instance: Instance, objective: Objective
) -> tuple[float, str] | None:
    if objective != Objective.MAKESPAN:
        return None
    metadata = dict(instance.metadata)
    if metadata.get("benchmark"):
        try:
            entry = benchmark_entry(str(metadata["benchmark"]))
        except KeyError:
            return None
        return float(entry["best_known_makespan"]), str(entry["reference_type"])
    known = metadata.get("known_optimum")
    if isinstance(known, Mapping) and known.get("makespan") is not None:
        return float(known["makespan"]), "known_optimum"
    return None


def run_experiment(
    datasets: Sequence[str],
    algorithms: Sequence[str],
    *,
    objective: Objective = Objective.MAKESPAN,
    time_limit: float = 5.0,
    seeds: Sequence[int] = (0, 1, 2),
    parameters: Mapping[str, Mapping[str, Any]] | None = None,
    validate: bool = True,
    progress: ProgressCallback | None = None,
    config: Mapping[str, Any] | None = None,
    instance_objects: Mapping[str, Instance] | None = None,
) -> ExperimentOutput:
    """Run every algorithm/dataset/seed combination under one time budget."""
    if not datasets:
        raise ValueError("至少选择一个数据集。")
    if not algorithms:
        raise ValueError("至少选择一个算法。")
    if not seeds:
        raise ValueError("至少选择一个随机种子。")
    if time_limit <= 0:
        raise ValueError("time_limit 必须为正数。")
    for name in algorithms:
        if name == "NSGA-II" or name not in ALGORITHM_SPECS:
            if name == "NSGA-II":
                raise ValueError("NSGA-II 是多目标算法，请使用多目标实验。")
            raise ValueError(f"未知算法 {name!r}。")
        if name == "BruteForce":
            raise ValueError("BruteForce 仅用于小规模验证，不进入公平性能对比。")

    parameter_map = {key: dict(value) for key, value in (parameters or {}).items()}
    instances = {
        name: (
            instance_objects[name]
            if instance_objects is not None and name in instance_objects
            else resolve_dataset(name)
        )
        for name in datasets
    }
    total = len(datasets) * len(algorithms) * len(seeds)
    completed = 0
    records: list[dict[str, Any]] = []
    metadata = collect_environment()
    metadata.update(
        {
            "time_limit_seconds": time_limit,
            "objective": objective.value,
            "seeds": list(seeds),
            "algorithms": list(algorithms),
            "datasets": list(datasets),
            "parameter_overrides": parameter_map,
            "validation_enabled": validate,
        }
    )
    started_all = time.perf_counter()
    for dataset_name, instance in instances.items():
        for algorithm_name in algorithms:
            for seed in seeds:
                if progress is not None:
                    progress(
                        completed,
                        total,
                        f"{dataset_name} / {algorithm_name} / seed={seed}",
                    )
                spec = ALGORITHM_SPECS[algorithm_name]
                scheduler = create_algorithm(algorithm_name)
                params = _spawn_params(algorithm_name, parameter_map, config or {})
                run_started = time.perf_counter()
                record: dict[str, Any] = {
                    "dataset": dataset_name,
                    "algorithm": algorithm_name,
                    "category": spec.category,
                    "objective": objective.value,
                    "seed": seed,
                    "time_limit_seconds": time_limit,
                    "run_index": len(records) + 1,
                }
                try:
                    result = scheduler.solve(
                        instance,
                        objective=objective,
                        time_limit=time_limit,
                        seed=seed,
                        **params,
                    )
                    record.update(
                        {
                            "status": result.status,
                            "proven_optimal": result.proven_optimal,
                            "objective_value": result.objective_value,
                            "makespan": result.metrics.makespan,
                            "total_completion_time": result.metrics.total_completion_time,
                            "total_tardiness": result.metrics.total_tardiness,
                            "weighted_tardiness": result.metrics.weighted_tardiness,
                            "average_flow_time": result.metrics.average_flow_time,
                            "average_utilization": result.metrics.average_utilization,
                            "runtime_seconds": result.runtime_seconds,
                            "wall_seconds": time.perf_counter() - run_started,
                            "best_bound": result.solver_metadata.get("best_bound"),
                            "solver_status": result.solver_metadata.get("status"),
                        }
                    )
                    if validate:
                        report = validate_result(
                            instance,
                            result.schedule,
                            objective=objective,
                            claimed_value=result.objective_value,
                            metrics_summary=result.metrics.summary(),
                        )
                        if not report.is_feasible:
                            raise ScheduleValidationError(
                                "; ".join(
                                    f"[{issue.code}] {issue.message}"
                                    for issue in report.issues[:5]
                                )
                            )
                    record["validation_ok"] = True
                    record["validation_message"] = ""
                except Exception as exc:  # recorded, never silently dropped
                    record.update(
                        {
                            "status": "error",
                            "proven_optimal": False,
                            "objective_value": np.nan,
                            "makespan": np.nan,
                            "total_completion_time": np.nan,
                            "total_tardiness": np.nan,
                            "weighted_tardiness": np.nan,
                            "average_flow_time": np.nan,
                            "average_utilization": np.nan,
                            "runtime_seconds": time.perf_counter() - run_started,
                            "wall_seconds": time.perf_counter() - run_started,
                            "best_bound": None,
                            "solver_status": None,
                            "validation_ok": False,
                            "validation_message": f"{type(exc).__name__}: {exc}",
                        }
                    )
                records.append(record)
                completed += 1
                if progress is not None:
                    progress(completed, total, f"完成 {dataset_name} / {algorithm_name}")

    runs = pd.DataFrame(records)
    runs = _add_reference_columns(runs, instances, objective)
    summary = summarize_runs(runs)
    metadata["total_wall_seconds"] = time.perf_counter() - started_all
    metadata["completed_runs"] = len(records)
    metadata["error_runs"] = int((runs["status"] == "error").sum())
    return ExperimentOutput(
        runs=runs,
        summary=summary,
        metadata=metadata,
        config={
            "datasets": list(datasets),
            "algorithms": list(algorithms),
            "objective": objective.value,
            "time_limit": time_limit,
            "seeds": list(seeds),
            "parameters": parameter_map,
            "validate": validate,
        },
    )


def _add_reference_columns(
    runs: pd.DataFrame,
    instances: Mapping[str, Instance],
    objective: Objective,
) -> pd.DataFrame:
    if runs.empty:
        return runs
    runs = runs.copy()
    references: dict[tuple[str, str], tuple[float, str]] = {}
    for dataset_name, instance in instances.items():
        known = _known_reference(instance, objective)
        if known is not None:
            references[(dataset_name, "known")] = known
        valid = runs[
            (runs["dataset"] == dataset_name) & (runs["status"] != "error")
        ]
        if valid.empty:
            references[(dataset_name, "best_found")] = (np.nan, "best_found_in_experiment")
        else:
            best_found = float(valid["objective_value"].min())
            references[(dataset_name, "best_found")] = (
                best_found,
                "best_found_in_experiment",
            )
    reference_values: list[float] = []
    reference_types: list[str] = []
    for _, row in runs.iterrows():
        dataset_name = row["dataset"]
        known = references.get((dataset_name, "known"))
        if known is not None:
            value, kind = known
        else:
            value, kind = references.get(
                (dataset_name, "best_found"), (np.nan, "best_found_in_experiment")
            )
        reference_values.append(float(value) if pd.notna(value) else np.nan)
        reference_types.append(kind)
    runs["reference_value"] = reference_values
    runs["reference_type"] = reference_types
    runs["relative_deviation_percent"] = (
        (runs["objective_value"] - runs["reference_value"])
        / runs["reference_value"].replace(0, np.nan)
        * 100.0
    )
    return runs


def summarize_runs(runs: pd.DataFrame) -> pd.DataFrame:
    """Aggregate raw runs by dataset/algorithm using real observed results."""
    if runs.empty:
        return pd.DataFrame()
    rows: list[dict[str, Any]] = []
    for (dataset, algorithm), group in runs.groupby(
        ["dataset", "algorithm"], sort=False
    ):
        valid = group[group["status"] != "error"]
        errors = group[group["status"] == "error"]
        if valid.empty:
            rows.append(
                {
                    "dataset": dataset,
                    "algorithm": algorithm,
                    "runs": len(group),
                    "valid_runs": 0,
                    "error_runs": len(errors),
                    "best": np.nan,
                    "worst": np.nan,
                    "mean": np.nan,
                    "std": np.nan,
                    "mean_runtime_seconds": group["runtime_seconds"].mean(),
                    "std_runtime_seconds": 0.0,
                    "reference_value": np.nan,
                    "reference_type": "unavailable",
                    "relative_deviation_best_percent": np.nan,
                    "relative_deviation_mean_percent": np.nan,
                }
            )
            continue
        std = float(valid["objective_value"].std(ddof=1)) if len(valid) > 1 else 0.0
        std_runtime = (
            float(valid["runtime_seconds"].std(ddof=1))
            if len(valid) > 1
            else 0.0
        )
        reference = valid["reference_value"].iloc[0]
        reference_type = valid["reference_type"].iloc[0]
        best = float(valid["objective_value"].min())
        mean = float(valid["objective_value"].mean())
        rows.append(
            {
                "dataset": dataset,
                "algorithm": algorithm,
                "runs": len(group),
                "valid_runs": len(valid),
                "error_runs": len(errors),
                "best": best,
                "worst": float(valid["objective_value"].max()),
                "mean": mean,
                "std": std,
                "mean_runtime_seconds": float(valid["runtime_seconds"].mean()),
                "std_runtime_seconds": std_runtime,
                "reference_value": float(reference),
                "reference_type": reference_type,
                "relative_deviation_best_percent": float(
                    (best - reference) / reference * 100.0
                )
                if pd.notna(reference) and reference
                else np.nan,
                "relative_deviation_mean_percent": float(
                    (mean - reference) / reference * 100.0
                )
                if pd.notna(reference) and reference
                else np.nan,
            }
        )
    columns = [
        "dataset",
        "algorithm",
        "runs",
        "valid_runs",
        "error_runs",
        "best",
        "worst",
        "mean",
        "std",
        "mean_runtime_seconds",
        "std_runtime_seconds",
        "reference_value",
        "reference_type",
        "relative_deviation_best_percent",
        "relative_deviation_mean_percent",
    ]
    return pd.DataFrame(rows, columns=columns)


def save_experiment(
    output: ExperimentOutput,
    directory: str | Path,
    *,
    name: str | None = None,
) -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = Path(directory) / f"{name or 'experiment'}-{stamp}"
    folder.mkdir(parents=True, exist_ok=True)
    output.runs.to_csv(folder / "runs.csv", index=False, encoding="utf-8-sig")
    output.summary.to_csv(
        folder / "summary.csv", index=False, encoding="utf-8-sig"
    )
    (folder / "metadata.json").write_text(
        json.dumps(output.metadata, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    (folder / "config.json").write_text(
        json.dumps(output.config, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    return folder


def load_config(path: str | Path) -> dict[str, Any]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise DataFormatError(f"实验配置无法读取：{exc}") from exc


def run_config(
    config: Mapping[str, Any],
    *,
    progress: ProgressCallback | None = None,
) -> ExperimentOutput:
    return run_experiment(
        datasets=list(config["datasets"]),
        algorithms=list(config["algorithms"]),
        objective=Objective(config.get("objective", "makespan")),
        time_limit=float(config.get("time_limit", 5.0)),
        seeds=tuple(int(seed) for seed in config.get("seeds", [0, 1, 2])),
        parameters=config.get("parameters", {}),
        validate=bool(config.get("validate", True)),
        progress=progress,
        config=config,
    )
