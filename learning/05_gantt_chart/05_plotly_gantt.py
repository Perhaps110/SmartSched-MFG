"""05 · 用 Plotly 画可缩放甘特图，并保存为 HTML。

先看：decode() 生成的排程表；go.Bar 的 base/x 如何拼成甘特图。
要掌握：设备做 y、开始时间做 base、时长做 x、颜色区分工件，以及保存 HTML。
自己重写：换一个序列、换配色，或改 hover 文本和 rangeslider。
验证掌握：outputs/case1_gantt.html 存在，浏览器中可缩放，makespan 断言为 10。
运行：python learning/05_gantt_chart/05_plotly_gantt.py
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.graph_objects as go


JOBS: dict[int, list[tuple[str, int]]] = {
    1: [("M1", 3), ("M2", 2), ("M3", 4)],
    2: [("M2", 2), ("M1", 3), ("M3", 1)],
    3: [("M3", 4), ("M1", 2), ("M2", 3)],
}
GOOD_SEQUENCE = (2, 3, 1, 1, 3, 1, 3, 2, 2)
COLORS = {"J1": "#4C78A8", "J2": "#F58518", "J3": "#54A24B"}


def decode(sequence: tuple[int, ...]) -> pd.DataFrame:
    next_op = {job: 0 for job in JOBS}
    job_ready = {job: 0 for job in JOBS}
    machine_ready = {"M1": 0, "M2": 0, "M3": 0}
    rows = []
    for job in sequence:
        index = next_op[job]
        machine, duration = JOBS[job][index]
        start = max(job_ready[job], machine_ready[machine])
        end = start + duration
        rows.append(
            {
                "job": f"J{job}",
                "operation": index + 1,
                "machine": machine,
                "start": start,
                "end": end,
                "duration": duration,
            }
        )
        next_op[job] += 1
        job_ready[job] = end
        machine_ready[machine] = end
    return pd.DataFrame(rows, columns=["job", "operation", "machine", "start", "end", "duration"])


def main() -> None:
    schedule = decode(GOOD_SEQUENCE)
    makespan = int(schedule["end"].max())
    assert makespan == 10
    print(schedule.to_string(index=False))

    fig = go.Figure()
    for job, color in COLORS.items():
        rows = schedule[schedule["job"] == job]
        fig.add_trace(
            go.Bar(
                x=rows["duration"],
                y=rows["machine"],
                base=rows["start"],
                orientation="h",
                name=job,
                marker_color=color,
                text=[f"O{op}" for op in rows["operation"]],
                textposition="inside",
                customdata=rows[["operation", "start", "end"]].to_numpy(),
                hovertemplate=(
                    "工件 %{fullData.name}<br>"
                    "工序 %{customdata[0]} · 设备 %{y}<br>"
                    "开始 %{customdata[1]} · 结束 %{customdata[2]}"
                    "<extra></extra>"
                ),
            )
        )

    fig.update_layout(
        title=f"案例1（3×3）甘特图 · makespan={makespan}",
        barmode="overlay",
        xaxis=dict(
            title="时间（分钟）",
            dtick=1,
            range=[0, makespan + 1],
            rangeslider=dict(visible=True),
        ),
        yaxis=dict(
            title="设备",
            categoryorder="array",
            categoryarray=["M3", "M2", "M1"],
        ),
        legend_title_text="工件",
        height=460,
    )

    output_dir = Path(__file__).resolve().parent / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    html_path = output_dir / "case1_gantt.html"
    csv_path = output_dir / "case1_schedule.csv"
    schedule.to_csv(csv_path, index=False, encoding="utf-8-sig")
    fig.write_html(str(html_path), include_plotlyjs=True, full_html=True)

    assert html_path.exists() and html_path.stat().st_size > 1000
    assert csv_path.exists() and csv_path.stat().st_size > 0
    print(f"\n已保存交互式甘特图: {html_path}")
    print(f"已保存排程表: {csv_path}")
    print("用浏览器打开 HTML 即可缩放/平移，鼠标悬停查看工序起止时间。")


if __name__ == "__main__":
    main()
