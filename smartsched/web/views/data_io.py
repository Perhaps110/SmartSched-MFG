"""Data import, generator and export page."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from ...benchmark import available_benchmarks, benchmark_entry, load_benchmark
from ...cases import CASE_TITLES, get_case
from ...dataio import (
    export_excel,
    instance_from_csv_text,
    instance_from_dict,
    instance_to_json,
    load_excel,
    operations_to_csv,
    schedule_to_csv,
)
from ...generator import random_instance
from ..components import callout, page_header, section_label
from ..state import current_instance, set_instance


def _flash(message: str) -> None:
    st.session_state["flash_message"] = message


def render() -> None:
    instance = current_instance()
    page_header(
        "Data workspace",
        "数据导入导出",
        "支持 JSON、CSV、Excel、内置案例、公开基准和固定种子的随机实例。"
        "JSON/Excel 用于完整实例；CSV 是扁平工序表，不携带停机窗口与换型矩阵。",
        chips=[
            (f"{instance.num_jobs} 订单", ""),
            (f"{instance.num_machines} 设备", ""),
            (f"{instance.num_operations} 工序", ""),
        ],
    )
    callout(
        "图片来源与许可：内置基准实例来自 ScheduleOpt/benchmarks，原始数据为 "
        "<a href='https://github.com/ScheduleOpt/benchmarks' target='_blank'>CC-BY-SA-4.0</a>；"
        "项目代码为 MIT。基准实例本身没有改动，来源、提交号和已知最优值记录在 "
        "<code>datasets/benchmarks/manifest.json</code>。",
    )

    load_tab, random_tab, export_tab, preview_tab = st.tabs(
        ["载入与上传", "随机生成", "导出当前数据", "当前实例"]
    )
    with load_tab:
        section_label("01", "内置教学案例", "自主设计，可追溯")
        left, right = st.columns([1, 1])
        with left:
            case_key = st.selectbox(
                "案例",
                options=list(CASE_TITLES),
                format_func=lambda key: CASE_TITLES[key],
                key="load_case_key",
            )
            case_preview = get_case(case_key)
            st.caption(case_preview.description)
            if st.button("载入该案例"):
                set_instance(case_preview, f"内置案例 · {CASE_TITLES[case_key]}")
                _flash(f"已载入 {CASE_TITLES[case_key]}")
                st.rerun()
        with right:
            benchmarks = available_benchmarks()
            benchmark_names = [entry["name"] for entry in benchmarks]
            benchmark_name = st.selectbox(
                "公开基准",
                options=benchmark_names,
                key="load_benchmark_name",
                format_func=lambda name: (
                    f"{name} · {benchmark_entry(name)['family']} · "
                    f"{benchmark_entry(name)['size']} · "
                    f"best={benchmark_entry(name)['best_known_makespan']}"
                ),
            )
            entry = benchmark_entry(benchmark_name)
            st.caption(
                f"{entry['source_url']} · 许可 {entry['license']} · "
                f"参考类型 {entry['reference_type']}"
            )
            if st.button("载入该基准"):
                benchmark_instance = load_benchmark(benchmark_name)
                set_instance(
                    benchmark_instance,
                    f"公开基准 · {benchmark_name} · {entry['license']}",
                )
                _flash(f"已载入基准 {benchmark_name}")
                st.rerun()

        section_label("02", "上传文件", "JSON / CSV / XLSX")
        uploaded = st.file_uploader(
            "选择实例文件",
            type=["json", "csv", "xlsx"],
            accept_multiple_files=False,
            key="instance_upload",
        )
        if uploaded is not None:
            st.caption(
                f"{uploaded.name} · {uploaded.size / 1024:.1f} KiB；"
                "只有点击下方按钮才会替换当前实例。"
            )
            if st.button("载入上传文件"):
                try:
                    suffix = Path(uploaded.name).suffix.lower()
                    if suffix == ".json":
                        import json

                        loaded = instance_from_dict(
                            json.loads(uploaded.getvalue().decode("utf-8"))
                        )
                    elif suffix == ".csv":
                        loaded = instance_from_csv_text(
                            uploaded.getvalue().decode("utf-8-sig"),
                            name=Path(uploaded.name).stem,
                        )
                    elif suffix == ".xlsx":
                        with tempfile.TemporaryDirectory() as directory:
                            path = Path(directory) / uploaded.name
                            path.write_bytes(uploaded.getvalue())
                            loaded = load_excel(path)
                    else:  # pragma: no cover - uploader filters types
                        raise ValueError(f"不支持的文件类型：{suffix}")
                    set_instance(loaded, f"上传文件 · {uploaded.name}")
                    _flash(f"已载入上传文件 {uploaded.name}")
                    st.rerun()
                except Exception as exc:
                    st.error(f"文件无法解析：{type(exc).__name__}: {exc}")
        else:
            st.caption("JSON/Excel 可完整保留设备停机、换型时间矩阵与 metadata；CSV 只保留工序表。")

    with random_tab:
        callout(
            "随机实例使用固定 seed 和明确参数。相同 seed、相同参数会生成完全相同的数据，"
            "适合复现实验，而不是预置某个“好看”的结果。",
        )
        with st.form("random_instance_form"):
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                jobs = st.number_input("订单数", min_value=1, max_value=100, value=10, step=1)
                machines = st.number_input("设备数", min_value=1, max_value=30, value=4, step=1)
            with c2:
                min_ops = st.number_input("每单最少工序", min_value=1, max_value=20, value=2, step=1)
                max_ops = st.number_input("每单最多工序", min_value=1, max_value=20, value=4, step=1)
            with c3:
                flexibility = st.number_input(
                    "平均可选设备数", min_value=1.0, max_value=5.0, value=1.5, step=0.5
                )
                families = st.number_input("换型族数", min_value=1, max_value=8, value=3, step=1)
            with c4:
                p_low = st.number_input("最短加工时间", min_value=1, max_value=100, value=1, step=1)
                p_high = st.number_input("最长加工时间", min_value=1, max_value=200, value=10, step=1)
            c5, c6, c7 = st.columns(3)
            with c5:
                release_times = st.checkbox("生成释放时间", value=True)
            with c6:
                downtime = st.number_input(
                    "单设备停机概率", min_value=0.0, max_value=1.0, value=0.25, step=0.05
                )
            with c7:
                seed = st.number_input("随机种子", min_value=0, max_value=2_000_000_000, value=0, step=1)
            submitted = st.form_submit_button("生成并载入")
            if submitted:
                try:
                    generated = random_instance(
                        name=f"随机生成 · {jobs}×{machines} · seed {seed}",
                        jobs=int(jobs),
                        machines=int(machines),
                        min_operations=int(min_ops),
                        max_operations=int(max_ops),
                        flexibility=float(flexibility),
                        processing_time_range=(int(p_low), int(p_high)),
                        setup_families=int(families),
                        release_times=bool(release_times),
                        downtime_probability=float(downtime),
                        seed=int(seed),
                    )
                    set_instance(generated, f"随机实例 · seed={seed}")
                    _flash("随机实例已生成")
                    st.rerun()
                except Exception as exc:
                    st.error(f"随机生成失败：{exc}")

    with export_tab:
        st.caption(
            "下载的是当前内存中实例的真实快照。JSON 与 Excel 包含完整约束；"
            "CSV 会明确丢失换型矩阵与停机窗口。"
        )
        data = instance_to_json(instance).encode("utf-8")
        csv_data = operations_to_csv(instance).encode("utf-8-sig")
        with tempfile.TemporaryDirectory() as directory:
            excel_path = Path(directory) / "instance.xlsx"
            export_excel(instance, excel_path)
            excel_bytes = excel_path.read_bytes()
        c1, c2, c3 = st.columns(3)
        with c1:
            st.download_button(
                "下载 JSON（完整）",
                data=data,
                file_name=f"{instance.name[:20].replace(' ', '_')}-instance.json",
                mime="application/json",
            )
        with c2:
            st.download_button(
                "下载 CSV（仅工序表）",
                data=csv_data,
                file_name="operations.csv",
                mime="text/csv",
            )
        with c3:
            st.download_button(
                "下载 Excel（完整）",
                data=excel_bytes,
                file_name="instance.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        result = st.session_state.get("result")
        if result is not None:
            section_label("01", "当前排程结果")
            st.download_button(
                "下载当前排程 CSV",
                data=schedule_to_csv(instance, result.schedule).encode("utf-8-sig"),
                file_name="schedule.csv",
                mime="text/csv",
            )
        else:
            st.caption("尚无单目标排程结果可导出。")

    with preview_tab:
        section_label("01", "当前实例概览")
        origin = st.session_state.get("instance_origin", "—")
        st.markdown(
            f"**来源：** {origin}  \n"
            f"**名称：** {instance.name}  \n"
            f"**说明：** {instance.description or '—'}"
        )
        with st.expander("查看当前实例 JSON"):
            st.json(instance.to_dict(), expanded=False)
        section_label("02", "工序数据预览")
        rows = []
        for job in instance.jobs:
            for operation in job.operations:
                rows.append(
                    {
                        "订单": job.id,
                        "工序": operation.id,
                        "名称": operation.name,
                        "顺序": operation.sequence,
                        "换型族": operation.setup_family,
                        "可加工设备（分钟）": "；".join(
                            f"{machine}:{duration}"
                            for machine, duration in operation.processing_times.items()
                        ),
                    }
                )
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, height=380)
        section_label("03", "手工编辑入口")
        st.caption("订单属性 → 订单管理；设备/停机/换型 → 设备管理；工序与设备选择 → 工艺路线。")
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("打开订单管理 →"):
                st.session_state["nav"] = "订单管理"
                st.rerun()
        with c2:
            if st.button("打开设备管理 →"):
                st.session_state["nav"] = "设备管理"
                st.rerun()
        with c3:
            if st.button("打开工艺路线 →"):
                st.session_state["nav"] = "工艺路线"
                st.rerun()
