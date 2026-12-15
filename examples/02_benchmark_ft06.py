"""Run CP-SAT and selected heuristics on the public Fisher-Thompson FT06."""

from __future__ import annotations

from smartsched.benchmark import load_benchmark
from smartsched.scheduling.cpsat import CPSATScheduler
from smartsched.scheduling.ga import GeneticAlgorithmScheduler
from smartsched.scheduling.ts import TabuSearchScheduler
from smartsched.validator import validate_schedule


def main() -> None:
    instance = load_benchmark("ft06")
    print(f"{instance.name}: {instance.num_jobs} jobs x {instance.num_machines} machines")
    runs = [
        ("CP-SAT", CPSATScheduler(), 5.0, {}),
        ("GA", GeneticAlgorithmScheduler(), 2.0, {"population_size": 40, "generations": 150}),
        ("TS", TabuSearchScheduler(), 2.0, {"iterations": 80}),
    ]
    for label, scheduler, budget, params in runs:
        result = scheduler.solve(instance, time_limit=budget, seed=0, **params)
        report = validate_schedule(instance, result.schedule)
        if not report.is_feasible:
            raise SystemExit(f"{label} produced an invalid schedule: {report.issues[:2]}")
        print(
            f"{label:<6} makespan={result.metrics.makespan:>4} "
            f"status={result.status:<8} runtime={result.runtime_seconds:.3f}s"
        )
    print("Known optimum for ft06: 55 (ScheduleOpt BKS manifest).")


if __name__ == "__main__":
    main()
