"""06 · OR-Tools CP-SAT：从零建模一个 3×3 Job Shop。

先看：每道工序的 start/end/IntervalVar，以及工件先后约束、设备 NoOverlap。
要掌握：决策变量、约束、目标；OPTIMAL 与启发式 feasible 的区别。
自己重写：把模型改成柔性版本（工序可在多台设备中选择）。
验证掌握：状态 OPTIMAL、makespan=10；能解释为什么不需要显式记录设备上的先后。
运行：python learning/06_ortools/06_cpsat_3x3.py
"""

from __future__ import annotations

from ortools.sat.python import cp_model


JOBS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],
    2: [("M2", 2), ("M1", 3), ("M3", 1)],
    3: [("M3", 4), ("M1", 2), ("M2", 3)],
}
MACHINES = ("M1", "M2", "M3")


def main() -> None:
    total_work = sum(duration for route in JOBS.values() for _, duration in route)
    horizon = total_work  # 28，足够容纳所有串行加工的可行解
    model = cp_model.CpModel()

    starts: dict[tuple[int, int], cp_model.IntVar] = {}
    ends: dict[tuple[int, int], cp_model.IntVar] = {}
    machine_intervals: dict[str, list[cp_model.IntervalVar]] = {
        machine: [] for machine in MACHINES
    }

    for job, route in JOBS.items():
        for index, (machine, duration) in enumerate(route):
            start = model.NewIntVar(0, horizon, f"start_J{job}_{index}")
            end = model.NewIntVar(0, horizon, f"end_J{job}_{index}")
            starts[(job, index)] = start
            ends[(job, index)] = end

            interval = model.NewIntervalVar(
                start, duration, end, f"interval_J{job}_{index}"
            )
            machine_intervals[machine].append(interval)

            if index > 0:
                # 同一工件的前一道工序结束后，下一道才能开始。
                model.Add(start >= ends[(job, index - 1)])

    # 同一台设备上的所有区间不能重叠。
    for machine in MACHINES:
        model.AddNoOverlap(machine_intervals[machine])

    makespan = model.NewIntVar(0, horizon, "makespan")
    model.AddMaxEquality(makespan, list(ends.values()))
    model.Minimize(makespan)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 5.0
    solver.parameters.num_search_workers = 1
    solver.parameters.random_seed = 0
    status = solver.Solve(model)

    print("CP-SAT status:", solver.StatusName(status))
    print("wall time (s):", round(solver.WallTime(), 4))
    assert status == cp_model.OPTIMAL, solver.StatusName(status)

    rows = []
    for job, route in JOBS.items():
        for index, (machine, duration) in enumerate(route):
            rows.append(
                {
                    "job": job,
                    "operation": index + 1,
                    "machine": machine,
                    "start": solver.Value(starts[(job, index)]),
                    "end": solver.Value(ends[(job, index)]),
                    "duration": duration,
                }
            )
    rows.sort(key=lambda row: (row["machine"], row["start"]))

    print("\n排程（按设备、开始时间排序）:")
    print("工件 工序 设备 开始 结束")
    for row in rows:
        print(
            f"J{row['job']:<4}{row['operation']:<5}{row['machine']:<5}"
            f"{row['start']:<5}{row['end']}"
        )

    # 独立检查解：区间长度、工件先后、设备不重叠、makespan。
    for row in rows:
        assert row["end"] - row["start"] == row["duration"]
        assert row["start"] >= 0
    for job, route in JOBS.items():
        job_rows = sorted(
            (row for row in rows if row["job"] == job),
            key=lambda row: row["operation"],
        )
        for previous, current in zip(job_rows, job_rows[1:]):
            assert current["start"] >= previous["end"]
    for machine in MACHINES:
        machine_rows = sorted(
            (row for row in rows if row["machine"] == machine),
            key=lambda row: row["start"],
        )
        for previous, current in zip(machine_rows, machine_rows[1:]):
            assert current["start"] >= previous["end"]

    solved_makespan = solver.Value(makespan)
    assert solved_makespan == 10
    assert max(row["end"] for row in rows) == solved_makespan
    print(f"\nmakespan = {solved_makespan}（已由求解器证明最优）")
    print("总加工时间 =", total_work, "；设备负载下界 = 9；最优 = 10。")


if __name__ == "__main__":
    main()
