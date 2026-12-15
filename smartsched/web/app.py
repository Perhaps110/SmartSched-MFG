"""SmartSched Streamlit application shell."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from .. import __version__
from .components import sidebar_brand
from .state import NAVIGATION, current_instance, initialize_state
from .styles import inject_css
from .views import (
    data_edit,
    data_io,
    dynamic,
    experiments_view,
    learning,
    overview,
    params,
    results,
    run,
)


def main() -> None:
    icon_candidates = [
        Path(__file__).parent / "assets" / "logo.svg",
        Path(__file__).resolve().parents[2] / "assets" / "logo.svg",
    ]
    icon = next((path for path in icon_candidates if path.exists()), None)
    st.set_page_config(
        page_title="SmartSched · 生产调度控制台",
        page_icon=str(icon) if icon else "▦",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    initialize_state()
    inject_css()
    instance = current_instance()
    page = st.session_state.get("nav", "生产概览")
    sidebar_instance = instance
    sidebar_origin = st.session_state.get("instance_origin", "—")
    if page == "动态调度":
        # The dynamic page runs the dedicated built-in case3 fixture. Make the
        # context switch explicit instead of showing an unrelated current case.
        from ..cases import case3_base_instance

        sidebar_instance = case3_base_instance()
        sidebar_origin = "内置动态场景 · 案例3（独立于当前实例）"
    with st.sidebar:
        sidebar_brand(
            sidebar_instance.name,
            sidebar_origin,
            sidebar_instance.num_jobs,
            sidebar_instance.num_machines,
            sidebar_instance.num_operations,
        )
        st.markdown('<div class="ss-side-label">导航 / Navigate</div>', unsafe_allow_html=True)
        st.radio(
            "导航",
            options=NAVIGATION,
            key="nav",
            label_visibility="collapsed",
        )
        st.markdown(
            f"""
            <div class="ss-side-instance">
              <span>本地优先 · 不调用付费 API</span><br>
              <span>算法核心与界面解耦</span><br>
              <span>v{__version__} · MIT Code / CC-BY-SA Data</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    flash = st.session_state.pop("flash_message", None)
    if flash:
        st.toast(flash)
    pages = {
        "生产概览": overview.render,
        "订单管理": data_edit.render_orders,
        "设备管理": data_edit.render_machines,
        "工艺路线": data_edit.render_routes,
        "调度参数": params.render,
        "算法运行": run.render,
        "结果分析": results.render,
        "对比实验": experiments_view.render,
        "动态调度": dynamic.render,
        "数据导入导出": data_io.render,
        "学习中心": learning.render,
    }
    pages[page]()


if __name__ == "__main__":
    main()
