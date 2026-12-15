"""Session-state helpers for the Streamlit application."""

from __future__ import annotations

import streamlit as st

from ..cases import case2_instance
from ..models import Instance, Objective
from ..results import SolveResult
from ..scheduling.dispatch import DispatchRuleScheduler

NAVIGATION = [
    "生产概览",
    "订单管理",
    "设备管理",
    "工艺路线",
    "调度参数",
    "算法运行",
    "结果分析",
    "对比实验",
    "动态调度",
    "数据导入导出",
    "学习中心",
]


def initialize_state() -> None:
    if "instance" not in st.session_state:
        st.session_state["instance"] = case2_instance()
        st.session_state["instance_origin"] = "内置案例 · 柔性加工车间"
        st.session_state["data_revision"] = 0
    if "config" not in st.session_state:
        st.session_state["config"] = {
            "algorithm": "MWKR",
            "objective_value": Objective.MAKESPAN.value,
            "secondary_objective": Objective.TOTAL_TARDINESS.value,
            "time_limit": 5.0,
            "seed": 0,
            "params": {},
        }
    defaults = {
        "result": None,
        "pareto_result": None,
        "baseline": None,
        "baseline_instance_id": None,
        "experiment_output": None,
        "dynamic_result": None,
        "nav": "生产概览",
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def set_instance(instance: Instance, origin: str) -> None:
    st.session_state["instance"] = instance
    st.session_state["instance_origin"] = origin
    st.session_state["data_revision"] = int(st.session_state.get("data_revision", 0)) + 1
    st.session_state["result"] = None
    st.session_state["pareto_result"] = None
    st.session_state["baseline"] = None
    st.session_state["baseline_instance_id"] = None
    st.session_state["dynamic_result"] = None
    st.session_state["experiment_output"] = None


def current_instance() -> Instance:
    return st.session_state["instance"]


def instance_id() -> tuple:
    instance = current_instance()
    return (
        instance.name,
        st.session_state.get("data_revision", 0),
        id(instance),
    )


def baseline_result() -> SolveResult:
    """EDD baseline cached per instance identity."""
    instance = current_instance()
    baseline = st.session_state.get("baseline")
    key = (id(instance), instance.name)
    if baseline is None or st.session_state.get("baseline_instance_id") != key:
        baseline = DispatchRuleScheduler("EDD").solve(instance)
        st.session_state["baseline"] = baseline
        st.session_state["baseline_instance_id"] = key
    return baseline


def clear_result() -> None:
    st.session_state["result"] = None
    st.session_state["pareto_result"] = None


def objective() -> Objective:
    return Objective(st.session_state["config"]["objective_value"])


def sync_secondary_objective_if_needed() -> None:
    config = st.session_state["config"]
    if config["secondary_objective"] == config["objective_value"]:
        config["secondary_objective"] = (
            Objective.TOTAL_COMPLETION.value
            if config["objective_value"] == Objective.TOTAL_TARDINESS.value
            else Objective.TOTAL_TARDINESS.value
        )


def get_config() -> dict:
    """Durable UI configuration, independent of transient widget keys."""
    return st.session_state["config"]
