"""Dynamic failure + urgent-order rescheduling page."""

from __future__ import annotations

import streamlit as st

from ...cases import case3_dynamic_template
from ...dynamic import Breakdown, reschedule
from ...models import Objective
from ...scheduling.dispatch import DispatchRuleScheduler
from ...scheduling.registry import ALGORITHM_SPECS, create_algorithm
from ...visualization import gantt_figure, playback_figure
from ..components import callout, empty_state, kpi_grid, page_header, plotly_chart, section_label
from .params import ALGORITHM_ORDER, collect_algorithm_params


def render() -> None:
    template = case3_dynamic_template()
    base_instance = template.instance
    # The baseline for the built-in dynamic scenario is intentionally a
    # transparent MWKR dispatch schedule; this is real data, not a canned image.
    base_result = DispatchRuleScheduler("MWKR").solve(base_instance)
    page_header(
        "Rolling horizon",
        "动态调度仿真",
        "观察维修、加急订单对交付和在制品的影响。每次试验都从相同的 MWKR 基线出发，不改动当前工作区。",
        chips=[("案例 3", ""), ("6 张订单", ""), ("3 台设备", "")],
    )
    policy = st.selectbox(
        "维修策略",
        options=["resume", "shift"],
        format_func=lambda key: {"resume": "突发停机 · 原机续做", "shift": "延迟维修 · 在制做完"}[key],
        key="dyn_policy",
    )
    c1, c2, c3, c4 = st.columns([1, 1, 1, 1])
    with c1:
        decision_time = st.number_input(
            "决策时刻（分钟）",
            min_value=0,
            max_value=120,
            value=13,
            help="t=12 正好落在 D3-01 开始边界。t=13 可以观察在制工序被打断。",
            step=1,
            key="dyn_decision",
        )
    with c2:
        machine_options = [machine.id for machine in base_instance.machines]
        default_machine = template.breakdown.machine_id
        if st.session_state.get("dyn_machine") not in machine_options:
            st.session_state["dyn_machine"] = default_machine
        machine_id = st.selectbox("故障设备", options=machine_options, key="dyn_machine")
    with c3:
        failure_duration = st.number_input(
            "维修时长（分钟）",
            min_value=0,
            max_value=80,
            value=8,
            step=1,
            key="dyn_duration",
        )
    with c4:
        include_urgent = st.checkbox("插入紧急订单", value=True, key="dyn_urgent")

    c5, c6, c7 = st.columns([1.2, 1, 1])
    with c5:
        dynamic_algorithm = st.selectbox(
            "重调度算法",
            options=[name for name in ALGORITHM_ORDER if name != "NSGA-II"],
            index=[name for name in ALGORITHM_ORDER if name != "NSGA-II"].index("MWKR"),
            key="dyn_algorithm",
            format_func=lambda name: f"{name} · {ALGORITHM_SPECS[name].label_zh}",
        )
    with c6:
        st.number_input(
            "重调度时间预算（秒）",
            min_value=0.1,
            max_value=60.0,
            value=3.0,
            step=0.5,
            format="%.1f",
            key="dyn_time_limit",
        )
    with c7:
        st.number_input(
            "随机种子",
            min_value=0,
            max_value=2_000_000_000,
            value=0,
            step=1,
            key="dyn_seed",
        )

    active = next(
        (
            e
            for e in base_result.schedule.entries
            if e.machine_id == machine_id and e.start < decision_time < e.end
        ),
        None,
    )
    if not failure_duration:
        callout("维修时长为 0，本次试验不插入故障。")
    elif active:
        if policy == "resume":
            callout(
                f"<b>{machine_id} · {active.operation_id}</b>　已完成 {decision_time - active.start} 分钟，"
                f"立即停机 {failure_duration} 分钟，预计在 t={decision_time + failure_duration}"
                f" 原机续做剩余 {active.end - decision_time} 分钟。"
            )
        else:
            callout(
                f"<b>{machine_id} · {active.operation_id}</b>　按原计划加工至 t={active.end}，"
                f"维修顺延至 [{active.end}, {active.end + failure_duration})。"
            )
    else:
        callout(
            f"<b>{machine_id}</b>　在 t={decision_time} 无需打断工序。"
            f"维修窗口 [{decision_time}, {decision_time + failure_duration})。"
        )
    params = collect_algorithm_params(dynamic_algorithm)
    settings = (
        decision_time,
        machine_id,
        failure_duration,
        include_urgent,
        dynamic_algorithm,
        policy,
        st.session_state["dyn_time_limit"],
        st.session_state["dyn_seed"],
        params,
    )
    if st.button("执行滚动重调度", type="primary", key="run_dynamic"):
        try:
            breakdowns = (
                [
                    Breakdown(
                        machine_id=machine_id,
                        start=int(decision_time),
                        end=int(decision_time) + int(failure_duration),
                        reason=f"设备 {machine_id} 故障维修",
                    )
                ]
                if failure_duration > 0
                else []
            )
            urgent = [template.urgent_job] if include_urgent else []
            solver = create_algorithm(dynamic_algorithm)
            with st.spinner("正在冻结历史、更新事件并重调度…"):
                result = reschedule(
                    base_instance,
                    base_result.schedule,
                    int(decision_time),
                    solver,
                    objective=Objective.MAKESPAN,
                    time_limit=float(st.session_state["dyn_time_limit"]),
                    seed=int(st.session_state["dyn_seed"]),
                    breakdowns=breakdowns,
                    urgent_jobs=urgent,
                    policy=policy,
                    parameters=params,
                )
            st.session_state["dynamic_result"] = {
                "result": result,
                "base_result": base_result,
                "base_instance": base_instance,
                "algorithm": dynamic_algorithm,
                "params": params,
                "settings": settings,
            }
            st.success("重调度完成，已核对历史记录、设备约束与累计加工时长。")
        except Exception as exc:
            st.error(f"动态重调度失败：{type(exc).__name__}: {exc}")

    stored = st.session_state.get("dynamic_result")
    if stored and stored.get("settings") != settings:
        st.info("参数已更改，请重新执行以查看新方案。")
        stored = None
    section_label("01", "初始计划", "MWKR 生成的滚动基线")
    plotly_chart(
        gantt_figure(
            base_instance,
            base_result.schedule,
            title="初始计划 / Initial MWKR schedule",
        ),
        key="dynamic_initial_gantt",
    )
    if stored:
        result = stored["result"]
        base = stored["base_result"]
        page_metrics = result.metrics
        base_metrics = base.metrics
        section_label(
            "02",
            "重调度结果",
            f"{stored['algorithm']} · 决策时刻 {result.decision_time}",
        )
        comparison_note = (
            "新增订单改变了统计分母，不能据此单独衡量求解器优劣。"
            if result.urgent_job_ids
            else "重排前后订单集合相同。"
        )
        callout(
            f"原计划（{base_instance.num_jobs} 单）→ 重调度后"
            f"（{result.effective_instance.num_jobs} 单）："
            f"makespan {base_metrics.makespan} → <b>{page_metrics.makespan}</b> min；"
            f"总拖期 {base_metrics.total_tardiness} → <b>{page_metrics.total_tardiness}</b> min；"
            f"准时率 {base_metrics.on_time_rate:.1%} → <b>{page_metrics.on_time_rate:.1%}</b>。"
            f"{comparison_note}",
        )
        kpi_grid(
            [
                {
                    "label": "重调度后 Makespan",
                    "value": f"{page_metrics.makespan}",
                    "unit": "min",
                    "caption": "冻结工序与重排工序合并后的结果",
                },
                {
                    "label": "总拖期",
                    "value": f"{page_metrics.total_tardiness}",
                    "unit": "min",
                    "caption": f"baseline {base_metrics.total_tardiness} min",
                },
                {
                    "label": "准时交付率",
                    "value": f"{page_metrics.on_time_rate:.1%}",
                    "caption": f"baseline {base_metrics.on_time_rate:.1%}",
                },
                {
                    "label": "冻结工序",
                    "value": f"{len(result.frozen_operation_ids)}",
                    "unit": "道",
                    "caption": "原区间不变的已开工工序",
                },
                {
                    "label": "紧急订单",
                    "value": f"{len(result.urgent_job_ids)}",
                    "unit": "单",
                    "caption": "、".join(result.urgent_job_ids) or "未插入",
                },
            ]
        )
        parts = result.schedule.entry_by_operation()
        for parent, ids in result.fragments.items():
            timeline = " → ".join(f"[{parts[i].start}, {parts[i].end})" for i in ids)
            st.caption(
                f"续做记录 · {parent}　{parts[parent].machine_id}　{timeline}　"
                f"累计加工 {sum(parts[i].duration for i in ids)} 分钟"
            )
        tab_after, tab_compare = st.tabs(["重调度后（冻结工序半透明）", "初始计划核对"])
        with tab_after:
            plotly_chart(
                gantt_figure(
                    result.effective_instance,
                    result.schedule,
                    title="重调度后的完整排程",
                    frozen_ids=result.frozen_operation_ids,
                ),
                key="dynamic_after_gantt",
            )
        with tab_compare:
            # Show the initial plan underneath the unchanged frozen operations.
            plotly_chart(
                gantt_figure(
                    base_instance,
                    base.schedule,
                    title="初始计划（用于核对已冻结部分）",
                ),
                key="dynamic_compare_gantt",
            )
        section_label("03", "冻结与事件", "以下工序保留原区间，故障拆分片段单独列示")
        frozen_by_id = base.schedule.entry_by_operation()
        st.dataframe(
            [
                {
                    "工序": operation_id,
                    "设备": frozen_by_id[operation_id].machine_id,
                    "开始": frozen_by_id[operation_id].start,
                    "结束": frozen_by_id[operation_id].end,
                    "状态": ("已完成" if frozen_by_id[operation_id].end <= result.decision_time else "在制"),
                }
                for operation_id in result.frozen_operation_ids
            ],
            width="stretch",
            hide_index=True,
        )
        if result.breakdowns:
            st.caption(
                "实际生效的故障窗口："
                + "；".join(f"{item.machine_id} [{item.start}, {item.end})" for item in result.breakdowns)
                + "。这是故障处理规则作用于冻结历史后的结果。"
            )
        st.caption(result.policy)
        if result.solver_result is not None:
            with st.expander("剩余工序的求解记录"):
                st.caption("状态及下界仅适用于剩余子问题，不代表整份计划已证明最优。")
                st.json(
                    {
                        "algorithm": stored["algorithm"],
                        "objective": result.solver_result.objective.value,
                        "status": result.solver_result.status,
                        "proven_optimal": result.solver_result.proven_optimal,
                        "runtime_seconds": result.solver_result.runtime_seconds,
                        "parameters": dict(result.solver_result.parameters),
                        "solver_metadata": dict(result.solver_result.solver_metadata),
                        "frozen_operations": list(result.frozen_operation_ids),
                    }
                )
        section_label("04", "动态过程回放", "点击播放，观察工序完成、加工中与未开始状态")
        plotly_chart(
            playback_figure(
                result.effective_instance,
                result.schedule,
                title="重调度后的生产过程回放",
            ),
            key="dynamic_playback",
        )
        st.caption("回放完全在浏览器端进行：实色为已完成，带描边为加工中，淡化且低透明度为未开始。")
    else:
        empty_state(
            "等待一次滚动重调度",
            "设置决策时刻、故障设备与维修时长，选择重调度算法后点击运行。当前页不会把初始计划当作动态结果。",
        )
