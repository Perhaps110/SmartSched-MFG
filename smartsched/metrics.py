"""Industrial-engineering metrics for a feasible schedule.

Definitions used consistently by the teacher documents, the validator and the
web application:

* processing time = ``p_ij`` (actual machining only);
* waiting time = start time minus the moment the job became ready;
* flow time = completion time minus release time = processing + waiting;
* completion time = end of the job's last operation;
* tardiness = ``max(0, C_j - d_j)``.

The setup gap is a minimum separation between consecutive operations on a
machine.  It is not a separate processing operation, so it appears as waiting
time rather than as processing time.

The historical utilization and idle fields use the full [0, Cmax) window.
Fields prefixed with available_ exclude unavailable time and the delay before
a machine is ready. A machine with no available time has no utilization ratio.
Tardiness and on-time statistics describe only jobs with known due dates.

"""

from __future__ import annotations

from dataclasses import dataclass
from statistics import pstdev
from types import MappingProxyType
from typing import Mapping

from .exceptions import ScheduleValidationError
from .models import Instance, Objective, Schedule, ScheduleEntry


@dataclass(frozen=True)
class Metrics:
    """Scalar and per-resource performance indicators."""

    makespan: int
    total_completion_time: int
    total_flow_time: int
    average_flow_time: float
    total_waiting_time: int
    total_processing_time: int
    total_required_setup_time: int
    total_tardiness: int
    weighted_tardiness: int
    on_time_rate: float | None
    tardy_job_count: int
    average_utilization: float
    utilization_by_machine: Mapping[str, float]
    idle_time_by_machine: Mapping[str, int]
    processing_time_by_machine: Mapping[str, int]
    load_balance_rate: float
    load_cv: float
    bottleneck_machine: str
    bottleneck_load: int
    max_wip: int
    average_wip: float
    job_completion_times: Mapping[str, int]
    job_flow_times: Mapping[str, int]
    due_job_count: int
    available_utilization: float | None
    available_time_by_machine: Mapping[str, int]
    available_idle_by_machine: Mapping[str, int]
    available_utilization_by_machine: Mapping[str, float | None]

    def audit_values(self) -> dict[str, object]:
        """Include every job and machine claim for validate_result or JSON."""
        return {
            key: dict(value) if isinstance(value, Mapping) else value for key, value in vars(self).items()
        }

    def objective_value(self, objective: Objective) -> float:
        return {
            Objective.MAKESPAN: float(self.makespan),
            Objective.TOTAL_COMPLETION: float(self.total_completion_time),
            Objective.TOTAL_TARDINESS: float(self.total_tardiness),
            Objective.WEIGHTED_TARDINESS: float(self.weighted_tardiness),
        }[objective]

    def summary(self) -> dict[str, float | int | str | None]:
        """Flat summary suitable for a results table or CSV export."""
        return {
            "makespan": self.makespan,
            "total_completion_time": self.total_completion_time,
            "total_flow_time": self.total_flow_time,
            "average_flow_time": self.average_flow_time,
            "total_waiting_time": self.total_waiting_time,
            "total_processing_time": self.total_processing_time,
            "total_required_setup_time": self.total_required_setup_time,
            "total_tardiness": self.total_tardiness,
            "weighted_tardiness": self.weighted_tardiness,
            "on_time_rate": self.on_time_rate,
            "tardy_job_count": self.tardy_job_count,
            "due_job_count": self.due_job_count,
            "available_utilization": self.available_utilization,
            "average_utilization": self.average_utilization,
            "load_balance_rate": self.load_balance_rate,
            "load_cv": self.load_cv,
            "bottleneck_machine": self.bottleneck_machine,
            "bottleneck_load": self.bottleneck_load,
            "max_wip": self.max_wip,
            "average_wip": self.average_wip,
        }


def _operation_maps(
    instance: Instance, schedule: Schedule
) -> tuple[dict[str, ScheduleEntry], dict[str, list[ScheduleEntry]]]:
    by_operation: dict[str, ScheduleEntry] = {}
    by_machine: dict[str, list[ScheduleEntry]] = {}
    for entry in schedule.entries:
        if entry.operation_id in by_operation:
            raise ScheduleValidationError(f"工序 {entry.operation_id} 被重复安排。")
        by_operation[entry.operation_id] = entry
        by_machine.setdefault(entry.machine_id, []).append(entry)
    for rows in by_machine.values():
        rows.sort(key=lambda e: e.start)
    return by_operation, by_machine


def machine_utilization(
    instance: Instance, schedule: Schedule, bucket_size: int | None = None
) -> dict[str, float] | dict[str, list[float]]:
    """Utilization per machine, optionally as a time-bucketed matrix.

    With ``bucket_size=None`` the denominator is the scheduling horizon
    ``[0, Cmax)``.  A bucket of length ``bucket_size`` divides the same horizon;
    the last bucket may be shorter.  Downtime is counted as idle time.
    """
    if schedule.makespan <= 0:
        raise ScheduleValidationError("空排程没有可计算的利用率。")
    _, by_machine = _operation_maps(instance, schedule)
    if bucket_size is None:
        horizon = schedule.makespan
        result: dict[str, float] = {}
        for machine in instance.machines:
            busy = sum(entry.processing_time for entry in by_machine.get(machine.id, []))
            result[machine.id] = busy / horizon
        return result
    if bucket_size <= 0:
        raise ValueError("bucket_size 必须为正整数。")
    horizon = schedule.makespan
    n_buckets = (horizon + bucket_size - 1) // bucket_size
    matrix: dict[str, list[float]] = {machine.id: [0.0] * n_buckets for machine in instance.machines}
    for entry in schedule.entries:
        start_bucket = entry.start // bucket_size
        end_bucket = (entry.end - 1) // bucket_size
        for bucket in range(start_bucket, end_bucket + 1):
            left = max(entry.start, bucket * bucket_size)
            right = min(entry.end, (bucket + 1) * bucket_size)
            if right > left:
                matrix[entry.machine_id][bucket] += right - left
    for machine_id, values in matrix.items():
        for index in range(len(values)):
            left = index * bucket_size
            right = min(horizon, (index + 1) * bucket_size)
            width = max(0, right - left)
            values[index] = values[index] / width if width else 0.0
    return matrix


def wip_profile(instance: Instance, schedule: Schedule) -> tuple[list[tuple[int, int]], int, float]:
    """Return WIP event points, maximum WIP and time-average WIP.

    A job is work-in-process from the start of its first operation until the
    completion of its last operation.  Jobs not yet started and finished jobs
    are excluded.
    """
    by_operation, _ = _operation_maps(instance, schedule)
    events: dict[int, int] = {}
    for job in instance.jobs:
        first = by_operation.get(job.operations[0].id)
        last = by_operation.get(job.operations[-1].id)
        if first is None or last is None:
            raise ScheduleValidationError(f"工件 {job.id} 的工序未全部排程。")
        events[first.start] = events.get(first.start, 0) + 1
        events[last.end] = events.get(last.end, 0) - 1

    current = 0
    previous_time = 0
    area = 0.0
    max_wip = 0
    points: list[tuple[int, int]] = []
    for time in sorted(events):
        area += current * (time - previous_time)
        current += events[time]
        previous_time = time
        max_wip = max(max_wip, current)
        if not points and time > 0:
            points.append((0, 0))
        points.append((time, current))
    horizon = schedule.makespan
    if horizon > 0:
        area += current * (horizon - previous_time)
    return points, max_wip, area / horizon if horizon else 0.0


def compute_metrics(instance: Instance, schedule: Schedule) -> Metrics:
    """Compute every reported metric from the schedule and the instance.

    This function assumes a complete schedule but does not trust the scheduler:
    duplicate, missing or unknown operations raise a validation error.
    """
    by_operation, by_machine = _operation_maps(instance, schedule)
    expected = {op.id for op in instance.operations}
    actual = set(by_operation)
    if expected != actual:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ScheduleValidationError(f"排程工序集合不完整：缺少 {missing}，未知 {extra}。")

    horizon = schedule.makespan
    if horizon <= 0:
        raise ScheduleValidationError("排程的最大完工时间必须为正数。")

    job_completion_times: dict[str, int] = {}
    job_flow_times: dict[str, int] = {}
    total_tardiness = 0
    weighted_tardiness = 0
    tardy_jobs = 0
    jobs_with_due = 0
    total_waiting = 0
    total_required_setup = 0

    for job in instance.jobs:
        operation_ready = job.release_time
        for operation in job.operations:
            try:
                entry = by_operation[operation.id]
            except KeyError as exc:
                raise ScheduleValidationError(f"缺少工序 {operation.id} 的排程记录。") from exc
            if entry.start < operation_ready:
                raise ScheduleValidationError(f"工件 {job.id} 的工序顺序/释放时间被违反。")
            total_waiting += entry.start - operation_ready
            operation_ready = entry.end
        completion = operation_ready
        job_completion_times[job.id] = completion
        job_flow_times[job.id] = completion - job.release_time
        if job.due_date is not None:
            jobs_with_due += 1
            tardiness = max(0, completion - job.due_date)
            total_tardiness += tardiness
            weighted_tardiness += job.priority * tardiness
            tardy_jobs += int(tardiness > 0)

    processing_by_machine: dict[str, int] = {}
    utilization: dict[str, float] = {}
    idle: dict[str, int] = {}
    available: dict[str, int] = {}
    available_idle: dict[str, int] = {}
    available_utilization: dict[str, float | None] = {}
    for machine in instance.machines:
        entries = by_machine.get(machine.id, [])
        busy = sum(entry.processing_time for entry in entries)
        processing_by_machine[machine.id] = busy
        utilization[machine.id] = busy / horizon
        idle[machine.id] = horizon - busy
        # 停机区间已互斥。只减去与可用起点至排程结束窗口的交集，避免重复扣时。
        left = min(machine.available_from, horizon)
        blocked = sum(
            max(0, min(window.end, horizon) - max(window.start, left)) for window in machine.unavailable
        )
        capacity = horizon - left - blocked
        available[machine.id] = capacity
        available_idle[machine.id] = capacity - busy
        available_utilization[machine.id] = busy / capacity if capacity else None
        required_setup = 0
        if entries:
            first_operation = instance.operation_index[entries[0].operation_id]
            required_setup = instance.setup_time(machine.initial_family, first_operation.setup_family)
        for previous, current in zip(entries, entries[1:]):
            prev_op = instance.operation_index[previous.operation_id]
            curr_op = instance.operation_index[current.operation_id]
            required_setup += instance.setup_time(prev_op.setup_family, curr_op.setup_family)
        total_required_setup += required_setup

    loads = list(processing_by_machine.values())
    bottleneck_machine = max(instance.machines, key=lambda m: (processing_by_machine[m.id], m.id)).id
    bottleneck_load = processing_by_machine[bottleneck_machine]
    mean_load = sum(loads) / len(loads)
    load_balance_rate = sum(loads) / (len(loads) * max(loads)) if max(loads) > 0 else 1.0
    load_cv = pstdev(loads) / mean_load if mean_load > 0 else 0.0

    _, max_wip, average_wip = wip_profile(instance, schedule)
    job_flow_total = sum(job_flow_times.values())
    on_time_rate = (jobs_with_due - tardy_jobs) / jobs_with_due if jobs_with_due else None

    total_capacity = sum(available.values())
    return Metrics(
        due_job_count=jobs_with_due,
        available_utilization=sum(loads) / total_capacity if total_capacity else None,
        available_time_by_machine=MappingProxyType(available),
        available_idle_by_machine=MappingProxyType(available_idle),
        available_utilization_by_machine=MappingProxyType(available_utilization),
        makespan=horizon,
        total_completion_time=sum(job_completion_times.values()),
        total_flow_time=job_flow_total,
        average_flow_time=job_flow_total / instance.num_jobs,
        total_waiting_time=total_waiting,
        total_processing_time=sum(processing_by_machine.values()),
        total_required_setup_time=total_required_setup,
        total_tardiness=total_tardiness,
        weighted_tardiness=weighted_tardiness,
        on_time_rate=on_time_rate,
        tardy_job_count=tardy_jobs,
        average_utilization=sum(utilization.values()) / len(utilization),
        utilization_by_machine=MappingProxyType(utilization),
        idle_time_by_machine=MappingProxyType(idle),
        processing_time_by_machine=MappingProxyType(processing_by_machine),
        load_balance_rate=load_balance_rate,
        load_cv=load_cv,
        bottleneck_machine=bottleneck_machine,
        bottleneck_load=bottleneck_load,
        max_wip=max_wip,
        average_wip=average_wip,
        job_completion_times=MappingProxyType(job_completion_times),
        job_flow_times=MappingProxyType(job_flow_times),
    )


def setup_gap_before(instance: Instance, schedule: Schedule) -> dict[str, int]:
    """Return the required changeover gap immediately before each operation.

    The value is computed from the actual machine sequence, not from the
    encoded chromosome.  It is useful for rendering setup blocks in the Gantt
    chart without pretending that setup is a separate resource-consuming task.
    """
    _, by_machine = _operation_maps(instance, schedule)
    gaps: dict[str, int] = {}
    for machine in instance.machines:
        entries = by_machine.get(machine.id, [])
        previous_family = machine.initial_family
        for entry in entries:
            operation = instance.operation_index[entry.operation_id]
            gaps[entry.operation_id] = instance.setup_time(previous_family, operation.setup_family)
            previous_family = operation.setup_family
    return gaps
