"""JSON / CSV / Excel import and export for SmartSched instances."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Mapping

from .exceptions import DataFormatError
from .metrics import setup_gap_before
from .models import (
    DEFAULT_SETUP_FAMILY,
    INITIAL_SETUP_FAMILY,
    Instance,
    Job,
    Machine,
    Operation,
    Schedule,
    UnavailableInterval,
)

INSTANCE_SCHEMA = "smartsched.instance/v1"


def instance_from_dict(data: Mapping[str, Any]) -> Instance:
    """Parse the documented ``smartsched.instance/v1`` JSON structure."""
    try:
        schema = data.get("schema")
        if schema not in (None, INSTANCE_SCHEMA):
            raise DataFormatError(f"不支持的实例 schema：{schema!r}")
        name = str(data["name"])
        machines_raw = data["machines"]
        machines = []
        for item in machines_raw:
            machines.append(
                Machine(
                    id=str(item["id"]),
                    name=str(item.get("name", "")),
                    available_from=int(item.get("available_from", 0)),
                    initial_family=str(
                        item.get("initial_family", INITIAL_SETUP_FAMILY)
                    ),
                    unavailable=tuple(
                        UnavailableInterval(
                            start=int(interval["start"]),
                            end=int(interval["end"]),
                            reason=str(interval.get("reason", "")),
                        )
                        for interval in item.get("unavailable", [])
                    ),
                )
            )
        jobs = []
        for job_item in data["jobs"]:
            operations = tuple(
                Operation(
                    id=str(operation["id"]),
                    job_id=str(job_item["id"]),
                    sequence=int(
                        operation.get("sequence", operation_index)
                    ),
                    name=str(operation.get("name", "")),
                    processing_times={
                        str(machine_id): int(duration)
                        for machine_id, duration in operation[
                            "processing_times"
                        ].items()
                    },
                    setup_family=str(
                        operation.get("setup_family", DEFAULT_SETUP_FAMILY)
                    ),
                )
                for operation_index, operation in enumerate(
                    job_item["operations"]
                )
            )
            jobs.append(
                Job(
                    id=str(job_item["id"]),
                    operations=operations,
                    name=str(job_item.get("name", "")),
                    release_time=int(job_item.get("release_time", 0)),
                    original_release_time=job_item.get("original_release_time"),
                    due_date=(
                        None
                        if job_item.get("due_date") is None
                        else int(job_item["due_date"])
                    ),
                    priority=int(job_item.get("priority", 1)),
                )
            )
        setup_times: dict[tuple[str, str], int] = {}
        raw_setup = data.get("setup_times", [])
        if isinstance(raw_setup, Mapping):
            for key, value in raw_setup.items():
                if isinstance(key, (list, tuple)) and len(key) == 2:
                    setup_times[(str(key[0]), str(key[1]))] = int(value)
        else:
            for item in raw_setup:
                setup_times[(str(item["from"]), str(item["to"]))] = int(
                    item["duration"]
                )
        return Instance(
            name=name,
            jobs=tuple(jobs),
            machines=tuple(machines),
            setup_times=setup_times,
            description=str(data.get("description", "")),
            metadata=dict(data.get("metadata", {})),
        )
    except DataFormatError:
        raise
    except Exception as exc:
        raise DataFormatError(f"实例 JSON 结构无效：{exc}") from exc


def load_json(path: str | Path) -> Instance:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception as exc:
        raise DataFormatError(f"无法读取 JSON 文件 {path}：{exc}") from exc
    return instance_from_dict(data)


def save_json(instance: Instance, path: str | Path) -> None:
    Path(path).write_text(
        json.dumps(instance.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def instance_to_json(instance: Instance) -> str:
    return json.dumps(instance.to_dict(), ensure_ascii=False, indent=2)


OPERATION_CSV_COLUMNS = [
    "job_id",
    "job_name",
    "release_time",
    "original_release_time",
    "due_date",
    "priority",
    "operation_id",
    "operation_name",
    "operation_sequence",
    "machine_id",
    "machine_name",
    "duration",
    "setup_family",
]


def operations_to_csv(instance: Instance) -> str:
    """Flat operation table; one row per (operation, eligible machine).

    The flat CSV intentionally contains operation/machine data only.  Use JSON
    or Excel when the instance has a setup matrix or machine downtime that must
    survive a round trip.
    """
    machine_names = {machine.id: machine.name for machine in instance.machines}
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=OPERATION_CSV_COLUMNS)
    writer.writeheader()
    for job in instance.jobs:
        for operation in job.operations:
            for machine_id, duration in operation.processing_times.items():
                writer.writerow(
                    {
                        "job_id": job.id,
                        "job_name": job.name,
                        "release_time": job.release_time,
                        "original_release_time": job.original_release_time,
                        "due_date": "" if job.due_date is None else job.due_date,
                        "priority": job.priority,
                        "operation_id": operation.id,
                        "operation_name": operation.name,
                        "operation_sequence": operation.sequence,
                        "machine_id": machine_id,
                        "machine_name": machine_names.get(machine_id, ""),
                        "duration": duration,
                        "setup_family": operation.setup_family,
                    }
                )
    return buffer.getvalue()


def _optional_int(value: Any, *, field: str) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError) as exc:
        raise DataFormatError(f"字段 {field} 不是整数：{value!r}") from exc


def instance_from_csv_text(
    text: str, *, name: str = "CSV 导入实例"
) -> Instance:
    """Rebuild an instance from the flat operation CSV.

    Machine downtime, machine-specific availability and the setup matrix cannot
    be represented in this flat file and default to empty.  ``setup_family`` is
    preserved per operation; changeover durations themselves are not.
    """
    reader = csv.DictReader(io.StringIO(text))
    required = {
        "job_id",
        "operation_id",
        "operation_sequence",
        "machine_id",
        "duration",
    }
    if reader.fieldnames is None or not required.issubset(reader.fieldnames):
        raise DataFormatError(
            f"CSV 缺少必要列：{sorted(required - set(reader.fieldnames or []))}"
        )
    job_data: dict[str, dict[str, Any]] = {}
    operation_rows: dict[str, dict[int, dict[str, Any]]] = {}
    for row_number, row in enumerate(reader, start=2):
        try:
            job_id = row["job_id"].strip()
            operation_id = row["operation_id"].strip()
            sequence = int(row["operation_sequence"])
            machine_id = row["machine_id"].strip()
            duration = int(float(row["duration"]))

            if job_id not in job_data:
                job_data[job_id] = {
                    "name": row.get("job_name", "") or "",
                    "release": _optional_int(
                        row.get("release_time"), field="release_time"
                    )
                    or 0,
                    "original_release": _optional_int(
                        row.get("original_release_time"), field="original_release_time"
                    ),
                    "due": _optional_int(row.get("due_date"), field="due_date"),
                    "priority": _optional_int(
                        row.get("priority"), field="priority"
                    )
                    or 1,
                }
            else:
                current = job_data[job_id]
                due = _optional_int(row.get("due_date"), field="due_date")
                if due != current["due"]:
                    raise DataFormatError(
                        f"第 {row_number} 行同一工件的 due_date 不一致。"
                    )
            operations = operation_rows.setdefault(job_id, {})
            operation = operations.setdefault(
                sequence,
                {
                    "id": operation_id,
                    "name": row.get("operation_name", "") or "",
                    "machines": {},
                    "setup_family": row.get("setup_family")
                    or DEFAULT_SETUP_FAMILY,
                },
            )
            if operation["id"] != operation_id:
                raise DataFormatError(
                    f"第 {row_number} 行工序序号 {sequence} 对应了两个不同工序。"
                )
            if machine_id in operation["machines"]:
                raise DataFormatError(
                    f"第 {row_number} 行重复给出设备 {machine_id} 的加工时间。"
                )
            operation["machines"][machine_id] = duration
        except DataFormatError:
            raise
        except Exception as exc:
            raise DataFormatError(f"CSV 第 {row_number} 行无效：{exc}") from exc
    if not job_data:
        raise DataFormatError("CSV 中没有作业数据。")

    machines: dict[str, str] = {}
    # Re-scan for machine names only; this avoids losing names from the first
    # occurrence while keeping the parser straightforward.
    for row in csv.DictReader(io.StringIO(text)):
        machine_id = (row.get("machine_id") or "").strip()
        if machine_id:
            machines.setdefault(machine_id, row.get("machine_name", "") or "")
    jobs = [
        Job(
            id=job_id,
            name=job_data[job_id]["name"],
            release_time=job_data[job_id]["release"],
            original_release_time=job_data[job_id]["original_release"],
            due_date=job_data[job_id]["due"],
            priority=job_data[job_id]["priority"],
            operations=tuple(
                Operation(
                    id=operation_rows[job_id][sequence]["id"],
                    job_id=job_id,
                    sequence=sequence,
                    name=operation_rows[job_id][sequence]["name"],
                    processing_times=operation_rows[job_id][sequence]["machines"],
                    setup_family=operation_rows[job_id][sequence]["setup_family"],
                )
                for sequence in sorted(operation_rows[job_id])
            ),
        )
        for job_id in job_data
    ]
    return Instance(
        name=name,
        jobs=tuple(jobs),
        machines=tuple(Machine(mid, n) for mid, n in machines.items()),
        metadata={
            "source": "csv",
            "note": "CSV 不包含机器停机与换型时间矩阵；请使用 JSON/Excel 保存完整实例。",
        },
        description="由 SmartSched 扁平 CSV 导入。",
    )


def load_csv(path: str | Path) -> Instance:
    return instance_from_csv_text(
        Path(path).read_text(encoding="utf-8-sig"),
        name=Path(path).stem,
    )


def save_operations_csv(instance: Instance, path: str | Path) -> None:
    Path(path).write_text(operations_to_csv(instance), encoding="utf-8-sig")


def export_excel(instance: Instance, path: str | Path) -> None:
    """Write a complete multi-sheet Excel workbook."""
    try:
        from openpyxl import Workbook
    except ImportError as exc:  # pragma: no cover
        raise DataFormatError("导出 Excel 需要安装 openpyxl。") from exc

    workbook = Workbook()
    default = workbook.active
    workbook.remove(default)

    def add_sheet(title: str, headers: list[str], rows: list[list[Any]]) -> None:
        sheet = workbook.create_sheet(title)
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
        sheet.freeze_panes = "A2"

    add_sheet(
        "jobs",
        ["job_id", "job_name", "release_time", "due_date", "priority", "original_release_time"],
        [
            [
                job.id,
                job.name,
                job.release_time,
                job.due_date,
                job.priority,
                job.original_release_time,
            ]
            for job in instance.jobs
        ],
    )
    operation_rows: list[list[Any]] = []
    for job in instance.jobs:
        for operation in job.operations:
            for machine_id, duration in operation.processing_times.items():
                operation_rows.append(
                    [
                        job.id,
                        operation.id,
                        operation.name,
                        operation.sequence,
                        machine_id,
                        duration,
                        operation.setup_family,
                    ]
                )
    add_sheet(
        "operations",
        [
            "job_id",
            "operation_id",
            "operation_name",
            "sequence",
            "machine_id",
            "duration",
            "setup_family",
        ],
        operation_rows,
    )
    add_sheet(
        "machines",
        ["machine_id", "machine_name", "available_from", "initial_family"],
        [
            [
                machine.id,
                machine.name,
                machine.available_from,
                machine.initial_family,
            ]
            for machine in instance.machines
        ],
    )
    add_sheet(
        "unavailable",
        ["machine_id", "start", "end", "reason"],
        [
            [machine.id, interval.start, interval.end, interval.reason]
            for machine in instance.machines
            for interval in machine.unavailable
        ],
    )
    add_sheet(
        "setup_times",
        ["from_family", "to_family", "duration"],
        [
            [source, target, duration]
            for (source, target), duration in sorted(
                instance.setup_times.items()
            )
        ],
    )
    add_sheet(
        "instance",
        ["key", "value"],
        [
            ["name", instance.name],
            ["description", instance.description],
            ["metadata", json.dumps(dict(instance.metadata), ensure_ascii=False)],
        ],
    )
    workbook.save(Path(path))


def load_excel(path: str | Path) -> Instance:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:  # pragma: no cover
        raise DataFormatError("导入 Excel 需要安装 openpyxl。") from exc
    try:
        workbook = load_workbook(Path(path), data_only=True)

        def rows(sheet_name: str) -> list[dict[str, Any]]:
            if sheet_name not in workbook.sheetnames:
                return []
            sheet = workbook[sheet_name]
            values = list(sheet.iter_rows(values_only=True))
            if not values:
                return []
            headers = [str(value) if value is not None else "" for value in values[0]]
            return [
                dict(zip(headers, row))
                for row in values[1:]
                if any(value is not None for value in row)
            ]

        meta_rows = {row["key"]: row["value"] for row in rows("instance")}
        jobs = []
        operations_by_job: dict[str, list[dict[str, Any]]] = {}
        for row in rows("operations"):
            operations_by_job.setdefault(str(row["job_id"]), []).append(row)
        for job_row in rows("jobs"):
            job_id = str(job_row["job_id"])
            operation_map: dict[int, dict[str, Any]] = {}
            for row in operations_by_job.get(job_id, []):
                sequence = int(row["sequence"])
                operation = operation_map.setdefault(
                    sequence,
                    {
                        "id": str(row["operation_id"]),
                        "name": str(row["operation_name"] or ""),
                        "machines": {},
                        "setup_family": str(
                            row.get("setup_family") or DEFAULT_SETUP_FAMILY
                        ),
                    },
                )
                operation["machines"][str(row["machine_id"])] = int(row["duration"])
            jobs.append(
                Job(
                    id=job_id,
                    name=str(job_row.get("job_name") or ""),
                    release_time=int(job_row.get("release_time") or 0),
                    original_release_time=job_row.get("original_release_time"),
                    due_date=(
                        None
                        if job_row.get("due_date") is None
                        else int(job_row["due_date"])
                    ),
                    priority=int(job_row.get("priority") or 1),
                    operations=tuple(
                        Operation(
                            id=operation_map[sequence]["id"],
                            job_id=job_id,
                            sequence=sequence,
                            name=operation_map[sequence]["name"],
                            processing_times=operation_map[sequence]["machines"],
                            setup_family=operation_map[sequence]["setup_family"],
                        )
                        for sequence in sorted(operation_map)
                    ),
                )
            )
        unavailable_by_machine: dict[str, list[UnavailableInterval]] = {}
        for row in rows("unavailable"):
            unavailable_by_machine.setdefault(str(row["machine_id"]), []).append(
                UnavailableInterval(
                    start=int(row["start"]),
                    end=int(row["end"]),
                    reason=str(row.get("reason") or ""),
                )
            )
        machines = [
            Machine(
                id=str(row["machine_id"]),
                name=str(row.get("machine_name") or ""),
                available_from=int(row.get("available_from") or 0),
                initial_family=str(
                    row.get("initial_family") or INITIAL_SETUP_FAMILY
                ),
                unavailable=tuple(
                    unavailable_by_machine.get(str(row["machine_id"]), [])
                ),
            )
            for row in rows("machines")
        ]
        setup_times = {
            (str(row["from_family"]), str(row["to_family"])): int(row["duration"])
            for row in rows("setup_times")
        }
        metadata: dict[str, Any] = {}
        if meta_rows.get("metadata"):
            metadata = json.loads(str(meta_rows["metadata"]))
        return Instance(
            name=str(meta_rows.get("name") or Path(path).stem),
            description=str(meta_rows.get("description") or ""),
            metadata=metadata,
            jobs=tuple(jobs),
            machines=tuple(machines),
            setup_times=setup_times,
        )
    except DataFormatError:
        raise
    except Exception as exc:
        raise DataFormatError(f"Excel 文件无法解析：{exc}") from exc


def load_instance(path: str | Path) -> Instance:
    suffix = Path(path).suffix.lower()
    if suffix == ".json":
        return load_json(path)
    if suffix == ".csv":
        return load_csv(path)
    if suffix in {".xlsx", ".xlsm"}:
        return load_excel(path)
    raise DataFormatError(f"不支持的文件类型：{suffix}；请使用 JSON/CSV/XLSX。")


def save_instance(instance: Instance, path: str | Path) -> None:
    suffix = Path(path).suffix.lower()
    if suffix == ".json":
        save_json(instance, path)
    elif suffix == ".csv":
        save_operations_csv(instance, path)
    elif suffix in {".xlsx", ".xlsm"}:
        export_excel(instance, path)
    else:
        raise DataFormatError(f"不支持的文件类型：{suffix}；请使用 JSON/CSV/XLSX。")


SCHEDULE_CSV_COLUMNS = [
    "job_id",
    "operation_id",
    "machine_id",
    "start",
    "end",
    "processing_time",
    "setup_gap_before",
]


def schedule_rows(instance: Instance, schedule: Schedule) -> list[dict[str, Any]]:
    gaps = setup_gap_before(instance, schedule)
    operations = instance.operation_index
    rows = []
    for entry in sorted(
        schedule.entries, key=lambda item: (item.start, item.machine_id)
    ):
        operation = operations.get(entry.operation_id)
        rows.append(
            {
                "job_id": entry.job_id,
                "operation_id": entry.operation_id,
                "machine_id": entry.machine_id,
                "start": entry.start,
                "end": entry.end,
                "processing_time": entry.processing_time,
                "setup_gap_before": gaps.get(entry.operation_id, 0),
                "operation_name": operation.name if operation else "",
                "setup_family": operation.setup_family if operation else "",
            }
        )
    return rows


def schedule_to_csv(instance: Instance, schedule: Schedule) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(
        buffer,
        fieldnames=SCHEDULE_CSV_COLUMNS
        + ["operation_name", "setup_family"],
    )
    writer.writeheader()
    writer.writerows(schedule_rows(instance, schedule))
    return buffer.getvalue()


def save_schedule_csv(
    instance: Instance, schedule: Schedule, path: str | Path
) -> None:
    Path(path).write_text(schedule_to_csv(instance, schedule), encoding="utf-8-sig")
