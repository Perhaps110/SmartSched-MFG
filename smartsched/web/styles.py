"""A compact, industrial CSS layer for the Streamlit application."""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

CSS = """
<style>
:root {
  --ss-ink: #182D40;
  --ss-muted: #597084;
  --ss-paper: #F3F6F8;
  --ss-panel: #ffffff;
  --ss-line: #d8e1e9;
  --ss-line-strong: #c3d0dd;
  --ss-accent: #007969;
  --ss-accent-soft: #e3efeb;
  --ss-amber: #a8662a;
  --ss-amber-soft: #f6ebdf;
  --ss-danger: #9d4e4b;
  --ss-danger-soft: #f6e5e3;
}

html, body {
  font-family: "IBM Plex Sans", "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
}

.stApp { background: var(--ss-paper); color: var(--ss-ink); }

.block-container {
  max-width: 1500px;
  padding: 2.8rem 2.3rem 3rem;
  padding-bottom: 3rem;
}

h1, h2, h3, h4 {
  font-family: "IBM Plex Sans", "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
  color: var(--ss-ink);
  letter-spacing: -0.025em;
}
h1 { font-size: 2rem !important; line-height: 1.2 !important; font-weight: 650 !important; }
h2 { font-size: 1.3rem !important; font-weight: 600 !important; }
h3 { font-size: 1.05rem !important; font-weight: 600 !important; }
p, li { line-height: 1.65; }
a { color: var(--ss-accent); }

header[data-testid="stHeader"] { background: transparent; height: 2.4rem; }
#MainMenu, footer, .stDeployButton { display: none !important; }

/* Sidebar: preserve Streamlit's native keyboard and radio state. */
section[data-testid="stSidebar"] { background: #102437; color:#f4fafc; }
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] { height:42px; padding:8px; }
section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding:0 18px 24px; }
section[data-testid="stSidebar"] [data-testid="stSidebarCollapseButton"] button { color:#dae5eb; }
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: .5rem; }
#stSidebar [role="radiogroup"] { gap:0; }
#stSidebar [role="radiogroup"] label {
  padding:.46rem .75rem; margin:1px 0; width:100%; min-height:39px;
  border-radius: 4px; color:#cad9e6; cursor:pointer;
}
#stSidebar [role="radiogroup"] label:hover { background: #1d3548; }
#stSidebar [role="radiogroup"] label:has(input:checked) {
  background:#145053; box-shadow: inset 3px 0 #34d7b8; color:#edfffd;
}
#stSidebar [role="radiogroup"] label:has(input:focus-visible) { outline: 2px solid #7ae0ca; }
#stSidebar [role="radiogroup"] label p { font-size:14px; font-weight:500; color: inherit; }
#stSidebar [data-testid="stRadioGroup"] > div:nth-child(5),
#stSidebar [data-testid="stRadioGroup"] > div:nth-child(10) {
  border-top:1px solid #284156; margin-top:9px; padding-top:9px;
}
#stSidebar [data-testid="stRadioOption"] > div > div:first-child { display:none; }
#stSidebar [data-testid="stRadioOption"] > div { gap:12px; }
#stSidebar [data-testid="stRadioOption"] > div::before {
  display:block; width:17px; height:17px; background:currentColor; content:"";
  mask: var(--icon) center / contain no-repeat;
}
.ss-brand { display:flex; gap:12px; align-items:center; padding:0 7px 17px; }
.ss-brand img { width:39px; }
.ss-brand-name { font-size:21px; font-weight:700; letter-spacing:-.6px; color:#fff; }
.ss-brand-name em { color:#57dbc4; font-size:12px; font-weight:650; letter-spacing:.4px; font-style:normal; }
.ss-brand-sub { color:#9fb8ca; font-size:12px; letter-spacing:1.2px; }
.ss-side-label { color:#87a7bf; font-size:11px; margin:12px 10px 2px; letter-spacing:1px; }
.ss-side-instance { background:#1a3348; border:1px solid #2a4358; border-radius:5px; padding:10px 14px; }
.ss-side-instance .ss-side-label { margin:0 0 4px; }
.ss-side-instance strong { font-weight:550; font-size:14px; color:#eff6fc; }
.ss-side-instance small { color:#9bb2c6; font-size:11px; display:block; margin:2px 0 6px; }
.ss-side-instance span { color:#cae1ec; font-size:12px; }
.ss-footer { font-size:11px; color:#8da9c0; line-height:1.8; margin:16px 10px; }
.ss-footer span:first-child { color:#52d7bb; }

/* Layout */
.ss-pagehead { display:grid; grid-template-columns:1fr auto; align-items:center; gap:5px 12px; padding-bottom:16px; border-bottom:1px solid var(--ss-line); }
.ss-eyebrow { grid-column:1 / -1; color:var(--ss-accent); font-size:11px; font-weight:650; letter-spacing:1.6px; text-transform:uppercase; }
.ss-title { font-size:28px; color:var(--ss-ink); font-weight:680; line-height:1.35; }
.ss-subtitle { grid-column:1 / -1; font-size:14px; color:var(--ss-muted); line-height:1.6; }
.ss-head-meta { grid-column:2; grid-row:2; display:flex; flex-wrap:wrap; gap:.4rem; justify-content:end; }
.ss-chip {
  display: inline-flex; align-items: center; min-height: 23px; padding: 2px 8px;
  border: 1px solid var(--ss-line-strong); border-radius: 4px;
  background: #f9faf7; color: #40504a; font-size: 0.7rem; line-height: 1.2;
  font-weight: 500; white-space: nowrap;
}
.ss-chip.ok { border-color: #b6cfc7; background: var(--ss-accent-soft); color: #0d4c45; }
.ss-chip.warn { border-color: #dec4a8; background: var(--ss-amber-soft); color: #794718; }
.ss-chip.bad { border-color: #dfbdbb; background: var(--ss-danger-soft); color: #7c3534; }
.ss-chip.dark { background: var(--ss-accent); border-color: var(--ss-ink); color: #f4f7f4; }

/* KPI strip */
.ss-kpi-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(134px, 1fr));
  gap: 1px; background: var(--ss-line); border: 1px solid var(--ss-line);
  border-radius:5px; overflow:hidden;
}
.ss-kpi { background: var(--ss-panel); padding: 1rem 0.95rem; min-height: 93px; }
.ss-kpi-label { font-size: 12px; font-weight:500; color: #52697f; margin-bottom: 0.4rem; }
.ss-kpi-value { font-family: "IBM Plex Mono", "JetBrains Mono", "SFMono-Regular", monospace; font-size: 1.7rem; line-height: 1.05; font-weight: 650; color: var(--ss-ink); }
.ss-kpi-unit { font-family: "IBM Plex Sans", "Noto Sans SC", sans-serif; font-size: 0.68rem; color: #7a8882; margin-left: 0.25rem; font-weight: 400; }
.ss-kpi-caption { font-size: 0.68rem; color:#61788c; margin-top: 0.42rem; line-height: 1.35; }

/* Section labels */
.ss-section { display: flex; align-items: baseline; gap: 0.65rem; margin:.4rem 0 0; }
.ss-section-no { color: var(--ss-accent); font-family:monospace; font-size:12px; border-right:1px solid #b8c8d5; padding-right:10px; }
.ss-section-title { font-size: 0.94rem; font-weight: 650; letter-spacing: -0.01em; }
.ss-section-note { color: var(--ss-muted); font-size: 0.73rem; margin-left: auto; }

/* Notes and callouts */
.ss-note {
  border-left: 2px solid var(--ss-accent); background: #edf4f0; padding: 0.7rem 0.85rem;
  color: #344840; font-size: 0.82rem; line-height: 1.55; margin:0;
}
.ss-note.warn { border-color: var(--ss-amber); background: #f8efe4; color: #68451f; }
.ss-note.bad { border-color: var(--ss-danger); background: #f8eae8; color: #703634; }
.ss-note strong { font-weight: 650; }
.ss-empty {
  border: 1px dashed var(--ss-line-strong); padding: 2.25rem 1.5rem; text-align: center;
  color: var(--ss-muted); background: #fafbf8; margin: 1rem 0;
}
.ss-empty strong { display: block; color: var(--ss-ink); font-size: 1rem; margin-bottom: 0.4rem; }
.ss-mini-label { font-size: 0.66rem; text-transform: uppercase; letter-spacing: 0.1em; color: #77847e; margin: 0.2rem 0 0.5rem; }
.ss-code { font-family: "IBM Plex Mono", monospace; font-size: 0.78rem; }
.ss-rule { border-top: 1px solid var(--ss-line); margin: 1.1rem 0; }

/* Streamlit controls */
.stButton > button, .stDownloadButton > button {
  border-radius: 4px;
  border: 1px solid var(--ss-accent);
  background: var(--ss-accent);
  color: #f4f7f4;
  font-weight: 500;
  letter-spacing: 0.01em;
  min-height: 2.35rem;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color:#005247;
  background:#005247;
  color: #fff;
}
.stButton > button:focus:not(:active), .stDownloadButton > button:focus:not(:active) {
  border-color: var(--ss-accent);
  color: #fff;
}
.stButton > button[kind="secondary"] {
  background: #fff; color: var(--ss-ink); border-color: var(--ss-line-strong);
}
.stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"] > div,
.stMultiSelect div[data-baseweb="select"] > div, .stTextArea textarea {
  border-radius: 2px !important;
  background: #fff !important;
  border-color: var(--ss-line-strong) !important;
}
.stTabs [data-baseweb="tab-list"] { gap: 0.1rem; border-bottom: 1px solid var(--ss-line-strong); }
.stTabs [data-baseweb="tab"] {
  border-radius: 0; padding: 0.55rem 0.85rem; background: transparent;
  color: var(--ss-muted); font-size: 0.82rem;
}
.stTabs [aria-selected="true"] { color: var(--ss-ink) !important; border-bottom: 2px solid var(--ss-accent); }
.stDataFrame { border: 1px solid var(--ss-line); }
div[data-testid="stExpander"] { border: 1px solid var(--ss-line); border-radius: 0; background: #fbfcf9; }
div[data-testid="stExpander"] summary { font-size: 0.82rem; }
.stAlert { border-radius: 4px; }
.stCaption p { font-size: 0.74rem; color: #77857f; }
.stProgress > div > div > div { background-color: var(--ss-accent); }
section[data-testid="stSidebar"] .stButton > button {
  background: #1e322d; border-color: #354b45; color: #eaf2ee;
}
section[data-testid="stSidebar"] .stButton > button:hover { background: #29433c; border-color: #6e9087; }

/* Plot containers are flat so the data, not the chrome, carries the page. */
.js-plotly-plot .plotly .modebar { background: transparent !important; }
div[data-testid="stPlotlyChart"] { border-radius:5px; overflow:hidden; background: #fff; border: 1px solid var(--ss-line); }

@media (max-width: 1250px) and (min-width:761px) {
  .ss-kpi-grid { grid-template-columns: repeat(3, 1fr); }
  .block-container { padding-left:1.3rem; padding-right:1.3rem; }
  .ss-head-meta { grid-column:1 / -1; grid-row:auto; justify-content:start; }
}
@media (max-width: 760px) {
  .block-container { padding: 3.2rem 0.8rem 2rem; }
  .ss-title { font-size: 1.55rem; }
  .ss-kpi-value { font-size: 1.3rem; }
  .ss-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .ss-pagehead { display:flex; align-items:start; flex-direction:column; }
  .ss-head-meta { gap: 0.3rem; justify-content:start; }
}
</style>
"""


# Order mirrors NAVIGATION. SVG masks keep icon strokes aligned with the selected row.
_PATHS = (
    "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    "M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6M9 16h3",
    "M3 5h18v14H3zM7 9h10v6H7zM7 21h10",
    "M3 4h6v6H3zM15 14h6v6h-6zM9 7h9v4M6 10v7h6",
    "M3 6h11M18 6h3M3 12h3M10 12h11M3 18h9M16 18h5M14 4h4v4h-4zM6 10h4v4H6zM12 16h4v4h-4z",
    "M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M10 8l6 4-6 4z",
    "M3 3v18h18M7 6h7M10 11h9M7 16h4",
    "M4 21V11h3v10zM11 21V3h3v18zM18 21V7h3v14z",
    "M2 12h5l3-9 4 18 3-9h5",
    "M4 8V3h16v5M4 16v5h16v-5M3 12h18m-4-4 4 4-4 4",
    "M12 6C9 4 6 4 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14",
)


def inject_css() -> None:
    icons = []
    for i, path in enumerate(_PATHS, start=1):
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
            f'stroke="black" stroke-width="1.8" stroke-linejoin="round"><path d="{path}"/></svg>'
        )
        uri = base64.b64encode(svg.encode()).decode("ascii")
        icons.append(
            f'#stSidebar [data-testid="stRadioGroup"] > div:nth-child({i})'
            f'{{--icon:url("data:image/svg+xml;base64,{uri}")}}'
        )
    st.markdown(CSS.replace("</style>", "".join(icons) + "</style>"), unsafe_allow_html=True)


def logo_data_uri() -> str:
    candidates = [
        Path(__file__).parent / "assets" / "logo.svg",
        Path(__file__).resolve().parents[2] / "assets" / "logo.svg",
    ]
    path = next((candidate for candidate in candidates if candidate.exists()), candidates[0])
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
