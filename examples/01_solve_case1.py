"""Solve the hand-checkable 3x3 case with several methods and validate them."""

from __future__ import annotations

from smartsched.cases import case1_instance
from smartsched.exceptions import ScheduleValidationError
from smartsched.scheduling.brute_force import brute_force
from smartsched.scheduling.cpsat import CPSATScheduler
from smartsched.scheduling.dispatch import DispatchRuleScheduler
from smartsched.validator import validate_schedule


def main() -> None:
    instance = case1_instance()
    print(instance.name)
    for rule in ("FCFS", "SPT", "LPT", "EDD", "MWKR"):
        result = DispatchRuleScheduler(rule).solve(instance)
        report = validate_schedule(instance, result.schedule)
        if not report.is_feasible:
            raise ScheduleValidationError(report.issues[0].message)
        print(
            f"{rule:<5} makespan={result.metrics.makespan:>3} "
            f"total_tardiness={result.metrics.total_tardiness:>2}"
        )
    exact = CPSATScheduler().solve(instance, time_limit=5, seed=0)
    print(f"CP-SAT {exact.status}, makespan={exact.metrics.makespan}")
    exhaustive = brute_force(instance)
    print(f"BruteForce best={exhaustive.best_value:g}, evaluated={exhaustive.schedules_evaluated}")
    assert exact.objective_value == exhaustive.best_value == 10
    print("All solvers agree with the hand-checkable optimum: 10.")


if __name__ == "__main__":
    main()
