"""Natural, tactile 3D styling and smooth CSS animations for the Streamlit app."""

from __future__ import annotations

import streamlit as st

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

:root {
    --bg-canvas: #F6F4EE;
    --bg-surface: #FFFFFF;
    --bg-surface-soft: #FBF9F5;
    --ink-primary: #18221E;
    --ink-secondary: #52605A;
    --brand-emerald: #1B6B52;
    --brand-emerald-dark: #134E3C;
    --brand-sage: #E5EFEA;
    --brand-terracotta: #C96D3B;
    --brand-amber-soft: #FDF3EC;
    --border-hairline: rgba(24, 34, 30, 0.09);
    --shadow-3d-sm: 0 4px 12px rgba(24, 34, 30, 0.05), 0 1px 2px rgba(24, 34, 30, 0.04);
    --shadow-3d-md: 0 14px 32px rgba(24, 34, 30, 0.08), 0 4px 10px rgba(24, 34, 30, 0.04);
    --shadow-3d-hover: 0 20px 42px rgba(27, 107, 82, 0.14), 0 6px 14px rgba(24, 34, 30, 0.06);
}

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    color: var(--ink-primary);
}

.stApp {
    background:
        radial-gradient(circle at 12% 8%, rgba(27, 107, 82, 0.06) 0%, transparent 38%),
        radial-gradient(circle at 88% 14%, rgba(201, 109, 59, 0.06) 0%, transparent 35%),
        var(--bg-canvas);
}

.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 3rem !important;
    max-width: 1260px !important;
}

h1, h2, h3 {
    font-family: 'Fraunces', Georgia, serif !important;
    letter-spacing: -0.02em;
    color: var(--ink-primary) !important;
}

/* Sidebar craft */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #FBF9F5 0%, #F2EFE7 100%) !important;
    border-right: 1px solid var(--border-hairline);
}

/* Natural 3D Surface Containers */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background: var(--bg-surface);
    border: 1px solid var(--border-hairline) !important;
    border-radius: 18px !important;
    box-shadow: var(--shadow-3d-sm);
    transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.28s cubic-bezier(0.22, 1, 0.36, 1);
}

div[data-testid="stVerticalBlockBorderWrapper"]:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-3d-md);
}

/* Tactile 3D Metric Tiles */
div[data-testid="stMetric"] {
    background: linear-gradient(180deg, #FFFFFF 0%, #FAF8F3 100%);
    border: 1px solid var(--border-hairline);
    border-radius: 16px;
    padding: 0.9rem 1.05rem;
    box-shadow: var(--shadow-3d-sm), inset 0 1px 0 rgba(255, 255, 255, 0.9);
    transition: transform 0.25s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.25s ease;
    animation: fadeSlideUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
}

div[data-testid="stMetric"]:hover {
    transform: translateY(-3px) scale(1.01);
    box-shadow: var(--shadow-3d-hover);
}

/* Polished Tactile Tabs */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.5rem;
    background: rgba(255, 255, 255, 0.72);
    backdrop-filter: blur(8px);
    padding: 0.45rem;
    border-radius: 16px;
    border: 1px solid var(--border-hairline);
    box-shadow: var(--shadow-3d-sm);
}

.stTabs [data-baseweb="tab"] {
    border-radius: 12px !important;
    padding: 0.55rem 1.15rem !important;
    font-weight: 600 !important;
    color: var(--ink-secondary) !important;
    transition: all 0.22s ease !important;
}

.stTabs [aria-selected="true"] {
    background: linear-gradient(135deg, var(--brand-emerald) 0%, var(--brand-emerald-dark) 100%) !important;
    color: #FFFFFF !important;
    box-shadow: 0 6px 16px rgba(27, 107, 82, 0.24) !important;
}

.stTabs [data-baseweb="tab-highlight"] {
    display: none !important;
}

/* 3D Tactile Buttons */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #1F7A5D 0%, #14533F 100%) !important;
    color: #FFFFFF !important;
    border: none !important;
    border-radius: 14px !important;
    padding: 0.65rem 1.3rem !important;
    font-weight: 600 !important;
    box-shadow: 0 8px 20px rgba(27, 107, 82, 0.26), inset 0 1px 0 rgba(255, 255, 255, 0.22) !important;
    transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease !important;
}

.stButton > button[kind="primary"]:hover {
    transform: translateY(-2px);
    box-shadow: 0 12px 26px rgba(27, 107, 82, 0.34), inset 0 1px 0 rgba(255, 255, 255, 0.28) !important;
}

.stButton > button[kind="secondary"], .stDownloadButton > button {
    background: #FFFFFF !important;
    color: var(--ink-primary) !important;
    border: 1px solid var(--border-hairline) !important;
    border-radius: 12px !important;
    font-weight: 600 !important;
    box-shadow: var(--shadow-3d-sm) !important;
    transition: transform 0.2s ease, box-shadow 0.2s ease !important;
}

.stButton > button[kind="secondary"]:hover, .stDownloadButton > button:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-3d-md) !important;
    border-color: rgba(27, 107, 82, 0.35) !important;
}

/* Inputs & File Uploader */
.stTextInput input, .stTextArea textarea, .stNumberInput input, div[data-baseweb="select"] > div {
    border-radius: 12px !important;
    border-color: rgba(24, 34, 30, 0.14) !important;
    background-color: #FCFBF8 !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}

.stTextInput input:focus, .stTextArea textarea:focus {
    border-color: var(--brand-emerald) !important;
    box-shadow: 0 0 0 3px rgba(27, 107, 82, 0.12) !important;
}

section[data-testid="stFileUploaderDropzone"] {
    background: linear-gradient(180deg, #FBF9F5 0%, #F2EFE7 100%) !important;
    border: 1.5px dashed rgba(27, 107, 82, 0.38) !important;
    border-radius: 16px !important;
    transition: transform 0.22s ease, border-color 0.22s ease;
}

section[data-testid="stFileUploaderDropzone"]:hover {
    border-color: var(--brand-emerald) !important;
    transform: translateY(-1px);
}

/* Natural Skill Pills & Editorial Cards */
.skill-pill {
    display: inline-block;
    padding: 0.28rem 0.72rem;
    margin: 0.2rem 0.28rem 0.2rem 0;
    border-radius: 999px;
    font-size: 0.82rem;
    font-weight: 600;
    box-shadow: 0 2px 6px rgba(24, 34, 30, 0.05);
    animation: fadeSlideUp 0.35s ease both;
}

.skill-pill-match {
    background: #E4F2EC;
    color: #14533F;
    border: 1px solid rgba(27, 107, 82, 0.2);
}

.skill-pill-miss {
    background: #FDF1EA;
    color: #9A4A22;
    border: 1px solid rgba(201, 109, 59, 0.25);
}

.editorial-card {
    background: #FFFFFF;
    border: 1px solid var(--border-hairline);
    border-radius: 18px;
    padding: 1.15rem 1.25rem;
    box-shadow: var(--shadow-3d-sm);
    margin-bottom: 0.9rem;
    animation: fadeSlideUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
}

.citation-card {
    background: #FCFBF8;
    border: 1px solid var(--border-hairline);
    border-left: 4px solid var(--brand-emerald);
    border-radius: 14px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.65rem;
    box-shadow: var(--shadow-3d-sm);
    transition: transform 0.22s ease, box-shadow 0.22s ease;
}

.citation-card:hover {
    transform: translateX(3px);
    box-shadow: var(--shadow-3d-md);
}

@keyframes fadeSlideUp {
    from {
        opacity: 0;
        transform: translateY(10px);
    }
    to {
        opacity: 1;
        transform: translateY(0);
    }
}
</style>
"""


def inject_custom_styles() -> None:
    """Inject natural 3D styling and smooth animations into the Streamlit page."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
