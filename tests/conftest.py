from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from smartsched.cases import case1_instance, case2_instance, case3_base_instance  # noqa: E402
from smartsched.models import (  # noqa: E402
    Instance,
    Job,
    Machine,
    Operation,
    Schedule,
    ScheduleEntry,
    UnavailableInterval,
)


@pytest.fixture()
def case1() -> Instance:
    return case1_instance()


@pytest.fixture()
def case2() -> Instance:
    return case2_instance()


@pytest.fixture()
def case3() -> Instance:
    return case3_base_instance()


@pytest.fixture()
def small_setup_instance() -> Instance:
    jobs = (
        Job(
            "A",
            (
                Operation(
                    "A-0",
                    "A",
                    0,
                    "rough",
                    {"M1": 3, "M2": 4},
                    "X",
                ),
                Operation("A-1", "A", 1, "finish", {"M2": 2}, "Y"),
            ),
            due_date=15,
            release_time=1,
        ),
        Job(
            "B",
            (
                Operation("B-0", "B", 0, "cut", {"M1": 2}, "Y"),
                Operation("B-1", "B", 1, "drill", {"M1": 2, "M2": 3}, "X"),
            ),
            due_date=12,
        ),
    )
    return Instance(
        "setup-test",
        jobs,
        (
            Machine(
                "M1",
                available_from=2,
                initial_family="INITIAL",
                unavailable=(UnavailableInterval(5, 7, "breakdown"),),
            ),
            Machine("M2"),
        ),
        setup_times={
            ("INITIAL", "X"): 1,
            ("INITIAL", "Y"): 1,
            ("X", "Y"): 2,
            ("Y", "X"): 3,
        },
    )


@pytest.fixture()
def case1_optimal_schedule() -> Schedule:
    """Hand-checkable optimum for case1, makespan 10, total completion 28."""
    entries = [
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
            ScheduleEntry(operation_id, job_id, machine_id, start, end, end - start)
            for operation_id, job_id, machine_id, start, end in entries
        )
    )
