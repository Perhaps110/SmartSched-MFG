"""滚动重排。已开工任务按原机执行，支持突发中断续做和延迟维修两种策略。"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal, Mapping, Sequence

from .exceptions import InstanceError, ScheduleValidationError
from .metrics import Metrics, compute_metrics
from .models import (
    Instance,
    Job,
    Machine,
    Objective,
    Operation,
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
        if type(self.start) is not int or type(self.end) is not int or self.start < 0:
            raise ValueError("故障窗口需要非负整数时间。")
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
    # 原工序 ID → 按执行顺序排列的所有片段 ID（包括第一段）。
    fragments: Mapping[str, tuple[str, ...]]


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
                reason="; ".join(filter(None, [previous.reason, interval.reason])),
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


def _windows(start: int, work: int, machine: Machine) -> list[tuple[int, int]]:
    """从原开工时刻向后扫描日历。维修只改变时钟，不消耗剩余加工量。"""
    points = []
    for a, b in machine.unavailable_times:
        if b <= start:
            continue
        if a > start:
            end = min(a, start + work)
            points.append((start, end))
            work -= end - start
            if not work:
                return points
        start = b
    return [*points, (start, start + work)]


def _unique(label: str, used: set[str]) -> str:
    while label in used:
        label += "_"
    used.add(label)
    return label


def _locked_groups(
    instance: Instance, schedule: Schedule, decision_time: int
) -> dict[str, tuple[ScheduleEntry, ...]]:
    """重排时再次遇到维修中的任务，必须保留该任务所有已预订的续做片段。"""
    saved = instance.metadata.get("resume_groups", {})
    entries = schedule.entry_by_operation()
    machines = instance.machine_index
    groups = {}
    for job in instance.jobs:
        i = 0
        while i < len(job.operations):
            op = job.operations[i]
            first = entries[op.id]
            if first.start >= decision_time:
                break
            group = saved.get(op.id, [op.id])
            # 只接受同一订单工艺链中连续相邻且与日历严格吻合的片段。
            if not group or list(group) != list(job.operation_ids[i : i + len(group)]):
                raise ScheduleValidationError("续做记录与工艺路线不一致。")
            parts = tuple(entries[key] for key in group)
            if len(parts) > 1:
                spans = _windows(first.start, sum(p.duration for p in parts), machines[first.machine_id])
                if any(p.machine_id != first.machine_id for p in parts) or spans != [
                    (p.start, p.end) for p in parts
                ]:
                    raise ScheduleValidationError("续做片段必须在原设备恢复后立即执行。")
            groups[op.id] = parts
            i += len(parts)
    return groups


def _defer(job: Job, earliest: int) -> Job:
    """释放时刻可以后移，承诺的交期不能被顺延，即使它已早于本次决策。"""
    if earliest <= job.release_time:
        return job
    origin = job.original_release_time
    return replace(
        job, release_time=earliest, original_release_time=job.release_time if origin is None else origin
    )


def _freeze(
    instance: Instance,
    locked: dict[str, tuple[ScheduleEntry, ...]],
    machines: dict[str, Machine],
    urgent: list[Job],
) -> tuple[list[Job], list[ScheduleEntry], dict[str, tuple[str, ...]], dict[tuple[str, str], int]]:
    """把受影响的在制工序拆成同机、定长的连续子工序，不让求解器重排它们。"""
    used_ids = {op.id for job in [*instance.jobs, *urgent] for op in job.operations}
    setup = dict(instance.setup_times)
    families = {op.setup_family for job in [*instance.jobs, *urgent] for op in job.operations}
    families.update(m.initial_family for m in machines.values())
    families.update(f for pair in setup for f in pair)
    groups = {}
    fixed = []
    jobs = []
    for job in instance.jobs:
        route: list[Operation] = []
        i = 0
        while i < len(job.operations):
            op = job.operations[i]
            if op.id not in locked:
                route.extend(job.operations[i:])
                break
            parts = locked[op.id]
            first = parts[0]
            machine = machines[first.machine_id]
            spans = _windows(first.start, sum(p.duration for p in parts), machine)
            if len(spans) == 1:
                route.append(op)
                fixed.append(first)
            else:
                # 续做不重复换型。若同族也需换型，用专属续做族保留对下一道工序的间隔。
                family = op.setup_family
                if instance.setup_time(family, family):
                    if len(parts) > 1:
                        family = job.operations[i + 1].setup_family
                    else:
                        family = _unique(f"{op.setup_family}@{op.id}", families)
                        for (source, dest), gap in instance.setup_times.items():
                            if source == op.setup_family:
                                setup[family, dest] = gap
                ids = []
                for k, (a, b) in enumerate(spans):
                    key = parts[k].operation_id if k < len(parts) else _unique(f"{op.id}~{k}", used_ids)
                    ids.append(key)
                    route.append(
                        replace(
                            op,
                            id=key,
                            name=f"{op.name} · 续做 {k}" if k else op.name,
                            processing_times={machine.id: b - a},
                            setup_family=family if k else op.setup_family,
                        )
                    )
                    fixed.append(ScheduleEntry(key, job.id, machine.id, a, b, b - a))
                groups[op.id] = tuple(ids)
            i += len(parts)
        jobs.append(replace(job, operations=tuple(replace(o, sequence=n) for n, o in enumerate(route))))
    return jobs, fixed, groups, setup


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
    policy: Literal["shift", "resume"] = "shift",
    parameters: Mapping[str, object] | None = None,
) -> DynamicResult:
    """执行一次滚动重排。shift 兼容旧版，resume 立即停机并在原机续做。

    再次重排时请传入上次的 effective_instance 与 schedule。返回的 solver_result
    只覆盖剩余任务，完整生产指标请读取 DynamicResult.metrics。
    """
    if type(decision_time) is not int or decision_time < 0:
        raise ValueError("decision_time 必须是非负整数。")
    if policy not in ("shift", "resume"):
        raise ValueError("故障策略仅支持 shift 或 resume。")
    if instance.metadata.get("dynamic_base") and decision_time < instance.metadata["decision_time"]:
        raise ValueError("不能回到上一次决策之前。")
    validate_schedule(instance, previous_schedule).raise_for_errors()
    locked = _locked_groups(instance, previous_schedule, decision_time)
    machines = instance.machine_index
    # 已开工的任务占有原机直到完成。可推迟的维修才允许移到完工之后。
    ready = {m.id: max(decision_time, m.available_from) for m in instance.machines}
    for parts in locked.values():
        last = parts[-1]
        ready[last.machine_id] = max(ready[last.machine_id], last.end)
    actual = []
    for event in breakdowns:
        if event.machine_id not in machines:
            raise InstanceError(f"故障事件引用未知设备 {event.machine_id}。")
        if policy == "shift":
            moved = _shift_breakdown(event, decision_time, ready[event.machine_id])
            if moved is None:
                continue
            event = moved
        elif event.start < decision_time:
            raise ValueError("即时停机不能追溯改写历史，请在故障发生时重排。")
        actual.append(event)
        m = machines[event.machine_id]
        interval = UnavailableInterval(event.start, event.end, event.reason)
        machines[m.id] = replace(m, unavailable=_merge_unavailable([*m.unavailable, interval]))

    urgent = [_defer(j, decision_time) for j in urgent_jobs]
    jobs, fixed, fragments, setup = _freeze(instance, locked, machines, urgent)
    effective = Instance(
        name=f"{instance.name} @ t={decision_time}",
        jobs=tuple(jobs + urgent),
        machines=tuple(machines.values()),
        setup_times=setup,
        description=instance.description,
        metadata={
            **instance.metadata,
            "dynamic_base": instance.name,
            "decision_time": decision_time,
            "resume_groups": {k: list(v) for k, v in fragments.items()},
        },
    )
    # 从完整问题中去掉冻结前缀。释放时刻约束订单，在制结束时刻约束占用设备。
    by_id = {e.operation_id: e for e in fixed}
    reduced_jobs = []
    for job in effective.jobs:
        tail = [op for op in job.operations if op.id not in by_id]
        if not tail:
            continue
        count = len(job.operations) - len(tail)
        prefix_end = by_id[job.operations[count - 1].id].end if count else 0
        ops = tuple(replace(op, sequence=k) for k, op in enumerate(tail))
        reduced_jobs.append(_defer(replace(job, operations=ops), max(decision_time, prefix_end)))
    last_by_machine = {e.machine_id: e for e in sorted(fixed, key=lambda x: x.end)}
    reduced_machines = []
    operations = effective.operation_index
    for m in effective.machines:
        if m.id in last_by_machine:
            end_op = last_by_machine[m.id]
            # 已经历的空档可抵扣换型间隔，不能从 T 再算一次。
            m = replace(
                m, available_from=end_op.end, initial_family=operations[end_op.operation_id].setup_family
            )
        reduced_machines.append(m)
    reduced_result = None
    if reduced_jobs:
        reduced = replace(
            effective,
            name=f"{instance.name} (remaining @ t={decision_time})",
            jobs=tuple(reduced_jobs),
            machines=tuple(reduced_machines),
            metadata={"decision_time": decision_time, "frozen_operation_count": len(fixed)},
        )
        scheduler.assert_supported(reduced)
        reduced_result = scheduler.solve(
            reduced, objective=objective, time_limit=time_limit, seed=seed, **(parameters or {})
        )
        validate_schedule(reduced, reduced_result.schedule).raise_for_errors()

    merged = Schedule(tuple(fixed) + (reduced_result.schedule.entries if reduced_result else ()))
    validate_schedule(effective, merged).raise_for_errors()

    # 冻结审计独立于设备可行性检查。历史前缀逐片一致，原工序累计工时不增不减。
    def prefix(plan: Schedule) -> set[tuple[str, str, int, int]]:
        return {
            (e.operation_id, e.machine_id, e.start, min(e.end, decision_time))
            for e in plan.entries
            if e.start < decision_time
        }

    if prefix(previous_schedule) != prefix(merged):
        raise ScheduleValidationError("重排改变了已执行的加工记录。")
    for key, before in locked.items():
        after = [by_id[k] for k in fragments.get(key, (key,))]
        if sum(e.duration for e in after) != sum(e.duration for e in before) or any(
            e.machine_id != before[0].machine_id for e in after
        ):
            raise ScheduleValidationError("续做任务的原机或累计工时被改变。")
    unchanged = tuple(
        e.operation_id
        for e in previous_schedule.entries
        if e.start < decision_time and by_id.get(e.operation_id) == e
    )
    return DynamicResult(
        scenario_name=effective.name,
        decision_time=decision_time,
        effective_instance=effective,
        schedule=merged,
        metrics=compute_metrics(effective, merged),
        frozen_operation_ids=unchanged,
        solver_result=reduced_result,
        breakdowns=tuple(actual),
        urgent_job_ids=tuple(j.id for j in urgent),
        fragments=fragments,
        policy=(
            "突发停机 · 保留已加工进度，修复后原机立即续做。"
            if policy == "resume"
            else "延迟维修 · 在制工序保持原计划，维修顺延并保留时长。"
        ),
    )
