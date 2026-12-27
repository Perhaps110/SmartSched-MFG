"""Core data model for SmartSched.

Everything in the optimisation layer depends only on this module (plus the
standard library), so the scheduling core can be imported without Streamlit,
Plotly or any UI dependency.

Time is modelled as a non-negative integer measured in a user-chosen unit
(normally minutes).  Integer time keeps the CP-SAT model exact.  The heuristic
algorithms also use the same unit, so all algorithms are directly comparable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from types import MappingProxyType
from typing import Any, Iterable, Mapping

from .exceptions import InstanceError

DEFAULT_SETUP_FAMILY = "default"
INITIAL_SETUP_FAMILY = "INITIAL"


class Objective(str, Enum):
    """Single-objective targets supported by the unified solver interface."""

    MAKESPAN = "makespan"
    TOTAL_COMPLETION = "total_completion_time"
    TOTAL_TARDINESS = "total_tardiness"
    WEIGHTED_TARDINESS = "weighted_tardiness"

    @property
    def label_zh(self) -> str:
        return {
            Objective.MAKESPAN: "最大完工时间",
            Objective.TOTAL_COMPLETION: "总完工时间",
            Objective.TOTAL_TARDINESS: "总拖期时间",
            Objective.WEIGHTED_TARDINESS: "加权总拖期时间",
        }[self]


class Constraint(str, Enum):
    """Hard modelling features that an algorithm must explicitly support."""

    FLEXIBLE_MACHINES = "flexible_machines"
    SEQUENCE_DEPENDENT_SETUP = "sequence_dependent_setup"
    MACHINE_AVAILABILITY = "machine_availability"
    JOB_RELEASE_TIMES = "job_release_times"


@dataclass(frozen=True, slots=True)
class UnavailableInterval:
    """A closed-open planned downtime window ``[start, end)`` on a machine."""

    start: int
    end: int
    reason: str = ""

    def __post_init__(self) -> None:
        if type(self.start) is not int or type(self.end) is not int:
            raise InstanceError("设备不可用时间必须是整数。")
        if self.start < 0:
            raise InstanceError("设备不可用时间不能为负数。")
        if self.end <= self.start:
            raise InstanceError("设备不可用区间的结束时间必须晚于开始时间。")

    @property
    def duration(self) -> int:
        return self.end - self.start


@dataclass(frozen=True, slots=True)
class Operation:
    """One manufacturing operation with machine-dependent processing times.

    Parameters
    ----------
    id:
        Globally unique operation identifier.
    job_id:
        Identifier of the owning job.
    sequence:
        Zero-based position inside the job's route.
    name:
        Human-readable operation name, e.g. ``"粗车"``.
    processing_times:
        Mapping ``machine_id -> duration``.  Only listed machines are eligible.
    setup_family:
        Family used by sequence-dependent changeovers.  Consecutive operations
        on a machine require ``setup_times[(prev_family, next_family)]``.
    """

    id: str
    job_id: str
    sequence: int
    name: str
    processing_times: Mapping[str, int]
    setup_family: str = DEFAULT_SETUP_FAMILY

    def __post_init__(self) -> None:
        if not self.id:
            raise InstanceError("工序编号不能为空。")
        if not self.job_id:
            raise InstanceError("工序必须属于一个工件。")
        if type(self.sequence) is not int or self.sequence < 0:
            raise InstanceError("工序序号必须是非负整数。")
        if not self.processing_times:
            raise InstanceError(f"工序 {self.id} 至少需要一台可加工设备。")
        clean: dict[str, int] = {}
        for machine_id, duration in self.processing_times.items():
            if not machine_id:
                raise InstanceError(f"工序 {self.id} 包含空的设备编号。")
            if not isinstance(duration, int) or isinstance(duration, bool):
                raise InstanceError(f"工序 {self.id} 的加工时间必须是整数。")
            if duration <= 0:
                raise InstanceError(f"工序 {self.id} 的加工时间必须为正数。")
            clean[machine_id] = duration
        object.__setattr__(self, "processing_times", MappingProxyType(clean))
        if not self.setup_family:
            raise InstanceError(f"工序 {self.id} 的换型族不能为空。")

    @property
    def eligible_machines(self) -> tuple[str, ...]:
        return tuple(self.processing_times.keys())

    def duration(self, machine_id: str) -> int:
        try:
            return self.processing_times[machine_id]
        except KeyError as exc:  # pragma: no cover - defensive guard
            raise InstanceError(
                f"工序 {self.id} 不能在设备 {machine_id} 上加工。"
            ) from exc

    @property
    def min_duration(self) -> int:
        return min(self.processing_times.values())

    @property
    def max_duration(self) -> int:
        return max(self.processing_times.values())

    @property
    def fastest_machine(self) -> str:
        # max() with a key keeps insertion order for ties, which makes the
        # interpretation of dispatch rules deterministic.
        return max(self.processing_times, key=lambda m: -self.processing_times[m])


@dataclass(frozen=True, slots=True)
class Job:
    """A production order and its ordered operation route."""

    id: str
    operations: tuple[Operation, ...]
    name: str = ""
    release_time: int = 0
    due_date: int | None = None
    priority: int = 1
    # 滚动调度会推迟剩余任务的可开工时刻，但保留接单时承诺的交期。
    original_release_time: int | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        if not self.id:
            raise InstanceError("工件编号不能为空。")
        if not self.operations:
            raise InstanceError(f"工件 {self.id} 至少需要一道工序。")
        ops = tuple(sorted(self.operations, key=lambda op: op.sequence))
        expected = list(range(len(ops)))
        if [op.sequence for op in ops] != expected:
            raise InstanceError(
                f"工件 {self.id} 的工序序号必须从 0 连续递增。"
            )
        object.__setattr__(self, "operations", ops)
        for op in ops:
            if op.job_id != self.id:
                raise InstanceError(
                    f"工序 {op.id} 的 job_id={op.job_id!r} 与所属工件 {self.id!r} 不一致。"
                )
        if type(self.release_time) is not int or self.release_time < 0:
            raise InstanceError("工件释放时间必须是非负整数。")
        if type(self.priority) is not int or self.priority < 1:
            raise InstanceError("工件优先级必须是不小于 1 的整数。")
        origin = self.original_release_time
        if origin is not None and (type(origin) is not int or not 0 <= origin <= self.release_time):
            raise InstanceError("原订单释放时间必须在 0 和实际释放时间之间。")
        if self.due_date is not None:
            if type(self.due_date) is not int:
                raise InstanceError("交货期必须是整数或 None。")
            if self.due_date < (self.release_time if origin is None else origin):
                raise InstanceError(
                    f"工件 {self.id} 的交货期早于释放时间，数据不合理。"
                )

    @property
    def operation_ids(self) -> tuple[str, ...]:
        return tuple(op.id for op in self.operations)

    @property
    def total_min_processing(self) -> int:
        return sum(op.min_duration for op in self.operations)


@dataclass(frozen=True, slots=True)
class Machine:
    """A machine with a start date, initial setup family and downtime."""

    id: str
    name: str = ""
    available_from: int = 0
    initial_family: str = INITIAL_SETUP_FAMILY
    unavailable: tuple[UnavailableInterval, ...] = ()

    def __post_init__(self) -> None:
        if not self.id:
            raise InstanceError("设备编号不能为空。")
        if type(self.available_from) is not int or self.available_from < 0:
            raise InstanceError("设备可用起始时间必须是非负整数。")
        if not self.initial_family:
            raise InstanceError("设备的初始换型族不能为空。")
        intervals = tuple(sorted(self.unavailable, key=lambda item: item.start))
        for previous, current in zip(intervals, intervals[1:]):
            if current.start < previous.end:
                raise InstanceError(
                    f"设备 {self.id} 的不可用区间存在重叠："
                    f"[{previous.start}, {previous.end}) 与 "
                    f"[{current.start}, {current.end})。"
                )
        object.__setattr__(self, "unavailable", intervals)

    @property
    def unavailable_times(self) -> tuple[tuple[int, int], ...]:
        return tuple((item.start, item.end) for item in self.unavailable)


@dataclass(frozen=True)
class Instance:
    """A complete scheduling instance and its provenance metadata."""

    name: str
    jobs: tuple[Job, ...]
    machines: tuple[Machine, ...]
    setup_times: Mapping[tuple[str, str], int] = field(default_factory=dict)
    description: str = ""
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.name:
            raise InstanceError("实例名称不能为空。")
        if not self.jobs:
            raise InstanceError("实例至少需要一个工件。")
        if not self.machines:
            raise InstanceError("实例至少需要一台设备。")

        job_ids = [job.id for job in self.jobs]
        if len(set(job_ids)) != len(job_ids):
            raise InstanceError("工件编号必须唯一。")
        machine_ids = [machine.id for machine in self.machines]
        if len(set(machine_ids)) != len(machine_ids):
            raise InstanceError("设备编号必须唯一。")

        operation_ids: set[str] = set()
        machine_set = set(machine_ids)
        for job in self.jobs:
            for operation in job.operations:
                if operation.id in operation_ids:
                    raise InstanceError(f"工序编号重复：{operation.id}")
                operation_ids.add(operation.id)
                unknown = set(operation.eligible_machines) - machine_set
                if unknown:
                    raise InstanceError(
                        f"工序 {operation.id} 引用了不存在的设备：{sorted(unknown)}"
                    )

        clean_setup: dict[tuple[str, str], int] = {}
        for key, value in self.setup_times.items():
            if not (isinstance(key, tuple) and len(key) == 2):
                raise InstanceError("setup_times 的键必须是 (from_family, to_family)。")
            if not isinstance(value, int) or isinstance(value, bool) or value < 0:
                raise InstanceError("换型时间必须是非负整数。")
            clean_setup[(str(key[0]), str(key[1]))] = value
        object.__setattr__(self, "setup_times", MappingProxyType(clean_setup))
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    # ------------------------------------------------------------------
    # Basic lookups and derived properties
    # ------------------------------------------------------------------
    @property
    def operations(self) -> tuple[Operation, ...]:
        return tuple(op for job in self.jobs for op in job.operations)

    @property
    def operation_index(self) -> dict[str, Operation]:
        return {op.id: op for job in self.jobs for op in job.operations}

    @property
    def job_index(self) -> dict[str, Job]:
        return {job.id: job for job in self.jobs}

    @property
    def machine_index(self) -> dict[str, Machine]:
        return {machine.id: machine for machine in self.machines}

    @property
    def num_jobs(self) -> int:
        return len(self.jobs)

    @property
    def num_machines(self) -> int:
        return len(self.machines)

    @property
    def num_operations(self) -> int:
        return sum(len(job.operations) for job in self.jobs)

    @property
    def machines_by_id(self) -> dict[str, Machine]:
        return self.machine_index

    @property
    def due_dates_present(self) -> bool:
        return all(job.due_date is not None for job in self.jobs)

    def setup_time(self, from_family: str, to_family: str) -> int:
        """Return the required changeover gap between two operation families."""
        return int(self.setup_times.get((from_family, to_family), 0))

    @property
    def constraints(self) -> frozenset[Constraint]:
        """Hard features present in the instance, used for capability checks."""
        features: set[Constraint] = set()
        if any(len(op.processing_times) > 1 for op in self.operations):
            features.add(Constraint.FLEXIBLE_MACHINES)
        if any(value > 0 for value in self.setup_times.values()):
            features.add(Constraint.SEQUENCE_DEPENDENT_SETUP)
        if any(
            machine.unavailable or machine.available_from > 0
            for machine in self.machines
        ):
            features.add(Constraint.MACHINE_AVAILABILITY)
        if any(job.release_time > 0 for job in self.jobs):
            features.add(Constraint.JOB_RELEASE_TIMES)
        return frozenset(features)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to the stable, human-readable ``smartsched.instance/v1`` form."""
        return {
            "schema": "smartsched.instance/v1",
            "name": self.name,
            "description": self.description,
            "jobs": [
                {
                    "id": job.id,
                    "name": job.name,
                    "release_time": job.release_time,
                    **({"original_release_time": job.original_release_time}
                       if job.original_release_time is not None else {}),
                    "due_date": job.due_date,
                    "priority": job.priority,
                    "operations": [
                        {
                            "id": op.id,
                            "name": op.name,
                            "sequence": op.sequence,
                            "processing_times": dict(op.processing_times),
                            "setup_family": op.setup_family,
                        }
                        for op in job.operations
                    ],
                }
                for job in self.jobs
            ],
            "machines": [
                {
                    "id": machine.id,
                    "name": machine.name,
                    "available_from": machine.available_from,
                    "initial_family": machine.initial_family,
                    "unavailable": [
                        {
                            "start": interval.start,
                            "end": interval.end,
                            "reason": interval.reason,
                        }
                        for interval in machine.unavailable
                    ],
                }
                for machine in self.machines
            ],
            "setup_times": [
                {"from": source, "to": target, "duration": duration}
                for (source, target), duration in sorted(self.setup_times.items())
            ],
            "metadata": dict(self.metadata),
        }


@dataclass(frozen=True, slots=True)
class ScheduleEntry:
    """A scheduled processing operation. Setup gaps are not separate entries."""

    operation_id: str
    job_id: str
    machine_id: str
    start: int
    end: int
    processing_time: int

    def __post_init__(self) -> None:
        if self.start < 0:
            raise InstanceError("工序开始时间不能为负数。")
        if self.end <= self.start:
            raise InstanceError("工序结束时间必须晚于开始时间。")
        if self.end - self.start != self.processing_time:
            raise InstanceError(
                f"工序 {self.operation_id} 的区间长度与加工时间不一致。"
            )

    @property
    def duration(self) -> int:
        return self.end - self.start


@dataclass(frozen=True)
class Schedule:
    """A complete schedule; ordering is intentionally not assumed by the core."""

    entries: tuple[ScheduleEntry, ...]

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "entries",
            tuple(sorted(self.entries, key=lambda e: (e.start, e.machine_id, e.operation_id))),
        )

    def by_machine(self) -> dict[str, list[ScheduleEntry]]:
        grouped: dict[str, list[ScheduleEntry]] = {}
        for entry in self.entries:
            grouped.setdefault(entry.machine_id, []).append(entry)
        for rows in grouped.values():
            rows.sort(key=lambda e: e.start)
        return grouped

    def by_job(self) -> dict[str, list[ScheduleEntry]]:
        grouped: dict[str, list[ScheduleEntry]] = {}
        for entry in self.entries:
            grouped.setdefault(entry.job_id, []).append(entry)
        for rows in grouped.values():
            rows.sort(key=lambda e: e.start)
        return grouped

    @property
    def makespan(self) -> int:
        return max((entry.end for entry in self.entries), default=0)

    def entry_by_operation(self) -> dict[str, ScheduleEntry]:
        return {entry.operation_id: entry for entry in self.entries}


def iter_job_operations(jobs: Iterable[Job]) -> Iterable[Operation]:
    for job in jobs:
        yield from job.operations
