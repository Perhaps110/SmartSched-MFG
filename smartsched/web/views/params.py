"""Scheduling parameter page and algorithm parameter helpers."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ...models import Constraint, Objective
from ...scheduling.base import capability_label
from ...scheduling.registry import ALGORITHM_SPECS
from ..components import callout, page_header, section_label
from ..state import current_instance, get_config

ALGORITHM_ORDER = [
    "FCFS",
    "SPT",
    "LPT",
    "EDD",
    "MWKR",
    "CP-SAT",
    "GA",
    "SA",
    "TS",
    "NSGA-II",
    "Hybrid GA+TS",
]


# name -> (type, default, minimum, maximum, step, label, help)
PARAM_SPECS: dict[str, dict[str, tuple]] = {
    "GA": {
        "population_size": (int, 50, 6, 400, 1, "种群规模", "每代保留的个体数。"),
        "generations": (int, 300, 1, 2000, 1, "最大代数", "时间预算先到则提前停止。"),
        "crossover_rate": (float, 0.9, 0.0, 1.0, 0.05, "交叉率", "工件的作业集交叉概率。"),
        "mutation_rate": (float, 0.25, 0.0, 1.0, 0.05, "序列变异率", "交换或插入工序标签的概率。"),
        "machine_mutation_rate": (float, 0.1, 0.0, 1.0, 0.01, "机器变异率", "逐工序改选可加工设备的概率。"),
    },
    "SA": {
        "iterations": (int, 50000, 10, 200000, 500, "最大迭代数", "时间预算先到则提前停止。"),
        "cooling_rate": (float, 0.985, 0.5, 0.9999, 0.005, "冷却率", "每个温度平台后温度乘以该系数。"),
        "machine_probability": (float, 0.2, 0.0, 1.0, 0.05, "机器邻域概率", "随机步选择设备改选的概率。"),
        "reheat": (bool, True, None, None, None, "触底升温重启", "温度降至下限后从当前最优适度升温继续探索。"),
    },
    "TS": {
        "iterations": (int, 1000, 1, 20000, 50, "最大迭代数", "时间预算先到则提前停止。"),
        "tenure": (int, 7, 1, 50, 1, "禁忌期限", "一次移动被禁止的迭代数。"),
        "max_pair_swaps": (int, 1000, 10, 20000, 50, "成对交换上限", "大实例中的邻域采样上限。"),
    },
    "Hybrid GA+TS": {
        "population_size": (int, 45, 6, 400, 1, "GA 种群规模", "全局搜索阶段。"),
        "generations": (int, 180, 1, 1000, 1, "GA 最大代数", "局部搜索可能继续使用剩余预算。"),
        "ga_share": (float, 0.6, 0.05, 0.95, 0.05, "GA 时间份额", "其余时间交给禁忌搜索强化。"),
        "ts_iterations": (int, 400, 1, 10000, 50, "TS 最大迭代数", "终局局部搜索上限。"),
    },
    "CP-SAT": {
        "use_hint": (bool, True, None, None, None, "使用最优规则初始提示", "提示只影响搜索，不限制最优解。"),
        "num_search_workers": (int, 1, 1, 16, 1, "并行搜索线程数", "1 为严格确定性；大于 1 可启用多核并行加速。"),
        "relative_gap_limit": (float, 0.0, 0.0, 0.5, 0.01, "允许的最优性差距", "0 表示要求证明最优；大于 0 可在达到差距时提前停止。"),
    },
    "NSGA-II": {
        "population_size": (int, 50, 6, 300, 1, "种群规模", "NSGA-II 主种群。"),
        "generations": (int, 150, 1, 1000, 1, "最大代数", "时间预算先到则提前停止。"),
    },
}


def _ui_key(algorithm: str, name: str) -> str:
    return f"ui_param_{algorithm}_{name}"


def ensure_parameter_defaults(algorithm: str) -> None:
    params = get_config().setdefault("params", {}).setdefault(algorithm, {})
    for name, spec in PARAM_SPECS.get(algorithm, {}).items():
        params.setdefault(name, spec[1])


def collect_algorithm_params(algorithm: str) -> dict:
    ensure_parameter_defaults(algorithm)
    values = {}
    stored = get_config()["params"][algorithm]
    for name in PARAM_SPECS.get(algorithm, {}):
        value = stored[name]
        if isinstance(value, float) and value == 0.0:
            # relative_gap_limit=0 means "do not pass"; keep explicit zero for
            # other float parameters only when meaningful.
            if name == "relative_gap_limit":
                continue
        values[name] = value
    return values


def _number_widget(algorithm: str, name: str, spec: tuple) -> None:
    kind, default, minimum, maximum, step, label, help_text = spec
    key = _ui_key(algorithm, name)
    st.session_state.setdefault(key, default)
    if kind is int:
        st.number_input(
            label,
            key=key,
            min_value=int(minimum),
            max_value=int(maximum),
            step=int(step),
            help=help_text,
        )
    else:
        st.number_input(
            label,
            key=key,
            min_value=float(minimum),
            max_value=float(maximum),
            step=float(step),
            format="%.3f",
            help=help_text,
        )


def render() -> None:
    instance = current_instance()
    config = get_config()
    # Initialize transient widget keys from durable configuration only when
    # they are absent (i.e. first visit or after leaving/re-entering the page).
    for key, value in {
        "ui_algorithm": config["algorithm"],
        "ui_objective_value": config["objective_value"],
        "ui_secondary_objective": config["secondary_objective"],
        "ui_time_limit": config["time_limit"],
        "ui_seed": config["seed"],
    }.items():
        st.session_state.setdefault(key, value)
    page_header(
        "Schedule setup",
        "调度参数",
        "所有算法共享同一套目标与预算定义；算法能力矩阵会在求解前强制检查，"
        "不具备某项约束能力的算法不会被允许忽略约束。",
        chips=[
            (f"目标：{Objective(config['objective_value']).label_zh}", ""),
            (f"预算：{config['time_limit']:.1f} s", ""),
            (f"seed：{config['seed']}", ""),
        ],
    )
    callout(
        "启发式算法返回 <b>feasible</b> 只表示可行；只有 CP-SAT 在证明上下界相等后才返回 "
        "<b>optimal</b>。调度规则不提供最优性证明。",
        title="状态口径：",
    )

    section_label("01", "算法能力矩阵", "✓ 表示算法显式支持该约束")
    constraints = list(Constraint)
    matrix_rows = []
    for name in ALGORITHM_ORDER:
        spec = ALGORITHM_SPECS[name]
        row = {
            "算法": name,
            "类别": spec.category,
        }
        for constraint in constraints:
            row[capability_label(constraint)] = (
                "✓" if constraint in spec.capabilities else "—"
            )
        row["确定性"] = "是" if spec.deterministic else "否"
        matrix_rows.append(row)
    st.dataframe(
        pd.DataFrame(matrix_rows),
        width="stretch",
        hide_index=True,
        height=430,
    )

    section_label("02", "当前算法与预算")
    c1, c2, c3 = st.columns([1.35, 1, 0.8])
    with c1:
        algorithm = st.selectbox(
            "算法",
            options=ALGORITHM_ORDER,
            key="ui_algorithm",
            format_func=lambda name: f"{name} · {ALGORITHM_SPECS[name].label_zh}",
        )
    with c2:
        objective_value = st.selectbox(
            "优化目标",
            options=[item.value for item in Objective],
            key="ui_objective_value",
            format_func=lambda value: f"{Objective(value).label_zh}",
        )
    with c3:
        st.number_input(
            "随机种子",
            key="ui_seed",
            min_value=0,
            max_value=2_000_000_000,
            step=1,
        )
    time_disabled = algorithm in {"FCFS", "SPT", "LPT", "EDD", "MWKR"}
    c4, c5 = st.columns([1, 2])
    with c4:
        st.number_input(
            "时间预算（秒）",
            key="ui_time_limit",
            min_value=0.1,
            max_value=600.0,
            step=0.5,
            format="%.1f",
            disabled=time_disabled,
            help="启发式算法在预算或内部停止条件先到时停止；规则求解不消耗预算。",
        )
    with c5:
        if algorithm == "NSGA-II":
            options = [
                item.value
                for item in Objective
                if item.value != objective_value
            ]
            if st.session_state.get("ui_secondary_objective") not in options:
                st.session_state["ui_secondary_objective"] = options[0]
            st.selectbox(
                "第二目标",
                options=options,
                key="ui_secondary_objective",
                format_func=lambda value: f"{Objective(value).label_zh}",
            )
        else:
            st.caption(
                "单目标算法最小化上方目标。平均流动时间、利用率等指标会在结果中独立报告，"
                "但不会偷偷混入目标函数。"
            )

    config["algorithm"] = algorithm
    config["objective_value"] = objective_value
    config["time_limit"] = float(st.session_state["ui_time_limit"])
    config["seed"] = int(st.session_state["ui_seed"])
    if algorithm == "NSGA-II":
        config["secondary_objective"] = st.session_state["ui_secondary_objective"]
    ensure_parameter_defaults(algorithm)
    for name, spec in PARAM_SPECS.get(algorithm, {}).items():
        st.session_state.setdefault(_ui_key(algorithm, name), config["params"][algorithm][name])
    section_label("03", "算法参数", "当前算法的真实可调参数")
    if algorithm in PARAM_SPECS:
        specs = list(PARAM_SPECS[algorithm].items())
        columns = st.columns(min(3, len(specs)))
        for index, (name, spec) in enumerate(specs):
            with columns[index % len(columns)]:
                if spec[0] is bool:
                    key = _ui_key(algorithm, name)
                    st.checkbox(spec[5], key=key, help=spec[6])
                else:
                    _number_widget(algorithm, name, spec)
        if algorithm == "CP-SAT":
            st.caption("默认单线程（num_search_workers=1）以保证严格可复现性；需要加速时可调高并行线程数。")
        st.button(
            "恢复该算法默认参数",
            on_click=_reset_algorithm_parameters,
            args=(algorithm,),
        )
        for name in PARAM_SPECS.get(algorithm, {}):
            config["params"][algorithm][name] = st.session_state[_ui_key(algorithm, name)]
    else:
        callout("调度规则没有额外参数；它们直接构造一个可行解。")

    spec = ALGORITHM_SPECS[algorithm]
    unsupported = instance.constraints - spec.capabilities
    section_label("04", "当前实例约束检查")
    chips_text = "、".join(
        capability_label(constraint) for constraint in sorted(instance.constraints, key=lambda item: item.value)
    ) or "无特殊约束"
    st.markdown(
        f"实例约束：<span class='ss-code'>{chips_text}</span>",
        unsafe_allow_html=True,
    )
    if unsupported:
        st.error(
            "当前算法不支持："
            + "、".join(capability_label(item) for item in unsupported)
        )
    else:
        st.success("当前算法显式支持该实例的全部硬约束。")
    callout(
        "求解会在「算法运行」页启动；CP-SAT 的 time_limit 只限制求解阶段，"
        "模型构建时间和结果校验时间另计。实验对比使用同一时间预算。",
    )
    if st.button("前往算法运行 →"):
        st.session_state["nav"] = "算法运行"
        st.rerun()


def _reset_algorithm_parameters(algorithm: str) -> None:
    config = get_config()
    params = config.setdefault("params", {}).setdefault(algorithm, {})
    for name, spec in PARAM_SPECS.get(algorithm, {}).items():
        params[name] = spec[1]
        st.session_state[_ui_key(algorithm, name)] = spec[1]
