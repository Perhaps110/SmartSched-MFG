"""Demonstrate non-preemptive rolling rescheduling on the built-in case 3."""

from __future__ import annotations

from smartsched.cases import case3_dynamic_template
from smartsched.dynamic import reschedule
from smartsched.scheduling.dispatch import DispatchRuleScheduler
from smartsched.validator import validate_schedule


def main() -> None:
    template = case3_dynamic_template()
    base = DispatchRuleScheduler("MWKR").solve(template.instance)
    result = reschedule(
        template.instance,
        base.schedule,
        template.decision_time,
        DispatchRuleScheduler("EDD"),
        breakdowns=[template.breakdown],
        urgent_jobs=[template.urgent_job],
    )
    report = validate_schedule(result.effective_instance, result.schedule)
    if not report.is_feasible:
        raise SystemExit(report.issues[:2])
    print(f"decision time = {result.decision_time}")
    print(f"frozen operations = {len(result.frozen_operation_ids)}")
    print(f"urgent jobs = {result.urgent_job_ids}")
    print(f"before makespan = {base.metrics.makespan}")
    print(f"after  makespan = {result.metrics.makespan}")
    print("Effective breakdowns:", result.breakdowns)
    print("Frozen operations are verified not to move.")


if __name__ == "__main__":
    main()
