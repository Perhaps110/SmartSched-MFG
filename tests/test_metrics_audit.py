"""Cross-check two independent computations, including data with no calendar capacity."""

from __future__ import annotations

from dataclasses import replace
from math import inf, nan

import pytest

from smartsched.metrics import compute_metrics
from smartsched.models import (
    Instance,
    Job,
    Machine,
    Objective,
    Operation,
    Schedule,
    ScheduleEntry,
    UnavailableInterval,
)
from smartsched.scheduling.dispatch import DispatchRuleScheduler
from smartsched.validator import validate_result, validate_schedule


def test_availability_clipping_and_wip_boundaries():
    # [0,10). MA ready at 2, down until 3 and again from 7. Capacity = 4.
    # MB starts at 5 and works to 10. MC is unavailable for the entire schedule.
    ma = Machine(
        "MA",
        available_from=2,
        unavailable=(UnavailableInterval(0, 3), UnavailableInterval(7, 15), UnavailableInterval(18, 20)),
    )
    mb = Machine("MB", available_from=5)
    mc = Machine("MC", available_from=13)
    a = Job("A", (Operation("a", "A", 0, "a", {"MA": 2}),), release_time=2, due_date=4, priority=4)
    b = Job("B", (Operation("b", "B", 0, "b", {"MB": 5}),))
    p = Instance("calendar", (a, b), (ma, mb, mc))
    schedule = Schedule((ScheduleEntry("a", "A", "MA", 3, 5, 2), ScheduleEntry("b", "B", "MB", 5, 10, 5)))
    m = compute_metrics(p, schedule)
    assert m.available_time_by_machine == {"MA": 4, "MB": 5, "MC": 0}
    assert m.available_idle_by_machine == {"MA": 2, "MB": 0, "MC": 0}
    assert m.available_utilization_by_machine == {"MA": 0.5, "MB": 1.0, "MC": None}
    assert m.available_utilization == pytest.approx(7 / 9)
    assert m.average_utilization == pytest.approx(7 / 30)
    assert m.idle_time_by_machine == {"MA": 8, "MB": 5, "MC": 10}
    assert m.due_job_count == 1 and m.weighted_tardiness == 4
    assert m.max_wip == 1 and m.average_wip == pytest.approx(0.7)
    assert validate_result(p, schedule, metrics_summary=m.audit_values()).is_feasible
    report = validate_result(p, schedule, objective=Objective.TOTAL_TARDINESS, claimed_value=1)
    assert "MISSING_DUE_DATE" in report.codes()


def test_independent_audit_of_every_metric(case2, monkeypatch):
    result = DispatchRuleScheduler("MWKR").solve(case2)
    values = result.metrics.audit_values()

    # Any use of the reporting function would be a circular validation.
    def disabled(*args, **kwargs):
        raise AssertionError("validator must not call reporting functions")

    monkeypatch.setattr("smartsched.metrics.compute_metrics", disabled)
    monkeypatch.setattr("smartsched.metrics.wip_profile", disabled)
    for objective in Objective:
        report = validate_result(
            case2,
            result.schedule,
            objective=objective,
            claimed_value=result.metrics.objective_value(objective),
            metrics_summary=values,
        )
        assert report.is_feasible, report.issues
    for name, original in values.items():
        if isinstance(original, dict):
            tampered = {**original, next(iter(original)): nan}
        else:
            tampered = nan
        report = validate_result(case2, result.schedule, metrics_summary={name: tampered})
        assert report.codes() == {"METRIC_MISMATCH"}, name
    malformed = {"job_completion_times": {}, "average_wip": 10**500, "max_wip": False}
    assert len(validate_result(case2, result.schedule, metrics_summary=malformed).issues) == 3


@pytest.mark.parametrize("claim", [nan, inf, -inf, "10", True])
def test_reject_invalid_objective_claims(case1, case1_optimal_schedule, claim):
    report = validate_result(case1, case1_optimal_schedule, objective=Objective.MAKESPAN, claimed_value=claim)
    assert report.codes() == {"OBJECTIVE_MISMATCH"}


def test_reject_missing_or_malformed_claim_identifiers(case1, case1_optimal_schedule):
    for params in (dict(claimed_value=0), dict(objective="unsupported")):
        report = validate_result(case1, case1_optimal_schedule, **params)
        assert "UNKNOWN_OBJECTIVE" in report.codes()
    report = validate_result(case1, case1_optimal_schedule, metrics_summary=["makespan"])
    assert "INVALID_METRICS" in report.codes()


def test_reject_malformed_entries(case1, case1_optimal_schedule):
    first, *others = case1_optimal_schedule.entries
    for value in (0.0, False):
        row = replace(first, start=value)
        assert "INVALID_TIME" in validate_schedule(case1, Schedule((row, *others))).codes()
    blank = replace(first, job_id="")
    assert "INVALID_ENTRY" in validate_schedule(case1, Schedule((blank, *others))).codes()
