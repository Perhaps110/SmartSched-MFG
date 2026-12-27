"""Fair multi-algorithm benchmark experiments with reproducible seeds."""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import os
import platform
import subprocess
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from itertools import product
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence

import numpy as np
import pandas as pd

from .benchmark import available_benchmarks, benchmark_entry, load_benchmark
from .cases import get_case
from .dataio import instance_from_dict
from .exceptions import DataFormatError, ScheduleValidationError
from .models import Instance, Objective, Schedule, ScheduleEntry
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


def _digest(data: Any) -> str:
    # Candidate insertion order breaks ties, so preserve dictionary order.
    serialized = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(serialized.encode()).hexdigest()


def _instances(datasets: Sequence[str], custom: Mapping[str, Instance]) -> dict[str, Instance]:
    return {name: custom[name] if name in custom else resolve_dataset(name) for name in datasets}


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
        dirty = bool(
            subprocess.check_output(
                ["git", "status", "--porcelain", "--", "smartsched"],
                cwd=project_root,
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=5,
            ).strip()
        )
    except (OSError, subprocess.SubprocessError):
        commit = dirty = None
    code = Path(__file__).parent
    sources = {
        path.relative_to(code).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(code.rglob("*.py"))
        if "web" not in path.relative_to(code).parts
    }
    cpu = platform.processor()
    memory = None
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
        memory = Path("/proc/meminfo").read_text().splitlines()[0].split(":")[-1].strip()
    except (OSError, IndexError):
        pass
    limits = {}
    for name in ("cpu.max", "memory.max"):
        try:
            limits[name] = (Path("/sys/fs/cgroup") / name).read_text().strip()
        except OSError:
            pass
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": cpu,
        "host_memory": memory,
        "cgroup_limits": limits,
        "cpu_count": os.cpu_count(),
        "python": sys.version,
        "packages": {
            name: _package_version(name)
            for name in ("numpy", "pandas", "ortools", "plotly", "streamlit", "openpyxl", "scipy")
        },
        "git_commit": commit,
        "package_dirty": dirty,
        "core_sha256": _digest(sources),
        "note": "CPU 型号、内存和实际负载由运行者环境决定；性能数据不能脱离硬件比较。",
    }


@dataclass
class ExperimentOutput:
    runs: pd.DataFrame
    summary: pd.DataFrame
    metadata: dict[str, Any]
    config: dict[str, Any]
    records: list[dict[str, Any]] = field(default_factory=list)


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


def _known_reference(instance: Instance, objective: Objective) -> tuple[float, str] | None:
    if objective != Objective.MAKESPAN:
        return None
    metadata = dict(instance.metadata)
    if metadata.get("benchmark"):
        try:
            entry = benchmark_entry(str(metadata["benchmark"]))
        except KeyError:
            return None
        if instance != load_benchmark(entry["name"]):
            return None  # 编辑过的实例不得沿用原基准的最优值。
        return float(entry["best_known_makespan"]), str(entry["reference_type"])
    known = metadata.get("known_optimum")
    if isinstance(known, Mapping) and instance == get_case("case1"):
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
    max_evaluations: int | None = None,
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
    if any(len(set(values)) != len(values) for values in (datasets, algorithms, seeds)):
        raise ValueError("数据集名称、算法名和随机种子各自不可重复。")
    if type(validate) is not bool:
        raise ValueError("validate 应为布尔值。")
    if not math.isfinite(time_limit) or time_limit <= 0:
        raise ValueError("time_limit 必须为正数。")
    for name in algorithms:
        if name == "NSGA-II" or name not in ALGORITHM_SPECS:
            if name == "NSGA-II":
                raise ValueError("NSGA-II 是多目标算法，请使用多目标实验。")
            raise ValueError(f"未知算法 {name!r}。")
        if name == "BruteForce":
            raise ValueError("BruteForce 仅用于小规模验证，不进入公平性能对比。")

    parameter_map = {key: _spawn_params(key, parameters or {}, config or {}) for key in algorithms}
    if any("max_evaluations" in params for params in parameter_map.values()):
        raise ValueError("请通过顶层 max_evaluations 指定统一的评价预算。")
    if max_evaluations is not None:
        if type(max_evaluations) is not int or max_evaluations < 1:
            raise ValueError("max_evaluations 必须为正整数。")
        if set(algorithms) - {"GA", "SA", "TS", "Hybrid GA+TS"}:
            raise ValueError("固定评价次数仅支持 GA、SA、TS、Hybrid GA+TS。")
    instances = _instances(datasets, instance_objects or {})
    instance_hashes = {name: _digest(p.to_dict()) for name, p in instances.items()}
    saved_config = {
        "datasets": list(datasets),
        "algorithms": list(algorithms),
        "objective": objective.value,
        "time_limit": time_limit,
        "max_evaluations": max_evaluations,
        "seeds": list(seeds),
        "parameters": parameter_map,
        "validate": validate,
        "input_sha256": instance_hashes,
        "custom_instances": {k: p.to_dict() for k, p in (instance_objects or {}).items() if k in instances},
    }
    if config and config.get("input_sha256") is not None and config["input_sha256"] != instance_hashes:
        raise DataFormatError("实例内容已经改变，不能使用旧实验配置复现结果。")
    details = []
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
            "config_sha256": _digest(saved_config),
            "input_sha256": instance_hashes,
            "budget": "evaluations" if max_evaluations is not None else "time",
            "max_evaluations": max_evaluations,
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
                params = dict(parameter_map[algorithm_name])
                if max_evaluations is not None:
                    params["max_evaluations"] = max_evaluations
                run_started = time.perf_counter()
                record: dict[str, Any] = {
                    "dataset": dataset_name,
                    "algorithm": algorithm_name,
                    "category": spec.category,
                    "objective": objective.value,
                    "seed": seed,
                    "time_limit_seconds": time_limit,
                    "run_index": len(records) + 1,
                    "validation_status": "not_run",
                    "validation_ok": None,
                    "budget": metadata["budget"],
                    "max_evaluations": max_evaluations,
                    "budget_reached": None,
                    "evaluations": None,
                    "stop_reason": None,
                    "relative_gap": None,
                }
                detail: dict[str, Any] = {}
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
                            "relative_gap": result.solver_metadata.get("relative_gap"),
                            "evaluations": result.solver_metadata.get("evaluations"),
                            "stop_reason": result.solver_metadata.get("stop_reason"),
                            "due_job_count": result.metrics.due_job_count,
                        }
                    )
                    detail.update(
                        parameters=dict(result.parameters),
                        solver_metadata=dict(result.solver_metadata),
                        history=[asdict(point) for point in result.history],
                        schedule=[asdict(entry) for entry in result.schedule.entries],
                        metrics=result.metrics.audit_values(),
                    )
                    if not math.isfinite(result.objective_value):
                        raise ValueError("目标值非有限数。")
                    if validate:
                        record.update(validation_status="failed", validation_ok=False)
                        report = validate_result(
                            instance,
                            result.schedule,
                            objective=objective,
                            claimed_value=result.objective_value,
                            metrics_summary=detail["metrics"],
                        )
                        if not report.is_feasible:
                            raise ScheduleValidationError(
                                "; ".join(f"[{issue.code}] {issue.message}" for issue in report.issues[:5])
                            )
                        record.update(validation_status="passed", validation_ok=True)
                    if max_evaluations is not None:
                        record["budget_reached"] = record["evaluations"] == max_evaluations
                        if not record["budget_reached"]:
                            raise ValueError(
                                f"实际评价 {record['evaluations']} 次，未按预算 {max_evaluations} 次完成。"
                            )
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
                            "validation_message": f"{type(exc).__name__}: {exc}",
                        }
                    )
                records.append(record)
                detail.update(
                    {
                        key: record[key]
                        for key in (
                            "run_index",
                            "dataset",
                            "algorithm",
                            "seed",
                            "status",
                            "validation_status",
                            "validation_message",
                        )
                    }
                )
                details.append(detail)
                completed += 1
                if progress is not None:
                    progress(completed, total, f"完成 {dataset_name} / {algorithm_name}")

    runs = pd.DataFrame(records)
    runs = _add_reference_columns(runs, instances, objective)
    summary = summarize_runs(runs)
    metadata["total_wall_seconds"] = time.perf_counter() - started_all
    metadata["completed_runs"] = len(records)
    metadata["error_runs"] = int((runs["status"] == "error").sum())
    metadata["verified_runs"] = int(summary["valid_runs"].sum())
    return ExperimentOutput(runs, summary, metadata, saved_config, details)


def _add_reference_columns(
    runs: pd.DataFrame,
    instances: Mapping[str, Instance],
    objective: Objective,
) -> pd.DataFrame:
    if runs.empty:
        return runs
    runs = runs.copy()
    best = runs.loc[_validated(runs)].groupby("dataset")["objective_value"].min()
    references = {
        name: _known_reference(instance, objective)
        or (best.get(name, np.nan), "best_found_in_experiment")
        for name, instance in instances.items()
    }
    runs["reference_value"] = runs["dataset"].map({k: float(v[0]) for k, v in references.items()})
    runs["reference_type"] = runs["dataset"].map({k: v[1] for k, v in references.items()})
    runs["relative_deviation_percent"] = (
        (runs["objective_value"] - runs["reference_value"])
        / runs["reference_value"].replace(0, np.nan)
        * 100.0
    )
    return runs


def _validated(runs: pd.DataFrame) -> pd.Series:
    feasible = runs["status"].isin(["feasible", "optimal"])
    if "validation_status" in runs:
        return feasible & runs["validation_status"].eq("passed")
    if "validation_ok" in runs:
        return feasible & runs["validation_ok"].eq(True)
    return feasible  # Historical tables with no validation fields.


def summarize_runs(runs: pd.DataFrame) -> pd.DataFrame:
    """Aggregate raw runs by dataset/algorithm using real observed results."""
    if runs.empty:
        return pd.DataFrame()
    for column in ("objective", "time_limit_seconds", "budget", "max_evaluations"):
        if column in runs and runs[column].nunique(dropna=False) > 1:
            raise ValueError(f"混合不同 {column} 的记录，请先按实验协议分组。")
    rows: list[dict[str, Any]] = []
    for (dataset, algorithm), group in runs.groupby(["dataset", "algorithm"], sort=False):
        valid = group[_validated(group)]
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
                    "mean_runtime_seconds": np.nan,
                    "std_runtime_seconds": np.nan,
                    "reference_value": np.nan,
                    "reference_type": "unavailable",
                    "relative_deviation_best_percent": np.nan,
                    "relative_deviation_mean_percent": np.nan,
                }
            )
            continue
        std = float(valid["objective_value"].std(ddof=1)) if len(valid) > 1 else np.nan
        std_runtime = float(valid["runtime_seconds"].std(ddof=1)) if len(valid) > 1 else np.nan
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
                "relative_deviation_best_percent": float((best - reference) / reference * 100.0)
                if pd.notna(reference) and reference
                else np.nan,
                "relative_deviation_mean_percent": float((mean - reference) / reference * 100.0)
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


def _file_digest(path: Path) -> str:
    content = path.read_bytes()
    if path.suffix == ".csv":  # Git 或 Windows 可能转换行尾
        content = content.replace(b"\r\n", b"\n")
    return hashlib.sha256(content).hexdigest()


def save_experiment(
    output: ExperimentOutput,
    directory: str | Path,
    *,
    name: str | None = None,
) -> Path:
    if name and any(c in name for c in "/\\:"):
        raise ValueError("实验名不能包含路径分隔符。")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder = Path(directory) / f"{name or 'experiment'}-{stamp}"
    folder.mkdir(parents=True, exist_ok=False)
    output.runs.to_csv(folder / "runs.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    output.summary.to_csv(folder / "summary.csv", index=False, encoding="utf-8-sig", lineterminator="\n")
    with gzip.open(folder / "records.jsonl.gz", "wt", encoding="utf-8") as stream:
        for detail in output.records:
            stream.write(json.dumps(detail, ensure_ascii=False, allow_nan=False) + "\n")
    checksums = {
        name: _file_digest(folder / name) for name in ("records.jsonl.gz", "runs.csv", "summary.csv")
    }
    (folder / "metadata.json").write_text(
        json.dumps({**output.metadata, "file_sha256": checksums}, ensure_ascii=False, indent=2),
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
        validate=config.get("validate", True),
        max_evaluations=config.get("max_evaluations"),
        instance_objects={k: instance_from_dict(v) for k, v in config.get("custom_instances", {}).items()},
        progress=progress,
        config=config,
    )


def verify_archive(directory: str | Path) -> int:
    """校验归档完整性，独立复核每份有效排程并重建汇总表。返回有效排程数。"""
    folder = Path(directory)
    config = load_config(folder / "config.json")
    metadata = load_config(folder / "metadata.json")
    if _digest(config) != metadata["config_sha256"]:
        raise DataFormatError("配置摘要不匹配。")
    for name in ("records.jsonl.gz", "runs.csv", "summary.csv"):
        if _file_digest(folder / name) != metadata["file_sha256"][name]:
            raise DataFormatError(f"{name} 与归档摘要不匹配。")

    datasets = _instances(
        config["datasets"],
        {name: instance_from_dict(data) for name, data in config["custom_instances"].items()},
    )
    for name, instance in datasets.items():
        if _digest(instance.to_dict()) != config["input_sha256"][name]:
            raise DataFormatError(f"{name} 的数据与实验输入不一致。")
    runs = pd.read_csv(
        folder / "runs.csv", dtype={"dataset": str}, converters={"time_limit_seconds": float},
        keep_default_na=False, na_values=[""],
    )
    expected_runs = set(product(config["datasets"], config["algorithms"], config["seeds"]))
    if len(runs) != len(expected_runs):
        raise DataFormatError("运行数量和配置不一致。")
    objective = Objective(config["objective"])
    budget = config["max_evaluations"]
    metric_fields = (
        "makespan", "total_completion_time", "total_tardiness", "weighted_tardiness",
        "average_flow_time", "average_utilization", "due_job_count",
    )
    count = 0
    with gzip.open(folder / "records.jsonl.gz", "rt", encoding="utf-8") as stream:
        for row, line in zip(runs.to_dict("records"), stream, strict=True):
            detail = json.loads(line)
            identity = ("run_index", "dataset", "algorithm", "seed", "status", "validation_status")
            if any(row[k] != detail[k] for k in identity):
                raise DataFormatError("排程与 CSV 原始记录不匹配。")
            key = row["dataset"], row["algorithm"], row["seed"]
            if key not in expected_runs:
                raise DataFormatError(f"运行组合重复或不在配置中：{key!r}。")
            expected_runs.remove(key)
            limit = row["max_evaluations"]
            if (
                row["objective"] != objective.value
                or row["time_limit_seconds"] != config["time_limit"]
                or row["budget"] != ("time" if budget is None else "evaluations")
                or (None if pd.isna(limit) else limit) != budget
            ):
                raise DataFormatError(f"运行 {key!r} 的目标或预算与配置不一致。")
            if row["status"] == "error":
                continue
            if row["status"] not in {"feasible", "optimal"} or (
                row["validation_status"] != ("passed" if config["validate"] else "not_run")
            ):
                raise DataFormatError(f"运行 {key!r} 的状态与配置不一致。")
            if budget is not None and row["evaluations"] != budget:
                raise DataFormatError(f"运行 {key!r} 未按评价预算完成。")
            if not config["validate"]:
                continue
            for metric in metric_fields:
                value = detail["metrics"].get(metric)
                if type(value) not in (int, float) or not (
                    row[metric] == value if isinstance(value, int)
                    else math.isclose(row[metric], value, rel_tol=1e-10, abs_tol=1e-10)
                ):
                    raise DataFormatError(f"运行 {key!r} 的 {metric} 与排程记录不匹配。")
            schedule = Schedule(tuple(ScheduleEntry(**entry) for entry in detail["schedule"]))
            report = validate_result(
                datasets[row["dataset"]],
                schedule,
                objective=objective,
                claimed_value=row["objective_value"],
                metrics_summary=detail["metrics"],
            )
            report.raise_for_errors()
            count += 1
    expected = pd.read_csv(
        folder / "summary.csv", dtype={"dataset": str}, keep_default_na=False, na_values=[""]
    )
    pd.testing.assert_frame_equal(summarize_runs(runs), expected, check_dtype=False, rtol=1e-9, atol=1e-10)
    return count
