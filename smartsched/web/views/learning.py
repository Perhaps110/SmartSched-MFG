"""In-app learning centre."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import streamlit as st

from ...models import Constraint
from ...scheduling.base import capability_label
from ...scheduling.registry import ALGORITHM_SPECS
from ..components import callout, page_header, section_label

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DOCS = Path(__file__).resolve().parents[2] / "resources" / "docs"
if not DOCS.is_dir():
    DOCS = PROJECT_ROOT / "docs"


DOCS_BY_FILE = {
    "06_传统调度规则.md": ["FCFS", "SPT", "LPT", "EDD", "MWKR"],
    "07_约束规划与ORTools.md": ["CP-SAT"],
    "08_遗传算法.md": ["GA"],
    "09_模拟退火算法.md": ["SA"],
    "10_禁忌搜索算法.md": ["TS"],
    "11_多目标优化.md": ["NSGA-II"],
    "18_如何独立开发新算法.md": ["Hybrid GA+TS"],
}

LEARNING_CODE = {
    "FCFS": "learning/04_dispatching_rules/",
    "SPT": "learning/04_dispatching_rules/",
    "LPT": "learning/04_dispatching_rules/",
    "EDD": "learning/04_dispatching_rules/",
    "MWKR": "learning/04_dispatching_rules/",
    "CP-SAT": "learning/06_ortools/",
    "GA": "learning/07_genetic_algorithm/",
    "SA": "learning/08_simulated_annealing/",
    "TS": "learning/09_tabu_search/",
    "NSGA-II": "learning/11_multi_objective/",
    "Hybrid GA+TS": "learning/12_research_experiments/",
}


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return None
    except Exception:
        return None


def _doc_options() -> list[str]:
    if not DOCS.exists():
        return []
    return sorted(
        path.name
        for path in DOCS.glob("*.md")
        if re.match(r"\d{2}_", path.name)
    )


def render() -> None:
    page_header(
        "Learning centre",
        "算法学习中心",
        "项目同时是一套可运行的教学材料：从 Python 基础到 JSSP、FJSP、元启发式、"
        "CP-SAT、多目标与动态调度，所有示例尽量围绕同一个 3×3 案例展开。",
        chips=[
            ("中文教学文档", ""),
            ("可运行 learning/", ""),
            ("12 周碎片化计划", "ok"),
        ],
    )
    callout(
        "建议顺序：先读 00 与 03，再运行 <code>learning/03_simple_scheduling</code>；"
        "之后按算法逐个推进。不要一开始就尝试同时读懂全部源码。Mermaid 图在 GitHub/VS Code "
        "中可渲染，本页按源码显示。",
    )
    doc_tab, route_tab, plan_tab, code_tab, research_tab = st.tabs(
        ["文档阅读", "学习路线图", "12 周计划", "算法 / 代码索引", "研究路线"]
    )
    with doc_tab:
        options = _doc_options()
        if not options:
            st.warning("docs/ 下还没有教学文档。")
        else:
            selected = st.selectbox("选择教学文档", options=options, key="learning_doc")
            content = _read(DOCS / selected)
            st.markdown(f"**文件：** `docs/{selected}`")
            if content:
                st.markdown(content)
            else:
                st.error("文档无法读取。")
    with route_tab:
        route_path = DOCS / "00_项目导读.md"
        route_content = _read(route_path)
        if route_content:
            st.markdown(route_content)
        else:
            st.info("尚未生成项目导读。")
        st.markdown("#### 独立学习示例 / learning")
        learning_root = PROJECT_ROOT / "learning"
        if learning_root.exists():
            items = sorted(
                path.name for path in learning_root.iterdir() if path.is_dir()
            )
            st.dataframe(
                pd.DataFrame(
                    {
                        "阶段目录": items,
                    }
                ),
                width="stretch",
                hide_index=True,
            )
            st.caption("从 01 开始逐个目录运行；notebooks 可在 Jupyter 中打开。")
    with plan_tab:
        plan = _read(DOCS / "learning_plan_12weeks.md")
        if plan:
            st.markdown(plan)
        else:
            st.info("尚未生成 12 周计划。")
    with code_tab:
        section_label("01", "算法索引", "代码位于核心包，示例位于 learning/")
        rows = []
        for name in (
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
        ):
            spec = ALGORITHM_SPECS[name]
            doc = next(
                (
                    filename
                    for filename, names in DOCS_BY_FILE.items()
                    if name in names
                ),
                "",
            )
            rows.append(
                {
                    "算法": name,
                    "类别": spec.category,
                    "核心代码": {
                        "FCFS": "smartsched/scheduling/dispatch.py",
                        "SPT": "smartsched/scheduling/dispatch.py",
                        "LPT": "smartsched/scheduling/dispatch.py",
                        "EDD": "smartsched/scheduling/dispatch.py",
                        "MWKR": "smartsched/scheduling/dispatch.py",
                        "CP-SAT": "smartsched/scheduling/cpsat.py",
                        "GA": "smartsched/scheduling/ga.py",
                        "SA": "smartsched/scheduling/sa.py",
                        "TS": "smartsched/scheduling/ts.py",
                        "NSGA-II": "smartsched/scheduling/nsga2.py",
                        "Hybrid GA+TS": "smartsched/scheduling/hybrid.py",
                    }[name],
                    "教学示例": LEARNING_CODE.get(name, ""),
                    "文档": f"docs/{doc}" if doc else "",
                }
            )
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, height=430)
        section_label("02", "约束能力速查")
        constraint_rows = []
        for name in ("CP-SAT", "GA", "SA", "TS", "NSGA-II", "Hybrid GA+TS"):
            spec = ALGORITHM_SPECS[name]
            row = {"算法": name}
            for constraint in Constraint:
                row[capability_label(constraint)] = (
                    "支持" if constraint in spec.capabilities else "不支持"
                )
            constraint_rows.append(row)
        st.dataframe(pd.DataFrame(constraint_rows), width="stretch", hide_index=True)
        st.caption("FCFS/SPT/LPT/EDD/MWKR 同样显式支持这些硬约束；它们只构造一个可行解，不提供最优性证明。")
    with research_tab:
        research = _read(PROJECT_ROOT / "RESEARCH_ROADMAP.md")
        if research:
            st.markdown(research)
        else:
            st.info("尚未生成研究路线。")
