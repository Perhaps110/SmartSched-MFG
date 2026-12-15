from __future__ import annotations

from dataclasses import replace

import pytest

from smartsched.exceptions import ScheduleValidationError
from smartsched.models import Schedule, ScheduleEntry
from smartsched.scheduling.dispatch import DispatchRuleScheduler
from smartsched.validator import frozen_violations, validate_result, validate_schedule


def _entries(schedule):
    return list(schedule.entries)


def test_validator_accepts_all_dispatch_rules(case1) -> None:
    for rule in ("FCFS", "SPT", "LPT", "EDD", "MWKR"):
        result = DispatchRuleScheduler(rule).solve(case1)
        report = validate_schedule(case1, result.schedule)
        assert report.is_feasible, report.issues


def test_validator_reports_missing_and_duplicate(case1, case1_optimal_schedule) -> None:
    entries = _entries(case1_optimal_schedule)
    missing = validate_schedule(case1, Schedule(tuple(entries[:-1])))
    assert "MISSING_OPERATION" in missing.codes()
    duplicate = validate_schedule(case1, Schedule(tuple(entries) + (entries[0],)))
    assert "DUPLICATE_OPERATION" in duplicate.codes()
    with_unknown = Schedule(tuple(entries) + (ScheduleEntry("X", "J1", "M1", 0, 1, 1),))
    assert "UNKNOWN_OPERATION" in validate_schedule(case1, with_unknown).codes()


def test_validator_reports_precedence_and_machine_overlap(case1, case1_optimal_schedule) -> None:
    entries = _entries(case1_optimal_schedule)
    # Move J2-02 to start before J2-01 ends.
    entries[-1] = replace(entries[-1], start=8, end=9)
    report = validate_schedule(case1, Schedule(tuple(entries)))
    assert "PRECEDENCE_VIOLATION" in report.codes()
    # Force two M1 operations to overlap.
    entries = _entries(case1_optimal_schedule)
    entries[4] = replace(entries[4], start=2, end=4)  # J3-01 on M1
    report = validate_schedule(case1, Schedule(tuple(entries)))
    assert "MACHINE_OVERLAP" in report.codes()


def test_validator_reports_eligibility_and_processing_time(case1, case1_optimal_schedule) -> None:
    entries = _entries(case1_optimal_schedule)
    entries[0] = replace(entries[0], machine_id="M2")
    report = validate_schedule(case1, Schedule(tuple(entries)))
    assert "INELIGIBLE_MACHINE" in report.codes()
    entries = _entries(case1_optimal_schedule)
    entries[0] = replace(entries[0], processing_time=99, end=99)
    report = validate_schedule(case1, Schedule(tuple(entries)))
    assert "PROCESSING_TIME_MISMATCH" in report.codes()


def test_validator_reports_release_downtime_and_setup(small_setup_instance) -> None:
    from smartsched.scheduling.dispatch import DispatchRuleScheduler

    result = DispatchRuleScheduler("MWKR").solve(small_setup_instance)
    assert validate_schedule(small_setup_instance, result.schedule).is_feasible
    entries = _entries(result.schedule)
    # Move A-0 (frozen) before its release time.
    first = next(e for e in entries if e.operation_id == "A-0")
    entries[entries.index(first)] = replace(
        first, start=0, end=first.processing_time
    )
    report = validate_schedule(small_setup_instance, Schedule(tuple(entries)))
    assert "RELEASE_TIME_VIOLATION" in report.codes()
    # Put a whole operation inside the M1 downtime [5, 7).
    entries = _entries(result.schedule)
    target = next(e for e in entries if e.machine_id == "M1" and e.operation_id != first.operation_id)
    entries[entries.index(target)] = replace(
        target, start=5, end=5 + target.processing_time
    )
    report = validate_schedule(small_setup_instance, Schedule(tuple(entries)))
    assert "DOWNTIME_VIOLATION" in report.codes()


def test_validator_catches_initial_setup_and_job_mismatch(small_setup_instance) -> None:
    from smartsched.scheduling.dispatch import DispatchRuleScheduler

    result = DispatchRuleScheduler("MWKR").solve(small_setup_instance)
    entries = _entries(result.schedule)
    machine_one = next(e for e in entries if e.machine_id == "M1")
    entries[entries.index(machine_one)] = replace(
        machine_one,
        start=1,
        end=1 + machine_one.processing_time,
    )
    report = validate_schedule(small_setup_instance, Schedule(tuple(entries)))
    assert {"INITIAL_SETUP_VIOLATION", "AVAILABLE_FROM_VIOLATION"} & report.codes()
    entries = _entries(result.schedule)
    entries[0] = replace(entries[0], job_id="WRONG")
    assert "JOB_MISMATCH" in validate_schedule(
        small_setup_instance, Schedule(tuple(entries))
    ).codes()


def test_frozen_violations(case1, case1_optimal_schedule) -> None:
    entries = _entries(case1_optimal_schedule)
    frozen = {entries[0].operation_id, entries[1].operation_id}
    assert frozen_violations(case1_optimal_schedule, frozen, case1_optimal_schedule) == []
    moved = list(entries)
    moved[0] = replace(moved[0], start=0, end=2, processing_time=2)
    violations = frozen_violations(
        case1_optimal_schedule, frozen, Schedule(tuple(moved))
    )
    assert any(issue.code == "FROZEN_OPERATION_MOVED" for issue in violations)


def test_validation_report_helpers_and_unknown_cases(case1, case1_optimal_schedule) -> None:
    entries = list(case1_optimal_schedule.entries)
    valid = validate_schedule(case1, case1_optimal_schedule)
    assert valid.errors == valid.issues
    valid.raise_for_errors()

    # Unknown device, unknown metric and early return for an invalid schedule.
    unknown_machine = list(entries)
    unknown_machine[0] = replace(unknown_machine[0], machine_id="NO-SUCH-MACHINE")
    report = validate_schedule(case1, Schedule(tuple(unknown_machine)))
    assert "UNKNOWN_MACHINE" in report.codes()
    early = validate_result(
        case1,
        Schedule(tuple(unknown_machine)),
        claimed_value=999,
        metrics_summary={"unknown_metric": 1},
    )
    assert "UNKNOWN_MACHINE" in early.codes()
    bad_metric = validate_result(
        case1,
        case1_optimal_schedule,
        metrics_summary={"unknown_metric": 1},
    )
    assert "UNKNOWN_METRIC" in bad_metric.codes()

    # Exercise the summarized error message and its "more than 8" suffix.
    many_duplicates = tuple(entries + entries[:9])
    bad_report = validate_schedule(case1, Schedule(many_duplicates))
    assert len(bad_report.issues) > 8
    with pytest.raises(ScheduleValidationError, match="另有"):
        bad_report.raise_for_errors()

    # An instance may contain a machine with no scheduled operations.
    from dataclasses import replace as dataclass_replace

    from smartsched.models import Machine

    with_spare = dataclass_replace(
        case1, machines=case1.machines + (Machine("SPARE"),)
    )
    assert validate_schedule(with_spare, case1_optimal_schedule).is_feasible


def test_frozen_violations_covers_bad_inputs(case1, case1_optimal_schedule) -> None:
    issues = frozen_violations(
        case1_optimal_schedule,
        ["NOT-IN-ORIGINAL"],
        case1_optimal_schedule,
    )
    assert [issue.code for issue in issues] == ["FROZEN_NOT_IN_ORIGINAL"]
    short = Schedule(case1_optimal_schedule.entries[:-1])
    lost = frozen_violations(
        case1_optimal_schedule,
        [case1_optimal_schedule.entries[-1].operation_id],
        short,
    )
    assert lost[0].code == "FROZEN_OPERATION_LOST"
