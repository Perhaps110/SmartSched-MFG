"""Independent feasibility validator.

The validator deliberately takes only an :class:`Instance` and a
:class:`Schedule`.  It does not call the decoder, dispatching rules, local
search or CP-SAT, so a bug in an optimisation algorithm cannot hide itself by
also corrupting the validation logic.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import defaultdict
from dataclasses import dataclass
from math import isclose, isfinite, sqrt
from typing import Iterable, Mapping

from .exceptions import ScheduleValidationError
from .models import Instance, Objective, Operation, Schedule, ScheduleEntry


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    operation_id: str | None = None


@dataclass(frozen=True)
class ValidationReport:
    issues: tuple[ValidationIssue, ...] = ()

    @property
    def is_feasible(self) -> bool:
        return not self.issues

    @property
    def errors(self) -> tuple[ValidationIssue, ...]:
        return self.issues

    def codes(self) -> set[str]:
        return {issue.code for issue in self.issues}

    def raise_for_errors(self) -> None:
        if self.issues:
            details = "; ".join(f"[{issue.code}] {issue.message}" for issue in self.issues[:8])
            suffix = f"（另有 {len(self.issues) - 8} 个问题）" if len(self.issues) > 8 else ""
            raise ScheduleValidationError(f"排程不可行：{details}{suffix}")


def _add(
    issues: list[ValidationIssue],
    code: str,
    message: str,
    operation_id: str | None = None,
) -> None:
    issues.append(ValidationIssue(code=code, message=message, operation_id=operation_id))


def _check_resume_groups(
    instance: Instance,
    operations: Mapping[str, Operation],
    entries: Mapping[str, ScheduleEntry],
    issues: list[ValidationIssue],
) -> None:
    """按工艺路线和设备日历独立核对已声明的中断续做片段。"""
    groups = instance.metadata.get("resume_groups", {})
    if not isinstance(groups, Mapping):
        _add(issues, "INVALID_RESUME_GROUP", "resume_groups 必须是工序编号到片段列表的映射。")
        return
    if not groups:
        return

    # 相邻的停机窗口之间没有可用工时，倒序扫描可一次确定真正的复机时刻。
    restart: dict[tuple[str, int], int] = {}
    for machine in instance.machines:
        for stop in reversed(machine.unavailable):
            restart[machine.id, stop.start] = restart.get((machine.id, stop.end), stop.end)

    seen: set[str] = set()
    for root, ids in groups.items():
        if not isinstance(ids, (list, tuple)) or len(ids) < 2 or ids[0] != root:
            _add(issues, "INVALID_RESUME_GROUP", "续做组须以原工序编号开头，且至少包含两个片段。")
            continue
        previous: ScheduleEntry | None = None
        for key in ids:
            if not isinstance(key, str) or key not in entries or key in seen:
                _add(issues, "INVALID_RESUME_GROUP", f"续做组 {root} 含无效或重复的片段编号。")
                break
            seen.add(key)
            current = entries[key]
            if previous is not None:
                if (
                    current.job_id != previous.job_id
                    or operations[key].sequence != operations[previous.operation_id].sequence + 1
                ):
                    _add(issues, "INVALID_RESUME_GROUP", f"续做组 {root} 在工艺路线中不连续。", key)
                    break
                if (
                    current.machine_id != previous.machine_id
                    or current.start != restart.get((previous.machine_id, previous.end))
                ):
                    _add(issues, "RESUME_VIOLATION", f"片段 {key} 必须在原机复机后立即续做。", key)
            previous = current


def validate_schedule(instance: Instance, schedule: Schedule) -> ValidationReport:
    """Check completeness, precedence, capacity, eligibility, setup, downtime and resumption.

    The returned report is exhaustive rather than fail-fast, which makes it
    useful for debugging an algorithm's output.  Call
    :meth:`ValidationReport.raise_for_errors` when a boolean answer is enough.
    """
    issues: list[ValidationIssue] = []
    operations = instance.operation_index
    entries: dict[str, ScheduleEntry] = {}
    machine_ids = set(instance.machine_index)

    # --- completeness and basic identity ---------------------------------
    for entry in schedule.entries:
        if not isinstance(entry, ScheduleEntry) or not all(
            isinstance(value, str) and value.strip()
            for value in (entry.operation_id, entry.job_id, entry.machine_id)
        ):
            _add(issues, "INVALID_ENTRY", "排程记录无效或编号为空。")
            continue
        # Python 中 bool 是 int 的子类。拒绝伪装成时间点的布尔值和非整数。
        if (
            not all(type(t) is int for t in (entry.start, entry.end, entry.processing_time))
            or entry.start < 0
            or entry.end <= entry.start
        ):
            _add(issues, "INVALID_TIME", f"工序 {entry.operation_id} 的时间无效。", entry.operation_id)
            continue
        if entry.operation_id in entries:
            _add(
                issues,
                "DUPLICATE_OPERATION",
                f"工序 {entry.operation_id} 被安排了多次。",
                entry.operation_id,
            )
            continue
        entries[entry.operation_id] = entry
        operation = operations.get(entry.operation_id)
        if operation is None:
            _add(
                issues,
                "UNKNOWN_OPERATION",
                f"排程包含未知工序 {entry.operation_id}。",
                entry.operation_id,
            )
            continue
        if entry.job_id != operation.job_id:
            _add(
                issues,
                "JOB_MISMATCH",
                f"工序 {operation.id} 属于 {operation.job_id}，但排程写成 {entry.job_id}。",
                operation.id,
            )
        if entry.machine_id not in machine_ids:
            _add(
                issues,
                "UNKNOWN_MACHINE",
                f"工序 {operation.id} 引用了不存在的设备 {entry.machine_id}。",
                operation.id,
            )
            continue
        if entry.machine_id not in operation.processing_times:
            _add(
                issues,
                "INELIGIBLE_MACHINE",
                f"工序 {operation.id} 不能在设备 {entry.machine_id} 上加工。",
                operation.id,
            )
            continue
        expected_processing = operation.processing_times[entry.machine_id]
        if entry.processing_time != expected_processing:
            _add(
                issues,
                "PROCESSING_TIME_MISMATCH",
                f"工序 {operation.id} 在 {entry.machine_id} 上应为 "
                f"{expected_processing}，排程写为 {entry.processing_time}。",
                operation.id,
            )
        if entry.end - entry.start != entry.processing_time:
            _add(
                issues,
                "DURATION_MISMATCH",
                f"工序 {operation.id} 的 [start, end) 与 processing_time 不一致。",
                operation.id,
            )

    expected_ids = set(operations)
    for missing in sorted(expected_ids - set(entries)):
        _add(
            issues,
            "MISSING_OPERATION",
            f"工序 {missing} 未被安排。",
            missing,
        )

    # --- job release and precedence --------------------------------------
    for job in instance.jobs:
        previous: ScheduleEntry | None = None
        for operation in job.operations:
            entry = entries.get(operation.id)
            if entry is None:
                continue
            if entry.start < job.release_time:
                _add(
                    issues,
                    "RELEASE_TIME_VIOLATION",
                    f"工件 {job.id} 的工序 {operation.id} 在释放时间 {job.release_time} 之前开始。",
                    operation.id,
                )
            if previous is not None and previous.end > entry.start:
                _add(
                    issues,
                    "PRECEDENCE_VIOLATION",
                    f"工件 {job.id} 的工序 {operation.id} 在上一道工序结束前开始 "
                    f"({previous.end} > {entry.start})。",
                    operation.id,
                )
            previous = entry

    # --- machine sequences, setup gaps and downtime ----------------------
    by_machine: dict[str, list[ScheduleEntry]] = {}
    for entry in entries.values():
        by_machine.setdefault(entry.machine_id, []).append(entry)
    for machine in instance.machines:
        rows = sorted(by_machine.get(machine.id, []), key=lambda e: (e.start, e.end))
        if not rows:
            continue
        first_operation = operations.get(rows[0].operation_id)
        if rows[0].start < machine.available_from:
            _add(
                issues,
                "AVAILABLE_FROM_VIOLATION",
                f"设备 {machine.id} 从 {machine.available_from} 才可用，"
                f"但工序 {rows[0].operation_id} 在 {rows[0].start} 开始。",
                rows[0].operation_id,
            )
        if first_operation is not None:
            initial_gap = instance.setup_time(machine.initial_family, first_operation.setup_family)
            if rows[0].start < machine.available_from + initial_gap:
                _add(
                    issues,
                    "INITIAL_SETUP_VIOLATION",
                    f"设备 {machine.id} 的首次换型需要 {initial_gap}，但首道工序在 {rows[0].start} 开始。",
                    rows[0].operation_id,
                )
        for previous, current in zip(rows, rows[1:]):
            if current.start < previous.end:
                _add(
                    issues,
                    "MACHINE_OVERLAP",
                    f"设备 {machine.id} 上工序 {previous.operation_id} 与 {current.operation_id} 重叠。",
                    current.operation_id,
                )
            previous_operation = operations.get(previous.operation_id)
            current_operation = operations.get(current.operation_id)
            if previous_operation is not None and current_operation is not None:
                gap = instance.setup_time(
                    previous_operation.setup_family,
                    current_operation.setup_family,
                )
                if current.start < previous.end + gap:
                    _add(
                        issues,
                        "SETUP_VIOLATION",
                        f"设备 {machine.id} 上 {previous.operation_id}→"
                        f"{current.operation_id} 需要换型间隔 {gap}，"
                        f"实际间隔 {current.start - previous.end}。",
                        current.operation_id,
                    )
        # 工序和停机窗口均按开始时间排序，已结束的停机不再影响后续工序。
        stops = machine.unavailable
        if not stops:
            continue
        first = 0
        for entry in rows:
            while first < len(stops) and stops[first].end <= entry.start:
                first += 1
            for index in range(first, len(stops)):
                interval = stops[index]
                if interval.start >= entry.end:
                    break
                _add(
                    issues,
                    "DOWNTIME_VIOLATION",
                    f"工序 {entry.operation_id} 与设备 {machine.id} 的"
                    f"不可用区间 [{interval.start}, {interval.end}) 冲突。",
                    entry.operation_id,
                )

    # --- final consistency checks ---------------------------------------
    if schedule.entries and not issues:
        _check_resume_groups(instance, operations, entries, issues)
        actual_makespan = max(entry.end for entry in schedule.entries)
        if schedule.makespan != actual_makespan:
            _add(
                issues,
                "MAKESPAN_MISMATCH",
                f"Schedule.makespan={schedule.makespan} 与最大完工时间 {actual_makespan} 不一致。",
            )
    return ValidationReport(tuple(issues))


def _audit_metrics(instance: Instance, schedule: Schedule) -> dict[str, object]:
    """Independently reconstruct KPIs after feasibility checks, using only raw facts.

    Work in process is measured from first machining to completion. Its integral
    equals the sum of those intervals. Waiting is flow less processing. Neither
    identity depends on how the reporting module accumulates events or waits.
    """
    by_machine: dict[str, list[ScheduleEntry]] = defaultdict(list)
    by_job: dict[str, list[ScheduleEntry]] = defaultdict(list)
    for row in schedule.entries:
        by_job[row.job_id].append(row)
        by_machine[row.machine_id].append(row)

    first = {j: min(e.start for e in rows) for j, rows in by_job.items()}
    end = {j: max(e.end for e in rows) for j, rows in by_job.items()}
    horizon = max(end.values())
    flow = {j.id: end[j.id] - j.release_time for j in instance.jobs}
    due = [(end[j.id] - j.due_date, j.priority) for j in instance.jobs if j.due_date is not None]
    late = [(delay, weight) for delay, weight in due if delay > 0]

    # 半开区间 [start, end) 中，同一时刻完工的订单已经离开车间。
    departures = sorted(end.values())
    peak = max(index - bisect_right(departures, t) for index, t in enumerate(sorted(first.values()), start=1))
    load: dict[str, int] = {}
    available: dict[str, int] = {}
    setup = 0
    operations = instance.operation_index
    for machine in instance.machines:
        mid = machine.id
        load[mid] = 0
        previous_family = machine.initial_family
        for row in sorted(by_machine[mid], key=lambda x: x.start):
            load[mid] += row.end - row.start
            family = operations[row.operation_id].setup_family
            setup += instance.setup_times.get((previous_family, family), 0)
            previous_family = family

        # 按日历拼接可用窗口，与生产模块的不可用时长扣减法交叉核对。
        cursor = machine.available_from
        capacity = 0
        for stop in machine.unavailable:
            if stop.start >= horizon:
                break
            capacity += max(0, stop.start - cursor)
            cursor = max(cursor, stop.end)
        available[mid] = capacity + max(0, horizon - cursor)

    total = sum(load.values())
    slots = sum(available.values())
    busiest = max(load, key=lambda m: (load[m], m))
    n = len(load)
    # 整数偏差可避免在大而接近的设备负载之间发生浮点数相消。
    cv = sqrt(sum((n * v - total) ** 2 for v in load.values()) / n) / total
    return {
        "makespan": horizon,
        "total_completion_time": sum(end.values()),
        "total_flow_time": sum(flow.values()),
        "average_flow_time": sum(flow.values()) / len(flow),
        "total_waiting_time": sum(flow.values()) - total,
        "total_processing_time": total,
        "total_required_setup_time": setup,
        "total_tardiness": sum(d for d, _ in late),
        "weighted_tardiness": sum(d * w for d, w in late),
        "on_time_rate": 1 - len(late) / len(due) if due else None,
        "tardy_job_count": len(late),
        "due_job_count": len(due),
        "average_utilization": total / (horizon * n),
        "utilization_by_machine": {m: v / horizon for m, v in load.items()},
        "idle_time_by_machine": {m: horizon - v for m, v in load.items()},
        "processing_time_by_machine": load,
        "available_time_by_machine": available,
        "available_idle_by_machine": {m: available[m] - v for m, v in load.items()},
        "available_utilization_by_machine": {
            m: v / available[m] if available[m] else None for m, v in load.items()
        },
        "available_utilization": total / slots,
        "load_balance_rate": total / (n * load[busiest]),
        "load_cv": cv,
        "bottleneck_machine": busiest,
        "bottleneck_load": load[busiest],
        "max_wip": peak,
        "average_wip": (sum(end.values()) - sum(first.values())) / horizon,
        "job_completion_times": end,
        "job_flow_times": flow,
    }


def _matches(expected: object, claimed: object) -> bool:
    """Reject non-finite numbers, coerced strings, booleans and partial maps."""
    if isinstance(expected, Mapping):
        return (
            isinstance(claimed, Mapping)
            and expected.keys() == claimed.keys()
            and all(_matches(value, claimed[key]) for key, value in expected.items())
        )
    if isinstance(expected, (int, float)):
        if type(claimed) not in (float, int):
            return False
        if isinstance(expected, int):
            # Integer-valued objectives are exported as floats in SolveResult.
            return expected == claimed
        try:
            return isfinite(claimed) and isclose(expected, claimed, abs_tol=1e-10, rel_tol=1e-10)
        except OverflowError:
            return False
    return type(expected) is type(claimed) and expected == claimed


def validate_result(
    instance: Instance,
    schedule: Schedule,
    *,
    objective: Objective | None = None,
    claimed_value: float | None = None,
    metrics_summary: Mapping[str, object] | None = None,
) -> ValidationReport:
    """Check feasibility and independently audit all supplied KPI claims.

    Use metrics.audit_values() to include machine and job maps, or supply a
    subset of KPI names. Any map that is supplied must be complete. A valid
    result confirms feasibility and arithmetic, not global optimality.
    """
    report = validate_schedule(instance, schedule)
    if not report.is_feasible:
        return report
    issues: list[ValidationIssue] = []
    computed = _audit_metrics(instance, schedule)
    if objective is not None:
        if not isinstance(objective, Objective):
            _add(issues, "UNKNOWN_OBJECTIVE", f"未知优化目标 {objective!r}。")
        elif (
            objective in (Objective.TOTAL_TARDINESS, Objective.WEIGHTED_TARDINESS)
            and not instance.due_dates_present
        ):
            _add(issues, "MISSING_DUE_DATE", "优化拖期要求所有工件具备交货期。")
        elif claimed_value is not None and not _matches(computed[objective.value], claimed_value):
            _add(
                issues,
                "OBJECTIVE_MISMATCH",
                f"声称的目标值 {claimed_value!r} 与独立重算值 {computed[objective.value]} 不一致。",
            )
    elif claimed_value is not None:
        _add(issues, "UNKNOWN_OBJECTIVE", "提供目标值时需指定优化目标。")
    if metrics_summary is not None:
        if not isinstance(metrics_summary, Mapping):
            _add(issues, "INVALID_METRICS", "指标必须是映射。")
        else:
            for key, claimed in metrics_summary.items():
                if key not in computed:
                    _add(issues, "UNKNOWN_METRIC", f"指标 {key} 不在可验证集合中。")
                elif not _matches(computed[key], claimed):
                    _add(issues, "METRIC_MISMATCH", f"指标 {key} 与独立重算值不一致。")
    return ValidationReport(tuple(issues))


def frozen_violations(
    original: Schedule,
    frozen_operation_ids: Iterable[str],
    new_schedule: Schedule,
) -> list[ValidationIssue]:
    """Check that completed/in-progress operations were not moved.

    A frozen operation must keep exactly the same machine, start and end in the
    new schedule.  This is the dynamic-rescheduling guarantee required by the
    project specification.
    """
    frozen = set(frozen_operation_ids)
    before = {entry.operation_id: entry for entry in original.entries}
    after = {entry.operation_id: entry for entry in new_schedule.entries}
    issues: list[ValidationIssue] = []
    for operation_id in sorted(frozen):
        old = before.get(operation_id)
        new = after.get(operation_id)
        if old is None:
            issues.append(
                ValidationIssue(
                    "FROZEN_NOT_IN_ORIGINAL",
                    f"冻结工序 {operation_id} 不在原排程中。",
                    operation_id,
                )
            )
        elif new is None:
            issues.append(
                ValidationIssue(
                    "FROZEN_OPERATION_LOST",
                    f"冻结工序 {operation_id} 在新排程中被删除。",
                    operation_id,
                )
            )
        elif old.machine_id != new.machine_id or old.start != new.start or old.end != new.end:
            issues.append(
                ValidationIssue(
                    "FROZEN_OPERATION_MOVED",
                    f"冻结工序 {operation_id} 被重新安排："
                    f"{old.machine_id}[{old.start},{old.end}) → "
                    f"{new.machine_id}[{new.start},{new.end})。",
                    operation_id,
                )
            )
    return issues
