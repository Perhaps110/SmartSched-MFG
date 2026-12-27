"""Pure editing helpers behind the web data editors.

Keeping the "apply edits" logic out of Streamlit pages makes it testable
without a browser and prevents a UI event from silently discarding malformed
rows.  Each function takes an immutable :class:`Instance` and returns a new
validated one, or raises a domain error.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pandas as pd

from .exceptions import InstanceError
from .models import (
    INITIAL_SETUP_FAMILY,
    Instance,
    Job,
    Machine,
    Operation,
    UnavailableInterval,
)


def _missing(value: Any) -> bool:
    try:
        return bool(pd.isna(value))
    except (TypeError, ValueError):
        return False


def _text(value: Any, default: str = "") -> str:
    return default if _missing(value) else str(value)


def _text_or(value: Any, default: str) -> str:
    text = _text(value).strip()
    return text or default


def _integer(value: Any, field: str) -> int:
    if _missing(value):
        raise InstanceError(f"字段 {field} 不能为空。")
    if isinstance(value, bool):
        raise InstanceError(f"字段 {field} 必须是整数。")
    if isinstance(value, int):
        return value
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise InstanceError(f"字段 {field} 必须是整数：{value!r}") from exc
    if not number.is_integer():
        raise InstanceError(f"字段 {field} 必须是整数：{value!r}")
    return int(number)


def _optional_integer(value: Any, field: str) -> int | None:
    return None if _missing(value) else _integer(value, field)


def _require_columns(frame: pd.DataFrame, columns: set[str]) -> None:
    missing = columns - set(frame.columns)
    if missing:
        raise InstanceError(f"表格缺少列：{', '.join(sorted(missing))}")


def _row_is_blank(row: dict[str, Any] | pd.Series) -> bool:
    return all(_missing(value) for value in row.values())


def apply_order_edits(instance: Instance, frame: pd.DataFrame) -> Instance:
    """Apply job-header edits while preserving each job's operations.

    The job id is an immutable key in the editor.  Adding/removing orders is
    done by explicit helper calls, never by inferring from a deleted row.
    """
    columns = {"job_id", "job_name", "release_time", "due_date", "priority"}
    _require_columns(frame, columns)
    rows = frame.to_dict("records")
    ids = [_text(row.get("job_id")) for row in rows]
    if any(not job_id for job_id in ids):
        raise InstanceError("订单号不能为空。")
    if len(ids) != len(set(ids)):
        raise InstanceError("订单号在表格中重复。")
    jobs = instance.job_index
    original_ids = jobs.keys()
    if set(ids) != original_ids:
        missing = sorted(original_ids - set(ids))
        added = sorted(set(ids) - original_ids)
        raise InstanceError(
            f"订单集合不能通过这张表增删（缺少 {missing}，多余 {added}）；"
            "请使用新增/删除订单表单。"
        )
    new_jobs = []
    for row in rows:
        job = jobs[str(row["job_id"])]
        new_jobs.append(
            replace(
                job,
                name=_text(row.get("job_name")),
                release_time=_integer(row.get("release_time"), "release_time"),
                due_date=_optional_integer(row.get("due_date"), "due_date"),
                priority=_integer(row.get("priority"), "priority"),
            )
        )
    return replace(instance, jobs=tuple(new_jobs))


def create_job(
    instance: Instance,
    *,
    job_id: str,
    name: str,
    release_time: int,
    due_date: int | None,
    priority: int,
    operation_name: str,
    machine_id: str,
    duration: int,
    setup_family: str,
) -> Instance:
    """Append a new order with one initial operation."""
    job_id = job_id.strip()
    if not job_id:
        raise InstanceError("订单号不能为空。")
    if job_id in instance.job_index:
        raise InstanceError(f"订单号 {job_id} 已存在。")
    if machine_id not in instance.machine_index:
        raise InstanceError(f"设备 {machine_id!r} 不存在。")
    operation = Operation(
        id=f"{job_id}-00",
        job_id=job_id,
        sequence=0,
        name=operation_name or "首道工序",
        processing_times={machine_id: duration},
        setup_family=setup_family or "default",
    )
    job = Job(
        id=job_id,
        operations=(operation,),
        name=name,
        release_time=release_time,
        due_date=due_date,
        priority=priority,
    )
    return replace(instance, jobs=instance.jobs + (job,))


def delete_job(instance: Instance, job_id: str) -> Instance:
    """Delete an order and its full route; the instance must stay non-empty."""
    if job_id not in instance.job_index:
        raise InstanceError(f"订单 {job_id} 不存在。")
    if instance.num_jobs <= 1:
        raise InstanceError("实例至少需要保留一个订单。")
    return replace(
        instance,
        jobs=tuple(job for job in instance.jobs if job.id != job_id),
    )


def apply_machine_edits(instance: Instance, frame: pd.DataFrame) -> Instance:
    """Apply machine-header edits while preserving each machine's downtime."""
    columns = {"machine_id", "machine_name", "available_from", "initial_family"}
    _require_columns(frame, columns)
    rows = frame.to_dict("records")
    ids = [_text(row.get("machine_id")) for row in rows]
    if any(not machine_id for machine_id in ids):
        raise InstanceError("设备编号不能为空。")
    if len(ids) != len(set(ids)):
        raise InstanceError("设备编号在表格中重复。")
    machines = instance.machine_index
    original_ids = machines.keys()
    if set(ids) != original_ids:
        missing = sorted(original_ids - set(ids))
        added = sorted(set(ids) - original_ids)
        raise InstanceError(
            f"设备集合不能通过这张表增删（缺少 {missing}，多余 {added}）；"
            "请使用新增/删除设备表单。"
        )
    new_machines = []
    for row in rows:
        machine = machines[str(row["machine_id"])]
        new_machines.append(
            replace(
                machine,
                name=_text(row.get("machine_name")),
                available_from=_integer(row.get("available_from"), "available_from"),
                initial_family=_text_or(
                    row.get("initial_family"), INITIAL_SETUP_FAMILY
                ),
            )
        )
    return replace(instance, machines=tuple(new_machines))


def apply_unavailability_edits(instance: Instance, frame: pd.DataFrame) -> Instance:
    """Replace downtime windows; partially filled rows are errors, not dropped."""
    columns = {"machine_id", "start", "end", "reason"}
    _require_columns(frame, columns)
    intervals: dict[str, list[UnavailableInterval]] = {
        machine.id: [] for machine in instance.machines
    }
    for row in frame.to_dict("records"):
        row = {key: row.get(key) for key in columns}
        if _row_is_blank(row):
            continue
        machine_id = _text(row.get("machine_id"))
        if not machine_id:
            raise InstanceError("停机窗口缺少设备编号。")
        if machine_id not in intervals:
            raise InstanceError(f"停机窗口引用了未知设备 {machine_id}。")
        intervals[machine_id].append(
            UnavailableInterval(
                start=_integer(row.get("start"), "start"),
                end=_integer(row.get("end"), "end"),
                reason=_text(row.get("reason")),
            )
        )
    machines = tuple(
        replace(machine, unavailable=tuple(intervals[machine.id]))
        for machine in instance.machines
    )
    return replace(instance, machines=machines)


def apply_setup_edits(instance: Instance, frame: pd.DataFrame) -> Instance:
    """Replace the sequence-dependent setup matrix."""
    columns = {"from_family", "to_family", "duration"}
    _require_columns(frame, columns)
    setup: dict[tuple[str, str], int] = {}
    for row in frame.to_dict("records"):
        row = {key: row.get(key) for key in columns}
        if _row_is_blank(row):
            continue
        source = _text(row.get("from_family"))
        target = _text(row.get("to_family"))
        if not source or not target:
            raise InstanceError("换型行必须同时填写前一族和后一族。")
        duration = _integer(row.get("duration"), "duration")
        if duration < 0:
            raise InstanceError("换型时间不能为负数。")
        key = (source, target)
        if key in setup:
            raise InstanceError(f"换型矩阵中 {source}→{target} 出现重复行。")
        setup[key] = duration
    return replace(instance, setup_times=setup)


def add_machine(
    instance: Instance,
    *,
    machine_id: str,
    name: str,
    available_from: int,
    initial_family: str,
) -> Instance:
    machine_id = machine_id.strip()
    if not machine_id:
        raise InstanceError("设备编号不能为空。")
    if machine_id in instance.machine_index:
        raise InstanceError(f"设备编号 {machine_id} 已存在。")
    machine = Machine(
        id=machine_id,
        name=name,
        available_from=available_from,
        initial_family=initial_family or INITIAL_SETUP_FAMILY,
    )
    return replace(instance, machines=instance.machines + (machine,))


def remove_machine(instance: Instance, machine_id: str) -> Instance:
    if machine_id not in instance.machine_index:
        raise InstanceError(f"设备 {machine_id} 不存在。")
    if instance.num_machines <= 1:
        raise InstanceError("实例至少需要保留一台设备。")
    used = {
        used_machine
        for operation in instance.operations
        for used_machine in operation.processing_times
    }
    if machine_id in used:
        raise InstanceError(
            f"设备 {machine_id} 仍被工序引用，不能删除。"
        )
    return replace(
        instance,
        machines=tuple(
            machine for machine in instance.machines if machine.id != machine_id
        ),
    )


def replace_job_route(instance: Instance, job_id: str, frame: pd.DataFrame) -> Instance:
    """Replace one job's route from the wide operation table.

    Rows are allowed to be added via the data editor.  Missing sequences on new
    rows are assigned after the current maximum; sequences must still be
    contiguous 0..n-1 after sorting.
    """
    if job_id not in instance.job_index:
        raise InstanceError(f"订单 {job_id} 不存在。")
    columns = {"operation_id", "operation_name", "sequence", "setup_family"}
    _require_columns(frame, columns)
    machine_ids = [machine.id for machine in instance.machines]
    job = instance.job_index[job_id]

    cleaned: list[dict[str, Any]] = []
    for row in frame.to_dict("records"):
        if (
            _missing(row.get("operation_id"))
            and _missing(row.get("operation_name"))
            and _missing(row.get("sequence"))
            and _missing(row.get("setup_family"))
            and all(_missing(row.get(machine_id)) for machine_id in machine_ids)
        ):
            continue
        cleaned.append(row)
    if not cleaned:
        raise InstanceError("订单至少需要一道工序。")

    known_sequences = [
        _integer(row.get("sequence"), "sequence")
        for row in cleaned
        if not _missing(row.get("sequence"))
    ]
    next_sequence = max(known_sequences, default=-1) + 1
    for row in cleaned:
        if _missing(row.get("sequence")):
            row["sequence"] = next_sequence
            next_sequence += 1

    ordered = sorted(cleaned, key=lambda row: _integer(row["sequence"], "sequence"))
    operations: list[Operation] = []
    used_ids: set[str] = set()
    for row in ordered:
        sequence = _integer(row["sequence"], "sequence")
        if sequence in {op.sequence for op in operations}:
            raise InstanceError(f"工序顺序 {sequence} 重复出现。")
        processing_times: dict[str, int] = {}
        for machine_id in machine_ids:
            if _missing(row.get(machine_id)):
                continue
            duration = _integer(row.get(machine_id), f"{machine_id} 加工时间")
            if duration <= 0:
                raise InstanceError(
                    f"工序顺序 {sequence} 在设备 {machine_id} 上的加工时间必须为正数。"
                )
            processing_times[machine_id] = duration
        if not processing_times:
            raise InstanceError(f"工序顺序 {sequence} 没有填写任何设备时间。")
        operation_id = (
            f"{job_id}-{sequence:02d}"
            if _missing(row.get("operation_id"))
            else _text(row.get("operation_id")).strip()
        )
        if not operation_id:
            operation_id = f"{job_id}-{sequence:02d}"
        if operation_id in used_ids:
            raise InstanceError(f"工序编号重复：{operation_id}")
        used_ids.add(operation_id)
        operations.append(
            Operation(
                id=operation_id,
                job_id=job_id,
                sequence=sequence,
                name=_text_or(row.get("operation_name"), "工序"),
                processing_times=processing_times,
                setup_family=_text_or(row.get("setup_family"), "default"),
            )
        )

    sequences = [operation.sequence for operation in operations]
    if sequences != list(range(len(operations))):
        raise InstanceError(
            "工序顺序必须从 0 开始连续递增；请修正 sequence 后重试。"
        )
    other_ids = {
        operation.id
        for other_job in instance.jobs
        if other_job.id != job_id
        for operation in other_job.operations
    }
    collision = sorted({operation.id for operation in operations} & other_ids)
    if collision:
        raise InstanceError(f"工序编号与其他订单冲突：{collision}")
    new_job = replace(job, operations=tuple(operations))
    return replace(
        instance,
        jobs=tuple(
            new_job if existing.id == job_id else existing
            for existing in instance.jobs
        ),
    )
