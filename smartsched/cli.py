"""Command-line interface for reproducible experiments and batch runs."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from . import __version__
from .benchmark import available_benchmarks, load_benchmark
from .cases import CASE_FACTORIES, get_case
from .dataio import load_instance, save_schedule_csv
from .experiments import run_config, save_experiment
from .logging_utils import configure_logging, get_logger
from .models import Objective
from .scheduling.nsga2 import NSGA2Scheduler
from .scheduling.registry import ALGORITHM_SPECS, create_algorithm
from .validator import validate_result

logger = get_logger(__name__)


def _resolve_instance(value: str):
    path = Path(value)
    if path.exists():
        return load_instance(path)
    if value in CASE_FACTORIES:
        return get_case(value)
    for entry in available_benchmarks():
        if entry["name"].lower() == value.lower():
            return load_benchmark(entry["name"])
    raise ValueError(
        f"无法解析实例 {value!r}：既不是文件，也不是内置案例或基准实例。"
    )


def _parse_params(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"--params 不是合法 JSON：{exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("--params 必须是 JSON 对象。")
    return data


def _result_payload(result, instance, validation) -> dict[str, Any]:
    return {
        "algorithm": result.algorithm,
        "instance": result.instance_name,
        "objective": result.objective.value,
        "objective_value": result.objective_value,
        "status": result.status,
        "proven_optimal": result.proven_optimal,
        "runtime_seconds": result.runtime_seconds,
        "metrics": result.metrics.audit_values(),
        "history": [asdict(point) for point in result.history],
        "parameters": dict(result.parameters),
        "solver_metadata": dict(result.solver_metadata),
        "validation": {
            "is_feasible": validation.is_feasible,
            "issues": [
                {"code": issue.code, "message": issue.message}
                for issue in validation.issues
            ],
        },
        "schedule": [
            {
                "operation_id": entry.operation_id,
                "job_id": entry.job_id,
                "machine_id": entry.machine_id,
                "start": entry.start,
                "end": entry.end,
                "processing_time": entry.processing_time,
            }
            for entry in result.schedule.entries
        ],
    }


def _cmd_list_cases(_args: argparse.Namespace) -> int:
    for key in CASE_FACTORIES:
        print(key)
    return 0


def _cmd_list_benchmarks(_args: argparse.Namespace) -> int:
    for entry in available_benchmarks():
        print(
            f"{entry['name']:<10} {entry['family']:<5} "
            f"{entry['size']:<8} best_known={entry['best_known_makespan']} "
            f"({entry['reference_type']})"
        )
    return 0


def _cmd_list_algorithms(_args: argparse.Namespace) -> int:
    for name, spec in ALGORITHM_SPECS.items():
        print(f"{name:<16} {spec.category:<8} {spec.label_zh}")
    return 0


def _cmd_solve(args: argparse.Namespace) -> int:
    if args.algorithm == "NSGA-II":
        print("NSGA-II 请使用 pareto 子命令。", file=sys.stderr)
        return 2
    instance = _resolve_instance(args.instance)
    algorithm = create_algorithm(args.algorithm)
    params = _parse_params(args.params)
    result = algorithm.solve(
        instance,
        objective=Objective(args.objective),
        time_limit=args.time_limit,
        seed=args.seed,
        **params,
    )
    validation = validate_result(
        instance, result.schedule, objective=result.objective,
        claimed_value=result.objective_value, metrics_summary=result.metrics.audit_values()
    )
    validation.raise_for_errors()
    logger.info(
        "solve algorithm=%s instance=%s objective=%s value=%s status=%s runtime=%.4fs",
        result.algorithm,
        instance.name,
        result.objective.value,
        result.objective_value,
        result.status,
        result.runtime_seconds,
    )
    if args.schedule_csv:
        save_schedule_csv(instance, result.schedule, args.schedule_csv)
    if args.result_json:
        payload = _result_payload(result, instance, validation)
        Path(args.result_json).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
    print(f"算法: {result.algorithm_label}")
    print(f"实例: {instance.name}")
    print(f"状态: {result.status} (proven_optimal={result.proven_optimal})")
    print(f"目标: {result.objective.value} = {result.objective_value:g}")
    if "relative_gap" in result.solver_metadata:
        meta = result.solver_metadata
        print(f"下界: {meta['best_bound']:g}  实际差距: {meta['relative_gap']:.3%}"
              f"  终止依据: {meta['stop_reason']}")
    print(f"最大完工时间: {result.metrics.makespan}")
    print(f"求解时间: {result.runtime_seconds:.6f} s")
    print(f"可行性: {validation.is_feasible}")
    return 0


def _cmd_pareto(args: argparse.Namespace) -> int:
    instance = _resolve_instance(args.instance)
    objectives = [Objective(item.strip()) for item in args.objectives.split(",")]
    result = NSGA2Scheduler().solve(
        instance,
        objectives=objectives,
        time_limit=args.time_limit,
        seed=args.seed,
        population_size=args.population_size,
        generations=args.generations,
    )
    print(
        f"NSGA-II objectives={[objective.value for objective in result.objectives]} "
        f"front_size={len(result.front)} runtime={result.runtime_seconds:.3f}s"
    )
    for point in result.front:
        for obj, value in zip(result.objectives, point.objective_values):
            validate_result(instance, point.schedule, objective=obj, claimed_value=value,
                            metrics_summary=point.metrics.audit_values()).raise_for_errors()
    for row in result.front_summary():
        print(json.dumps(row, ensure_ascii=False))
    if args.result_json:
        payload = {
            "algorithm": result.algorithm,
            "objectives": [objective.value for objective in result.objectives],
            "front": result.front_summary(),
            "parameters": result.parameters,
            "solver_metadata": result.solver_metadata,
        }
        Path(args.result_json).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )
    return 0


def _cmd_experiment(args: argparse.Namespace) -> int:
    config = json.loads(Path(args.config).read_text(encoding="utf-8"))
    output = run_config(config)
    folder = save_experiment(
        output,
        args.output,
        name=str(config.get("name", "experiment")),
    )
    print(f"实验已保存：{folder}")
    print(output.summary.to_string(index=False))
    if output.metadata["error_runs"]:
        print(
            f"注意：有 {output.metadata['error_runs']} 次运行失败，详见 runs.csv。",
            file=sys.stderr,
        )
        return 1
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    """Validate a schedule exported by the CLI (JSON schedule file)."""
    instance = _resolve_instance(args.instance)
    data = json.loads(Path(args.schedule_json).read_text(encoding="utf-8"))
    payload = data if isinstance(data, dict) else {}
    if payload:
        data = payload["schedule"]
    from .models import Schedule, ScheduleEntry

    entries = tuple(
        ScheduleEntry(
            operation_id=item["operation_id"],
            job_id=item["job_id"],
            machine_id=item["machine_id"],
            start=item["start"],
            end=item["end"],
            processing_time=item["processing_time"],
        )
        for item in data
    )
    report = validate_result(instance, Schedule(entries),
        objective=Objective(payload["objective"]) if "objective" in payload else None,
        claimed_value=payload.get("objective_value"), metrics_summary=payload.get("metrics"))
    meta = payload.get("solver_metadata", {})
    if payload.get("proven_optimal") or payload.get("status") == "optimal" or meta.get("optimality_proven"):
        value = payload.get("objective_value")
        if (payload.get("algorithm") != "CP-SAT" or meta.get("status") != "OPTIMAL"
                or payload.get("status") != "optimal" or payload.get("proven_optimal") is not True
                or meta.get("optimality_proven") is not True or value is None or abs(value) >= 2**53
                or meta.get("best_bound") != value or meta.get("relative_gap") != 0):
            raise ValueError("最优性声明与导出的目标和下界不一致")
    print(f"可行性: {report.is_feasible}")
    for issue in report.issues:
        print(f"[{issue.code}] {issue.message}")
    return 0 if report.is_feasible else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="smartsched",
        description="SmartSched MFG · 生产调度与优化实验",
    )
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument(
        "--log-level",
        default="WARNING",
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="stderr 日志级别（默认 WARNING）",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("list-cases", help="列出内置案例").set_defaults(
        func=_cmd_list_cases
    )
    subparsers.add_parser("list-benchmarks", help="列出基准实例").set_defaults(
        func=_cmd_list_benchmarks
    )
    subparsers.add_parser("list-algorithms", help="列出算法").set_defaults(
        func=_cmd_list_algorithms
    )

    solve = subparsers.add_parser("solve", help="求解单个实例")
    solve.add_argument("--instance", required=True)
    solve.add_argument("--algorithm", required=True)
    solve.add_argument("--objective", choices=[item.value for item in Objective], default="makespan")
    solve.add_argument("--time-limit", type=float, default=10.0)
    solve.add_argument("--seed", type=int, default=0)
    solve.add_argument("--params", default=None, help="算法参数 JSON 对象")
    solve.add_argument("--schedule-csv", default=None)
    solve.add_argument("--result-json", default=None)
    solve.set_defaults(func=_cmd_solve)

    pareto = subparsers.add_parser("pareto", help="运行 NSGA-II 多目标优化")
    pareto.add_argument("--instance", required=True)
    pareto.add_argument("--objectives", default="makespan,total_tardiness")
    pareto.add_argument("--time-limit", type=float, default=10.0)
    pareto.add_argument("--seed", type=int, default=0)
    pareto.add_argument("--population-size", type=int, default=40)
    pareto.add_argument("--generations", type=int, default=60)
    pareto.add_argument("--result-json", default=None)
    pareto.set_defaults(func=_cmd_pareto)

    experiment = subparsers.add_parser("experiment", help="按配置运行对比实验")
    experiment.add_argument("--config", required=True)
    experiment.add_argument("--output", default="reports/experiments")
    experiment.set_defaults(func=_cmd_experiment)

    validate = subparsers.add_parser("validate", help="校验导出的排程 JSON")
    validate.add_argument("--instance", required=True)
    validate.add_argument("--schedule-json", required=True)
    validate.set_defaults(func=_cmd_validate)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_logging(args.log_level)
    try:
        return int(args.func(args))
    except Exception as exc:
        print(f"错误：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
