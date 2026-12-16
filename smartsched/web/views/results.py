"""Detailed schedule analytics."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ...dataio import schedule_rows, schedule_to_csv
from ...visualization import (
    convergence_figure,
    delivery_figure,
    gantt_figure,
    machine_load_figure,
    pareto_front_figure,
    utilization_heatmap_figure,
    wip_figure,
)
from ..components import (
    callout,
    chip,
    empty_state,
    kpi_grid,
    page_header,
    plotly_chart,
    section_label,
)
from ..state import baseline_result, current_instance, navigate


def _delta_row(
    label: str,
    baseline: float,
    current: float,
    lower_better: bool = True,
    *,
    kind: str = "number",
) -> dict:
    delta = current - baseline
    if abs(delta) < 1e-9:
        direction = "持平"
    elif (delta < 0) == lower_better:
        direction = "改善"
    else:
        direction = "变差"
    if kind == "percent":
        def fmt(value: float) -> str:
            return f"{value:.1%}"

        def fmt_delta(value: float) -> str:
            return f"{value:+.1%}"
    elif kind == "float":
        def fmt(value: float) -> str:
            return f"{value:.2f}"

        def fmt_delta(value: float) -> str:
            return f"{value:+.2f}"
    else:
        def fmt(value: float) -> str:
            return f"{value:g}"

        def fmt_delta(value: float) -> str:
            return f"{value:+g}"
    return {
        "指标": label,
        "基线": fmt(baseline),
        "当前结果": fmt(current),
        "变化": fmt_delta(delta),
        "判断": direction,
    }


def _render_single(instance, result) -> None:
    metrics = result.metrics
    baseline = baseline_result()
    baseline_metrics = baseline.metrics
    optimal_text = (
        "本结果带有最优性证明。"
        if result.proven_optimal
        else "本结果只是当前算法找到的可行解，不代表已证明最优。"
    )
    page_header(
        "Schedule analytics",
        "结果分析",
        "从甘特图、设备负载、利用率热力图、收敛曲线、交付情况和 WIP 六个角度审视同一条排程。"
        "所有指标都由独立指标计算器从排程反算。",
        chips=[
            (result.algorithm, "dark"),
            (result.status, "ok" if result.proven_optimal else "warn"),
            (result.objective.label_zh, ""),
            (f"{result.runtime_seconds:.3f} s", ""),
        ],
    )
    callout(
        f"<b>{optimal_text}</b> 求解器元数据与目标值如下："
        f"{result.objective.value} = {result.objective_value:g}。",
        tone="" if result.proven_optimal else "warn",
    )
    if result.algorithm == "CP-SAT":
        meta = result.solver_metadata
        st.caption(
            f"下界 {meta['best_bound']:g}  ·  相对差距 {meta['relative_gap']:.2%}  ·  "
            f"停止原因 {meta['stop_reason']}  ·  原始状态 {meta['status']}"
        )
    kpi_grid(
        [
            {
                "label": "目标值 / Objective",
                "value": f"{result.objective_value:g}",
                "unit": "min",
                "caption": result.objective.label_zh,
            },
            {
                "label": "最大完工时间 / Cmax",
                "value": f"{metrics.makespan}",
                "unit": "min",
                "caption": "调度期长度",
            },
            {
                "label": "订单准时交付率",
                "value": "—" if metrics.on_time_rate is None else f"{metrics.on_time_rate:.1%}",
                "caption": f"{metrics.due_job_count} 单有交期，{metrics.tardy_job_count} 单拖期",
            },
            {
                "label": "总拖期 / Tardiness",
                "value": str(metrics.total_tardiness) if metrics.due_job_count else "—",
                "unit": "min",
                "caption": "ΣT_j；加权口径单列计算",
            },
            {
                "label": "平均流动时间",
                "value": f"{metrics.average_flow_time:.2f}",
                "unit": "min",
                "caption": "Σ(C_j − r_j)/n",
            },
            {
                "label": "瓶颈设备",
                "value": metrics.bottleneck_machine,
                "caption": f"加工负载 {metrics.bottleneck_load} min",
            },
        ]
    )

    section_label("01", "优化前后对比", f"基线为 {baseline.algorithm} 调度规则")
    comparison_rows = [
            _delta_row("最大完工时间", baseline_metrics.makespan, metrics.makespan),
            _delta_row(
                "总完工时间",
                baseline_metrics.total_completion_time,
                metrics.total_completion_time,
            ),
            _delta_row(
                "平均流动时间",
                baseline_metrics.average_flow_time,
                metrics.average_flow_time,
            ),
            _delta_row(
                "总拖期时间",
                baseline_metrics.total_tardiness,
                metrics.total_tardiness,
            ),
            _delta_row(
                "加权总拖期",
                baseline_metrics.weighted_tardiness,
                metrics.weighted_tardiness,
            ),
        ]
    if not metrics.due_job_count:
        comparison_rows = comparison_rows[:3]
    if metrics.on_time_rate is not None and baseline_metrics.on_time_rate is not None:
        comparison_rows.append(
            _delta_row(
                "订单准时交付率",
                baseline_metrics.on_time_rate,
                metrics.on_time_rate,
                lower_better=False,
                kind="percent",
            )
        )
    comparison_rows.extend(
        [
            _delta_row(
                "平均设备利用率",
                baseline_metrics.average_utilization,
                metrics.average_utilization,
                lower_better=False,
                kind="percent",
            ),
            _delta_row(
                "设备负载平衡率",
                baseline_metrics.load_balance_rate,
                metrics.load_balance_rate,
                lower_better=False,
                kind="percent",
            ),
            _delta_row(
                "平均 WIP",
                baseline_metrics.average_wip,
                metrics.average_wip,
                kind="float",
            ),
        ]
    )
    comparison = pd.DataFrame(comparison_rows)
    st.dataframe(
        comparison,
        width="stretch",
        hide_index=True,
        height=min(430, 38 * len(comparison) + 44),
    )
    st.caption(
        "变化 = 当前 − 基线。设备利用率、准时率与平衡率越高越好，其余越低越好。"
        "表中只比较独立重算值；不同量纲不混合成一个分数。"
    )

    section_label("02", "可交互甘特图", "悬停查看工序，滚轮缩放，拖动平移")
    tab_after, tab_before = st.tabs(["优化后排程", f"{baseline.algorithm} 基线排程"])
    with tab_after:
        plotly_chart(
            gantt_figure(instance, result.schedule, title="优化后排程 / Optimised"),
            key="results_gantt_after",
        )
    with tab_before:
        plotly_chart(
            gantt_figure(
                instance,
                baseline.schedule,
                title=f"优化前 · {baseline.algorithm} 基线 / Baseline",
            ),
            key="results_gantt_before",
        )
    st.caption("换型准备时间是相邻加工操作之间的最小间隔，不作为独立占用任务绘制；悬停信息中会显示该间隔。")

    section_label("03", "设备负载、利用率与瓶颈")
    left, right = st.columns([1, 1.1])
    with left:
        plotly_chart(machine_load_figure(instance, metrics), key="results_load")
    with right:
        bucket = st.selectbox(
            "利用率时间桶（分钟）",
            options=[10, 30, 60, 120],
            index=1,
            key="util_bucket",
        )
        plotly_chart(
            utilization_heatmap_figure(
                instance, result.schedule, bucket_size=int(bucket)
            ),
            key="results_heatmap",
        )
    bottleneck = instance.machine_index[metrics.bottleneck_machine]
    st.markdown(
        f"{chip(f'瓶颈设备 {metrics.bottleneck_machine}', 'warn')} "
        f"{chip(f'负载 {metrics.bottleneck_load} min', '')} "
        f"{chip(f'设备负载平衡率 {metrics.load_balance_rate:.1%}', '')} "
        f"{chip(f'负载 CV {metrics.load_cv:.2f}', '')}",
        unsafe_allow_html=True,
    )
    st.caption(
        f"瓶颈设备名称：{bottleneck.name}。利用率分母是 [0, Cmax)，停机时间计入空闲。"
        "设备利用率、节点平衡率和 OEE 是三个不同概念；本版本只计算前两者。"
    )
    machine_stats = pd.DataFrame(
        [
            {
                "设备": machine.id,
                "加工时间": metrics.processing_time_by_machine[machine.id],
                "日历空闲": metrics.idle_time_by_machine[machine.id],
                "可用工时": metrics.available_time_by_machine[machine.id],
                "可用空闲": metrics.available_idle_by_machine[machine.id],
                "可用利用率": metrics.available_utilization_by_machine[machine.id],
                "利用率": f"{metrics.utilization_by_machine[machine.id]:.1%}",
            }
            for machine in instance.machines
        ]
    )
    with st.expander("设备加工、空闲与利用率明细"):
        st.dataframe(machine_stats, width="stretch", hide_index=True)

    section_label("04", "收敛、交付与在制品")
    left, right = st.columns([1, 1])
    with left:
        plotly_chart(convergence_figure(result), key="results_convergence")
    with right:
        if metrics.due_job_count:
            plotly_chart(delivery_figure(instance, metrics), key="results_delivery")
        else:
            st.info("没有交期，无法分析交付表现。")
    left, right = st.columns([1, 1])
    with left:
        plotly_chart(wip_figure(instance, result.schedule), key="results_wip")
    with right:
        st.markdown("##### 工业工程指标 / IE indicators")
        st.dataframe(
            [
                {
                    "指标": "总完工时间 ΣC_j",
                    "值": metrics.total_completion_time,
                    "口径": "所有订单最后一道工序完工时刻之和",
                },
                {
                    "指标": "总等待时间",
                    "值": metrics.total_waiting_time,
                    "口径": "各工序开始 − 工件/前序可用时刻",
                },
                {
                    "指标": "总加工时间",
                    "值": metrics.total_processing_time,
                    "口径": "所有工序 processing time 之和",
                },
                {
                    "指标": "需要换型间隔",
                    "值": metrics.total_required_setup_time,
                    "口径": "相邻工序之间 setup gap 之和",
                },
                {
                    "指标": "加权总拖期",
                    "值": metrics.weighted_tardiness if metrics.due_job_count else None,
                    "口径": "Σ priority_j · T_j",
                },
                {
                    "指标": "最大 WIP",
                    "值": metrics.max_wip,
                    "口径": "同时处于已开工未完工状态的订单数",
                },
            ],
            width="stretch",
            hide_index=True,
        )

    section_label("05", "排程明细", "可下载 CSV")
    detail = pd.DataFrame(schedule_rows(instance, result.schedule))
    with st.expander("展开全部工序"):
        st.dataframe(detail, width="stretch", hide_index=True, height=380)
    st.download_button(
        "下载排程 CSV",
        data=schedule_to_csv(instance, result.schedule).encode("utf-8-sig"),
        file_name=f"{instance.name.split('：')[0]}-schedule.csv",
        mime="text/csv",
    )
    with st.expander("求解器元数据 / provenance"):
        st.json(
            {
                "status": result.status,
                "proven_optimal": result.proven_optimal,
                "objective": result.objective.value,
                "objective_value": result.objective_value,
                "runtime_seconds": result.runtime_seconds,
                "seed": result.seed,
                "parameters": dict(result.parameters),
                "solver_metadata": dict(result.solver_metadata),
            },
            expanded=False,
        )
    if not result.proven_optimal:
        st.caption(
            "明确标注：当前排程是启发式/规则方法得到的可行解，不是已证明最优解。"
            "Benchmark 报告中的相对偏差会以公开最优值或当前实验最佳值为参照。"
        )


def _render_pareto(instance, pareto) -> None:
    page_header(
        "Pareto analytics",
        "结果分析 · 多目标",
        "当前会话只有 NSGA-II 的 Pareto 结果。每个点都是一条完整可行排程，"
        "点之间不存在严格的支配关系。",
        chips=[
            ("NSGA-II", "dark"),
            (f"{len(pareto.front)} 个非支配解", "ok"),
            (f"{pareto.runtime_seconds:.3f} s", ""),
        ],
    )
    callout(
        "多目标结果没有唯一的“最优排程”。请根据交期、产能和管理偏好从 Pareto 前沿中选择，"
        "本版本不将某个权重伪装成客观最优。"
    )
    plotly_chart(pareto_front_figure(pareto), key="results_pareto")
    st.dataframe(
        pd.DataFrame(pareto.front_summary()),
        width="stretch",
        hide_index=True,
    )
    labels = [objective.label_zh for objective in pareto.objectives]
    options = [
        f"#{index + 1} · {labels[0]} {solution.objective_values[0]:g} · "
        f"{labels[1]} {solution.objective_values[1]:g}"
        for index, solution in enumerate(pareto.front)
    ]
    selected = st.selectbox(
        "选择一个 Pareto 解查看排程",
        options=range(len(pareto.front)),
        format_func=lambda index: options[index],
        key="pareto_solution_select",
    )
    solution = pareto.front[selected]
    metrics = solution.metrics
    kpi_grid(
        [
            {"label": labels[0], "value": f"{solution.objective_values[0]:g}"},
            {"label": labels[1], "value": f"{solution.objective_values[1]:g}"},
            {
                "label": "准时交付率",
                "value": "—" if metrics.on_time_rate is None else f"{metrics.on_time_rate:.1%}",
            },
            {"label": "平均利用率", "value": f"{metrics.average_utilization:.1%}"},
            {"label": "平均 WIP", "value": f"{metrics.average_wip:.2f}"},
        ]
    )
    plotly_chart(
        gantt_figure(
            instance,
            solution.schedule,
            title="所选 Pareto 解的排程",
        ),
        key="results_pareto_gantt",
    )
def render() -> None:
    instance = current_instance()
    result = st.session_state.get("result")
    pareto = st.session_state.get("pareto_result")
    if result is None and pareto is None:
        page_header(
            "Schedule analytics",
            "结果分析",
            "还没有可分析的排程。",
        )
        empty_state(
            "暂无结果",
            "先在「算法运行」中求解一个实例。分析页不会伪造数据，也不会用占位图代替真实排程。",
        )
        st.button("前往算法运行 →", on_click=navigate, args=("算法运行",))
        return
    if result is not None:
        _render_single(instance, result)
    else:
        _render_pareto(instance, pareto)
