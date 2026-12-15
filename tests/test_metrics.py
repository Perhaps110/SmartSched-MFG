from __future__ import annotations

import math

import pytest

from smartsched.cases import case1_instance
from smartsched.exceptions import ScheduleValidationError
from smartsched.metrics import (
    compute_metrics,
    machine_utilization,
    setup_gap_before,
    wip_profile,
)
from smartsched.models import Objective, Schedule, ScheduleEntry
from smartsched.validator import validate_result


def test_case1_metrics_hand_calculation(case1_optimal_schedule) -> None:
    instance = case1_instance()
    metrics = compute_metrics(instance, case1_optimal_schedule)
    assert metrics.makespan == 10
    assert metrics.total_completion_time == 28
    assert metrics.total_flow_time == 28
    assert metrics.average_flow_time == pytest.approx(28 / 3)
    assert metrics.total_waiting_time == 4
    assert metrics.total_processing_time == 24
    assert metrics.total_tardiness == 0
    assert metrics.weighted_tardiness == 0
    assert metrics.on_time_rate == 1.0
    assert metrics.average_utilization == pytest.approx(0.8)
    assert dict(metrics.utilization_by_machine) == pytest.approx(
        {"M1": 0.8, "M2": 0.7, "M3": 0.9}
    )
    assert dict(metrics.idle_time_by_machine) == {"M1": 2, "M2": 3, "M3": 1}
    assert metrics.bottleneck_machine == "M3"
    assert metrics.bottleneck_load == 9
    assert metrics.load_balance_rate == pytest.approx(24 / 27)
    assert metrics.load_cv == pytest.approx(math.sqrt(2 / 3) / 8)
    assert metrics.max_wip == 3
    assert metrics.average_wip == pytest.approx(2.8)
    assert metrics.job_completion_times == {"J1": 9, "J2": 10, "J3": 9}
    assert metrics.job_flow_times == {"J1": 9, "J2": 10, "J3": 9}
    assert metrics.objective_value(Objective.MAKESPAN) == 10
    assert metrics.objective_value(Objective.TOTAL_COMPLETION) == 28


def test_tardiness_uses_positive_part_and_priority_weight() -> None:
    instance = case1_instance()
    # Make J1 tardy by 1 and J2 tardy by 0; J3 due 15 remains on time.
    instance = instance.__class__(
        instance.name,
        tuple(
            job.__class__(
                job.id,
                job.operations,
                job.name,
                job.release_time,
                8 if job.id == "J1" else job.due_date,
                job.priority,
            )
            for job in instance.jobs
        ),
        instance.machines,
        instance.setup_times,
        instance.description,
        instance.metadata,
    )
    metrics = compute_metrics(instance, _schedule())
    assert metrics.total_tardiness == 1
    assert metrics.weighted_tardiness == 2
    assert metrics.tardy_job_count == 1
    assert metrics.on_time_rate == pytest.approx(2 / 3)


def _schedule() -> Schedule:
    rows = [
        ("J1-00", "J1", "M1", 0, 3),
        ("J2-00", "J2", "M2", 0, 2),
        ("J3-00", "J3", "M3", 0, 4),
        ("J1-01", "J1", "M2", 3, 5),
        ("J3-01", "J3", "M1", 4, 6),
        ("J1-02", "J1", "M3", 5, 9),
        ("J2-01", "J2", "M1", 6, 9),
        ("J3-02", "J3", "M2", 6, 9),
        ("J2-02", "J2", "M3", 9, 10),
    ]
    return Schedule(
        tuple(
            ScheduleEntry(op, job, machine, start, end, end - start)
            for op, job, machine, start, end in rows
        )
    )


def test_wip_profile_has_real_event_points() -> None:
    points, maximum, average = wip_profile(case1_instance(), _schedule())
    assert points == [(0, 3), (9, 1), (10, 0)]
    assert maximum == 3
    assert average == pytest.approx(2.8)


def test_time_bucketed_utilization() -> None:
    instance = case1_instance()
    matrix = machine_utilization(instance, _schedule(), bucket_size=5)
    assert matrix["M1"][0] == pytest.approx(0.8)
    assert matrix["M1"][1] == pytest.approx(0.8)
    assert matrix["M3"][1] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        machine_utilization(instance, _schedule(), bucket_size=0)


def test_setup_gap_before_and_result_validation(case2) -> None:
    from smartsched.scheduling.dispatch import DispatchRuleScheduler

    result = DispatchRuleScheduler("MWKR").solve(case2)
    gaps = setup_gap_before(case2, result.schedule)
    assert set(gaps) == {op.id for op in case2.operations}
    assert all(value >= 0 for value in gaps.values())
    report = validate_result(
        case2,
        result.schedule,
        objective=Objective.MAKESPAN,
        claimed_value=result.objective_value,
        metrics_summary=result.metrics.summary(),
    )
    assert report.is_feasible
    bad = validate_result(
        case2,
        result.schedule,
        objective=Objective.MAKESPAN,
        claimed_value=result.objective_value + 1,
        metrics_summary={"makespan": 0},
    )
    assert {"OBJECTIVE_MISMATCH", "METRIC_MISMATCH"} <= bad.codes()


def test_compute_metrics_rejects_incomplete_schedule() -> None:
    schedule = Schedule(tuple(entry for entry in _schedule().entries[:-1]))
    with pytest.raises(ScheduleValidationError, match="不完整"):
        compute_metrics(case1_instance(), schedule)
