from __future__ import annotations

from pathlib import Path

from streamlit.testing.v1 import AppTest

from smartsched.web.state import NAVIGATION

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def _app() -> AppTest:
    app = AppTest.from_file(str(APP_PATH), default_timeout=120)
    app.run()
    return app


def test_every_page_renders_without_exception() -> None:
    app = _app()
    assert not app.exception
    for page in NAVIGATION:
        app.radio[0].set_value(page).run()
        assert not app.exception, (page, [str(item) for item in app.exception])


def test_algorithm_choice_survives_navigation_and_runs() -> None:
    app = _app()
    app.radio[0].set_value("调度参数").run()
    algorithm_select = next(
        select for select in app.selectbox if select.label == "算法"
    )
    index = next(
        index
        for index, option in enumerate(algorithm_select.options)
        if option.startswith("CP-SAT ·")
    )
    algorithm_select.select_index(index)
    app.run()
    for widget in app.number_input:
        if widget.label == "时间预算（秒）":
            widget.set_value(3.0)
    app.run()
    assert app.session_state["config"]["algorithm"] == "CP-SAT"

    app.radio[0].set_value("算法运行").run()
    assert app.session_state["config"]["algorithm"] == "CP-SAT"
    next(button for button in app.button if button.label == "开始求解").click()
    app.run()
    assert not app.exception, [str(item) for item in app.exception]
    result = app.session_state["result"]
    assert result is not None
    assert result.algorithm == "CP-SAT"
    assert result.status in {"optimal", "feasible"}
    app.radio[0].set_value("结果分析").run()
    assert not app.exception
    assert app.get("plotly_chart")


def test_dynamic_page_executes_real_reschedule() -> None:
    app = _app()
    app.radio[0].set_value("动态调度").run()
    assert not app.exception
    next(
        button for button in app.button if button.label == "执行滚动重调度"
    ).click()
    app.run()
    assert not app.exception
    assert app.session_state["dynamic_result"] is not None
    assert app.get("plotly_chart")


def test_data_editor_apply_buttons_reach_validated_editing_helpers() -> None:
    """Click the real save buttons so Streamlit serialization is covered too."""
    app = _app()
    pages_and_buttons = {
        "订单管理": ["应用订单属性修改"],
        "设备管理": ["应用设备属性修改", "应用停机窗口", "应用换型矩阵"],
        "工艺路线": ["应用当前订单的工艺路线"],
    }
    for page, button_labels in pages_and_buttons.items():
        app.radio[0].set_value(page).run()
        assert not app.exception
        for label in button_labels:
            button = next(item for item in app.button if item.label == label)
            button.click()
            app.run()
            assert not app.exception, (page, label, [str(e) for e in app.exception])


def test_undated_benchmark_switch_disables_edd_and_delivery_objectives():
    app = _app()
    app.radio(key="nav").set_value("调度参数").run()
    app.selectbox(key="ui_algorithm").set_value("EDD").run()
    app.radio(key="nav").set_value("数据导入导出").run()
    app.selectbox(key="load_benchmark_name").set_value("ft06").run()
    next(b for b in app.button if b.label == "载入该基准").click().run()
    assert not app.exception
    assert app.session_state["config"]["algorithm"] == "MWKR"
    app.radio(key="nav").set_value("调度参数").run()
    assert not any(s.startswith("EDD") for s in app.selectbox(key="ui_algorithm").options)
    assert len(app.selectbox(key="ui_objective_value").options) == 2
    app.radio(key="nav").set_value("算法运行").run()
    app.button(key="run_solver").click().run()
    app.radio(key="nav").set_value("结果分析").run()
    assert not app.exception
    assert app.session_state["baseline"].algorithm == "MWKR"
    assert any("MWKR" in tab.label for tab in app.tabs)
