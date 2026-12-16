"""04 · 调度规则：FCFS / SPT / LPT / EDD / MWKR 在案例 1 上的对比。

先看：每种规则只决定“下一步选哪个工件”，然后共用 decode()。
要掌握：五种规则各自的排序键、释放时间/优先级/交期如何打破平局、公平比较。
自己重写：dispatch_sequence()；再新增一个自己的规则。
验证掌握：FCFS=20、SPT=20、LPT=15、EDD=23、MWKR=10（本案例恰好碰到最优，但规则没有最优性证明）。
运行：python learning/04_dispatching_rules/04_dispatch_rules.py
"""

from __future__ import annotations


JOBS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],
    2: [("M2", 2), ("M1", 3), ("M3", 1)],
    3: [("M3", 4), ("M1", 2), ("M2", 3)],
}
DUE = {1: 12, 2: 10, 3: 15}
PRIORITY = {1: 2, 2: 1, 3: 1}
RELEASE = {1: 0, 2: 0, 3: 0}
RULES = ("FCFS", "SPT", "LPT", "EDD", "MWKR")
EXPECTED = {"FCFS": 20, "SPT": 20, "LPT": 15, "EDD": 23, "MWKR": 10}
KNOWN_OPTIMUM = 10


def dispatch_sequence(rule: str) -> tuple[int, ...]:
    """按规则逐步选工件，生成长度为 9 的优先级序列。"""
    if rule not in RULES:
        raise ValueError(rule)
    next_op = {job: 0 for job in JOBS}
    remaining_work = {
        job: sum(duration for _, duration in route) for job, route in JOBS.items()
    }
    sequence: list[int] = []

    for _ in range(sum(len(route) for route in JOBS.values())):
        candidates = [job for job in JOBS if next_op[job] < len(JOBS[job])]

        def sort_key(job: int) -> tuple[int, ...]:
            duration = JOBS[job][next_op[job]][1]
            if rule == "FCFS":
                return (RELEASE[job], -PRIORITY[job], job)
            if rule == "SPT":
                return (duration, -PRIORITY[job], DUE[job], job)
            if rule == "LPT":
                return (-duration, -PRIORITY[job], DUE[job], job)
            if rule == "EDD":
                return (DUE[job], -PRIORITY[job], RELEASE[job], job)
            return (-remaining_work[job], DUE[job], -PRIORITY[job], job)  # MWKR

        chosen = min(candidates, key=sort_key)
        sequence.append(chosen)
        duration = JOBS[chosen][next_op[chosen]][1]
        next_op[chosen] += 1
        remaining_work[chosen] -= duration

    return tuple(sequence)


def decode(sequence: tuple[int, ...]) -> int:
    """与 01/03 相同的串行解码，这里只返回 makespan。"""
    next_op = {job: 0 for job in JOBS}
    job_ready = {job: 0 for job in JOBS}
    machine_ready = {"M1": 0, "M2": 0, "M3": 0}
    makespan = 0
    for job in sequence:
        machine, duration = JOBS[job][next_op[job]]
        start = max(job_ready[job], machine_ready[machine])
        end = start + duration
        job_ready[job] = end
        machine_ready[machine] = end
        next_op[job] += 1
        makespan = max(makespan, end)
    return makespan


def insert_into_gaps(sequence: tuple[int, ...]) -> int:
    """本例无停机和换型。按开始时间扫描空位，遇到能放下的第一个就停。"""
    occupied = {m: [] for m in ("M1", "M2", "M3")}
    ready = {j: 0 for j in JOBS}
    index = {j: 0 for j in JOBS}
    for job in sequence:
        machine, duration = JOBS[job][index[job]]
        start = ready[job]
        for left, right in sorted(occupied[machine]):
            if start + duration <= left:
                break
            start = max(start, right)
        ready[job] = start + duration
        occupied[machine].append((start, ready[job]))
        index[job] += 1
    return max(ready.values())


def main() -> None:
    rows: list[tuple[str, tuple[int, ...], int]] = []
    for rule in RULES:
        sequence = dispatch_sequence(rule)
        makespan = decode(sequence)
        rows.append((rule, sequence, makespan))

    active = {r: insert_into_gaps(seq) for r, seq, _ in rows}
    assert active == {"FCFS": 11, "SPT": 11, "LPT": 11, "EDD": 14, "MWKR": 10}
    print("规则    末尾追加  主动插空  优先级序列")
    for rule, sequence, makespan in rows:
        print(f"{rule:<7}{makespan:<9}{active[rule]:<10}{sequence}")

    values = {rule: makespan for rule, _, makespan in rows}
    assert values == EXPECTED, values
    best_rule = min(values, key=lambda rule: (values[rule], rule))
    assert best_rule == "MWKR" and values[best_rule] == 10
    assert values[best_rule] == KNOWN_OPTIMUM
    print(f"\n最佳规则: {best_rule} (makespan={values[best_rule]})")
    print(
        f"本案例规则恰好达到全局最优 {KNOWN_OPTIMUM}；"
        "但这只是实例上的表现，规则本身没有最优性证明。"
    )

    # 额外练习用得上的信息：规则是“每一步都只看局部信息”。
    print("\n提示：把 DUE[2] 从 10 改成 20，再运行，EDD 会改为先加工 J1，结果会变。")


if __name__ == "__main__":
    main()
