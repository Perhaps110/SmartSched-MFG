"""Algorithm execution page."""

from __future__ import annotations

import streamlit as st

from ...models import Objective
from ...scheduling.base import capability_label
from ...scheduling.nsga2 import NSGA2Scheduler
from ...scheduling.registry import ALGORITHM_SPECS, create_algorithm
from ...validator import validate_result
from ...visualization import convergence_figure, gantt_figure, pareto_front_figure
from ..components import (
    callout,
    chip,
    empty_state,
    kpi_grid,
    page_header,
    plotly_chart,
    section_label,
)
from ..state import current_instance, get_config, navigate
from .params import collect_algorithm_params


def _validate_then_store_single(instance, algorithm_name: str, result) -> None:
    report = validate_result(
        instance, result.schedule, objective=result.objective,
        claimed_value=result.objective_value, metrics_summary=result.metrics.audit_values(),
    )
    if not report.is_feasible:
        raise RuntimeError(
            "求解结果未通过独立验证器："
            + "；".join(
                f"[{issue.code}] {issue.message}" for issue in report.issues[:4]
            )
        )
    st.session_state["result"] = result
    st.session_state["pareto_result"] = None
    st.session_state["validation_report"] = report


def render() -> None:
    instance = current_instance()
    config = get_config()
    algorithm_name = config["algorithm"]
    spec = ALGORITHM_SPECS[algorithm_name]
    objective = Objective(config["objective_value"])
    ensure_supported = instance.constraints <= spec.capabilities
    page_header(
        "Run optimisation",
        "算法运行",
        f"{instance.name} · {instance.num_operations} 道工序 · {instance.num_machines} 台设备",
        chips=[
            (algorithm_name, "dark"),
            (objective.label_zh, ""),
            (f"{config['time_limit']:.1f} s 预算", ""),
            (f"seed {config['seed']}", ""),
        ],
    )
    if not ensure_supported:
        st.error(
            "当前算法声明的能力不足："
            + "、".join(capability_label(item) for item in instance.constraints - spec.capabilities)
        )
    callout(
        "求解后自动核验工序、设备、目标值与生产指标。可在结果分析中对照基线。"
    )

    params = collect_algorithm_params(algorithm_name)
    if algorithm_name == "NSGA-II":
        primary = Objective(config["objective_value"])
        secondary = config.get("secondary_objective")
        if secondary == primary.value:
            st.error("两个多目标不能相同，请回到「调度参数」修改第二目标。")
            ensure_supported = False
    with st.expander("本次运行的完整参数"):
        st.json(
            {
                "algorithm": algorithm_name,
                "objective": objective.value,
                "time_limit_seconds": config["time_limit"],
                "seed": config["seed"],
                "parameters": params,
                "instance_constraints": [
                    item.value for item in sorted(instance.constraints, key=lambda x: x.value)
                ],
            }
        )

    if st.button(
        "开始求解",
        type="primary",
        disabled=not ensure_supported,
        key="run_solver",
    ):
        try:
            with st.spinner(f"{algorithm_name} 正在求解…"):
                if algorithm_name == "NSGA-II":
                    objectives = [
                        Objective(config["objective_value"]),
                        Objective(config["secondary_objective"]),
                    ]
                    result = NSGA2Scheduler().solve(
                        instance,
                        objectives=objectives,
                        time_limit=float(config["time_limit"]),
                        seed=int(config["seed"]),
                        **params,
                    )
                    for solution in result.front:
                        for target, value in zip(objectives, solution.objective_values, strict=True):
                            report = validate_result(
                                instance, solution.schedule, objective=target,
                                claimed_value=value, metrics_summary=solution.metrics.audit_values(),
                            )
                            if not report.is_feasible:
                                raise RuntimeError("Pareto 解未通过独立验证器：" + report.issues[0].message)
                    st.session_state["pareto_result"] = result
                    st.session_state["result"] = None
                    st.session_state["validation_report"] = None
                else:
                    scheduler = create_algorithm(algorithm_name)
                    result = scheduler.solve(
                        instance,
                        objective=objective,
                        time_limit=float(config["time_limit"]),
                        seed=int(config["seed"]),
                        **params,
                    )
                    _validate_then_store_single(instance, algorithm_name, result)
            st.success("求解完成，独立验证已通过。")
        except Exception as exc:
            st.error(f"运行失败：{type(exc).__name__}: {exc}")

    result = st.session_state.get("result")
    pareto = st.session_state.get("pareto_result")
    section_label("01", "最近一次结果")
    if result is not None:
        metrics = result.metrics
        tone = "ok" if result.proven_optimal else "warn"
        st.markdown(
            f"{chip(result.algorithm, 'dark')} {chip(result.status, tone)} "
            f"{chip(result.objective.label_zh, '')} "
            f"{chip(f'{result.runtime_seconds:.3f} s', '')}",
            unsafe_allow_html=True,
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
                    "label": "目标值",
                    "value": f"{result.objective_value:g}",
                    "caption": result.objective.value,
                },
                {
                    "label": "Makespan",
                    "value": f"{metrics.makespan}",
                    "unit": "min",
                    "caption": "最大完工时间",
                },
                {
                    "label": "总拖期",
                    "value": str(metrics.total_tardiness) if metrics.due_job_count else "—",
                    "unit": "min",
                    "caption": "所有订单拖期之和",
                },
                {
                    "label": "平均利用率",
                    "value": f"{metrics.average_utilization:.1%}",
                    "caption": "加工时间 / Cmax",
                },
                {
                    "label": "瓶颈设备",
                    "value": metrics.bottleneck_machine,
                    "caption": f"负载 {metrics.bottleneck_load} min",
                },
            ]
        )
        plotly_chart(
            gantt_figure(
                instance,
                result.schedule,
                title=f"{result.algorithm_label} / 当前排程",
            ),
            key="run_gantt",
        )
        left, right = st.columns([1, 1])
        with left:
            plotly_chart(convergence_figure(result), key="run_convergence")
        with right:
            with st.expander("求解器元数据", expanded=True):
                st.json(
                    {
                        **dict(result.solver_metadata),
                        "validation": "passed",
                        "parameters": dict(result.parameters),
                    },
                    expanded=True,
                )
        st.button("进入完整结果分析 →", on_click=navigate, args=("结果分析",))
    elif pareto is not None:
        st.markdown(
            f"{chip('NSGA-II', 'dark')} {chip(f'front {len(pareto.front)} 个解', 'ok')} "
            f"{chip(f'{pareto.runtime_seconds:.3f} s', '')}",
            unsafe_allow_html=True,
        )
        callout(
            "Pareto 前沿上的每个点都对应一条真实可行排程。"
            "启发式前沿不等同于已证明的完整 Pareto 最优集。"
        )
        plotly_chart(pareto_front_figure(pareto), key="run_pareto")
        st.dataframe(
            pareto.front_summary(),
            width="stretch",
            hide_index=True,
        )
        st.button("进入结果分析查看 Pareto 解 →", on_click=navigate, args=("结果分析",))
    else:
        empty_state(
            "尚未运行",
            "配置目标与时间预算后点击「开始求解」。调度规则会在毫秒级返回可行解，"
            "CP-SAT 则尝试证明最优性。",
        )
