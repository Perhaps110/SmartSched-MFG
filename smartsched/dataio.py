"""JSON / CSV / Excel import and export for SmartSched instances."""

from __future__ import annotations

import csv
import io
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Mapping

from .exceptions import DataFormatError, InstanceError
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


def _integer(value: Any, field: str) -> int:
    """接受 3、3.0 等整数表示，禁止截短小数或把布尔值当作工时。"""
    if type(value) is int:
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str):
        try:
            # 保留十进制原值，避免经浮点转换把小数或大整数舍入。
            number = Decimal(value)
            if math.isfinite(number) and number == number.to_integral_value():
                return int(number)
        except (InvalidOperation, ValueError):
            pass
    raise DataFormatError(f"字段 {field} 必须是整数：{value!r}")


def _optional_int(value: Any, field: str, default: int | None = None) -> int | None:
    return default if value is None or value == "" else _integer(value, field)


def _identifier(value: Any, field: str) -> str:
    if value is None or not str(value).strip():
        raise DataFormatError(f"字段 {field} 不能为空。")
    return str(value)


def _add_setup(
    matrix: dict[tuple[str, str], int], source: Any, target: Any, duration: Any
) -> None:
    key = (_identifier(source, "from_family"), _identifier(target, "to_family"))
    if key in matrix:
        raise DataFormatError(f"重复的换型时间：{key[0]} → {key[1]}。")
    matrix[key] = _integer(duration, "setup_times.duration")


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
                    id=_identifier(item["id"], "machine_id"),
                    name=str(item.get("name", "")),
                    available_from=_integer(item.get("available_from", 0), "available_from"),
                    initial_family=str(
                        item.get("initial_family", INITIAL_SETUP_FAMILY)
                    ),
                    unavailable=tuple(
                        UnavailableInterval(
                            start=_integer(interval["start"], "start"),
                            end=_integer(interval["end"], "end"),
                            reason=str(interval.get("reason", "")),
                        )
                        for interval in item.get("unavailable", [])
                    ),
                )
            )
        jobs = []
        for job_item in data["jobs"]:
            job_id = _identifier(job_item["id"], "job_id")
            operations = tuple(
                Operation(
                    id=_identifier(operation["id"], "operation_id"),
                    job_id=job_id,
                    sequence=_integer(operation.get("sequence", operation_index), "sequence"),
                    name=str(operation.get("name", "")),
                    processing_times={
                        _identifier(machine_id, "machine_id"): _integer(duration, "processing_times")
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
                    id=job_id,
                    operations=operations,
                    name=str(job_item.get("name", "")),
                    release_time=_integer(job_item.get("release_time", 0), "release_time"),
                    original_release_time=_optional_int(
                        job_item.get("original_release_time"), "original_release_time"
                    ),
                    due_date=_optional_int(job_item.get("due_date"), "due_date"),
                    priority=_integer(job_item.get("priority", 1), "priority"),
                )
            )
        setup_times: dict[tuple[str, str], int] = {}
        raw_setup = data.get("setup_times", [])
        if isinstance(raw_setup, Mapping):
            for key, value in raw_setup.items():
                if not isinstance(key, tuple) or len(key) != 2:
                    raise DataFormatError("JSON 的 setup_times 请使用含 from、to、duration 的数组。")
                _add_setup(setup_times, key[0], key[1], value)
        elif isinstance(raw_setup, (list, tuple)):
            for item in raw_setup:
                _add_setup(setup_times, item["from"], item["to"], item["duration"])
        else:
            raise DataFormatError("setup_times 必须是换型记录数组。")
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


def _job_fields(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "name": str(row.get("job_name") or ""),
        "release_time": _optional_int(row.get("release_time"), "release_time", 0),
        "original_release_time": _optional_int(row.get("original_release_time"), "original_release_time"),
        "due_date": _optional_int(row.get("due_date"), "due_date"),
        "priority": _optional_int(row.get("priority"), "priority", 1),
    }


def _add_operation(
    operations: dict[int, dict[str, Any]], row: Mapping[str, Any], sequence_field: str
) -> None:
    """CSV 和 Excel 均按工序序号合并候选设备，不允许后续行改写工序。"""
    sequence = _integer(row[sequence_field], sequence_field)
    machine_id = _identifier(row["machine_id"], "machine_id")
    fields = {
        "id": _identifier(row["operation_id"], "operation_id"),
        "name": str(row.get("operation_name") or ""),
        "setup_family": str(row.get("setup_family") or DEFAULT_SETUP_FAMILY),
    }
    operation = operations.setdefault(sequence, {**fields, "processing_times": {}})
    for key, value in fields.items():
        if operation[key] != value:
            raise DataFormatError(f"工序序号 {sequence} 的 {key} 不一致。")
    times = operation["processing_times"]
    if machine_id in times:
        raise DataFormatError(f"工序 {fields['id']} 重复给出设备 {machine_id} 的加工时间。")
    times[machine_id] = _integer(row["duration"], "duration")


def _build_job(job_id: str, fields: dict[str, Any], operations: dict[int, dict[str, Any]]) -> Job:
    return Job(
        id=job_id,
        operations=tuple(
            Operation(job_id=job_id, sequence=seq, **values)
            for seq, values in sorted(operations.items())
        ),
        **fields,
    )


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
    if len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise DataFormatError("CSV 存在重复列名。")
    job_data: dict[str, dict[str, Any]] = {}
    operation_rows: dict[str, dict[int, dict[str, Any]]] = {}
    machines: dict[str, str] = {}
    for row_number, row in enumerate(reader, start=2):
        try:
            if None in row:
                raise DataFormatError("数据列数超过表头。")
            for field in ("job_id", "operation_id", "machine_id"):
                row[field] = _identifier(row[field], field).strip()
            job_id = row["job_id"]
            fields = _job_fields(row)
            current = job_data.setdefault(job_id, fields)
            for key, value in fields.items():
                if current[key] != value:
                    raise DataFormatError(f"同一工件 {job_id} 的 {key} 不一致。")
            machine_id = row["machine_id"]
            machine_name = row.get("machine_name") or ""
            if machines.setdefault(machine_id, machine_name) != machine_name:
                raise DataFormatError(f"同一设备 {machine_id} 的名称不一致。")
            _add_operation(operation_rows.setdefault(job_id, {}), row, "operation_sequence")
        except DataFormatError as exc:
            raise DataFormatError(f"CSV 第 {row_number} 行无效：{exc}") from exc
    if not job_data:
        raise DataFormatError("CSV 中没有作业数据。")

    try:
        jobs = tuple(
            _build_job(job_id, fields, operation_rows[job_id])
            for job_id, fields in job_data.items()
        )
        return Instance(
            name=name,
            jobs=jobs,
            machines=tuple(Machine(mid, n) for mid, n in machines.items()),
            metadata={
                "source": "csv",
                "note": "CSV 不包含机器停机与换型时间矩阵；请使用 JSON/Excel 保存完整实例。",
            },
            description="由 SmartSched 扁平 CSV 导入。",
        )
    except InstanceError as exc:
        raise DataFormatError(f"CSV 实例无效：{exc}") from exc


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
            if len(set(headers) - {""}) != sum(bool(header) for header in headers):
                raise DataFormatError(f"Excel 表 {sheet_name} 存在重复列名。")
            return [
                dict(zip(headers, row))
                for row in values[1:]
                if any(value is not None for value in row)
            ]

        meta_rows = {row["key"]: row["value"] for row in rows("instance")}
        job_rows = rows("jobs")
        operations_by_job: dict[str, dict[int, dict[str, Any]]] = {
            _identifier(row["job_id"], "job_id"): {} for row in job_rows
        }
        for row in rows("operations"):
            job_id = _identifier(row["job_id"], "job_id")
            if job_id not in operations_by_job:
                raise DataFormatError(f"Excel 表 operations 引用了不存在的工件 {job_id}。")
            _add_operation(operations_by_job[job_id], row, "sequence")
        jobs = [
            _build_job(str(row["job_id"]), _job_fields(row), operations_by_job[str(row["job_id"])])
            for row in job_rows
        ]
        unavailable_by_machine: dict[str, list[UnavailableInterval]] = {}
        for row in rows("unavailable"):
            machine_id = _identifier(row["machine_id"], "machine_id")
            unavailable_by_machine.setdefault(machine_id, []).append(
                UnavailableInterval(
                    start=_integer(row["start"], "start"),
                    end=_integer(row["end"], "end"),
                    reason=str(row.get("reason") or ""),
                )
            )
        machines = [
            Machine(
                id=_identifier(row["machine_id"], "machine_id"),
                name=str(row.get("machine_name") or ""),
                available_from=_optional_int(row.get("available_from"), "available_from", 0),
                initial_family=str(
                    row.get("initial_family") or INITIAL_SETUP_FAMILY
                ),
                unavailable=tuple(
                    unavailable_by_machine.get(str(row["machine_id"]), [])
                ),
            )
            for row in rows("machines")
        ]
        unknown = set(unavailable_by_machine) - {machine.id for machine in machines}
        if unknown:
            raise DataFormatError(f"Excel 表 unavailable 引用了不存在的设备：{sorted(unknown)}。")
        setup_times: dict[tuple[str, str], int] = {}
        for row in rows("setup_times"):
            _add_setup(setup_times, row["from_family"], row["to_family"], row["duration"])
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
