"""Production overview page."""

from __future__ import annotations

import streamlit as st

from ...visualization import (
    delivery_figure,
    gantt_figure,
    machine_load_figure,
    wip_figure,
)
from ..components import (
    format_percent,
    kpi_grid,
    page_header,
    plotly_chart,
    section_label,
)
from ..state import baseline_result, current_instance, navigate


def render() -> None:
    instance = current_instance()
    result = st.session_state.get("result")
    baseline = baseline_result()
    active = result or baseline
    metrics = active.metrics
    is_baseline = result is None
    page_header(
        "Operations overview",
        "生产概览",
        instance.name,
        chips=[
            (f"{active.algorithm} 基线" if is_baseline else f"{active.algorithm} 结果", "ok"),
            (f"{instance.num_jobs} 个订单", ""),
            (f"{instance.num_machines} 台设备", ""),
            (f"{instance.num_operations} 道工序", ""),
        ],
    )
    due_caption = f"{metrics.due_job_count} 单有交期 · {metrics.tardy_job_count} 单拖期"
    kpi_grid(
        [
            {
                "label": "最大完工时间",
                "value": metrics.makespan,
                "unit": "min",
                "caption": "Makespan",
            },
            {
                "label": "准时交付率",
                "value": format_percent(metrics.on_time_rate),
                "caption": due_caption if metrics.due_job_count else "订单未提供交期",
            },
            {
                "label": "平均流动时间",
                "value": f"{metrics.average_flow_time:.1f}",
                "unit": "min",
                "caption": "投放至订单完工",
            },
            {
                "label": "设备利用率",
                "value": format_percent(metrics.available_utilization),
                "caption": "加工时间 / 可用产能",
            },
            {
                "label": "平均在制品",
                "value": f"{metrics.average_wip:.2f}",
                "unit": "单",
                "caption": f"在制峰值 {metrics.max_wip} 单",
            },
            {
                "label": "最高负载设备",
                "value": metrics.bottleneck_machine,
                "caption": f"加工负载 {metrics.bottleneck_load} min",
            },
        ]
    )
    section_label("01", "生产排程", "悬停查看工序 · 滚轮缩放 · 单击图例筛选订单")
    note = "基线排程" if is_baseline else ("已证明最优" if result.proven_optimal else "可行方案")
    plotly_chart(
        gantt_figure(
            instance, active.schedule,
            title=f"{active.algorithm}  ·  {note}    /    设备甘特图",
            height=max(292, 54 * instance.num_machines + 112),
        ),
        key="overview_gantt",
    )
    section_label("02", "设备与订单", "橙色标注最高负载设备")
    left, right = st.columns([1, 1.15])
    with left:
        plotly_chart(machine_load_figure(instance, metrics), key="overview_load")
    with right:
        if metrics.due_job_count:
            plotly_chart(delivery_figure(instance, metrics), key="overview_delivery")
        else:
            plotly_chart(wip_figure(instance, active.schedule), key="overview_wip")
    section_label("03", "生产状态", "灰色区间表示设备不可用")
    left, right = st.columns([1.1, 1])
    with left:
        if metrics.due_job_count:
            plotly_chart(wip_figure(instance, active.schedule), key="overview_wip")
        else:
            st.caption("当前实例缺少交期，已使用 MWKR 作为基线。可在订单管理中补充交期。")
    with right:
        st.markdown("##### 设备状态 / Machine status")
        rows = []
        for machine in instance.machines:
            if machine.unavailable:
                windows = "、".join(
                    f"{interval.start}–{interval.end}" for interval in machine.unavailable
                )
            else:
                windows = "无停机窗口"
            rows.append(
                {
                    "设备": machine.id,
                    "名称": machine.name,
                    "可用起点": machine.available_from,
                    "不可用窗口": windows,
                }
            )
        st.dataframe(
            rows,
            width="stretch",
            hide_index=True,
            height=min(260, 42 * len(rows) + 42),
            column_config={
                "设备": st.column_config.TextColumn(width="small"),
                "名称": st.column_config.TextColumn(width="medium"),
                "可用起点": st.column_config.NumberColumn(width="small"),
                "不可用窗口": st.column_config.TextColumn(width="large"),
            },
        )
        if is_baseline:
            st.caption("优化结果保存后，这里会展示实际使用的目标值与状态。")

    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        st.button("配置调度参数 →", on_click=navigate, args=("调度参数",))
    with c2:
        st.button("查看算法运行 →", on_click=navigate, args=("算法运行",))
    with c3:
        st.button("导入 / 生成数据 →", on_click=navigate, args=("数据导入导出",))
