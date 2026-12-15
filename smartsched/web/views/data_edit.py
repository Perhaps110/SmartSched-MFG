"""Order, machine and routing editors backed by immutable domain objects."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from ...editing import (
    add_machine,
    apply_machine_edits,
    apply_order_edits,
    apply_setup_edits,
    apply_unavailability_edits,
    create_job,
    delete_job,
    remove_machine,
    replace_job_route,
)
from ...models import INITIAL_SETUP_FAMILY
from ...visualization import route_matrix_figure
from ..components import callout, page_header, plotly_chart, section_label
from ..state import current_instance, set_instance


def _persist(updated, origin: str) -> None:
    set_instance(updated, origin)
    st.rerun()


def render_orders() -> None:
    instance = current_instance()
    revision = st.session_state.get("data_revision", 0)
    page_header(
        "Order book",
        "订单管理",
        "编辑交期、释放时间与优先级；新增订单先生成一条占位工艺，再前往「工艺路线」补充。"
        "订单优先级目前用于加权拖期和规则平局裁决，这一点在指标文档里有明确公式。",
        chips=[(f"{instance.num_jobs} 个订单", ""), ("修改后需点击应用", "warn")],
    )
    callout(
        "订单字段是数据而不是指令。由于 <code>job_id</code> 被工序引用，这里只能编辑属性，"
        "不能直接改编号；需要新增或删除订单时使用下方表单。",
    )

    job_rows = [
        {
            "job_id": job.id,
            "job_name": job.name,
            "release_time": job.release_time,
            "due_date": job.due_date,
            "priority": job.priority,
            "operation_count": len(job.operations),
        }
        for job in instance.jobs
    ]
    frame = pd.DataFrame(
        job_rows,
        columns=[
            "job_id",
            "job_name",
            "release_time",
            "due_date",
            "priority",
            "operation_count",
        ],
    )
    edited = st.data_editor(
        frame,
        key=f"orders_{revision}_{id(instance)}",
        num_rows="fixed",
        hide_index=True,
        width="stretch",
        disabled=["job_id", "operation_count"],
        column_config={
            "job_id": st.column_config.TextColumn("订单号", width="small"),
            "job_name": st.column_config.TextColumn("名称", width="medium"),
            "release_time": st.column_config.NumberColumn(
                "释放时间", min_value=0, step=1, format="%d", width="small"
            ),
            "due_date": st.column_config.NumberColumn(
                "交货期", min_value=0, step=1, format="%d", width="small"
            ),
            "priority": st.column_config.NumberColumn(
                "优先级", min_value=1, step=1, format="%d", width="small"
            ),
            "operation_count": st.column_config.NumberColumn(
                "工序数", width="small"
            ),
        },
    )
    if st.button("应用订单属性修改"):
        try:
            _persist(
                apply_order_edits(instance, edited),
                "手动编辑 · 订单属性",
            )
        except Exception as exc:
            st.error(f"订单属性无效：{exc}")

    section_label("01", "新增订单")
    with st.expander("新增订单并创建第一道工序"):
        with st.form("add_order_form"):
            c1, c2, c3 = st.columns(3)
            with c1:
                new_id = st.text_input("订单号", value=f"J{instance.num_jobs + 1}")
                new_name = st.text_input("订单名称", value="新订单")
            with c2:
                release = st.number_input(
                    "释放时间", min_value=0, value=0, step=1
                )
                due = st.number_input(
                    "交货期", min_value=0, value=60, step=1
                )
            with c3:
                priority = st.number_input(
                    "优先级", min_value=1, value=1, step=1
                )
                machine_options = [machine.id for machine in instance.machines]
                first_machine = st.selectbox("首道工序设备", options=machine_options)
            c4, c5, c6 = st.columns(3)
            with c4:
                operation_name = st.text_input("首道工序名称", value="首道工序")
            with c5:
                duration = st.number_input(
                    "加工时间", min_value=1, value=5, step=1
                )
            with c6:
                families = sorted(
                    {operation.setup_family for operation in instance.operations}
                    | {"default"}
                )
                family = st.selectbox("换型族", options=families)
            submitted = st.form_submit_button("创建订单")
            if submitted:
                try:
                    _persist(
                        create_job(
                        instance,
                        job_id=new_id,
                        name=new_name,
                        release_time=int(release),
                        due_date=int(due),
                        priority=int(priority),
                        operation_name=operation_name,
                        machine_id=first_machine,
                        duration=int(duration),
                        setup_family=family,
                    ),
                        "手动新增订单",
                    )
                except Exception as exc:
                    st.error(f"无法创建订单：{exc}")

    section_label("02", "删除订单")
    with st.expander("删除订单及其全部工艺路线"):
        if instance.num_jobs <= 1:
            st.caption("实例至少需要一个订单，最后一条订单不能删除。")
        else:
            delete_id = st.selectbox(
                "要删除的订单",
                options=[job.id for job in instance.jobs],
                key="delete_order_id",
            )
            confirmed = st.checkbox(
                "我确认删除该订单及其全部工序",
                key="delete_order_confirm",
            )
            if st.button("删除订单", disabled=not confirmed):
                try:
                    _persist(delete_job(instance, delete_id), "手动删除订单")
                except Exception as exc:
                    st.error(f"删除失败：{exc}")


def render_machines() -> None:
    instance = current_instance()
    revision = st.session_state.get("data_revision", 0)
    page_header(
        "Resources & constraints",
        "设备管理",
        "维护设备起始可用时间、初始换型族、计划停机窗口与顺序相关换型矩阵。"
        "任何修改都会立即让先前结果失效，避免展示过期排程。",
        chips=[
            (f"{instance.num_machines} 台设备", ""),
            (f"{sum(len(m.unavailable) for m in instance.machines)} 个停机窗口", ""),
        ],
    )
    frame = pd.DataFrame(
        [
            {
                "machine_id": machine.id,
                "machine_name": machine.name,
                "available_from": machine.available_from,
                "initial_family": machine.initial_family,
            }
            for machine in instance.machines
        ]
    )
    machine_edited = st.data_editor(
        frame,
        key=f"machines_{revision}_{id(instance)}",
        num_rows="fixed",
        hide_index=True,
        width="stretch",
        disabled=["machine_id"],
        column_config={
            "machine_id": st.column_config.TextColumn("设备编号", width="small"),
            "machine_name": st.column_config.TextColumn("设备名称", width="large"),
            "available_from": st.column_config.NumberColumn(
                "可用起点", min_value=0, step=1, format="%d"
            ),
            "initial_family": st.column_config.TextColumn("初始换型族"),
        },
    )
    if st.button("应用设备属性修改"):
        try:
            _persist(
                apply_machine_edits(instance, machine_edited),
                "手动编辑 · 设备属性",
            )
        except Exception as exc:
            st.error(f"设备属性无效：{exc}")

    section_label("01", "计划停机与维修窗口")
    callout(
        "区间按 <code>[start, end)</code> 解释，且不能重叠。"
        "在 CP-SAT 模型里它们是固定不可用区间；在启发式解码中加工区间会跳过它们。"
        "换型间隔是两道加工之间的最小间隔，不属于独立的占用任务。",
    )
    unavailable_rows = [
        {
            "machine_id": machine.id,
            "start": interval.start,
            "end": interval.end,
            "reason": interval.reason,
        }
        for machine in instance.machines
        for interval in machine.unavailable
    ]
    unavailable_frame = pd.DataFrame(
        unavailable_rows,
        columns=["machine_id", "start", "end", "reason"],
    )
    machine_ids = [machine.id for machine in instance.machines]
    unavailable_edited = st.data_editor(
        unavailable_frame,
        key=f"unavailable_{revision}_{id(instance)}",
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "machine_id": st.column_config.SelectboxColumn(
                "设备", options=machine_ids, required=True
            ),
            "start": st.column_config.NumberColumn(
                "开始", min_value=0, step=1, format="%d", required=True
            ),
            "end": st.column_config.NumberColumn(
                "结束", min_value=1, step=1, format="%d", required=True
            ),
            "reason": st.column_config.TextColumn("原因"),
        },
    )
    if st.button("应用停机窗口"):
        try:
            _persist(
                apply_unavailability_edits(instance, unavailable_edited),
                "手动编辑 · 停机窗口",
            )
        except Exception as exc:
            st.error(f"停机窗口无效（检查区间是否重叠或结束是否大于开始）：{exc}")

    section_label("02", "换型时间矩阵")
    setup_frame = pd.DataFrame(
        [
            {"from_family": source, "to_family": target, "duration": duration}
            for (source, target), duration in sorted(instance.setup_times.items())
        ],
        columns=["from_family", "to_family", "duration"],
    )
    family_options = sorted(
        {
            INITIAL_SETUP_FAMILY,
            *[operation.setup_family for operation in instance.operations],
            *[source for source, _ in instance.setup_times],
            *[target for _, target in instance.setup_times],
            *[machine.initial_family for machine in instance.machines],
        }
    )
    setup_edited = st.data_editor(
        setup_frame,
        key=f"setup_{revision}_{id(instance)}",
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config={
            "from_family": st.column_config.SelectboxColumn(
                "前一族", options=family_options, required=True
            ),
            "to_family": st.column_config.SelectboxColumn(
                "后一族", options=family_options, required=True
            ),
            "duration": st.column_config.NumberColumn(
                "换型间隔（分钟）", min_value=0, step=1, format="%d", required=True
            ),
        },
    )
    if st.button("应用换型矩阵"):
        try:
            _persist(
                apply_setup_edits(instance, setup_edited),
                "手动编辑 · 换型矩阵",
            )
        except Exception as exc:
            st.error(f"换型矩阵无效：{exc}")

    section_label("03", "新增 / 删除设备")
    with st.expander("新增设备"):
        with st.form("add_machine_form"):
            c1, c2, c3 = st.columns(3)
            with c1:
                new_machine_id = st.text_input("设备编号", value="M-new")
            with c2:
                new_machine_name = st.text_input("设备名称", value="新设备")
            with c3:
                new_available = st.number_input(
                    "可用起点", min_value=0, value=0, step=1
                )
            initial_family = st.text_input("初始换型族", value=INITIAL_SETUP_FAMILY)
            submitted = st.form_submit_button("新增设备")
            if submitted:
                try:
                    _persist(
                        add_machine(
                            instance,
                            machine_id=new_machine_id,
                            name=new_machine_name,
                            available_from=int(new_available),
                            initial_family=initial_family,
                        ),
                        "手动新增设备",
                    )
                except Exception as exc:
                    st.error(f"无法新增设备：{exc}")
    with st.expander("删除未使用设备"):
        used = {
            machine_id
            for operation in instance.operations
            for machine_id in operation.processing_times
        }
        removable = [machine.id for machine in instance.machines if machine.id not in used]
        if not removable:
            st.caption("所有设备都被工艺路线引用，不能删除。")
        elif instance.num_machines <= 1:
            st.caption("实例至少需要一台设备。")
        else:
            machine_id = st.selectbox("未使用设备", options=removable)
            if st.button("删除所选设备"):
                try:
                    _persist(remove_machine(instance, machine_id), "手动删除设备")
                except Exception as exc:
                    st.error(f"删除设备失败：{exc}")


def render_routes() -> None:
    instance = current_instance()
    revision = st.session_state.get("data_revision", 0)
    page_header(
        "Process routes",
        "工艺路线",
        "每行是一道工序，行顺序由 sequence 决定。某台设备的加工时间留空表示该工序不能在该设备加工；"
        "填写多个设备即形成柔性工艺。",
        chips=[("支持多机柔性", ""), ("sequence 必须从 0 连续", "warn")],
    )
    job_ids = [job.id for job in instance.jobs]
    if st.session_state.get("route_job_select") not in job_ids:
        st.session_state["route_job_select"] = job_ids[0]
    job_id = st.selectbox("选择订单", options=job_ids, key="route_job_select")
    job = instance.job_index[job_id]
    machine_ids = [machine.id for machine in instance.machines]
    family_options = sorted(
        {
            "default",
            *[operation.setup_family for operation in instance.operations],
            *[machine.initial_family for machine in instance.machines],
        }
    )
    rows = []
    for operation in job.operations:
        row = {
            "operation_id": operation.id,
            "operation_name": operation.name,
            "sequence": operation.sequence,
            "setup_family": operation.setup_family,
        }
        for machine_id in machine_ids:
            row[machine_id] = operation.processing_times.get(machine_id)
        rows.append(row)
    frame = pd.DataFrame(
        rows,
        columns=[
            "operation_id",
            "operation_name",
            "sequence",
            "setup_family",
            *machine_ids,
        ],
    )
    column_config = {
        "operation_id": st.column_config.TextColumn("工序编号", width="small"),
        "operation_name": st.column_config.TextColumn("工序名称", width="medium"),
        "sequence": st.column_config.NumberColumn(
            "顺序", min_value=0, step=1, format="%d", width="small"
        ),
        "setup_family": st.column_config.SelectboxColumn(
            "换型族", options=family_options, width="small"
        ),
    }
    for machine_id in machine_ids:
        column_config[machine_id] = st.column_config.NumberColumn(
            f"{machine_id} 分钟", min_value=1, step=1, format="%d", width="small"
        )
    edited = st.data_editor(
        frame,
        key=f"routes_{revision}_{id(instance)}_{job_id}",
        num_rows="dynamic",
        hide_index=True,
        width="stretch",
        column_config=column_config,
    )
    if st.button("应用当前订单的工艺路线"):
        try:
            _persist(
                replace_job_route(instance, job_id, edited),
                f"手动编辑 · {job.id} 工艺路线",
            )
        except Exception as exc:
            st.error(f"工艺路线无效：{exc}")

    section_label("01", "工艺路线矩阵", "当前实例；行是工序，列是设备")
    plotly_chart(route_matrix_figure(instance), key="routes_matrix")
    with st.expander("当前订单的只读工序明细"):
        st.dataframe(
            [
                {
                    "工序": operation.id,
                    "名称": operation.name,
                    "顺序": operation.sequence,
                    "换型族": operation.setup_family,
                    "可加工设备": "、".join(
                        f"{machine}:{duration}"
                        for machine, duration in operation.processing_times.items()
                    ),
                }
                for operation in job.operations
            ],
            width="stretch",
            hide_index=True,
        )
