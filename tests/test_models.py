from __future__ import annotations

import pytest

from smartsched.cases import case1_instance, case2_instance
from smartsched.exceptions import InstanceError
from smartsched.models import (
    Constraint,
    Instance,
    Job,
    Machine,
    Objective,
    Operation,
    Schedule,
    ScheduleEntry,
    UnavailableInterval,
)


def test_case_models_are_valid_and_have_expected_sizes() -> None:
    one = case1_instance()
    two = case2_instance()
    assert one.num_jobs == 3 and one.num_machines == 3
    assert one.num_operations == 9
    assert two.num_jobs == 8 and two.num_machines == 4
    assert two.constraints == frozenset(
        {
            Constraint.FLEXIBLE_MACHINES,
            Constraint.SEQUENCE_DEPENDENT_SETUP,
            Constraint.MACHINE_AVAILABILITY,
            Constraint.JOB_RELEASE_TIMES,
        }
    )


def test_operation_rejects_invalid_processing_time() -> None:
    with pytest.raises(InstanceError):
        Operation("O", "J", 0, "bad", {"M": 0})
    with pytest.raises(InstanceError):
        Operation("O", "J", 0, "bad", {})
    with pytest.raises(InstanceError):
        Operation("O", "J", 0, "bad", {"M": 1.5})


def test_job_requires_contiguous_route_and_matching_job_id() -> None:
    a = Operation("A", "J", 0, "a", {"M": 1})
    b = Operation("B", "J", 2, "b", {"M": 1})
    with pytest.raises(InstanceError):
        Job("J", (a, b))
    with pytest.raises(InstanceError):
        Job("J", (Operation("A", "OTHER", 0, "a", {"M": 1}),))
    with pytest.raises(InstanceError):
        Job("J", (a,), release_time=5, due_date=4)
    with pytest.raises(InstanceError):
        Job("J", (a,), priority=0)


def test_job_sorts_operations_by_sequence() -> None:
    b = Operation("B", "J", 1, "b", {"M": 1})
    a = Operation("A", "J", 0, "a", {"M": 1})
    job = Job("J", (b, a))
    assert job.operation_ids == ("A", "B")


def test_machine_downtime_overlap_is_rejected() -> None:
    with pytest.raises(InstanceError):
        Machine(
            "M",
            unavailable=(
                UnavailableInterval(2, 5),
                UnavailableInterval(4, 6),
            ),
        )
    with pytest.raises(InstanceError):
        UnavailableInterval(5, 5)


def test_instance_rejects_duplicate_ids_and_unknown_machine() -> None:
    op = Operation("O1", "J1", 0, "a", {"M1": 1})
    job = Job("J1", (op,))
    machine = Machine("M1")
    with pytest.raises(InstanceError):
        Instance("x", (job, job), (machine,))
    unknown = Operation("O2", "J2", 0, "a", {"NOPE": 1})
    with pytest.raises(InstanceError):
        Instance("x", (Job("J2", (unknown,)),), (machine,))
    duplicate_op = Operation("O1", "J2", 0, "a", {"M1": 1})
    with pytest.raises(InstanceError):
        Instance("x", (job, Job("J2", (duplicate_op,))), (machine,))
    with pytest.raises(InstanceError):
        Instance("x", (job,), (machine,), setup_times={("A", "B"): -1})


def test_setup_lookup_and_objective_labels() -> None:
    instance = case2_instance()
    assert instance.setup_time("A", "C") == 3
    assert instance.setup_time("unknown", "unknown") == 0
    assert Objective.MAKESPAN.label_zh == "最大完工时间"
    assert Objective.WEIGHTED_TARDINESS.value == "weighted_tardiness"
    assert instance.due_dates_present is True
    assert instance.job_index["J1"].id == "J1"
    assert instance.machine_index["L1"].id == "L1"
    assert instance.operation_index["J1-00"].sequence == 0


def test_schedule_entries_are_immutable_and_sorted() -> None:
    first = ScheduleEntry("A", "J", "M", 5, 7, 2)
    second = ScheduleEntry("B", "K", "M", 0, 1, 1)
    schedule = Schedule((first, second))
    assert [entry.operation_id for entry in schedule.entries] == ["B", "A"]
    assert schedule.makespan == 7
    assert [e.operation_id for e in schedule.by_machine()["M"]] == ["B", "A"]
    with pytest.raises(InstanceError):
        ScheduleEntry("A", "J", "M", 0, 2, 1)
