"""Reusable HTML and Plotly helpers for pages."""

from __future__ import annotations

import html
from typing import Iterable, Sequence

import plotly.graph_objects as go
import streamlit as st

from .styles import logo_data_uri

PLOTLY_CONFIG = {
    "displaylogo": False,
    "responsive": True,
    "scrollZoom": True,
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}


def sidebar_brand(instance_name: str, origin: str, n_jobs: int, n_machines: int, n_ops: int) -> None:
    st.markdown(
        f"""
        <div class="ss-brand">
          <img src="{logo_data_uri()}" alt="SmartSched">
          <div>
            <div class="ss-brand-name">SmartSched <em>MFG</em></div>
            <div class="ss-brand-sub">制造调度与优化工作台</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        f"""
        <div class="ss-side-instance">
          <div class="ss-side-label">当前实例</div>
          <strong>{html.escape(instance_name.split(" / ")[0])}</strong><br>
          <small>{html.escape(origin)}</small>
          <span>{n_jobs} 订单 · {n_machines} 设备 · {n_ops} 工序</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def page_header(
    eyebrow: str,
    title: str,
    subtitle: str,
    chips: Sequence[tuple[str, str]] = (),
) -> None:
    chip_html = "".join(
        f'<span class="ss-chip {tone}">{html.escape(label)}</span>'
        for label, tone in chips
    )
    meta = f'<div class="ss-head-meta">{chip_html}</div>' if chip_html else ""
    st.markdown(
        f"""
        <div class="ss-pagehead">
          <div class="ss-eyebrow">{html.escape(eyebrow)}</div>
          <div class="ss-title">{html.escape(title)}</div>
          <div class="ss-subtitle">{html.escape(subtitle)}</div>
          {meta}
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_label(number: str, title: str, note: str = "") -> None:
    note_html = f'<span class="ss-section-note">{html.escape(note)}</span>' if note else ""
    st.markdown(
        f"""
        <div class="ss-section">
          <span class="ss-section-no">{html.escape(number)}</span>
          <span class="ss-section-title">{html.escape(title)}</span>
          {note_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def kpi_grid(items: Iterable[dict]) -> None:
    cards = []
    for item in items:
        unit = item.get("unit", "")
        unit_html = f'<span class="ss-kpi-unit">{html.escape(unit)}</span>' if unit else ""
        caption = item.get("caption", "")
        caption_html = (
            f'<div class="ss-kpi-caption">{html.escape(caption)}</div>' if caption else ""
        )
        cards.append(
            f'<div class="ss-kpi">'
            f'<div class="ss-kpi-label">{html.escape(str(item["label"]))}</div>'
            f'<div class="ss-kpi-value">{html.escape(str(item["value"]))}{unit_html}</div>'
            f"{caption_html}</div>"
        )
    st.markdown(
        f'<div class="ss-kpi-grid">{"".join(cards)}</div>',
        unsafe_allow_html=True,
    )


def callout(text: str, *, tone: str = "info", title: str | None = None) -> None:
    prefix = f"<strong>{html.escape(title)}</strong> " if title else ""
    st.markdown(
        f'<div class="ss-note {"" if tone == "info" else tone}">{prefix}{text}</div>',
        unsafe_allow_html=True,
    )


def empty_state(title: str, description: str) -> None:
    st.markdown(
        f'<div class="ss-empty"><strong>{html.escape(title)}</strong>'
        f"{html.escape(description)}</div>",
        unsafe_allow_html=True,
    )


def chip(label: str, tone: str = "") -> str:
    return f'<span class="ss-chip {tone}">{html.escape(label)}</span>'


def plotly_chart(figure: go.Figure, *, key: str | None = None) -> None:
    figure.update_layout(title_font_size=15, title_font_weight=600, title_pad_l=17)
    st.plotly_chart(
        figure,
        width="stretch",
        config=PLOTLY_CONFIG,
        key=key,
    )


def format_percent(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def format_minutes(value: int | float) -> str:
    return f"{value / 60:.1f}" if value > 200 else f"{value:g}"
