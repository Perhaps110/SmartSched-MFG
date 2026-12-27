"""续做语义由独立校验器复核，不依赖重排器构造测试数据。"""

from dataclasses import replace

from smartsched.models import (
    Instance,
    Job,
    Machine,
    Operation,
    Schedule,
    ScheduleEntry,
    UnavailableInterval,
)
from smartsched.validator import validate_result, validate_schedule


def _plan() -> tuple[Instance, Schedule]:
    route = (
        Operation("O", "A", 0, "切削", {"M": 2}),
        Operation("P", "A", 1, "续做", {"M": 2, "N": 2}),
        Operation("Q", "A", 2, "检测", {"M": 1}),
    )
    other = Job("B", (Operation("K", "B", 0, "切削", {"M": 1}),))
    stops = (UnavailableInterval(2, 3), UnavailableInterval(3, 4))
    instance = Instance(
        "维修后续做",
        (Job("A", route), other),
        (Machine("M", unavailable=stops), Machine("N")),
        metadata={"resume_groups": {"O": ["O", "P"]}},
    )
    schedule = Schedule(
        (
            ScheduleEntry("O", "A", "M", 0, 2, 2),
            ScheduleEntry("P", "A", "M", 4, 6, 2),
            ScheduleEntry("K", "B", "M", 6, 7, 1),
            ScheduleEntry("Q", "A", "M", 7, 8, 1),
        )
    )
    return instance, schedule


def test_resume_must_use_first_available_slot_on_original_machine():
    instance, schedule = _plan()
    assert validate_result(instance, schedule).is_feasible
    first, part, other, last = schedule.entries
    delayed = Schedule(
        (
            first,
            replace(other, start=4, end=5),
            replace(part, start=5, end=7),
            last,
        )
    )
    moved = Schedule((first, replace(part, machine_id="N"), other, last))
    for plan in (delayed, moved):
        assert validate_result(instance, plan).codes() == {"RESUME_VIOLATION"}
        for metadata in ({}, {"resume_groups": {}}):
            assert validate_schedule(replace(instance, metadata=metadata), plan).is_feasible

    # 若停机前已经空闲了一段时间，不能将这段空闲算作维修。
    machine = Machine("M", unavailable=(UnavailableInterval(3, 4),))
    idle = replace(instance, machines=(machine, Machine("N")))
    assert validate_schedule(idle, schedule).codes() == {"RESUME_VIOLATION"}


def test_resume_groups_require_distinct_consecutive_operations():
    instance, schedule = _plan()
    for groups in (
        None,
        [],
        {"O": []},
        {"O": ["O"]},
        {"O": "OP"},
        {"X": ["O", "P"]},
        {"O": ["O", []]},
        {"O": ["O", "X"]},
        {"O": ["O", "K"]},
        {"O": ["O", "Q"]},
        {"O": ["O", "P"], "P": ["P", "Q"]},
    ):
        malformed = replace(instance, metadata={"resume_groups": groups})
        assert validate_schedule(malformed, schedule).codes() == {"INVALID_RESUME_GROUP"}


def test_downtime_sweep_reports_all_collisions_even_when_tasks_overlap():
    instance, schedule = _plan()
    first, part, other, last = schedule.entries
    bad = Schedule((replace(first, start=2, end=4), replace(other, start=3, end=4), part, last))
    report = validate_schedule(replace(instance, metadata={}), bad)
    hits = [issue.operation_id for issue in report.issues if issue.code == "DOWNTIME_VIOLATION"]
    assert sorted(hits) == ["K", "O", "O"]
