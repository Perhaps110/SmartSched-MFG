"""Non-preemptive dynamic rescheduling.

Policy
------
At decision time ``T``:

* operations with ``start < T`` are frozen (completed or in progress);
* operations with ``start >= T`` may be moved;
* an in-progress operation is allowed to finish on its original machine; no
  operation is preempted or split;
* a breakdown detected during that operation is shifted to start after the
  frozen operation finishes, preserving its repair duration;
* all remaining operations must start at or after ``T``;
* urgent jobs are released no earlier than ``T``.

The reduced instance is solved by a normal SmartSched algorithm.  Frozen
entries are then merged back and the result is independently validated.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Sequence

from .exceptions import InstanceError, ScheduleValidationError
from .metrics import Metrics, compute_metrics
from .models import (
    Instance,
    Job,
    Machine,
    Objective,
    Schedule,
    ScheduleEntry,
    UnavailableInterval,
)
from .results import SolveResult
from .scheduling.base import BaseScheduler
from .validator import validate_schedule


@dataclass(frozen=True)
class Breakdown:
    """A newly reported failure/repair window on one machine."""

    machine_id: str
    start: int
    end: int
    reason: str = "设备故障"

    def __post_init__(self) -> None:
        if self.end <= self.start:
            raise ValueError("故障结束时间必须晚于开始时间。")


@dataclass(frozen=True)
class DynamicResult:
    """Result of one dynamic rescheduling decision."""

    scenario_name: str
    decision_time: int
    effective_instance: Instance
    schedule: Schedule
    metrics: Metrics
    frozen_operation_ids: tuple[str, ...]
    solver_result: SolveResult | None
    breakdowns: tuple[Breakdown, ...]
    urgent_job_ids: tuple[str, ...]
    policy: str


def _merge_unavailable(intervals: list[UnavailableInterval]) -> tuple[UnavailableInterval, ...]:
    if not intervals:
        return ()
    ordered = sorted(intervals, key=lambda item: (item.start, item.end))
    merged: list[UnavailableInterval] = []
    for interval in ordered:
        if not merged or interval.start >= merged[-1].end:
            merged.append(interval)
        else:
            previous = merged[-1]
            merged[-1] = UnavailableInterval(
                start=previous.start,
                end=max(previous.end, interval.end),
                reason="; ".join(
                    filter(None, [previous.reason, interval.reason])
                ),
            )
    return tuple(merged)


def _shift_breakdown(
    breakdown: Breakdown,
    decision_time: int,
    machine_ready: int,
) -> Breakdown | None:
    """Apply the documented non-preemptive repair policy."""
    if breakdown.end <= decision_time:
        return None
    if breakdown.start < decision_time:
        # A repair already in progress: keep its remaining length, but do not
        # interrupt an operation that was frozen while it was running.
        remaining = breakdown.end - decision_time
        return Breakdown(
            machine_id=breakdown.machine_id,
            start=machine_ready,
            end=machine_ready + remaining,
            reason=breakdown.reason,
        )
    if breakdown.start < machine_ready:
        return Breakdown(
            machine_id=breakdown.machine_id,
            start=machine_ready,
            end=machine_ready + (breakdown.end - breakdown.start),
            reason=breakdown.reason,
        )
    return breakdown


def reschedule(
    instance: Instance,
    previous_schedule: Schedule,
    decision_time: int,
    scheduler: BaseScheduler,
    *,
    objective: Objective = Objective.MAKESPAN,
    time_limit: float = 10.0,
    seed: int | None = None,
    breakdowns: Sequence[Breakdown] = (),
    urgent_jobs: Sequence[Job] = (),
) -> DynamicResult:
    """Freeze executed work, insert events and optimise the remaining problem."""
    if decision_time < 0:
        raise ValueError("decision_time 不能为负数。")
    scheduler.assert_supported(instance)
    previous_entries = previous_schedule.entry_by_operation()
    missing = {
        op.id for op in instance.operations
    } - set(previous_entries)
    if missing:
        raise ScheduleValidationError(
            f"原排程缺少工序，无法作为动态调度基线：{sorted(missing)}"
        )

    machine_index = instance.machine_index
    for breakdown in breakdowns:
        if breakdown.machine_id not in machine_index:
            raise InstanceError(f"故障事件引用未知设备 {breakdown.machine_id}。")
    existing_job_ids = {job.id for job in instance.jobs}
    for job in urgent_jobs:
        if job.id in existing_job_ids:
            raise InstanceError(f"插入订单 {job.id} 与原订单编号冲突。")
        existing_job_ids.add(job.id)
    operation_ids = {op.id for op in instance.operations}
    for job in urgent_jobs:
        for operation in job.operations:
            if operation.id in operation_ids:
                raise InstanceError(f"插入订单的工序编号重复：{operation.id}")
            operation_ids.add(operation.id)

    frozen_entries: list[ScheduleEntry] = []
    frozen_count: dict[str, int] = {}
    frozen_ids: list[str] = []
    last_frozen_by_machine: dict[str, ScheduleEntry] = {}
    prefix_end_by_job: dict[str, int] = {}
    for job in instance.jobs:
        count = 0
        prefix_end = job.release_time
        for operation in job.operations:
            entry = previous_entries[operation.id]
            if entry.start < decision_time:
                count += 1
                prefix_end = entry.end
                frozen_entries.append(entry)
                frozen_ids.append(operation.id)
                old = last_frozen_by_machine.get(entry.machine_id)
                if old is None or entry.end > old.end:
                    last_frozen_by_machine[entry.machine_id] = entry
            else:
                break
        frozen_count[job.id] = count
        prefix_end_by_job[job.id] = prefix_end

    machine_ready = {
        machine.id: max(
            decision_time,
            machine.available_from,
            last_frozen_by_machine[machine.id].end
            if machine.id in last_frozen_by_machine
            else 0,
        )
        if machine.id in last_frozen_by_machine
        else max(decision_time, machine.available_from)
        for machine in instance.machines
    }

    shifted_breakdowns: list[Breakdown] = []
    for breakdown in breakdowns:
        shifted = _shift_breakdown(
            breakdown,
            decision_time,
            machine_ready[breakdown.machine_id],
        )
        if shifted is not None:
            shifted_breakdowns.append(shifted)

    # Effective full instance: original + urgent jobs and original + new
    # unavailability.  This is the instance the merged schedule is judged on.
    effective_jobs = list(instance.jobs) + list(urgent_jobs)
    effective_machines: list[Machine] = []
    for machine in instance.machines:
        unavailable = list(machine.unavailable)
        for breakdown in shifted_breakdowns:
            if breakdown.machine_id == machine.id:
                unavailable.append(
                    UnavailableInterval(
                        start=breakdown.start,
                        end=breakdown.end,
                        reason=breakdown.reason,
                    )
                )
        effective_machines.append(
            replace(machine, unavailable=_merge_unavailable(unavailable))
        )
    effective_instance = Instance(
        name=f"{instance.name} @ t={decision_time}",
        jobs=tuple(effective_jobs),
        machines=tuple(effective_machines),
        setup_times=instance.setup_times,
        description=instance.description,
        metadata={
            **dict(instance.metadata),
            "dynamic_base": instance.name,
            "decision_time": decision_time,
        },
    )

    # Reduced instance for the solver.
    reduced_jobs: list[Job] = []
    for job in instance.jobs:
        frozen = frozen_count[job.id]
        if frozen >= len(job.operations):
            continue
        remaining = job.operations[frozen:]
        operations = tuple(
            replace(operation, sequence=new_index)
            for new_index, operation in enumerate(remaining)
        )
        release = max(decision_time, job.release_time, prefix_end_by_job[job.id])
        reduced_jobs.append(
            Job(
                id=job.id,
                operations=operations,
                name=job.name,
                release_time=release,
                due_date=job.due_date,
                priority=job.priority,
            )
        )
    for job in urgent_jobs:
        release = max(decision_time, job.release_time)
        reduced_jobs.append(
            Job(
                id=job.id,
                operations=job.operations,
                name=job.name,
                release_time=release,
                due_date=job.due_date,
                priority=job.priority,
            )
        )

    reduced_machines: list[Machine] = []
    for machine in effective_machines:
        last_frozen = last_frozen_by_machine.get(machine.id)
        if last_frozen is None:
            initial_family = machine.initial_family
        else:
            initial_family = instance.operation_index[
                last_frozen.operation_id
            ].setup_family
        reduced_machines.append(
            replace(
                machine,
                available_from=machine_ready[machine.id],
                initial_family=initial_family,
            )
        )

    if not reduced_jobs:
        merged = Schedule(tuple(frozen_entries))
        report = validate_schedule(effective_instance, merged)
        report.raise_for_errors()
        metrics = compute_metrics(effective_instance, merged)
        return DynamicResult(
            scenario_name=effective_instance.name,
            decision_time=decision_time,
            effective_instance=effective_instance,
            schedule=merged,
            metrics=metrics,
            frozen_operation_ids=tuple(frozen_ids),
            solver_result=None,
            breakdowns=tuple(shifted_breakdowns),
            urgent_job_ids=tuple(job.id for job in urgent_jobs),
            policy=_POLICY,
        )

    reduced_instance = Instance(
        name=f"{instance.name} (remaining @ t={decision_time})",
        jobs=tuple(reduced_jobs),
        machines=tuple(reduced_machines),
        setup_times=instance.setup_times,
        description=instance.description,
        metadata={
            **dict(instance.metadata),
            "dynamic_base": instance.name,
            "decision_time": decision_time,
            "frozen_operation_count": len(frozen_entries),
        },
    )
    scheduler.assert_supported(reduced_instance)
    solver_result = scheduler.solve(
        reduced_instance,
        objective=objective,
        time_limit=time_limit,
        seed=seed,
    )
    merged_entries = tuple(frozen_entries) + tuple(solver_result.schedule.entries)
    merged = Schedule(merged_entries)
    report = validate_schedule(effective_instance, merged)
    report.raise_for_errors()
    metrics = compute_metrics(effective_instance, merged)
    return DynamicResult(
        scenario_name=effective_instance.name,
        decision_time=decision_time,
        effective_instance=effective_instance,
        schedule=merged,
        metrics=metrics,
        frozen_operation_ids=tuple(frozen_ids),
        solver_result=solver_result,
        breakdowns=tuple(shifted_breakdowns),
        urgent_job_ids=tuple(job.id for job in urgent_jobs),
        policy=_POLICY,
    )


_POLICY = (
    "非抢占式滚动重调度：decision_time 之前已开工（含已完成与在制）的工序冻结；"
    "在制工序按原设备原时间完成；若故障窗口与冻结工序冲突，维修窗口顺延，"
    "时长保持不变；未开工工序只能在 decision_time 之后重新安排。"
)
