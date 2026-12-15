from __future__ import annotations

import pytest

from smartsched.cases import case3_dynamic_template
from smartsched.dynamic import Breakdown, reschedule
from smartsched.exceptions import InstanceError
from smartsched.models import Instance, Job, Machine, Objective, Operation
from smartsched.scheduling.dispatch import DispatchRuleScheduler
from smartsched.validator import frozen_violations, validate_schedule


def test_dynamic_reschedule_freezes_and_validates() -> None:
    template = case3_dynamic_template()
    base = DispatchRuleScheduler("MWKR").solve(
        template.instance, objective=Objective.MAKESPAN, time_limit=2
    )
    result = reschedule(
        template.instance,
        base.schedule,
        template.decision_time,
        DispatchRuleScheduler("MWKR"),
        time_limit=2,
        seed=1,
        breakdowns=[template.breakdown],
        urgent_jobs=[template.urgent_job],
    )
    report = validate_schedule(result.effective_instance, result.schedule)
    assert report.is_feasible, report.issues
    assert frozen_violations(
        base.schedule, result.frozen_operation_ids, result.schedule
    ) == []
    assert template.urgent_job.id in {job.id for job in result.effective_instance.jobs}
    assert all(
        result.schedule.entry_by_operation()[entry.operation_id] == entry
        for entry in base.schedule.entries
        if entry.start < template.decision_time
    )
    assert "U1-00" in result.schedule.entry_by_operation()
    # Unfrozen work may not start before the decision time.
    for entry in result.schedule.entries:
        if entry.operation_id not in result.frozen_operation_ids:
            assert entry.start >= template.decision_time


def test_dynamic_policy_shifts_breakdown_after_in_progress_operation() -> None:
    template = case3_dynamic_template()
    base = DispatchRuleScheduler("MWKR").solve(template.instance)
    ongoing = [
        entry
        for entry in base.schedule.entries
        if entry.start < template.decision_time < entry.end
    ]
    assert ongoing
    result = reschedule(
        template.instance,
        base.schedule,
        template.decision_time,
        DispatchRuleScheduler("EDD"),
        breakdowns=[template.breakdown],
    )
    assert validate_schedule(result.effective_instance, result.schedule).is_feasible
    effective_breakdown = next(
        item for item in result.effective_instance.machine_index["MC1"].unavailable
    )
    frozen_mc1 = [
        entry for entry in base.schedule.entries
        if entry.machine_id == "MC1" and entry.start < template.decision_time
    ]
    assert effective_breakdown.start >= max(
        template.decision_time, max(entry.end for entry in frozen_mc1)
    )
    assert effective_breakdown.end - effective_breakdown.start == 8
    for entry in ongoing:
        assert result.schedule.entry_by_operation()[entry.operation_id] == entry


def test_dynamic_all_frozen_returns_without_solver() -> None:
    template = case3_dynamic_template()
    base = DispatchRuleScheduler("MWKR").solve(template.instance)
    result = reschedule(
        template.instance,
        base.schedule,
        base.schedule.makespan + 1,
        DispatchRuleScheduler("MWKR"),
    )
    assert result.solver_result is None
    assert result.frozen_operation_ids
    assert validate_schedule(result.effective_instance, result.schedule).is_feasible


def test_dynamic_rejects_duplicate_urgent_job() -> None:
    template = case3_dynamic_template()
    base = DispatchRuleScheduler("MWKR").solve(template.instance)
    duplicate = template.instance.jobs[0]
    with pytest.raises(InstanceError):
        reschedule(
            template.instance,
            base.schedule,
            5,
            DispatchRuleScheduler("MWKR"),
            urgent_jobs=[duplicate],
        )
    with pytest.raises(InstanceError):
        reschedule(
            template.instance,
            base.schedule,
            5,
            DispatchRuleScheduler("MWKR"),
            breakdowns=[Breakdown("NOPE", 5, 8)],
        )


def test_dynamic_breakdown_actually_shifts_past_in_progress_operation() -> None:
    template = case3_dynamic_template()
    base = DispatchRuleScheduler("MWKR").solve(template.instance)
    # At t=13, D3-01 is running on MC1 during [12,15). The failed report at
    # t=13 must not pre-empt it, so the repair window moves to [15,23).
    decision_time = 13
    ongoing = [
        entry
        for entry in base.schedule.entries
        if entry.machine_id == "MC1" and entry.start < decision_time < entry.end
    ]
    assert ongoing
    result = reschedule(
        template.instance,
        base.schedule,
        decision_time,
        DispatchRuleScheduler("EDD"),
        breakdowns=[Breakdown("MC1", start=decision_time, end=decision_time + 8)],
    )
    assert validate_schedule(result.effective_instance, result.schedule).is_feasible
    assert result.breakdowns[0].start == max(entry.end for entry in ongoing)
    assert result.breakdowns[0].end - result.breakdowns[0].start == 8
    for entry in ongoing:
        assert result.schedule.entry_by_operation()[entry.operation_id] == entry


def test_dynamic_preserves_machine_start_date_without_frozen_ops() -> None:
    job = Job(
        "J",
        (Operation("J-0", "J", 0, "op", {"M1": 3}),),
        due_date=30,
    )
    instance = Instance(
        "late machine",
        (job,),
        (Machine("M1", available_from=10),),
    )
    base = DispatchRuleScheduler("MWKR").solve(instance)
    assert base.schedule.makespan == 13
    # Decision time is before the machine even becomes available; the reduced
    # problem must keep available_from=10 rather than lowering it to t=5.
    result = reschedule(
        instance,
        base.schedule,
        decision_time=5,
        scheduler=DispatchRuleScheduler("MWKR"),
    )
    assert result.frozen_operation_ids == ()
    assert validate_schedule(result.effective_instance, result.schedule).is_feasible
    assert min(entry.start for entry in result.schedule.entries) >= 10
