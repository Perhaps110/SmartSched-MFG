"""02 · NumPy / Pandas：把 3×3 调度变成表格。

先看：如何把 JOBS 展开成一行一道工序的 DataFrame；groupby 怎样算负载。
要掌握：长表、分组汇总、用 NumPy 求下界、把排程保存成 CSV。
自己重写：从零构造工序表，并换一个序列重新解码。
验证掌握：设备负载 M1=8/M2=7/M3=9，下界 9，给定序列 makespan=10。
运行：python learning/02_numpy_pandas/02_pandas_case1.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

JOBS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],
    2: [("M2", 2), ("M1", 3), ("M3", 1)],
    3: [("M3", 4), ("M1", 2), ("M2", 3)],
}
GOOD_SEQUENCE = (2, 3, 1, 1, 3, 1, 3, 2, 2)


def decode(sequence: tuple[int, ...]) -> list[dict[str, int | str]]:
    """把工件优先级序列转成带开始/结束时间的排程记录。"""
    next_op = {job: 0 for job in JOBS}
    job_ready = {job: 0 for job in JOBS}
    machine_ready = {"M1": 0, "M2": 0, "M3": 0}
    records: list[dict[str, int | str]] = []

    for job in sequence:
        index = next_op[job]
        machine, duration = JOBS[job][index]
        start = max(job_ready[job], machine_ready[machine])
        end = start + duration
        records.append(
            {
                "job": f"J{job}",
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
    return records


def main() -> None:
    # 1) 一行一道工序（含可选设备，这里每道工序只有一台设备）。
    operation_rows = []
    for job, route in JOBS.items():
        for index, (machine, duration) in enumerate(route):
            operation_rows.append(
                {
                    "job": f"J{job}",
                    "operation": index + 1,
                    "machine": machine,
                    "duration": duration,
                }
            )
    operations = pd.DataFrame(
        operation_rows, columns=["job", "operation", "machine", "duration"]
    )
    assert len(operations) == 9
    print("工序表（长表）:")
    print(operations.to_string(index=False))

    # 2) groupby 汇总设备负载与工件总工时，用 NumPy 求下界。
    machine_load = operations.groupby("machine", sort=True)["duration"].sum()
    job_total = operations.groupby("job", sort=True)["duration"].sum()
    loads = machine_load.to_numpy()
    assert loads.max() == 9
    assert machine_load.to_dict() == {"M1": 8, "M2": 7, "M3": 9}
    lower_bound = int(max(loads.max(), job_total.to_numpy().max()))
    assert lower_bound == 9
    print("\n设备负载:\n", machine_load)
    print("\n工件总工时:\n", job_total)
    print(f"\nmakespan 下界 = max(设备负载, 工件总工时) = {lower_bound}")

    # 3) 解码给定序列并保存为排程表。
    schedule = pd.DataFrame(decode(GOOD_SEQUENCE))
    assert len(schedule) == 9
    makespan = int(schedule["end"].to_numpy().max())
    print(f"\n序列 {GOOD_SEQUENCE} 的排程:")
    print(schedule.to_string(index=False))
    print(f"\nmakespan = {makespan}")
    assert makespan == 10

    completion = schedule.groupby("job", sort=True)["end"].max()
    assert completion.to_dict() == {"J1": 9, "J2": 10, "J3": 9}, completion.to_dict()
    print("\n工件完工时间:\n", completion)

    # 4) 保存到 outputs/，方便 05 节或自己分析时复用。
    output_dir = Path(__file__).resolve().parent / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    operations_path = output_dir / "case1_operations.csv"
    schedule_path = output_dir / "case1_schedule.csv"
    operations.to_csv(operations_path, index=False, encoding="utf-8-sig")
    schedule.to_csv(schedule_path, index=False, encoding="utf-8-sig")
    assert operations_path.exists() and operations_path.stat().st_size > 0
    assert schedule_path.exists() and schedule_path.stat().st_size > 0
    print(f"\n已保存: {operations_path}")
    print(f"已保存: {schedule_path}")


if __name__ == "__main__":
    main()
