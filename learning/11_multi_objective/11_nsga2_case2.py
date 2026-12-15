"""11 · 多目标：用主项目 NSGA-II 在案例 2 上做小实验。

先看：两个目标（makespan、总拖期）与 NSGA2Scheduler().solve(...) 的返回。
要掌握：支配、Pareto 前沿、NSGA-II 的近似性、两目标可能冲突。
自己重写：换目标（如总完工时间）、改种群/代数，观察前沿变化。
验证掌握：前沿非空、每个前沿解可行且互不支配、CSV 可读。
运行：python learning/11_multi_objective/11_nsga2_case2.py
环境变量：LEARNING_TIME_LIMIT（默认 1.0 秒）
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd

from smartsched.cases import case2_instance
from smartsched.models import Objective
from smartsched.scheduling.nsga2 import NSGA2Scheduler
from smartsched.validator import validate_schedule


def dominates(left: tuple[float, ...], right: tuple[float, ...]) -> bool:
    return all(a <= b for a, b in zip(left, right)) and any(
        a < b for a, b in zip(left, right)
    )


def main() -> None:
    time_limit = float(os.environ.get("LEARNING_TIME_LIMIT", "1.0"))
    instance = case2_instance()
    objectives = (Objective.MAKESPAN, Objective.TOTAL_TARDINESS)
    result = NSGA2Scheduler().solve(
        instance,
        objectives=objectives,
        time_limit=time_limit,
        seed=42,
        population_size=20,
        generations=15,
    )

    print("实例:", instance.name)
    print("目标:", [objective.label_zh for objective in objectives])
    print(f"前沿解数量: {len(result.front)}，用时 {result.runtime_seconds:.4f}s")
    assert result.front, "Pareto 前沿为空"

    # 每个前沿解都必须是可行排程，且确实对应两个目标值。
    for solution in result.front:
        report = validate_schedule(instance, solution.schedule)
        assert report.is_feasible, [issue.message for issue in report.issues]
        assert len(solution.objective_values) == 2
        assert solution.objective_values[0] == solution.metrics.makespan
        assert solution.objective_values[1] == solution.metrics.total_tardiness

    # 前沿内部不应存在支配关系（否则说明“前沿”有误）。
    values = [solution.objective_values for solution in result.front]
    for i, left in enumerate(values):
        for j, right in enumerate(values):
            if i != j:
                assert not dominates(left, right), (i, j, left, right)

    rows = result.front_summary()
    frame = pd.DataFrame(rows)
    display_columns = [
        "objective_makespan",
        "objective_total_tardiness",
        "makespan",
        "total_tardiness",
        "total_completion_time",
        "average_utilization",
    ]
    print("\n近似 Pareto 前沿:")
    print(frame[display_columns].to_string(index=False))

    output_dir = Path(__file__).resolve().parent / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "case2_pareto_front.csv"
    frame.to_csv(csv_path, index=False, encoding="utf-8-sig")
    assert csv_path.exists() and csv_path.stat().st_size > 0
    print(f"\n已保存前沿: {csv_path}")
    print("注意：这是启发式近似前沿，不代表已证明的完整 Pareto 集。")

    # 小练习：换成 TotalCompletionTime 对比一下可能更有冲突感。
    print("可试着把 objectives 改成 (Objective.MAKESPAN, Objective.TOTAL_COMPLETION)。")


if __name__ == "__main__":
    main()
