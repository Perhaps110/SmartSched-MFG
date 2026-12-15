"""03 · 简单调度：串行调度生成（SGS）+ 独立可行性检查。

先看：decode() 如何把工件优先序列变成排程；validate() 如何独立检查可行性。
要掌握：操作序列编码、最早开工时间、完整性/先后/不重叠检查、ASCII 甘特图。
自己重写：decode() 与 validate()；再换一个优先级序列观察结果。
验证掌握：给定序列 makespan=10 且可行；坏序列 makespan=20；能解释差异。
运行：python learning/03_simple_scheduling/03_serial_sgs.py
"""

from __future__ import annotations


JOBS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],
    2: [("M2", 2), ("M1", 3), ("M3", 1)],
    3: [("M3", 4), ("M1", 2), ("M2", 3)],
}
GOOD_SEQUENCE = (2, 3, 1, 1, 3, 1, 3, 2, 2)
BAD_SEQUENCE = (1, 1, 1, 2, 2, 2, 3, 3, 3)
MACHINES = ("M1", "M2", "M3")


def decode(sequence: tuple[int, ...]) -> list[dict[str, int | str]]:
    """串行调度生成：按序列顺序，把每道工序排到最早可开工的时刻。"""
    next_op = {job: 0 for job in JOBS}
    job_ready = {job: 0 for job in JOBS}
    machine_ready = {machine: 0 for machine in MACHINES}
    entries: list[dict[str, int | str]] = []

    for job in sequence:
        index = next_op[job]
        machine, duration = JOBS[job][index]
        start = max(job_ready[job], machine_ready[machine])
        end = start + duration
        entries.append(
            {
                "job": job,
                "operation": index + 1,
                "machine": machine,
                "start": start,
                "end": end,
                "duration": duration,
            }
        )
        next_op[job] += 1
        job_ready[job] = end
        machine_ready[machine] = end

    assert sum(next_op.values()) == sum(len(route) for route in JOBS.values())
    return entries


def validate(entries: list[dict[str, int | str]]) -> int:
    """独立检查：完整性、工艺路线、先后关系、设备容量。返回 makespan。"""
    assert len(entries) == 9

    # 1) 完整性 + 工件内工序顺序 + 设备/时长一致。
    by_job: dict[int, list[dict[str, int | str]]] = {}
    for entry in entries:
        by_job.setdefault(int(entry["job"]), []).append(entry)
    for job, route in JOBS.items():
        rows = sorted(by_job[job], key=lambda row: int(row["operation"]))
        assert len(rows) == len(route), (job, len(rows))
        for index, (row, (machine, duration)) in enumerate(zip(rows, route)):
            assert int(row["operation"]) == index + 1
            assert row["machine"] == machine
            assert int(row["duration"]) == duration
            assert int(row["end"]) - int(row["start"]) == duration
            if index > 0:
                previous = rows[index - 1]
                assert int(row["start"]) >= int(previous["end"]), (
                    f"工件 {job} 的工序先后被违反"
                )

    # 2) 同一台设备上的区间不能重叠。
    for machine in MACHINES:
        rows = sorted(
            (entry for entry in entries if entry["machine"] == machine),
            key=lambda entry: int(entry["start"]),
        )
        for previous, current in zip(rows, rows[1:]):
            assert int(current["start"]) >= int(previous["end"]), (
                f"设备 {machine} 上发生重叠: {previous} 与 {current}"
            )

    # 3) 时间非负。
    assert all(int(entry["start"]) >= 0 for entry in entries)
    return max(int(entry["end"]) for entry in entries)


def print_ascii_gantt(entries: list[dict[str, int | str]], makespan: int) -> None:
    """每个字符代表 1 个时间单位；数字是工件号，'.' 表示空闲。"""
    print("\nASCII 甘特图（行=设备，列=时间；数字=工件号）:")
    print("      " + "".join(f"{t:<3}" for t in range(makespan)) + str(makespan))
    for machine in MACHINES:
        cells = ["."] * makespan
        for entry in entries:
            if entry["machine"] != machine:
                continue
            for time in range(int(entry["start"]), int(entry["end"])):
                cells[time] = str(entry["job"])
        print(f"{machine:<6}" + "".join(f"{cell:<3}" for cell in cells))


def main() -> None:
    entries = decode(GOOD_SEQUENCE)
    makespan = validate(entries)
    print("优先级序列:", GOOD_SEQUENCE)
    print("工件 工序 设备 开始 结束")
    for entry in entries:
        print(
            f"J{entry['job']:<4}{entry['operation']:<5}{entry['machine']:<5}"
            f"{entry['start']:<5}{entry['end']}"
        )
    print("\n校验通过，makespan =", makespan)
    assert makespan == 10
    assert validate(entries) == makespan  # 再校验一次，确认函数无副作用

    print_ascii_gantt(entries, makespan)

    bad_entries = decode(BAD_SEQUENCE)
    bad_makespan = validate(bad_entries)
    print("\n对比：坏序列", BAD_SEQUENCE, "makespan =", bad_makespan)
    assert bad_makespan == 20
    assert bad_makespan > makespan

    print("\n验证通过：同一个实例，优先级序列不同，makespan 可以从 20 变成 10。")


if __name__ == "__main__":
    main()
