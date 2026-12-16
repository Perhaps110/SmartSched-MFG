"""Public benchmark loader and parsers.

Bundled instances come from the ScheduleOpt repository and are distributed
under CC-BY-SA-4.0.  The raw files remain unmodified; the manifest records the
upstream commit, source path, citation data and known optimum.  Classic
JSPLIB/FJSPLIB text formats are also accepted through the import helpers.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any
from urllib.error import URLError
from urllib.request import Request, urlopen

from .exceptions import DataFormatError
from .models import Instance, Job, Machine, Operation

DATASET_DIR = Path(__file__).resolve().parent / "resources" / "benchmarks"
if not DATASET_DIR.is_dir():
    DATASET_DIR = Path(__file__).resolve().parent.parent / "datasets" / "benchmarks"


def manifest_path() -> Path:
    return DATASET_DIR / "manifest.json"


def load_manifest() -> dict[str, Any]:
    try:
        return json.loads(manifest_path().read_text(encoding="utf-8"))
    except Exception as exc:
        raise DataFormatError(f"无法读取基准清单 {manifest_path()}：{exc}") from exc


def available_benchmarks(family: str | None = None) -> list[dict[str, Any]]:
    entries = load_manifest().get("instances", [])
    if family:
        entries = [entry for entry in entries if entry["family"].upper() == family.upper()]
    return entries


def benchmark_entry(name: str) -> dict[str, Any]:
    for entry in available_benchmarks():
        if entry["name"].lower() == name.lower():
            return entry
    raise KeyError(f"未知基准实例 {name!r}。")


def _operations_from_jssp_json(data: dict[str, Any]) -> Instance:
    jobs_count = int(data["jobs"])
    machines_count = int(data["machines"])
    by_job: dict[int, list[dict[str, Any]]] = {}
    for row in data["operations"]:
        by_job.setdefault(int(row["job"]), []).append(row)
    jobs = []
    for job_index in range(jobs_count):
        rows = sorted(by_job[job_index], key=lambda row: int(row["step"]))
        operations = tuple(
            Operation(
                id=f"J{job_index}-O{int(row['step'])}",
                job_id=f"J{job_index}",
                sequence=int(row["step"]),
                name=f"O{int(row['step'])}",
                processing_times={f"M{int(row['machine'])}": int(row["duration"])},
            )
            for row in rows
        )
        jobs.append(Job(id=f"J{job_index}", operations=operations))
    machines = tuple(Machine(f"M{i}", f"Machine {i}") for i in range(machines_count))
    return Instance(
        name=str(data.get("instance", "jssp")),
        jobs=tuple(jobs),
        machines=machines,
        metadata={
            "family": data.get("family"),
            "family_long": data.get("family_long"),
            "year": data.get("year"),
            "format": "ScheduleOpt-JSSP-JSON",
        },
    )


def _operations_from_fjsp_json(data: dict[str, Any]) -> Instance:
    rows_by_operation: dict[int, list[dict[str, Any]]] = {}
    for row in data["operations"]:
        rows_by_operation.setdefault(int(row["operation"]), []).append(row)

    edges_by_job: dict[int, list[tuple[int, int]]] = {}
    operation_job: dict[int, int] = {}
    for precedence in data.get("precedences", []):
        job = int(precedence["job"])
        before = int(precedence["before"])
        after = int(precedence["after"])
        edges_by_job.setdefault(job, []).append((before, after))
        operation_job[before] = job
        operation_job[after] = job
    if not edges_by_job:
        raise DataFormatError("FJSP JSON 缺少 precedences，无法确定工序所属工件。")
    if set(rows_by_operation) != set(operation_job):
        raise DataFormatError(
            "FJSP JSON 中有工序未出现在任何 precedence 中，无法可靠分组。"
        )
    max_machine = max(
        int(row["machine"])
        for rows in rows_by_operation.values()
        for row in rows
    )
    jobs = []
    for job_index in sorted(edges_by_job):
        edges = edges_by_job[job_index]
        outgoing: dict[int, int] = {}
        incoming: dict[int, int] = {}
        for before, after in edges:
            outgoing[before] = after
            incoming[after] = before
        firsts = [node for node in operation_job if operation_job[node] == job_index and node not in incoming]
        if len(firsts) != 1:
            raise DataFormatError(
                f"FJSP 工件 {job_index} 的前驱结构不是单链。"
            )
        chain = []
        cursor = firsts[0]
        seen: set[int] = set()
        while True:
            if cursor in seen:
                raise DataFormatError(f"FJSP 工件 {job_index} 的 precedence 存在环。")
            seen.add(cursor)
            chain.append(cursor)
            if cursor not in outgoing:
                break
            cursor = outgoing[cursor]
        if len(chain) != sum(
            1 for value in operation_job.values() if value == job_index
        ):
            raise DataFormatError(
                f"FJSP 工件 {job_index} 的 precedence 未覆盖全部工序。"
            )
        operations = []
        for step, operation_index in enumerate(chain):
            options: dict[str, int] = {}
            for row in rows_by_operation[operation_index]:
                options[f"M{int(row['machine'])}"] = int(row["duration"])
            operations.append(
                Operation(
                    id=f"J{job_index}-O{step}",
                    job_id=f"J{job_index}",
                    sequence=step,
                    name=f"O{step}",
                    processing_times=options,
                )
            )
        jobs.append(Job(id=f"J{job_index}", operations=tuple(operations)))
    machines = tuple(Machine(f"M{i}", f"Machine {i}") for i in range(max_machine + 1))
    return Instance(
        name=str(data.get("instance", "fjsp")),
        jobs=tuple(jobs),
        machines=machines,
        metadata={
            "family": data.get("family"),
            "family_long": data.get("family_long"),
            "year": data.get("year"),
            "format": "ScheduleOpt-FJSP-JSON",
        },
    )


def parse_scheduleopt_json(data: dict[str, Any]) -> Instance:
    if "precedences" in data and "operations" in data:
        if any("job" in row for row in data["operations"]) and data.get("jobs"):
            return _operations_from_jssp_json(data)
        return _operations_from_fjsp_json(data)
    if "jobs" in data and "operations" in data:
        return _operations_from_jssp_json(data)
    raise DataFormatError("无法识别的 ScheduleOpt JSON 结构。")


def load_benchmark(name: str) -> Instance:
    entry = benchmark_entry(name)
    path = DATASET_DIR / entry["path"]
    if not path.exists():
        raise DataFormatError(
            f"基准文件缺失：{path}。请从 {entry['source_url']} 重新获取。"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise DataFormatError(f"基准 JSON 无法解析：{path}：{exc}") from exc
    instance = parse_scheduleopt_json(data)
    merged_metadata = dict(instance.metadata)
    merged_metadata.update(
        {
            "benchmark": entry["name"],
            "benchmark_family": entry["family"],
            "license": entry["license"],
            "source_url": entry["source_url"],
            "source_commit": entry["source_commit"],
        }
    )
    return replace(instance, metadata=merged_metadata)


def load_jsp_text(text: str, *, name: str = "jsp-instance") -> Instance:
    """Parse the classic JSPLIB line format: ``n m`` then n rows of m pairs."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise DataFormatError("JSP 文件为空。")
    header = lines[0].split()
    if len(header) != 2:
        raise DataFormatError("JSP 文件首行应为两个整数：工件数 设备数。")
    jobs_count, machines_count = map(int, header)
    if len(lines) < jobs_count + 1:
        raise DataFormatError("JSP 文件的工件数据行不足。")
    jobs = []
    used_machines: set[int] = set()
    for job_index in range(jobs_count):
        numbers = list(map(int, lines[job_index + 1].split()))
        if len(numbers) != 2 * machines_count:
            raise DataFormatError(
                f"JSP 第 {job_index + 1} 个工件应有 {machines_count} 对数据。"
            )
        operations = []
        for step in range(machines_count):
            machine_index, duration = numbers[2 * step : 2 * step + 2]
            used_machines.add(machine_index)
            operations.append(
                Operation(
                    id=f"J{job_index}-O{step}",
                    job_id=f"J{job_index}",
                    sequence=step,
                    name=f"O{step}",
                    processing_times={f"M{machine_index}": duration},
                )
            )
        jobs.append(Job(f"J{job_index}", tuple(operations)))
    machines = tuple(Machine(f"M{i}", f"Machine {i}") for i in range(machines_count))
    return Instance(
        name=name,
        jobs=tuple(jobs),
        machines=machines,
        metadata={"format": "JSPLIB-text"},
    )


def load_fjsplib_text(text: str, *, name: str = "fjsplib-instance") -> Instance:
    """Parse the FJSPLIB line format documented in PyJobShop/FJSPLIB."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        raise DataFormatError("FJSPLIB 文件为空。")
    header = list(map(int, lines[0].split()))
    if len(header) != 3:
        raise DataFormatError("FJSPLIB 首行应为三个整数。")
    jobs_count, machines_count, _average_flexibility = header
    if len(lines) < jobs_count + 1:
        raise DataFormatError("FJSPLIB 工件数据行不足。")
    jobs = []
    for job_index in range(jobs_count):
        tokens = list(map(int, lines[job_index + 1].split()))
        operation_count = tokens[0]
        cursor = 1
        operations = []
        for step in range(operation_count):
            option_count = tokens[cursor]
            cursor += 1
            options = {}
            for _ in range(option_count):
                machine_index = tokens[cursor]
                duration = tokens[cursor + 1]
                cursor += 2
                options[f"M{machine_index}"] = duration
            operations.append(
                Operation(
                    id=f"J{job_index}-O{step}",
                    job_id=f"J{job_index}",
                    sequence=step,
                    name=f"O{step}",
                    processing_times=options,
                )
            )
        if cursor != len(tokens):
            raise DataFormatError(
                f"FJSPLIB 工件 {job_index} 的字段数量不一致。"
            )
        jobs.append(Job(f"J{job_index}", tuple(operations)))
    machines = tuple(Machine(f"M{i}", f"Machine {i}") for i in range(machines_count))
    return Instance(
        name=name,
        jobs=tuple(jobs),
        machines=machines,
        metadata={"format": "FJSPLIB-text"},
    )


def load_jsp_file(path: str | Path) -> Instance:
    return load_jsp_text(Path(path).read_text(encoding="utf-8"), name=Path(path).stem)


def load_fjsplib_file(path: str | Path) -> Instance:
    return load_fjsplib_text(
        Path(path).read_text(encoding="utf-8"), name=Path(path).stem
    )


def fetch_scheduleopt_instance(
    source_path: str,
    destination: str | Path,
    *,
    commit: str = "main",
    timeout: float = 30.0,
) -> Path:
    """Fetch one extra ScheduleOpt JSON file (for instances not bundled)."""
    url = f"https://raw.githubusercontent.com/ScheduleOpt/benchmarks/{commit}/{source_path}"
    request = Request(url, headers={"User-Agent": "SmartSched/0.1"})
    try:
        with urlopen(request, timeout=timeout) as response:
            data = response.read()
    except URLError as exc:  # pragma: no cover - network path
        raise DataFormatError(f"下载失败：{url}：{exc}") from exc
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)
    return target
