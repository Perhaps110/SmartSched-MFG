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
    callout,
    kpi_grid,
    page_header,
    plotly_chart,
    section_label,
)
from ..state import baseline_result, current_instance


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
        (
            f"当前实例：{instance.name}。"
            "先看履约、设备和瓶颈，再决定进入哪个分析页面。"
        ),
        chips=[
            ("EDD 基线" if is_baseline else f"{active.algorithm} 结果", "ok" if not is_baseline else ""),
            (f"{instance.num_jobs} 个订单", ""),
            (f"{instance.num_machines} 台设备", ""),
            (f"{instance.num_operations} 道工序", ""),
        ],
    )
    if result is None:
        callout(
            "尚未保存优化结果。下面的数字来自一条 EDD 可行排程，只用于理解基线。"
            "前往「调度参数」配置预算，再到「算法运行」比较真实结果。",
            tone="warn",
        )
    else:
        callout(
            f"当前展示 {active.algorithm} 的排程；结果状态为 "
            f"<b>{active.status}</b>。理论最优证伪与求解器元数据可在「结果分析」查看。",
        )

    kpi_grid(
        [
            {
                "label": "最大完工时间 / Makespan",
                "value": f"{metrics.makespan}",
                "unit": "min",
                "caption": "最后一道工序的完工时刻",
            },
            {
                "label": "订单准时交付率",
                "value": "—" if metrics.on_time_rate is None else f"{metrics.on_time_rate:.0%}",
                "caption": f"{metrics.tardy_job_count} 个订单拖期",
            },
            {
                "label": "总拖期时间",
                "value": f"{metrics.total_tardiness}",
                "unit": "min",
                "caption": "max(0, C_j − d_j) 求和",
            },
            {
                "label": "平均设备利用率",
                "value": f"{metrics.average_utilization:.1%}",
                "caption": "加工时间 / Cmax",
            },
            {
                "label": "平均在制品 / WIP",
                "value": f"{metrics.average_wip:.2f}",
                "unit": "单",
                "caption": f"峰值为 {metrics.max_wip} 单",
            },
            {
                "label": "瓶颈设备",
                "value": metrics.bottleneck_machine,
                "caption": f"加工负载 {metrics.bottleneck_load} min",
            },
        ]
    )

    section_label("01", "资源负载与订单履约", "基于当前选择/基线排程")
    left, right = st.columns([1.15, 1])
    with left:
        plotly_chart(machine_load_figure(instance, metrics), key="overview_load")
    with right:
        plotly_chart(delivery_figure(instance, metrics), key="overview_delivery")

    section_label("02", "当前排程", f"{'基线 EDD' if is_baseline else active.algorithm_label}")
    plotly_chart(
        gantt_figure(
            instance,
            active.schedule,
            title="当前排程视图 / Current schedule",
        ),
        key="overview_gantt",
    )

    section_label("03", "生产状态", "WIP 与设备可用性")
    left, right = st.columns([1.1, 1])
    with left:
        plotly_chart(wip_figure(instance, active.schedule), key="overview_wip")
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
        if st.button("配置调度参数 →"):
            st.session_state["nav"] = "调度参数"
            st.rerun()
    with c2:
        if st.button("查看算法运行 →"):
            st.session_state["nav"] = "算法运行"
            st.rerun()
    with c3:
        if st.button("导入 / 生成数据 →"):
            st.session_state["nav"] = "数据导入导出"
            st.rerun()
