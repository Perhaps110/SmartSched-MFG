"""12 · 研究实验：读取公开基准 ft06，比较 GA 与 SA。

先看：available_benchmarks()/load_benchmark() 怎样读取公开基准；
run_experiment() 怎样统一管理种子、时间预算和可行性验证。
要掌握：known optimum 作为参考值、公平比较、可复现实验、时间预算。
自己重写：把数据集换成 la01 或 mk01，把算法换成 TS，并保持相同预算。
验证掌握：ft06 的 known optimum=55；两次同种子运行结果一致；CSV 可读。
运行：python learning/12_research_experiments/12_benchmark_compare.py
环境变量：LEARNING_TIME_LIMIT（默认 2.0 秒/次运行）
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from smartsched.benchmark import (
    available_benchmarks,
    benchmark_entry,
    load_benchmark,
)
from smartsched.experiments import run_experiment
from smartsched.models import Objective


def main() -> None:
    time_limit = float(os.environ.get("LEARNING_TIME_LIMIT", "2.0"))
    benchmark_names = [entry["name"] for entry in available_benchmarks()]
    print("可用公开基准:", ", ".join(benchmark_names))

    name = "ft06"
    instance = load_benchmark(name)
    info = benchmark_entry(name)
    known_optimum = float(info["best_known_makespan"])
    print(
        f"\n{name}: {instance.num_jobs}×{instance.num_machines}，"
        f"{instance.num_operations} 道工序；known optimum = {known_optimum}"
    )
    print(f"来源: {info['source_url']}")
    print(f"许可: {info['license']}")

    # 参数固定为给定迭代次数；时间上限只作为安全阀，避免时间失控。
    parameters = {
        "GA": {"population_size": 12, "generations": 8},
        "SA": {"iterations": 100},
    }
    seeds = (42,)
    algorithms = ["GA", "SA"]

    output = run_experiment(
        [name],
        algorithms,
        objective=Objective.MAKESPAN,
        time_limit=time_limit,
        seeds=seeds,
        parameters=parameters,
    )

    columns = [
        "algorithm",
        "objective_value",
        "runtime_seconds",
        "wall_seconds",
        "validation_ok",
        "reference_value",
        "reference_type",
    ]
    print("\n每次运行的结果:")
    print(output.runs[columns].to_string(index=False))
    print("\n汇总:")
    print(
        output.summary[
            [
                "algorithm",
                "best",
                "mean",
                "reference_value",
                "relative_deviation_best_percent",
            ]
        ].to_string(index=False)
    )

    assert len(output.runs) == len(algorithms)
    assert bool(output.runs["validation_ok"].all())
    assert bool((output.runs["status"] == "feasible").all())
    assert bool((output.runs["objective_value"] >= known_optimum).all())
    assert bool((output.runs["reference_type"] == "known_optimum").all())

    output_dir = Path(__file__).resolve().parent / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    runs_path = output_dir / "ft06_comparison.csv"
    summary_path = output_dir / "ft06_summary.csv"
    output.runs.to_csv(runs_path, index=False, encoding="utf-8-sig")
    output.summary.to_csv(summary_path, index=False, encoding="utf-8-sig")
    assert runs_path.exists() and runs_path.stat().st_size > 0
    assert summary_path.exists() and summary_path.stat().st_size > 0
    print(f"\n已保存: {runs_path}")
    print(f"已保存: {summary_path}")

    # 可复现性检查：相同参数 + 相同种子再跑一次。
    output_again = run_experiment(
        [name],
        algorithms,
        objective=Objective.MAKESPAN,
        time_limit=time_limit,
        seeds=seeds,
        parameters=parameters,
    )
    for algorithm in algorithms:
        first = float(
            output.runs.loc[
                output.runs["algorithm"] == algorithm, "objective_value"
            ].iloc[0]
        )
        second = float(
            output_again.runs.loc[
                output_again.runs["algorithm"] == algorithm, "objective_value"
            ].iloc[0]
        )
        assert first == second, (algorithm, first, second)
        print(f"{algorithm}: 同种子复跑 makespan 一致 = {first}")
    print("\n验证通过：公开基准读取、双算法对比、验证与分析文件均成功。")
    print("若结果远大于 known optimum，先看预算是否过小；启发式不保证最优。")


if __name__ == "__main__":
    main()
