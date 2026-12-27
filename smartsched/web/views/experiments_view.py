"""Multi-algorithm, multi-seed comparison page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ...benchmark import available_benchmarks
from ...experiments import run_experiment, save_experiment
from ...models import Objective
from ...visualization import algorithm_comparison_figure
from ..components import callout, empty_state, page_header, plotly_chart, section_label
from ..state import current_instance, objective_options
from .params import (
    ALGORITHM_ORDER,
    PARAM_SPECS,
    collect_algorithm_params,
    ensure_parameter_defaults,
)

REFERENCE_LABELS = {
    "known_optimum": "已知最优",
    "best_known": "最佳已知",
    "best_found_in_experiment": "实验最佳可行",
    "unavailable": "不可用",
}


def _display_summary(summary: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "dataset",
        "algorithm",
        "runs",
        "valid_runs",
        "best",
        "worst",
        "mean",
        "std",
        "mean_runtime_seconds",
        "reference_value",
        "reference_type",
        "relative_deviation_best_percent",
    ]
    frame = summary[[name for name in columns if name in summary]].copy()
    frame["reference_type"] = frame["reference_type"].map(
        lambda value: REFERENCE_LABELS.get(value, value)
    )
    frame = frame.rename(
        columns={
            "dataset": "数据集",
            "algorithm": "算法",
            "runs": "运行次数",
            "valid_runs": "有效",
            "best": "最优",
            "worst": "最差",
            "mean": "均值",
            "std": "标准差",
            "mean_runtime_seconds": "平均耗时(s)",
            "reference_value": "参考值",
            "reference_type": "参考类型",
            "relative_deviation_best_percent": "最优相对偏差(%)",
        }
    )
    return frame


def render() -> None:
    instance = current_instance()
    page_header(
        "Fair comparison",
        "对比实验",
        "使用相同目标和预算对比多种算法。重复确定性规则可核对一致性，不构成独立随机样本。",
    )
    callout(
        "相对偏差只在有公开最优值/最佳已知值时才有客观意义；"
        "没有外部参考时使用“实验最佳可行值”，并明确标记为 best_found_in_experiment。",
    )

    benchmark_names = [entry["name"] for entry in available_benchmarks()]
    dataset_options = ["当前实例", "case1", "case2", *benchmark_names]
    default_algorithms = ["FCFS", "MWKR", "CP-SAT", "GA", "SA", "TS"]
    selected_datasets = st.multiselect(
        "数据集（可多选）",
        options=dataset_options,
        default=["当前实例"],
        key="exp_datasets",
    )
    has_due = all(
        (instance.due_dates_present if name == "当前实例" else name in {"case1", "case2"})
        for name in selected_datasets
    )
    if not has_due:
        st.caption("包含未提供完整交期的数据集，已禁用 EDD 和拖期目标。")
        if "exp_algorithms" in st.session_state:
            st.session_state["exp_algorithms"] = [
                a for a in st.session_state["exp_algorithms"] if a != "EDD"
            ]
        if st.session_state.get("exp_objective") not in objective_options(False):
            st.session_state["exp_objective"] = Objective.MAKESPAN.value
    selected_algorithms = st.multiselect(
        "算法（可多选）",
        options=[name for name in ALGORITHM_ORDER if name != "NSGA-II" and (name != "EDD" or has_due)],
        default=default_algorithms,
        key="exp_algorithms",
    )
    c1, c2, c3, c4 = st.columns([1, 1, 1, 1])
    with c1:
        st.session_state.setdefault("exp_objective", Objective.MAKESPAN.value)
        st.selectbox(
            "优化目标",
            options=objective_options(has_due),
            key="exp_objective",
            format_func=lambda value: Objective(value).label_zh,
        )
    with c2:
        st.session_state.setdefault("exp_time_limit", 2.0)
        st.number_input(
            "每个算法的时间预算（秒）",
            key="exp_time_limit",
            min_value=0.1,
            max_value=120.0,
            step=0.5,
            format="%.1f",
        )
    with c3:
        st.session_state.setdefault("exp_seed_count", 2)
        st.number_input(
            "重复次数（种子 0..k−1）",
            key="exp_seed_count",
            min_value=1,
            max_value=30,
            step=1,
        )
    with c4:
        estimated_runs = (
            len(selected_datasets)
            * len(selected_algorithms)
            * int(st.session_state.get("exp_seed_count", 2))
        )
        st.metric("预计运行次数", estimated_runs)

    max_evaluations = None
    if selected_algorithms and set(selected_algorithms) <= {"GA", "SA", "TS", "Hybrid GA+TS"}:
        if st.checkbox("固定每次运行的候选评价次数", key="fixed_budget"):
            max_evaluations = st.number_input("每次评价数", min_value=1, value=300, step=50)
            st.caption("重复候选计数，时间上限仍有效。未用满评价预算的运行记为失败。")
    else:
        st.caption("仅选择 GA、SA、TS 或 Hybrid GA+TS 时可固定评价次数。")
    parameter_map = {}
    for name in selected_algorithms:
        if name in PARAM_SPECS:
            ensure_parameter_defaults(name)
            parameter_map[name] = collect_algorithm_params(name)
    with st.expander("本次实验的算法参数"):
        st.json(parameter_map)
    worst_case = (
        len(selected_datasets)
        * len(selected_algorithms)
        * int(st.session_state.get("exp_seed_count", 2))
        * float(st.session_state.get("exp_time_limit", 2.0))
    )
    if worst_case > 240:
        st.warning(
            f"预算合计约 {worst_case:.0f} 秒（不含界面开销）。"
            "手机环境建议减少算法、数据集或预算。"
        )

    if st.button("运行对比实验", type="primary", key="run_experiment_button"):
        if not selected_datasets or not selected_algorithms:
            st.error("请至少选择一个数据集和一个算法。")
        else:
            progress = st.progress(0)
            message = st.empty()

            def callback(done: int, total: int, text: str) -> None:
                progress.progress(done / total if total else 0.0)
                message.caption(text)

            try:
                instance_objects = {"当前实例": instance}
                with st.spinner("正在执行对比实验…"):
                    output = run_experiment(
                        list(selected_datasets),
                        list(selected_algorithms),
                        objective=Objective(st.session_state["exp_objective"]),
                        time_limit=float(st.session_state["exp_time_limit"]),
                        seeds=tuple(range(int(st.session_state["exp_seed_count"]))),
                        parameters=parameter_map,
                        validate=True,
                        max_evaluations=max_evaluations,
                        progress=callback,
                        instance_objects=instance_objects,
                    )
                st.session_state["experiment_output"] = output
                failures = len(output.runs) - int(output.summary["valid_runs"].sum())
                if failures:
                    st.warning(f"{failures} 次运行失败或未验证，详见原始记录。")
                else:
                    st.success("实验完成，所有结果均通过独立验证。")
            except Exception as exc:
                st.error(f"实验失败：{type(exc).__name__}: {exc}")

    output = st.session_state.get("experiment_output")
    section_label("01", "最近一次实验")
    if output is None:
        empty_state(
            "尚无实验结果",
            "选择数据集与算法后运行。结果会包含原始 runs 与统计 summary，可下载复核。",
        )
        return
    if output.metadata["error_runs"]:
        callout(
            f"有 {output.metadata['error_runs']} 次运行失败，原始原因保存在 runs.csv 中；"
            "统计表只聚合有效运行，不会把失败伪装成成功。",
            tone="bad",
        )
    else:
        callout(
            f"共完成 {output.metadata['completed_runs']} 次运行，无失败；"
            "所有有效解均通过独立验证器。",
        )
    st.dataframe(
        _display_summary(output.summary),
        width="stretch",
        hide_index=True,
        height=min(600, 46 * len(output.summary) + 44),
    )
    st.caption(
        "标准差使用样本标准差（ddof=1）；有效样本不足两次时不估计。"
        "相对偏差 =（最优值 − 参考值）/ 参考值 × 100%。"
    )
    dataset = st.selectbox(
        "选择数据集查看性能图",
        options=list(output.summary["dataset"].drop_duplicates()),
        key="exp_plot_dataset",
    )
    plotly_chart(
        algorithm_comparison_figure(output.summary, dataset),
        key="experiment_comparison",
    )
    with st.expander("原始运行记录 / raw runs"):
        st.dataframe(output.runs, width="stretch", hide_index=True)
    with st.expander("实验环境、版本与配置"):
        st.json(output.metadata, expanded=False)
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        st.download_button(
            "下载 summary.csv",
            output.summary.to_csv(index=False).encode("utf-8-sig"),
            file_name="summary.csv",
            mime="text/csv",
        )
    with c2:
        st.download_button(
            "下载 runs.csv",
            output.runs.to_csv(index=False).encode("utf-8-sig"),
            file_name="runs.csv",
            mime="text/csv",
        )
    with c3:
        if st.button("保存到 reports/experiments"):
            folder = save_experiment(
                output,
                "reports/experiments",
                name="web-experiment",
            )
            st.success(f"已保存：{folder}")
