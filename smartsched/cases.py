"""Built-in teaching and demonstration instances.

The three cases are original SmartSched data, not copies of published
benchmarks.  They intentionally increase in realism:

1. a 3x3 JSSP that can be checked by hand;
2. a flexible machining workshop with setup families, release dates and a
   planned maintenance window;
3. a dynamic workshop used for failure + urgent-order rescheduling.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .dynamic import Breakdown
from .models import (
    DEFAULT_SETUP_FAMILY,
    INITIAL_SETUP_FAMILY,
    Instance,
    Job,
    Machine,
    Operation,
    UnavailableInterval,
)


def _op(
    job_id: str,
    sequence: int,
    name: str,
    durations: dict[str, int],
    family: str,
) -> Operation:
    return Operation(
        id=f"{job_id}-{sequence:02d}",
        job_id=job_id,
        sequence=sequence,
        name=name,
        processing_times=durations,
        setup_family=family,
    )


def _job(
    job_id: str,
    name: str,
    routes: list[tuple[str, dict[str, int], str]],
    *,
    release: int = 0,
    due: int,
    priority: int = 1,
) -> Job:
    operations = tuple(
        _op(job_id, index, operation_name, durations, family)
        for index, (operation_name, durations, family) in enumerate(routes)
    )
    return Job(
        id=job_id,
        name=name,
        operations=operations,
        release_time=release,
        due_date=due,
        priority=priority,
    )


def _machines() -> tuple[Machine, Machine, Machine]:
    return (
        Machine("M1", "车削中心 CNC-L1", initial_family=INITIAL_SETUP_FAMILY),
        Machine("M2", "立式加工中心 VMC-1", initial_family=INITIAL_SETUP_FAMILY),
        Machine("M3", "磨削中心 GR-1", initial_family=INITIAL_SETUP_FAMILY),
    )


def case1_instance() -> Instance:
    """3 jobs x 3 machines, fixed routes, no setup, all released at time 0."""
    jobs = (
        _job(
            "J1",
            "阶梯轴",
            [
                ("粗车", {"M1": 3}, DEFAULT_SETUP_FAMILY),
                ("铣槽", {"M2": 2}, DEFAULT_SETUP_FAMILY),
                ("磨外圆", {"M3": 4}, DEFAULT_SETUP_FAMILY),
            ],
            due=12,
            priority=2,
        ),
        _job(
            "J2",
            "法兰盘",
            [
                ("铣端面", {"M2": 2}, DEFAULT_SETUP_FAMILY),
                ("车外圆", {"M1": 3}, DEFAULT_SETUP_FAMILY),
                ("磨端面", {"M3": 1}, DEFAULT_SETUP_FAMILY),
            ],
            due=10,
            priority=1,
        ),
        _job(
            "J3",
            "齿轮坯",
            [
                ("磨端面", {"M3": 4}, DEFAULT_SETUP_FAMILY),
                ("车外圆", {"M1": 2}, DEFAULT_SETUP_FAMILY),
                ("铣槽", {"M2": 3}, DEFAULT_SETUP_FAMILY),
            ],
            due=15,
            priority=1,
        ),
    )
    return Instance(
        name="案例1：3×3 入门调度 / 3x3 introductory JSSP",
        jobs=jobs,
        machines=_machines(),
        description=(
            "三工件、三设备、每工件三道固定路线工序，释放时间均为 0。"
            "适合用穷举和手算理解优先约束、机器容量与 makespan。"
        ),
        metadata={
            "case": "case1",
            "source": "SmartSched original",
            "known_optimum": {
                "makespan": 10,
                "method": "exhaustive enumeration of all 1,680 operation sequences",
                "verified_by": "CP-SAT 9.15",
            },
        },
    )


def _workshop_machines() -> tuple[Machine, ...]:
    return (
        Machine("L1", "数控车床 CNC-L1", initial_family=INITIAL_SETUP_FAMILY),
        Machine("MC1", "立式加工中心 VMC-1", initial_family=INITIAL_SETUP_FAMILY),
        Machine("MC2", "卧式加工中心 HMC-2", initial_family=INITIAL_SETUP_FAMILY),
        Machine(
            "G1",
            "外圆磨床 GR-1",
            initial_family=INITIAL_SETUP_FAMILY,
            unavailable=(
                UnavailableInterval(32, 38, "计划保养"),
            ),
        ),
    )


def _workshop_setup() -> dict[tuple[str, str], int]:
    return {
        (INITIAL_SETUP_FAMILY, "A"): 1,
        (INITIAL_SETUP_FAMILY, "B"): 1,
        (INITIAL_SETUP_FAMILY, "C"): 1,
        ("A", "B"): 2,
        ("B", "A"): 2,
        ("A", "C"): 3,
        ("C", "A"): 3,
        ("B", "C"): 2,
        ("C", "B"): 2,
    }


def case2_instance() -> Instance:
    """Hydraulic-components flexible job shop with industrial constraints."""
    jobs = (
        _job(
            "J1",
            "液压缸体",
            [
                ("粗车", {"L1": 6, "MC1": 7}, "A"),
                ("铣面", {"MC1": 5, "MC2": 6}, "B"),
                ("钻孔", {"MC1": 4, "MC2": 3}, "C"),
                ("精磨", {"G1": 5}, "C"),
            ],
            due=55,
            priority=2,
        ),
        _job(
            "J2",
            "阀块",
            [
                ("铣面", {"MC1": 4, "MC2": 5}, "B"),
                ("钻孔", {"MC1": 3, "MC2": 4}, "C"),
                ("精磨", {"G1": 4}, "C"),
            ],
            release=2,
            due=45,
        ),
        _job(
            "J3",
            "泵体",
            [
                ("粗车", {"L1": 7}, "A"),
                ("铣面", {"MC1": 6, "MC2": 7}, "B"),
                ("钻孔", {"MC1": 5, "MC2": 4}, "C"),
                ("精磨", {"G1": 6}, "C"),
            ],
            due=60,
        ),
        _job(
            "J4",
            "端盖",
            [
                ("粗车", {"L1": 5}, "A"),
                ("钻孔", {"MC1": 3, "MC2": 3}, "C"),
                ("精磨", {"G1": 4}, "C"),
            ],
            release=5,
            due=50,
        ),
        _job(
            "J5",
            "法兰盘",
            [
                ("粗车", {"L1": 4}, "A"),
                ("铣面", {"MC1": 4, "MC2": 5}, "B"),
                ("钻孔", {"MC1": 3, "MC2": 3}, "C"),
            ],
            due=48,
            priority=2,
        ),
        _job(
            "J6",
            "壳体",
            [
                ("粗车", {"L1": 6}, "A"),
                ("铣面", {"MC1": 5, "MC2": 6}, "B"),
                ("钻孔", {"MC1": 4, "MC2": 4}, "C"),
                ("精磨", {"G1": 5}, "C"),
            ],
            release=8,
            due=65,
        ),
        _job(
            "J7",
            "连接件",
            [
                ("粗车", {"L1": 3}, "A"),
                ("钻孔", {"MC1": 2, "MC2": 3}, "C"),
            ],
            release=3,
            due=35,
            priority=3,
        ),
        _job(
            "J8",
            "阀芯",
            [
                ("粗车", {"L1": 4}, "A"),
                ("铣面", {"MC1": 5}, "B"),
                ("精磨", {"G1": 3}, "C"),
            ],
            release=6,
            due=42,
            priority=2,
        ),
    )
    return Instance(
        name="案例2：液压零部件柔性加工车间 / Flexible machining workshop",
        jobs=jobs,
        machines=_workshop_machines(),
        setup_times=_workshop_setup(),
        description=(
            "8 个订单、4 台设备，部分工序可在立式/卧式加工中心间选择；"
            "包含 A/B/C 换型族、订单优先级、释放时间与 G1 计划保养窗口。"
        ),
        metadata={"case": "case2", "source": "SmartSched original"},
    )


def case3_base_instance() -> Instance:
    """Base schedule for the dynamic failure + urgent-order scenario."""
    jobs = (
        _job(
            "D1",
            "主轴套",
            [
                ("粗车", {"L1": 5}, "A"),
                ("铣面", {"MC1": 4}, "B"),
                ("精磨", {"G1": 4}, "C"),
            ],
            due=35,
            priority=2,
        ),
        _job(
            "D2",
            "端盖",
            [
                ("铣面", {"MC1": 3}, "B"),
                ("钻孔", {"MC1": 2}, "C"),
            ],
            due=24,
            priority=2,
        ),
        _job(
            "D3",
            "泵壳",
            [
                ("粗车", {"L1": 4}, "A"),
                ("钻孔", {"MC1": 3}, "C"),
                ("精磨", {"G1": 3}, "C"),
            ],
            due=34,
        ),
        _job(
            "D4",
            "法兰",
            [
                ("粗车", {"L1": 3}, "A"),
                ("铣面", {"MC1": 4}, "B"),
            ],
            due=28,
        ),
        _job(
            "D5",
            "阀体",
            [
                ("铣面", {"MC1": 5}, "B"),
                ("钻孔", {"MC1": 3}, "C"),
            ],
            due=32,
            priority=2,
        ),
        _job(
            "D6",
            "齿轮轴",
            [
                ("粗车", {"L1": 6}, "A"),
                ("精磨", {"G1": 4}, "C"),
            ],
            due=38,
            priority=2,
        ),
    )
    return Instance(
        name="案例3：动态调度基线车间 / Dynamic workshop baseline",
        jobs=jobs,
        machines=(
            Machine("L1", "数控车床 CNC-L1", initial_family=INITIAL_SETUP_FAMILY),
            Machine("MC1", "立式加工中心 VMC-1", initial_family=INITIAL_SETUP_FAMILY),
            Machine("G1", "外圆磨床 GR-1", initial_family=INITIAL_SETUP_FAMILY),
        ),
        setup_times=_workshop_setup(),
        description=(
            "用于故障与紧急插单实验的 6 订单基线。"
            "在 t=12 时 MC1 发生故障，并到达一个新订单。"
        ),
        metadata={"case": "case3-base", "source": "SmartSched original"},
    )


def case3_urgent_job() -> Job:
    """Urgent repair order used by the dynamic scenario."""
    return _job(
        "U1",
        "紧急返修订单",
        [
            ("粗车", {"L1": 3}, "A"),
            ("钻孔", {"MC1": 2}, "C"),
            ("精磨", {"G1": 2}, "C"),
        ],
        release=12,
        due=26,
        priority=5,
    )


@dataclass(frozen=True)
class DynamicTemplate:
    instance: Instance
    decision_time: int
    breakdown: Breakdown
    urgent_job: Job


def case3_dynamic_template() -> DynamicTemplate:
    return DynamicTemplate(
        instance=case3_base_instance(),
        decision_time=12,
        breakdown=Breakdown("MC1", start=12, end=20, reason="主轴报警停机维修"),
        urgent_job=case3_urgent_job(),
    )


CaseFactory = Callable[[], Instance]

CASE_FACTORIES: dict[str, CaseFactory] = {
    "case1": case1_instance,
    "case2": case2_instance,
    "case3_base": case3_base_instance,
}

CASE_TITLES = {
    "case1": "案例1 · 3×3 入门",
    "case2": "案例2 · 柔性加工车间",
    "case3_base": "案例3 · 动态调度基线",
}


def get_case(name: str) -> Instance:
    try:
        return CASE_FACTORIES[name]()
    except KeyError as exc:
        raise KeyError(
            f"未知内置案例 {name!r}，可选：{sorted(CASE_FACTORIES)}"
        ) from exc


def list_cases() -> list[str]:
    return list(CASE_FACTORIES)
