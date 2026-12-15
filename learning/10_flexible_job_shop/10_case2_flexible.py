"""10 · 柔性作业车间：用主项目真实接口跑案例 2。

先看：case2_instance() 的规模与约束；MWKR 规则和短预算 GA 的同一个 solve 接口。
要掌握：柔性工序、主项目统一接口、validate_schedule 的独立验证。
自己重写：换规则、换搜索参数；或自己写一个只挑最快设备的小策略对照。
验证掌握：两个结果都可行；GA 不劣于初始的 MWKR 规则；CSV 可读。
运行：python learning/10_flexible_job_shop/10_case2_flexible.py
环境变量：LEARNING_TIME_LIMIT（默认 1.0 秒）
"""

from __future__ import annotations

import csv
import os
import sys
from pathlib import Path

# 让直接运行本脚本时也能 import 主项目（learning/<本节>/本文件 -> SmartSched/）。
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from smartsched.cases import case2_instance
from smartsched.models import Objective
from smartsched.scheduling.registry import create_algorithm
from smartsched.validator import validate_schedule


def main() -> None:
    time_limit = float(os.environ.get("LEARNING_TIME_LIMIT", "1.0"))
    instance = case2_instance()

    flexible_operations = [
        operation
        for operation in instance.operations
        if len(operation.processing_times) > 1
    ]
    print("实例:", instance.name)
    print(
        f"规模: {instance.num_jobs} 工件, {instance.num_machines} 设备, "
        f"{instance.num_operations} 道工序"
    )
    print("约束:", sorted(constraint.value for constraint in instance.constraints))
    print(f"可柔性选择的工序: {len(flexible_operations)} / {instance.num_operations}")
    print(f"每算法时间预算: {time_limit} 秒")

    rule_result = create_algorithm("MWKR").solve(
        instance, objective=Objective.MAKESPAN, time_limit=time_limit, seed=42
    )
    ga_result = create_algorithm("GA").solve(
        instance,
        objective=Objective.MAKESPAN,
        time_limit=time_limit,
        seed=42,
        population_size=20,
        generations=15,
    )

    for name, result in (("MWKR", rule_result), ("GA", ga_result)):
        report = validate_schedule(instance, result.schedule)
        assert report.is_feasible, [issue.message for issue in report.issues]
        assert len(result.schedule.entries) == instance.num_operations
        assert result.status == "feasible"
        print(
            f"{name}: makespan={result.metrics.makespan}, "
            f"总拖期={result.metrics.total_tardiness}, "
            f"用时={result.runtime_seconds:.4f}s"
        )

    # GA 的初始种群包含五条调度规则，所以不会比其中最好的规则差；
    # 这里 MWKR 就是该初始种群中的一个个体。
    assert ga_result.objective_value <= rule_result.objective_value
    print(
        "\n结论: GA 结果不劣于初始的 MWKR 规则；"
        "启发式给出可行解，但不证明最优。"
    )

    output_dir = Path(__file__).resolve().parent / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "case2_ga_schedule.csv"
    columns = ["operation_id", "job_id", "machine_id", "start", "end", "processing_time"]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for entry in ga_result.schedule.entries:
            writer.writerow(
                [
                    entry.operation_id,
                    entry.job_id,
                    entry.machine_id,
                    entry.start,
                    entry.end,
                    entry.processing_time,
                ]
            )
    assert csv_path.exists() and csv_path.stat().st_size > 0
    print(f"已保存 GA 排程: {csv_path}")

    print("\nGA 排程前 5 行:")
    for entry in ga_result.schedule.entries[:5]:
        print(
            f"  {entry.operation_id:<6} {entry.machine_id:<4} "
            f"[{entry.start}, {entry.end}) 工件 {entry.job_id}"
        )


if __name__ == "__main__":
    main()
