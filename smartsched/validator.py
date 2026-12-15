"""Independent feasibility validator.

The validator deliberately takes only an :class:`Instance` and a
:class:`Schedule`.  It does not call the decoder, dispatching rules, local
search or CP-SAT, so a bug in an optimisation algorithm cannot hide itself by
also corrupting the validation logic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Mapping

from .exceptions import ScheduleValidationError
from .metrics import compute_metrics
from .models import Instance, Objective, Schedule, ScheduleEntry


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
            details = "; ".join(
                f"[{issue.code}] {issue.message}" for issue in self.issues[:8]
            )
            suffix = (
                f"（另有 {len(self.issues) - 8} 个问题）"
                if len(self.issues) > 8
                else ""
            )
            raise ScheduleValidationError(f"排程不可行：{details}{suffix}")


def _add(
    issues: list[ValidationIssue],
    code: str,
    message: str,
    operation_id: str | None = None,
) -> None:
    issues.append(ValidationIssue(code=code, message=message, operation_id=operation_id))


def validate_schedule(instance: Instance, schedule: Schedule) -> ValidationReport:
    """Check completeness, precedence, capacity, eligibility, setup and downtime.

    The returned report is exhaustive rather than fail-fast, which makes it
    useful for debugging an algorithm's output.  Call
    :meth:`ValidationReport.raise_for_errors` when a boolean answer is enough.
    """
    issues: list[ValidationIssue] = []
    operations = instance.operation_index
    entries: dict[str, ScheduleEntry] = {}

    # --- completeness and basic identity ---------------------------------
    for entry in schedule.entries:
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
        machine_ids = {machine.id for machine in instance.machines}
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
                    f"工件 {job.id} 的工序 {operation.id} 在释放时间 "
                    f"{job.release_time} 之前开始。",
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
            initial_gap = instance.setup_time(
                machine.initial_family, first_operation.setup_family
            )
            if rows[0].start < machine.available_from + initial_gap:
                _add(
                    issues,
                    "INITIAL_SETUP_VIOLATION",
                    f"设备 {machine.id} 的首次换型需要 {initial_gap}，"
                    f"但首道工序在 {rows[0].start} 开始。",
                    rows[0].operation_id,
                )
        for previous, current in zip(rows, rows[1:]):
            if current.start < previous.end:
                _add(
                    issues,
                    "MACHINE_OVERLAP",
                    f"设备 {machine.id} 上工序 {previous.operation_id} 与 "
                    f"{current.operation_id} 重叠。",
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
        for interval in machine.unavailable:
            for entry in rows:
                if entry.start < interval.end and entry.end > interval.start:
                    _add(
                        issues,
                        "DOWNTIME_VIOLATION",
                        f"工序 {entry.operation_id} 与设备 {machine.id} 的"
                        f"不可用区间 [{interval.start}, {interval.end}) 冲突。",
                        entry.operation_id,
                    )

    # --- final consistency checks ---------------------------------------
    if schedule.entries:
        actual_makespan = max(entry.end for entry in schedule.entries)
        if schedule.makespan != actual_makespan:
            _add(
                issues,
                "MAKESPAN_MISMATCH",
                f"Schedule.makespan={schedule.makespan} 与最大完工时间 "
                f"{actual_makespan} 不一致。",
            )
    return ValidationReport(tuple(issues))


def validate_result(
    instance: Instance,
    schedule: Schedule,
    *,
    objective: Objective | None = None,
    claimed_value: float | None = None,
    metrics_summary: Mapping[str, object] | None = None,
) -> ValidationReport:
    """Validate feasibility and, optionally, the claimed target/metric values."""
    report = validate_schedule(instance, schedule)
    issues = list(report.issues)
    if not report.is_feasible:
        return ValidationReport(tuple(issues))
    try:
        computed = compute_metrics(instance, schedule)
    except ScheduleValidationError as exc:
        issues.append(ValidationIssue("METRICS_ERROR", str(exc)))
        return ValidationReport(tuple(issues))
    if objective is not None and claimed_value is not None:
        actual = computed.objective_value(objective)
        if abs(actual - float(claimed_value)) > 1e-9:
            issues.append(
                ValidationIssue(
                    "OBJECTIVE_MISMATCH",
                    f"声称的目标值 {claimed_value} 与独立重算值 {actual} 不一致。",
                )
            )
    if metrics_summary is not None:
        recomputed = computed.summary()
        for key, claimed in metrics_summary.items():
            if key not in recomputed:
                issues.append(
                    ValidationIssue(
                        "UNKNOWN_METRIC", f"指标 {key} 不在可验证集合中。"
                    )
                )
                continue
            actual = recomputed[key]
            if isinstance(actual, float):
                equal = abs(actual - float(claimed)) <= 1e-9
            else:
                equal = actual == claimed
            if not equal:
                issues.append(
                    ValidationIssue(
                        "METRIC_MISMATCH",
                        f"指标 {key} 声称 {claimed}，独立重算为 {actual}。",
                    )
                )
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
        elif (
            old.machine_id != new.machine_id
            or old.start != new.start
            or old.end != new.end
        ):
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
