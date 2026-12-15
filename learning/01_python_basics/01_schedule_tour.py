"""01 · Python 基础：案例 1 的数据、解码与穷举。

先看：JOBS 字典如何描述 3 个工件；decode() 如何按优先级序列求最早开工。
要掌握：字典/列表、函数、循环、去重全排列、用 assert 自检。
自己重写：decode() 与 unique_sequences()。
验证掌握：能解释为什么 1680 个序列里最优 makespan 是 10。
运行：python learning/01_python_basics/01_schedule_tour.py
"""

from __future__ import annotations

from itertools import permutations


# 3 个工件，每个 3 道工序；每道工序是 (设备, 加工时间)。
JOBS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],  # J1 阶梯轴
    2: [("M2", 2), ("M1", 3), ("M3", 1)],  # J2 法兰盘
    3: [("M3", 4), ("M1", 2), ("M2", 3)],  # J3 齿轮坯
}
DUE = {1: 12, 2: 10, 3: 15}


def decode(sequence: tuple[int, ...]) -> tuple[list[tuple[int, int, str, int, int]], int]:
    """按工件号序列解码，返回 (排程行, makespan)。

    每个工件号出现一次，就取该工件的下一道工序。序列保证每个工件恰好
    出现 3 次，所以解码结束后所有 9 道工序都已被安排。
    """
    next_op = {job: 0 for job in JOBS}
    job_ready = {job: 0 for job in JOBS}
    machine_ready = {"M1": 0, "M2": 0, "M3": 0}
    entries: list[tuple[int, int, str, int, int]] = []

    for job in sequence:
        index = next_op[job]
        machine, duration = JOBS[job][index]
        start = max(job_ready[job], machine_ready[machine])
        end = start + duration
        # (工件, 第几道工序, 设备, 开始, 结束)
        entries.append((job, index + 1, machine, start, end))
        next_op[job] += 1
        job_ready[job] = end
        machine_ready[machine] = end

    makespan = max(entry[4] for entry in entries)
    return entries, makespan


def unique_sequences() -> list[tuple[int, ...]]:
    """返回所有不重复的工件号排列，共 1680 个。"""
    labels = [1, 1, 1, 2, 2, 2, 3, 3, 3]
    # set() 去掉重复排列；sorted() 让遍历顺序固定，结果可复现。
    return sorted(set(permutations(labels)))


def main() -> None:
    # 1) 数据检查：路线长度、总工时、设备负载。
    assert len(JOBS) == 3
    assert all(len(operations) == 3 for operations in JOBS.values())
    assert sum(duration for ops in JOBS.values() for _, duration in ops) == 24

    machine_load = {"M1": 0, "M2": 0, "M3": 0}
    for operations in JOBS.values():
        for machine, duration in operations:
            machine_load[machine] += duration
    assert machine_load == {"M1": 8, "M2": 7, "M3": 9}, machine_load
    lower_bound = max(machine_load.values())
    print("设备总负载:", machine_load, "=> makespan 下界 =", lower_bound)

    # 2) 手工给一个序列，打印它的排程表。
    good = (2, 3, 1, 1, 3, 1, 3, 2, 2)
    entries, makespan = decode(good)
    print("\n序列", good, "的排程表:")
    print("工件  工序  设备  开始  结束")
    for job, operation, machine, start, end in entries:
        print(f"J{job}    {operation}     {machine}    {start:<5}{end}")
    assert makespan == 10

    # 3) 穷举全部 1680 个序列，验证最优值。
    sequences = unique_sequences()
    assert len(sequences) == 1680, len(sequences)
    best_makespan = 10**9
    best_sequence: tuple[int, ...] | None = None
    for sequence in sequences:
        _, value = decode(sequence)
        if value < best_makespan:
            best_makespan, best_sequence = value, sequence

    print(
        f"\n穷举 {len(sequences)} 个序列："
        f"最优 makespan = {best_makespan}，序列 = {best_sequence}"
    )
    assert best_makespan == 10
    assert best_sequence is not None

    # 4) 一个对比：按工件号从前到后排列会差很多。
    naive = (1, 1, 1, 2, 2, 2, 3, 3, 3)
    _, naive_value = decode(naive)
    print(f"朴素序列 {naive} 的 makespan = {naive_value}")
    assert naive_value > best_makespan

    print("\n验证通过：3×3 案例的最优 makespan 确实是 10。")


if __name__ == "__main__":
    main()
