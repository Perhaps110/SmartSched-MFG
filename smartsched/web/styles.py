"""A compact, industrial CSS layer for the Streamlit application."""

from __future__ import annotations

import base64
from pathlib import Path

import streamlit as st

CSS = """
<style>
:root {
  --ss-ink: #17211f;
  --ss-muted: #65736e;
  --ss-paper: #f4f5f1;
  --ss-panel: #ffffff;
  --ss-line: #dce2db;
  --ss-line-strong: #bcc8c0;
  --ss-accent: #0f5e56;
  --ss-accent-soft: #e3efeb;
  --ss-amber: #a8662a;
  --ss-amber-soft: #f6ebdf;
  --ss-danger: #9d4e4b;
  --ss-danger-soft: #f6e5e3;
}

html, body, [class*="css"] {
  font-family: "IBM Plex Sans", "Noto Sans SC", "PingFang SC", "Microsoft YaHei", sans-serif;
}

.stApp { background: var(--ss-paper); color: var(--ss-ink); }

.block-container {
  max-width: 1500px;
  padding-top: 1.5rem;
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

header[data-testid="stHeader"] { background: rgba(244,245,241,0.86); }
#MainMenu, footer, .stDeployButton, [data-testid="stBaseButton-header"] { display: none !important; }

/* Sidebar */
section[data-testid="stSidebar"] {
  background: #12201d;
  border-right: 1px solid #24332f;
}
section[data-testid="stSidebar"] * { color: #dce5e1; }
section[data-testid="stSidebar"] .stMarkdown p { color: #aebcb7; }
section[data-testid="stSidebar"] hr { border-color: #2a3a35; }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
  padding: 0.37rem 0.55rem;
  margin: 0.12rem 0;
  border-left: 2px solid transparent;
  border-radius: 0;
  transition: background 160ms ease, border-color 160ms ease;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover { background: #1b2b27; }
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
  background: #1a2d29;
  border-left-color: #d39a56;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {
  font-size: 0.86rem;
  font-weight: 500;
  color: #e7efeb;
}
section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] { padding-bottom: 0; }
section[data-testid="stSidebar"] .stCaption p { color: #91a39d; }
.ss-brand { display: flex; gap: 0.75rem; align-items: center; padding: 0.25rem 0 0.85rem; }
.ss-brand img { width: 42px; height: 42px; display: block; }
.ss-brand-name { font-size: 1.08rem; letter-spacing: 0.11em; font-weight: 650; color: #f3f7f4; line-height: 1.15; }
.ss-brand-sub { margin-top: 4px; font-size: 0.68rem; letter-spacing: 0.045em; color: #9eb1aa; line-height: 1.4; }
.ss-side-label { font-size: 10px; letter-spacing: 0.16em; color: #7f978f; text-transform: uppercase; margin: 0.9rem 0 0.2rem; }
.ss-side-instance {
  margin-top: 0.7rem; border-top: 1px solid #2a3a35; padding-top: 0.75rem;
  font-size: 0.72rem; line-height: 1.5; color: #c4d3ce;
}
.ss-side-instance strong { color: #f0f5f2; font-weight: 550; }
.ss-side-instance span { color: #849b94; }

/* Page header */
.ss-pagehead { border-bottom: 1px solid var(--ss-line-strong); padding: 0.15rem 0 1.05rem; margin-bottom: 1.3rem; }
.ss-eyebrow { color: var(--ss-accent); font-size: 0.68rem; font-weight: 650; letter-spacing: 0.15em; text-transform: uppercase; margin-bottom: 0.4rem; }
.ss-title { font-size: 2rem; line-height: 1.18; font-weight: 650; letter-spacing: -0.035em; color: var(--ss-ink); margin: 0; }
.ss-subtitle { margin-top: 0.55rem; max-width: 950px; font-size: 0.92rem; line-height: 1.6; color: var(--ss-muted); }
.ss-head-meta { margin-top: 0.8rem; display: flex; flex-wrap: wrap; gap: 0.4rem; align-items: center; }

.ss-chip {
  display: inline-flex; align-items: center; min-height: 23px; padding: 2px 8px;
  border: 1px solid var(--ss-line-strong); border-radius: 2px;
  background: #f9faf7; color: #40504a; font-size: 0.7rem; line-height: 1.2;
  font-weight: 500; white-space: nowrap;
}
.ss-chip.ok { border-color: #b6cfc7; background: var(--ss-accent-soft); color: #0d4c45; }
.ss-chip.warn { border-color: #dec4a8; background: var(--ss-amber-soft); color: #794718; }
.ss-chip.bad { border-color: #dfbdbb; background: var(--ss-danger-soft); color: #7c3534; }
.ss-chip.dark { background: var(--ss-ink); border-color: var(--ss-ink); color: #f4f7f4; }

/* KPI strip */
.ss-kpi-grid {
  display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 1px; background: var(--ss-line); border: 1px solid var(--ss-line);
  margin: 0.35rem 0 1.35rem;
}
.ss-kpi { background: var(--ss-panel); padding: 0.88rem 1rem 0.82rem; min-height: 93px; }
.ss-kpi-label { font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.075em; color: #73807b; margin-bottom: 0.4rem; }
.ss-kpi-value { font-family: "IBM Plex Mono", "JetBrains Mono", "SFMono-Regular", monospace; font-size: 1.55rem; line-height: 1.05; font-weight: 560; color: var(--ss-ink); }
.ss-kpi-unit { font-family: "IBM Plex Sans", "Noto Sans SC", sans-serif; font-size: 0.68rem; color: #7a8882; margin-left: 0.25rem; font-weight: 400; }
.ss-kpi-caption { font-size: 0.68rem; color: #82908a; margin-top: 0.42rem; line-height: 1.35; }

/* Section labels */
.ss-section { display: flex; align-items: baseline; gap: 0.65rem; margin: 1.4rem 0 0.55rem; padding-bottom: 0.45rem; border-bottom: 1px solid var(--ss-line); }
.ss-section-no { color: var(--ss-accent); font-family: "IBM Plex Mono", monospace; font-size: 0.68rem; }
.ss-section-title { font-size: 0.94rem; font-weight: 650; letter-spacing: -0.01em; }
.ss-section-note { color: var(--ss-muted); font-size: 0.73rem; margin-left: auto; }

/* Notes and callouts */
.ss-note {
  border-left: 2px solid var(--ss-accent); background: #edf4f0; padding: 0.7rem 0.85rem;
  color: #344840; font-size: 0.82rem; line-height: 1.55; margin: 0.65rem 0;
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
  border-radius: 2px;
  border: 1px solid var(--ss-ink);
  background: var(--ss-ink);
  color: #f4f7f4;
  font-weight: 500;
  letter-spacing: 0.01em;
  min-height: 2.35rem;
}
.stButton > button:hover, .stDownloadButton > button:hover {
  border-color: var(--ss-accent);
  background: var(--ss-accent);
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
.stAlert { border-radius: 2px; }
.stCaption p { font-size: 0.74rem; color: #77857f; }
.stProgress > div > div > div { background-color: var(--ss-accent); }
section[data-testid="stSidebar"] .stButton > button {
  background: #1e322d; border-color: #354b45; color: #eaf2ee;
}
section[data-testid="stSidebar"] .stButton > button:hover { background: #29433c; border-color: #6e9087; }

/* Plot containers are flat so the data, not the chrome, carries the page. */
.js-plotly-plot .plotly .modebar { background: transparent !important; }
div[data-testid="stPlotlyChart"] { background: #fff; border: 1px solid var(--ss-line); }

@media (max-width: 760px) {
  .block-container { padding: 1rem 0.8rem 2rem; }
  .ss-title { font-size: 1.55rem; }
  .ss-kpi-value { font-size: 1.3rem; }
  .ss-kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .ss-head-meta { gap: 0.3rem; }
}
</style>
"""


def inject_css() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def logo_data_uri() -> str:
    candidates = [
        Path(__file__).parent / "assets" / "logo.svg",
        Path(__file__).resolve().parents[2] / "assets" / "logo.svg",
    ]
    path = next((candidate for candidate in candidates if candidate.exists()), candidates[0])
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/svg+xml;base64,{encoded}"
