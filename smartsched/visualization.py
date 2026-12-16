"""Plotly figures with a restrained industrial visual language.

The core module returns figures and never reads Streamlit state.  The web app
can therefore be replaced without touching the chart logic.
"""

from __future__ import annotations

from typing import Iterable

import plotly.graph_objects as go

from .metrics import machine_utilization, setup_gap_before, wip_profile
from .models import Instance, Schedule
from .results import SolveResult
from .scheduling.nsga2 import NSGAResult

FONT_FAMILY = "IBM Plex Sans, Noto Sans SC, PingFang SC, Microsoft YaHei, sans-serif"
JOB_COLORS = [
    "#2F6F68",
    "#C27A3A",
    "#4F6480",
    "#8A6247",
    "#657A45",
    "#A15E5C",
    "#6C6079",
    "#4D7A8C",
    "#927B3F",
    "#7B6C58",
    "#446B5A",
    "#8C5D74",
]
GRID = "#E4E8E2"
INK = "#17211F"
MUTED = "#5C6965"


def _base_layout(**kwargs) -> dict:
    layout = {
        "font": {"family": FONT_FAMILY, "color": INK, "size": 12},
        "paper_bgcolor": "#FFFFFF",
        "plot_bgcolor": "#FFFFFF",
        "margin": {"l": 80, "r": 24, "t": 56, "b": 48},
        "hoverlabel": {
            "bgcolor": "#FFFFFF",
            "bordercolor": "#C8D0C9",
            "font": {"family": FONT_FAMILY, "color": INK, "size": 12},
        },
        "legend": {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
            "bgcolor": "rgba(0,0,0,0)",
            "font": {"size": 11},
        },
    }
    layout.update(kwargs)
    if layout.get("showlegend", True) and isinstance(layout.get("title"), dict):
        # 将标题固定在图框上缘，给可切换的水平图例留出独立一行。
        layout["margin"]["t"] = max(78, layout["margin"]["t"])
        layout["title"].update(y=0.98, yanchor="top", yref="container")
    return layout


def gantt_figure(
    instance: Instance,
    schedule: Schedule,
    *,
    title: str = "生产调度甘特图 / Gantt",
    frozen_ids: Iterable[str] = (),
    height: int | None = None,
) -> go.Figure:
    """Interactive machine-row Gantt chart, coloured by job."""
    operation_map = instance.operation_index
    gaps = setup_gap_before(instance, schedule)
    frozen = set(frozen_ids)
    job_colors = {
        job.id: JOB_COLORS[index % len(JOB_COLORS)]
        for index, job in enumerate(instance.jobs)
    }
    figure = go.Figure()
    machine_names = {
        machine.id: f"{machine.id}  {machine.name}".strip()
        for machine in instance.machines
    }
    for job in instance.jobs:
        rows = [
            entry
            for entry in schedule.entries
            if entry.job_id == job.id
        ]
        if not rows:
            continue
        colors = []
        for entry in rows:
            base_color = job_colors[job.id]
            colors.append(
                _with_alpha(base_color, 0.45) if entry.operation_id in frozen else base_color
            )
        figure.add_trace(
            go.Bar(
                name=job.id,
                legendgroup=job.id,
                orientation="h",
                y=[machine_names.get(entry.machine_id, entry.machine_id) for entry in rows],
                x=[entry.processing_time for entry in rows],
                base=[entry.start for entry in rows],
                width=0.56,
                marker={
                    "color": colors,
                    "line": {"color": "#FFFFFF", "width": 0.4},
                },
                text=[
                    operation_map[entry.operation_id].name
                    or operation_map[entry.operation_id].id
                    for entry in rows
                ],
                textposition="inside",
                insidetextanchor="middle",
                textfont={"color": "#FFFFFF", "size": 10},
                cliponaxis=False,
                customdata=[
                    [
                        entry.start,
                        entry.end,
                        operation_map[entry.operation_id].name
                        or operation_map[entry.operation_id].id,
                        entry.processing_time,
                        gaps.get(entry.operation_id, 0),
                        entry.machine_id,
                    ]
                    for entry in rows
                ],
                hovertemplate=(
                    "<b>%{customdata[2]}</b><br>"
                    "订单 %{fullData.name}<br>"
                    "设备 %{customdata[5]}<br>"
                    "加工 %{customdata[3]} 分钟<br>"
                    "开始 %{customdata[0]} · 结束 %{customdata[1]}<br>"
                    "加工前换型间隔 %{customdata[4]} 分钟"
                    "<extra></extra>"
                ),
            )
        )
    figure.update_layout(
        **_base_layout(
            title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 17}},
            barmode="overlay",
            height=height or max(320, 66 * instance.num_machines + 120),
            xaxis={
                "title": "时间（分钟）",
                "gridcolor": GRID,
                "zerolinecolor": GRID,
                "fixedrange": False,
                "rangemode": "tozero",
            },
            yaxis={
                "title": "",
                "categoryorder": "array",
                "categoryarray": [
                    machine_names.get(machine.id, machine.id)
                    for machine in instance.machines
                ],
                "autorange": "reversed",
                "showgrid": False,
            },
            bargap=0.22,
        )
    )
    return figure


def _with_alpha(hex_color: str, alpha: float) -> str:
    value = hex_color.lstrip("#")
    red, green, blue = (int(value[index : index + 2], 16) for index in (0, 2, 4))
    return f"rgba({red},{green},{blue},{alpha})"


def machine_load_figure(
    instance: Instance,
    metrics,
    *,
    title: str = "设备加工负载 / Machine load",
) -> go.Figure:
    machine_ids = [machine.id for machine in instance.machines]
    loads = [metrics.processing_time_by_machine[machine_id] for machine_id in machine_ids]
    colors = [
        "#C27A3A" if machine_id == metrics.bottleneck_machine else "#2F6F68"
        for machine_id in machine_ids
    ]
    figure = go.Figure(
        go.Bar(
            x=machine_ids,
            y=loads,
            marker={"color": colors},
            text=[f"{load} 分" for load in loads],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="设备 %{x}<br>总加工时间 %{y} 分钟<extra></extra>",
        )
    )
    figure.update_layout(
        **_base_layout(
            title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 17}},
            xaxis={"title": "设备", "showgrid": False},
            yaxis={"title": "加工时间（分钟）", "gridcolor": GRID},
            showlegend=False,
            height=320,
        )
    )
    return figure


def utilization_heatmap_figure(
    instance: Instance,
    schedule: Schedule,
    *,
    bucket_size: int = 30,
    title: str = "设备利用率热力图 / Utilization by time bucket",
) -> go.Figure:
    matrix = machine_utilization(instance, schedule, bucket_size=bucket_size)
    machine_ids = [machine.id for machine in instance.machines]
    columns = [value for value in next(iter(matrix.values()))]
    x = [
        f"{index * bucket_size}-{min(schedule.makespan, (index + 1) * bucket_size)}"
        for index in range(len(columns))
    ]
    figure = go.Figure(
        go.Heatmap(
            z=[matrix[machine_id] for machine_id in machine_ids],
            x=x,
            y=machine_ids,
            colorscale=[
                [0.0, "#F2F4EF"],
                [0.45, "#BFD6CF"],
                [0.75, "#5E9E93"],
                [1.0, "#0F5E56"],
            ],
            zmin=0,
            zmax=1,
            text=[[f"{value:.0%}" for value in row] for row in matrix.values()],
            texttemplate="%{text}",
            textfont={"size": 10},
            colorbar={"title": "利用率", "tickformat": ".0%", "thickness": 12},
            hovertemplate="设备 %{y}<br>时间桶 %{x}<br>利用率 %{z:.1%}<extra></extra>",
        )
    )
    figure.update_layout(
        **_base_layout(
            title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 17}},
            xaxis={"title": f"时间桶（宽度 {bucket_size} 分钟）", "showgrid": False},
            yaxis={"title": "", "autorange": "reversed"},
            height=320,
        )
    )
    return figure


def convergence_figure(result: SolveResult) -> go.Figure:
    points = list(result.history)
    figure = go.Figure()
    if points:
        figure.add_trace(
            go.Scatter(
                x=[point.step for point in points],
                y=[point.best_value for point in points],
                mode="lines+markers",
                name="历史最优 / best-so-far",
                line={"color": "#0F5E56", "width": 2},
                marker={"size": 4},
                customdata=[point.elapsed_seconds for point in points],
                hovertemplate="迭代/解序号 %{x}<br>最优目标 %{y:g}<br>耗时 %{customdata:.3f} s<extra></extra>",
            )
        )
        populated = [point for point in points if point.current_value is not None]
        if populated:
            figure.add_trace(
                go.Scatter(
                    x=[point.step for point in populated],
                    y=[point.current_value for point in populated],
                    mode="lines",
                    name="当前值 / current",
                    line={"color": "#A9B4AE", "width": 1.2},
                    hovertemplate="迭代 %{x}<br>当前值 %{y:g}<extra></extra>",
                )
            )
        bounded = [point for point in points if point.bound is not None]
        if bounded:
            figure.add_trace(
                go.Scatter(
                    x=[point.step for point in bounded],
                    y=[point.bound for point in bounded],
                    mode="lines",
                    name="对偶下界 / bound",
                    line={"color": "#C27A3A", "width": 1.5, "dash": "dot"},
                    hovertemplate="解序号 %{x}<br>下界 %{y:g}<extra></extra>",
                )
            )
    figure.update_layout(
        **_base_layout(
            title={
                "text": f"收敛过程 / Convergence · {result.algorithm}",
                "x": 0,
                "xanchor": "left",
                "font": {"size": 17},
            },
            xaxis={"title": "迭代或找到的解序号", "gridcolor": GRID},
            yaxis={"title": result.objective.label_zh, "gridcolor": GRID},
            hovermode="x unified",
            height=330,
        )
    )
    return figure


def delivery_figure(instance: Instance, metrics) -> go.Figure:
    """Completion vs due-date chart; bars colour late orders."""
    jobs = instance.jobs
    figure = go.Figure()
    completions = [metrics.job_completion_times[job.id] for job in jobs]
    due_values = [
        job.due_date if job.due_date is not None else None for job in jobs
    ]
    colors = [
        "#A15E5C"
        if job.due_date is not None and completion > job.due_date
        else "#2F6F68"
        for job, completion in zip(jobs, completions)
    ]
    figure.add_trace(
        go.Bar(
            x=[job.id for job in jobs],
            y=completions,
            marker={"color": colors},
            name="完工时间",
            text=completions,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="订单 %{x}<br>完工时间 %{y}<extra></extra>",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=[job.id for job in jobs],
            y=due_values,
            mode="markers",
            name="交货期",
            marker={"symbol": "line-ns", "size": 16, "color": "#17211F", "line": {"width": 2}},
            hovertemplate="订单 %{x}<br>交货期 %{y}<extra></extra>",
        )
    )
    figure.update_layout(
        **_base_layout(
            title={
                "text": "订单交付情况 / Delivery performance",
                "x": 0,
                "xanchor": "left",
                "font": {"size": 17},
            },
            xaxis={"title": "订单", "showgrid": False},
            yaxis={"title": "时间（分钟）", "gridcolor": GRID},
            height=340,
        )
    )
    return figure


def route_matrix_figure(instance: Instance) -> go.Figure:
    """Route matrix: rows are operations, columns machines, colour is duration."""
    rows = []
    for job in instance.jobs:
        for operation in job.operations:
            label = f"{job.id} · {operation.sequence + 1} {operation.name}".strip()
            rows.append((label, operation))
    machine_ids = [machine.id for machine in instance.machines]
    z = []
    text = []
    for _, operation in rows:
        z.append(
            [
                operation.processing_times.get(machine_id)
                if machine_id in operation.processing_times
                else None
                for machine_id in machine_ids
            ]
        )
        text.append(
            [
                f"{operation.processing_times[machine_id]}"
                if machine_id in operation.processing_times
                else "—"
                for machine_id in machine_ids
            ]
        )
    figure = go.Figure(
        go.Heatmap(
            z=z,
            x=machine_ids,
            y=[label for label, _ in rows],
            text=text,
            texttemplate="%{text}",
            colorscale=[
                [0.0, "#F2F4EF"],
                [0.5, "#9BBFB7"],
                [1.0, "#2F6F68"],
            ],
            hovertemplate="工序 %{y}<br>设备 %{x}<br>加工时间 %{z} 分钟<extra></extra>",
            colorbar={"title": "加工时间", "thickness": 12},
        )
    )
    figure.update_layout(
        **_base_layout(
            title={
                "text": "工艺路线矩阵 / Routing matrix",
                "x": 0,
                "xanchor": "left",
                "font": {"size": 17},
            },
            xaxis={"title": "可加工设备", "showgrid": False, "side": "top"},
            yaxis={"title": "", "autorange": "reversed", "showgrid": False},
            height=max(320, 26 * len(rows) + 180),
            margin={"l": 180, "r": 24, "t": 86, "b": 40},
        )
    )
    return figure


def wip_figure(instance: Instance, schedule: Schedule) -> go.Figure:
    points, maximum, average = wip_profile(instance, schedule)
    figure = go.Figure(
        go.Scatter(
            x=[point[0] for point in points],
            y=[point[1] for point in points],
            mode="lines+markers",
            line={"color": "#4F6480", "width": 2, "shape": "hv"},
            marker={"size": 4},
            name="在制品数量",
            hovertemplate="时间 %{x}<br>WIP %{y}<extra></extra>",
            fill="tozeroy",
            fillcolor="rgba(79,100,128,0.12)",
        )
    )
    figure.update_layout(
        **_base_layout(
            title={
                "text": f"在制品变化 / WIP · 峰值 {maximum} · 平均 {average:.2f}",
                "x": 0,
                "xanchor": "left",
                "font": {"size": 17},
            },
            xaxis={"title": "时间（分钟）", "gridcolor": GRID},
            yaxis={"title": "在制订单数", "gridcolor": GRID, "rangemode": "tozero"},
            showlegend=False,
            height=300,
        )
    )
    return figure


def pareto_front_figure(result: NSGAResult) -> go.Figure:
    if not result.front:
        return go.Figure().update_layout(**_base_layout(title="Pareto front (empty)"))
    labels = result.objectives
    x_values = [solution.objective_values[0] for solution in result.front]
    y_values = [solution.objective_values[1] for solution in result.front]
    text = [
        f"{labels[0].label_zh} {solution.objective_values[0]:g}<br>"
        f"{labels[1].label_zh} {solution.objective_values[1]:g}<br>"
        f"平均利用率 {solution.metrics.average_utilization:.1%}"
        for solution in result.front
    ]
    figure = go.Figure(
        go.Scatter(
            x=x_values,
            y=y_values,
            mode="markers+lines",
            text=text,
            marker={"size": 9, "color": "#2F6F68", "line": {"color": "#FFFFFF", "width": 1}},
            line={"color": "#A9B4AE", "width": 1},
            hovertemplate="%{text}<extra></extra>",
            name="Pareto solutions",
        )
    )
    figure.update_layout(
        **_base_layout(
            title={
                "text": "Pareto 前沿 / Pareto front",
                "x": 0,
                "xanchor": "left",
                "font": {"size": 17},
            },
            xaxis={"title": labels[0].label_zh, "gridcolor": GRID},
            yaxis={"title": labels[1].label_zh, "gridcolor": GRID},
            height=380,
        )
    )
    return figure


def algorithm_comparison_figure(
    summary,
    dataset: str | None = None,
    *,
    metric: str = "mean",
) -> go.Figure:
    """Bars of mean objective with one-sample standard-deviation error bars."""
    frame = summary
    if dataset is not None and "dataset" in frame:
        frame = frame[frame["dataset"] == dataset]
    if frame.empty:
        return go.Figure().update_layout(**_base_layout(title="暂无实验数据"))
    algorithms = list(frame["algorithm"])
    reference_metric = "mean" if metric not in frame else metric
    best = list(frame[reference_metric])
    std = list(frame.get("std", [0] * len(frame)))
    colors = [
        "#C27A3A" if value == min(best) else "#2F6F68" for value in best
    ]
    figure = go.Figure(
        go.Bar(
            y=algorithms,
            x=best,
            orientation="h",
            marker={"color": colors},
            error_x={"type": "data", "array": std, "visible": True},
            text=[f"{value:g}" for value in best],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>%{x:g}<extra></extra>",
        )
    )
    figure.update_layout(
        **_base_layout(
            title={
                "text": (
                    f"算法性能对比 / Comparison · {dataset or ''} · "
                    f"{'均值 ± 标准差' if reference_metric == 'mean' else reference_metric}"
                ),
                "x": 0,
                "xanchor": "left",
                "font": {"size": 17},
            },
            xaxis={"title": "目标值（越小越好）", "gridcolor": GRID},
            yaxis={"title": "", "autorange": "reversed", "showgrid": False},
            height=max(300, 34 * len(algorithms) + 120),
            showlegend=False,
        )
    )
    return figure


def playback_figure(
    instance: Instance,
    schedule: Schedule,
    *,
    title: str = "生产过程回放 / Production playback",
    max_frames: int = 80,
) -> go.Figure:
    """Client-side Plotly animation of processing states over time.

    Bars keep their job colour.  Completed operations are fully opaque, the
    operation currently in progress is outlined, and not-yet-started operations
    are faded.  The vertical line marks the playback instant.  No solver or
    server rerun is needed while the animation is playing.
    """
    operation_map = instance.operation_index
    gaps = setup_gap_before(instance, schedule)
    job_colors = {
        job.id: JOB_COLORS[index % len(JOB_COLORS)]
        for index, job in enumerate(instance.jobs)
    }
    job_rows: list[list] = []
    for job in instance.jobs:
        rows = [entry for entry in schedule.entries if entry.job_id == job.id]
        if rows:
            job_rows.append([job, rows])
    machine_names = {
        machine.id: f"{machine.id}  {machine.name}".strip()
        for machine in instance.machines
    }
    times = sorted(
        {
            0,
            schedule.makespan,
            *[entry.start for entry in schedule.entries],
            *[entry.end for entry in schedule.entries],
        }
    )
    if len(times) > max_frames:
        stride = len(times) / max_frames
        sampled = {times[int(index * stride)] for index in range(max_frames)}
        sampled.add(schedule.makespan)
        times = sorted(sampled)

    def bar_trace(job, rows, current_time: int) -> go.Bar:
        opacities = []
        line_colors = []
        line_widths = []
        statuses = []
        for entry in rows:
            if entry.end <= current_time:
                statuses.append("已完成")
                opacity = 0.94
                line_width = 0
            elif entry.start <= current_time < entry.end:
                statuses.append("加工中")
                opacity = 1.0
                line_width = 2
            else:
                statuses.append("未开始")
                opacity = 0.18
                line_width = 0
            opacities.append(opacity)
            line_colors.append("#F4F7F4")
            line_widths.append(line_width)
        return go.Bar(
            name=job.id,
            legendgroup=job.id,
            orientation="h",
            y=[machine_names.get(entry.machine_id, entry.machine_id) for entry in rows],
            x=[entry.processing_time for entry in rows],
            base=[entry.start for entry in rows],
            width=0.56,
            marker={
                "color": [job_colors[job.id]] * len(rows),
                "opacity": opacities,
                "line": {"color": line_colors, "width": line_widths},
            },
            text=[
                operation_map[entry.operation_id].name
                or operation_map[entry.operation_id].id
                for entry in rows
            ],
            textposition="inside",
            insidetextanchor="middle",
            textfont={"color": "#FFFFFF", "size": 10},
            cliponaxis=False,
            customdata=[
                [
                    entry.start,
                    entry.end,
                    operation_map[entry.operation_id].name
                    or operation_map[entry.operation_id].id,
                    entry.processing_time,
                    gaps.get(entry.operation_id, 0),
                    entry.machine_id,
                    statuses[index],
                ]
                for index, entry in enumerate(rows)
            ],
            hovertemplate=(
                "<b>%{customdata[2]}</b><br>"
                "订单 %{fullData.name} · 状态 %{customdata[6]}<br>"
                "设备 %{customdata[5]}<br>"
                "加工 %{customdata[3]} 分钟<br>"
                "开始 %{customdata[0]} · 结束 %{customdata[1]}<br>"
                "加工前换型间隔 %{customdata[4]} 分钟"
                "<extra></extra>"
            ),
        )

    def vertical_shape(time: int) -> dict:
        return {
            "type": "line",
            "xref": "x",
            "yref": "paper",
            "x0": time,
            "x1": time,
            "y0": 0,
            "y1": 1,
            "line": {"color": "#A8662A", "width": 1.5, "dash": "dot"},
        }

    def time_annotation(time: int) -> dict:
        return {
            "x": time,
            "y": 1.08,
            "xref": "x",
            "yref": "paper",
            "text": f"t = {time} min",
            "showarrow": False,
            "font": {"size": 11, "color": "#7A4A1D"},
            "bgcolor": "#F6EBDF",
            "bordercolor": "#DEC4A8",
            "borderwidth": 1,
        }

    figure = go.Figure(
        data=[bar_trace(job, rows, 0) for job, rows in job_rows]
    )
    frames = []
    for time_value in times:
        frames.append(
            go.Frame(
                name=str(time_value),
                data=[bar_trace(job, rows, time_value) for job, rows in job_rows],
                layout={
                    "shapes": [vertical_shape(time_value)],
                    "annotations": [time_annotation(time_value)],
                },
            )
        )
    figure.frames = frames
    figure.update_layout(
        **_base_layout(
            title={"text": title, "x": 0, "xanchor": "left", "font": {"size": 17}},
            barmode="overlay",
            height=max(340, 66 * instance.num_machines + 150),
            xaxis={
                "title": "时间（分钟）",
                "gridcolor": GRID,
                "zerolinecolor": GRID,
                "range": [0, schedule.makespan],
            },
            yaxis={
                "title": "",
                "categoryorder": "array",
                "categoryarray": [
                    machine_names.get(machine.id, machine.id)
                    for machine in instance.machines
                ],
                "autorange": "reversed",
                "showgrid": False,
            },
            shapes=[vertical_shape(0)],
            annotations=[time_annotation(0)],
            bargap=0.22,
            updatemenus=[
                {
                    "type": "buttons",
                    "direction": "left",
                    "x": 1,
                    "y": 1.18,
                    "xanchor": "right",
                    "yanchor": "top",
                    "showactive": False,
                    "buttons": [
                        {
                            "label": "▶ 播放",
                            "method": "animate",
                            "args": [
                                None,
                                {
                                    "frame": {"duration": 550, "redraw": True},
                                    "transition": {"duration": 160},
                                    "fromcurrent": True,
                                },
                            ],
                        },
                        {
                            "label": "❚❚ 暂停",
                            "method": "animate",
                            "args": [
                                [None],
                                {
                                    "mode": "immediate",
                                    "frame": {"duration": 0, "redraw": False},
                                    "transition": {"duration": 0},
                                },
                            ],
                        },
                    ],
                }
            ],
            sliders=[
                {
                    "active": 0,
                    "x": 0.1,
                    "len": 0.82,
                    "y": -0.15,
                    "currentvalue": {"prefix": "时间：", "suffix": " min"},
                    "steps": [
                        {
                            "label": str(time_value),
                            "method": "animate",
                            "args": [
                                [str(time_value)],
                                {
                                    "mode": "immediate",
                                    "frame": {"duration": 0, "redraw": True},
                                    "transition": {"duration": 0},
                                },
                            ],
                        }
                        for time_value in times
                    ],
                }
            ],
        )
    )
    return figure
