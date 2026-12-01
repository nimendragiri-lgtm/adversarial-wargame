"""Adversarial Wargame & Competitive Intelligence War-Room (Streamlit UI)."""

from __future__ import annotations

import html as _html
import os
import re
from urllib.parse import urlparse

import plotly.graph_objects as go
import streamlit as st

from agents import (
    build_competitor_xray,
    generate_final_battlecard,
    run_ai_twin_turn,
)
from mock_data import (
    get_mock_battlecard,
    get_mock_raw_signals,
    get_mock_wargame_turn,
    get_mock_xray,
)
from schemas import Battlecard, CompetitorXRay, WargameTurn
from scraper_engine import (
    fetch_all_competitor_signals,
    fetch_live_market_news,
)

_e = _html.escape


def _quote_text(q: str) -> str:
    return (q or "").strip().strip('"\u201c\u201d').strip()


def _src_html(pp) -> str:
    url = getattr(pp, "source_url", "") or ""
    if not url.startswith("http"):
        return ""
    host = urlparse(url).netloc.removeprefix("www.")
    return f' &mdash; <a href="{_e(url)}" target="_blank" rel="noopener">{_e(host)}</a>'


def _news_query(company: str, move: str) -> str:
    """Short, search-friendly query: company + up to 3 meaningful words from the move."""
    stop = {"launch", "offer", "with", "that", "this", "their", "from", "your", "free", "ship", "targeting", "customers", "users", "tier"}
    words = [w for w in re.findall(r"[A-Za-z]{5,}", move) if w.lower() not in stop][:3]
    return f"{company} {' '.join(words)}".strip()


# ---------------------------------------------------------------------------
# Page Configuration & War-Room Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Competitor Intel in 60 Seconds | Adversarial Wargame",
    page_icon="⚔️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Sync Streamlit Cloud secrets (st.secrets) into os.environ when configured
try:
    for _secret_key in ("SCRAPINGDOG_API_KEY", "GROQ_API_KEY", "GROQ_MODEL", "CACHE_DB_PATH", "CACHE_DISABLED"):
        if not os.getenv(_secret_key) and _secret_key in st.secrets:
            os.environ[_secret_key] = str(st.secrets[_secret_key])
except Exception:
    pass

WAR_ROOM_CSS = """
<style>
    /* Global Soft Rose / Light Pink Palette */
    .stApp {
        background-color: #FFF5F7;
        color: #1E293B;
    }
    section[data-testid="stSidebar"] {
        background-color: #FFE4E6;
        border-right: 1px solid #FECDD3;
    }
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] span {
        color: #1E293B !important;
    }
    h1, h2, h3, h4, h5, h6 {
        color: #1E293B !important;
        letter-spacing: -0.01em;
    }
    p, span, label {
        color: #1E293B;
    }
    .stCaption, caption {
        color: #475569 !important;
    }

    /* Inputs & Form Controls */
    .stTextInput input, .stTextArea textarea {
        background-color: #FFFFFF !important;
        color: #1E293B !important;
        border: 1px solid #FECDD3 !important;
        border-radius: 6px !important;
    }
    .stTextInput input:focus, .stTextArea textarea:focus {
        border-color: #E11D48 !important;
        box-shadow: 0 0 0 1px #E11D48 !important;
    }

    /* Buttons */
    button[kind="primary"], .stButton > button[kind="primary"], div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
        background-color: #E11D48 !important;
        color: #FFFFFF !important;
        border: 1px solid #BE123C !important;
        font-weight: 600 !important;
    }
    button[kind="primary"]:hover, .stButton > button[kind="primary"]:hover {
        background-color: #BE123C !important;
        color: #FFFFFF !important;
    }
    button[kind="secondary"], .stButton > button[kind="secondary"], div[data-testid="stFormSubmitButton"] > button[kind="secondary"] {
        background-color: #FFFFFF !important;
        color: #1E293B !important;
        border: 1px solid #FECDD3 !important;
        font-weight: 500 !important;
    }
    button[kind="secondary"]:hover, .stButton > button[kind="secondary"]:hover {
        background-color: #FFF1F2 !important;
        color: #E11D48 !important;
        border-color: #E11D48 !important;
    }

    /* Tabs */
    button[data-baseweb="tab"] {
        color: #475569 !important;
        font-weight: 600 !important;
        font-size: 0.95rem !important;
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        color: #E11D48 !important;
        font-weight: 700 !important;
        border-bottom-color: #E11D48 !important;
    }
    div[data-baseweb="tab-highlight"] {
        background-color: #E11D48 !important;
    }
    div[data-baseweb="tab-border"] {
        background-color: #FECDD3 !important;
    }

    /* Expanders */
    div[data-testid="stExpander"] {
        background-color: #FFFFFF !important;
        border: 1px solid #FECDD3 !important;
        border-radius: 8px !important;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.04) !important;
    }
    div[data-testid="stExpander"] summary {
        color: #1E293B !important;
        font-weight: 600 !important;
    }
    div[data-testid="stExpander"] summary:hover {
        color: #E11D48 !important;
    }

    /* Hero Header Banner */
    .hero-header {
        background: linear-gradient(135deg, #FFFFFF 0%, #FFF1F2 100%);
        border: 1px solid #FECDD3;
        border-left: 5px solid #E11D48;
        border-radius: 10px;
        padding: 1.15rem 1.45rem;
        margin-bottom: 1rem;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.06);
    }
    .hero-title {
        font-size: 1.65rem;
        font-weight: 800;
        color: #1E293B;
        margin: 0;
        letter-spacing: -0.02em;
    }
    .hero-subtitle {
        font-size: 0.95rem;
        color: #475569;
        margin-top: 0.3rem;
        font-weight: 500;
    }

    /* Problem & Solution Boxes */
    .problem-box {
        background-color: #FFF1F2;
        border: 1px solid #FECDD3;
        border-left: 4px solid #E11D48;
        border-radius: 8px;
        padding: 0.95rem 1.15rem;
        height: 100%;
        color: #1E293B;
        box-shadow: 0 1px 2px rgba(225, 29, 72, 0.04);
    }
    .solution-box {
        background-color: #F0FDF4;
        border: 1px solid #BBF7D0;
        border-left: 4px solid #10B981;
        border-radius: 8px;
        padding: 0.95rem 1.15rem;
        height: 100%;
        color: #1E293B;
        box-shadow: 0 1px 2px rgba(16, 185, 129, 0.04);
    }
    .banner-title {
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        margin-bottom: 0.35rem;
    }

    /* 4-Step How It Works Strip */
    .how-strip {
        background-color: #FFFFFF;
        border: 1px solid #FECDD3;
        border-radius: 10px;
        padding: 0.85rem 1.1rem;
        margin-top: 0.85rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.04);
    }
    .step-pill {
        background-color: #FFF1F2;
        border: 1px solid #FECDD3;
        border-radius: 6px;
        padding: 0.5rem 0.65rem;
        font-size: 0.82rem;
        font-weight: 600;
        color: #1E293B;
        text-align: center;
    }
    .step-num {
        color: #E11D48;
        font-weight: 800;
        margin-right: 0.25rem;
    }

    /* 4-Card Scrapingdog Pipeline Status Row */
    .pipe-card {
        background-color: #FFFFFF;
        border: 1px solid #FECDD3;
        border-radius: 8px;
        padding: 0.85rem 1rem;
        height: 100%;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.04);
        display: flex;
        flex-direction: column;
        justify-content: space-between;
    }
    .pipe-endpoint {
        font-family: monospace;
        font-size: 0.74rem;
        font-weight: 700;
        color: #E11D48;
        background-color: #FFF1F2;
        padding: 0.15rem 0.4rem;
        border-radius: 4px;
        border: 1px solid #FECDD3;
        display: inline-block;
        margin-bottom: 0.35rem;
    }
    .pipe-title {
        font-size: 0.9rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    .pipe-desc {
        font-size: 0.78rem;
        color: #475569;
        margin-bottom: 0.5rem;
        line-height: 1.35;
    }
    .pipe-status {
        font-size: 0.8rem;
        font-weight: 600;
        color: #E11D48;
        border-top: 1px dashed #FECDD3;
        padding-top: 0.4rem;
    }

    /* Metric Cards */
    .metric-card {
        background-color: #FFFFFF;
        border: 1px solid #FECDD3;
        border-radius: 10px;
        padding: 1rem 1.15rem;
        height: 100%;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.05), 0 1px 2px rgba(0, 0, 0, 0.03);
    }
    .metric-label {
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #475569;
        margin-bottom: 0.35rem;
        font-weight: 600;
    }
    .metric-value {
        font-size: 1.65rem;
        font-weight: 700;
        color: #1E293B;
        line-height: 1.2;
    }
    .metric-sub {
        font-size: 0.8rem;
        color: #E11D48;
        margin-top: 0.25rem;
        font-weight: 500;
    }

    /* Pain Point Cards */
    .pain-card {
        background-color: #FFFFFF;
        border: 1px solid #FECDD3;
        border-top: 3px solid #F59E0B;
        border-radius: 8px;
        padding: 1rem 1.15rem;
        margin-bottom: 0.85rem;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
    }
    .pain-cat {
        font-size: 0.78rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #B45309;
        margin-bottom: 0.35rem;
    }
    .pain-summary {
        font-size: 0.92rem;
        color: #1E293B;
        margin-bottom: 0.6rem;
    }
    .pain-quote {
        background-color: #FEF3C7;
        border-left: 3px solid #F59E0B;
        padding: 0.55rem 0.8rem;
        font-size: 0.84rem;
        font-style: italic;
        color: #1E293B;
        border-radius: 0 6px 6px 0;
    }

    /* Red Alert Vulnerability Boxes */
    .vuln-alert {
        background-color: #FFF1F2;
        border: 1px solid #FECDD3;
        border-left: 4px solid #E11D48;
        border-radius: 8px;
        padding: 0.85rem 1rem;
        margin-bottom: 0.65rem;
        color: #1E293B;
        font-size: 0.92rem;
        box-shadow: 0 1px 2px rgba(225, 29, 72, 0.04);
    }
    .vuln-tag {
        font-size: 0.72rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #E11D48;
        margin-bottom: 0.2rem;
    }

    /* Tactical Info Cards */
    .tactical-card {
        background-color: #FFFFFF;
        border: 1px solid #FECDD3;
        border-radius: 8px;
        padding: 0.95rem 1.1rem;
        margin-bottom: 0.75rem;
        color: #1E293B;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.04);
    }

    /* Threat Level Badges */
    .threat-badge {
        display: inline-block;
        padding: 0.25rem 0.7rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 700;
        letter-spacing: 0.06em;
        text-transform: uppercase;
    }
    .threat-low {
        background-color: #ECFDF5;
        color: #047857;
        border: 1px solid #A7F3D0;
    }
    .threat-med {
        background-color: #FEF3C7;
        color: #B45309;
        border: 1px solid #FDE68A;
    }
    .threat-high {
        background-color: #FFF1F2;
        color: #E11D48;
        border: 1px solid #FECDD3;
    }

    /* 48-Hour Counter-Move Box */
    .counter-move-box {
        background-color: #FAF5FF;
        border: 1px solid #E9D5FF;
        border-left: 4px solid #9333EA;
        border-radius: 8px;
        padding: 0.9rem 1.05rem;
        margin-top: 0.65rem;
        color: #1E293B;
        box-shadow: 0 1px 2px rgba(147, 51, 234, 0.04);
    }

    /* Why This Score Card */
    .why-score-card {
        background-color: #FFFFFF;
        border: 1px solid #FECDD3;
        border-left: 4px solid #E11D48;
        border-radius: 8px;
        padding: 0.95rem 1.15rem;
        margin-top: 0.65rem;
        margin-bottom: 0.85rem;
        color: #1E293B;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.04);
    }

    /* Notice / Empty State Card */
    .empty-card {
        background-color: #FFFBEB;
        border: 1px solid #FDE68A;
        border-left: 4px solid #F59E0B;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        color: #92400E;
        font-size: 0.92rem;
        font-weight: 500;
        margin-bottom: 0.85rem;
    }

    /* Battlecard Hook Box */
    .hook-box {
        background: linear-gradient(135deg, #F0FDF4 0%, #FFFFFF 100%);
        border: 1px solid #BBF7D0;
        border-left: 4px solid #10B981;
        border-radius: 10px;
        padding: 1.1rem 1.25rem;
        color: #1E293B;
        font-size: 1.02rem;
        font-weight: 500;
        box-shadow: 0 1px 3px rgba(16, 185, 129, 0.08);
    }

    /* Code blocks */
    div[data-testid="stCodeBlock"] {
        background-color: #FFF1F2 !important;
        border: 1px solid #FECDD3 !important;
    }
    div[data-testid="stCodeBlock"] pre,
    div[data-testid="stCodeBlock"] code {
        color: #1E293B !important;
        white-space: pre-wrap !important;
        word-break: break-word !important;
    }
</style>
"""
st.markdown(WAR_ROOM_CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Session State Initialization
# ---------------------------------------------------------------------------
def _init_state() -> None:
    defaults: dict = {
        "xray": None,
        "raw_signals": {},
        "wargame_history": [],
        "battlecard": None,
        "company_name": "",
        "target_domain": "",
        "active_company": "",
        "active_domain": "",
        "demo_mode": False,
        "pipeline_error": "",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()


# ---------------------------------------------------------------------------
# Backend Dispatch Helpers (Demo Cache vs. Live Pipeline)
# ---------------------------------------------------------------------------
def run_competitor_analysis(company_name: str, domain: str, use_demo: bool,
                            force_refresh: bool = False, ticker: str = "") -> CompetitorXRay | None:
    """Live pipeline. Mock data is used ONLY when demo mode is explicitly switched on."""
    st.session_state["pipeline_error"] = ""
    st.session_state["demo_mode"] = bool(use_demo)
    if use_demo:
        st.session_state["raw_signals"] = get_mock_raw_signals(company_name=company_name, domain=domain)
        return get_mock_xray(company_name=company_name, domain=domain)
    try:
        raw = fetch_all_competitor_signals(domain=domain, company_name=company_name,
                                           force_refresh=force_refresh, ticker_override=ticker)
        st.session_state["raw_signals"] = raw
        return build_competitor_xray(raw)
    except Exception as exc:
        st.session_state["pipeline_error"] = f"Live pipeline failed: {exc}"
        st.error(st.session_state["pipeline_error"])
        return None


def execute_wargame_move(xray: CompetitorXRay, history: list[WargameTurn], user_move: str,
                         use_demo: bool) -> WargameTurn | None:
    turn_num = len(history) + 1
    if use_demo:
        return get_mock_wargame_turn(turn_number=turn_num, user_move=user_move)
    try:
        news = fetch_live_market_news(_news_query(xray.company_name, user_move))
        if len(news) < 3:  # query too narrow -> widen to company-level headlines
            seen = {n["title"] for n in news}
            news += [n for n in fetch_live_market_news(xray.company_name) if n["title"] not in seen]
        if not news:  # fall back to headlines already scraped for this company
            news = (st.session_state.get("raw_signals", {}) or {}).get("news", []) or []
        return run_ai_twin_turn(xray=xray, history=history, user_move=user_move, live_news=news)
    except Exception as exc:
        st.error(f"AI Twin turn failed: {exc}")
        return None


def build_battlecard(xray: CompetitorXRay, history: list[WargameTurn], use_demo: bool) -> Battlecard | None:
    if use_demo:
        return get_mock_battlecard(xray=xray, history=history)
    try:
        return generate_final_battlecard(xray=xray, history=history)
    except Exception as exc:
        st.error(f"Battlecard generation failed: {exc}")
        return None


def battlecard_to_markdown(xray: CompetitorXRay, card: Battlecard) -> str:
    """Format a Battlecard as a downloadable Markdown report."""
    blind_spots_md = "\n".join(f"- {item}" for item in card.exploitable_blind_spots)
    headlines_md = "\n".join(f"- `{h}`" for h in card.counter_ad_headlines)
    steps_md = "\n".join(f"{idx}. {step}" for idx, step in enumerate(card.immediate_next_steps, 1))

    return (
        f"# Winning Battlecard: {xray.company_name} ({xray.domain})\n\n"
        f"**Win Probability:** {card.win_probability}%\n\n"
        f"## Executive Verdict\n{card.executive_verdict}\n\n"
        f"## Exploitable Blind Spots\n{blind_spots_md}\n\n"
        f"## Counter-Ad Headlines\n{headlines_md}\n\n"
        f"## Landing Page Hook\n> {card.landing_page_hook}\n\n"
        f"## Immediate Next Steps\n{steps_md}\n"
    )


# ---------------------------------------------------------------------------
# Sidebar Controls
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("### ⚔️ Target Controls")
    st.caption("⚡ Model: **Groq (Llama 3.3 70B)**")
    company_input = st.text_input("Company Name", value=st.session_state["company_name"], placeholder="e.g. Swiggy")
    domain_input = st.text_input("Target Domain", value=st.session_state["target_domain"], placeholder="e.g. swiggy.com")

    analyze_clicked = st.button(
        "🔍 Analyze Competitor",
        type="primary",
        use_container_width=True,
    )

    has_live_keys = bool(os.getenv("SCRAPINGDOG_API_KEY")) and bool(os.getenv("GROQ_API_KEY"))
    use_demo_cache = st.toggle(
        "Demo mode (static sample data)",
        value=not has_live_keys,
        help="Uses bundled sample data. Nothing is fetched live. Turn OFF for real, current intelligence.",
    )
    force_refresh = st.toggle(
        "Force fresh data (bypass cache)",
        value=False,
        help="Ignore cached API responses for this run. Costs Scrapingdog credits.",
    )
    ticker_override = st.text_input(
        "Ticker override (optional)",
        placeholder="e.g. SWIGGY.NS, GOOGL",
        help="Only needed if the listing is not auto-detected (Yahoo Finance symbol).",
    )
    if use_demo_cache:
        st.warning("DEMO MODE: static sample data, not live intelligence.")
    elif not has_live_keys:
        st.error("SCRAPINGDOG_API_KEY and/or GROQ_API_KEY missing from .env or Streamlit Secrets")

    st.divider()
    active_target_co = st.session_state.get("active_company") or (st.session_state["xray"].company_name if st.session_state.get("xray") else company_input)
    active_target_dom = st.session_state.get("active_domain") or (st.session_state["xray"].domain if st.session_state.get("xray") else domain_input)
    st.caption(
        f"Active Target: **{active_target_co}** "
        f"(`{active_target_dom}`)"
    )


if analyze_clicked:
    clean_company = company_input.strip()
    clean_domain = domain_input.strip()
    if not clean_company or not clean_domain:
        st.sidebar.error("Enter both a company name and a domain.")
    else:
        st.session_state["company_name"] = clean_company
        st.session_state["target_domain"] = clean_domain
        st.session_state["active_company"] = clean_company
        st.session_state["active_domain"] = clean_domain
        st.session_state["xray"] = None
        st.session_state["raw_signals"] = {}
        st.session_state["wargame_history"] = []
        st.session_state["battlecard"] = None

        with st.spinner(f"Running live Competitor X-Ray for {clean_company}..."):
            result = run_competitor_analysis(clean_company, clean_domain, use_demo_cache,
                                             force_refresh=force_refresh, ticker=ticker_override.strip())
        if result is not None:
            st.session_state["xray"] = result
            st.rerun()


# ---------------------------------------------------------------------------
# 1. Plain Hero Title & Subtitle
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="hero-header">
        <div class="hero-title">Competitor Intel in 60 Seconds</div>
        <div class="hero-subtitle">Adversarial Wargame & Live OSINT Engine • Powered by Groq (Llama 3.3 70B)</div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 2. Problem & Solution Banner
# ---------------------------------------------------------------------------
p_col, s_col = st.columns(2)
with p_col:
    st.markdown(
        """
        <div class="problem-box">
            <div class="banner-title" style="color:#BE123C;">🚨 Problem</div>
            Founders launch pricing and product moves blind—manual research takes days and only shows yesterday's news.
        </div>
        """,
        unsafe_allow_html=True,
    )
with s_col:
    st.markdown(
        """
        <div class="solution-box">
            <div class="banner-title" style="color:#047857;">💡 Solution</div>
            Scrape live competitor hiring, reviews, and web signals to test your move against an AI Twin before risking real budget.
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# 3. Visible "How It Works" Strip
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="how-strip">
        <div style="font-size:0.75rem; text-transform:uppercase; letter-spacing:0.08em; font-weight:700; color:#475569; margin-bottom:0.45rem;">
            ⚡ How It Works: 5 Live OSINT Pillars to Execution
        </div>
        <div style="display:grid; grid-template-columns: 1fr auto 1fr auto 1fr auto 1fr; align-items:center; gap:0.5rem;">
            <div class="step-pill">
                <span class="step-num">1</span> 5 Scrapingdog Pillars<br>
                <span style="font-size:0.73rem; font-weight:normal; color:#475569;">Jobs + Profile + Stocks + Scraper + News</span>
            </div>
            <div style="color:#E11D48; font-weight:bold; font-size:1.1rem; text-align:center;">→</div>
            <div class="step-pill">
                <span class="step-num">2</span> Signal Extraction<br>
                <span style="font-size:0.73rem; font-weight:normal; color:#475569;">Multi-Portal Headcount, SKUs & Reddit</span>
            </div>
            <div style="color:#E11D48; font-weight:bold; font-size:1.1rem; text-align:center;">→</div>
            <div class="step-pill">
                <span class="step-num">3</span> Groq (Llama 3.3 70B)<br>
                <span style="font-size:0.73rem; font-weight:normal; color:#475569;">AI Twin Simulation & Counter-Moves</span>
            </div>
            <div style="color:#E11D48; font-weight:bold; font-size:1.1rem; text-align:center;">→</div>
            <div class="step-pill">
                <span class="step-num">4</span> Execution Battlecard<br>
                <span style="font-size:0.73rem; font-weight:normal; color:#475569;">Win Probability & Copyable Ads</span>
            </div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# 4. Scrapingdog Pipeline: Visible 5-Pillar Status Row on Main Page
# ---------------------------------------------------------------------------
raw_signals = st.session_state.get("raw_signals", {}) or {}
raw_jobs = raw_signals.get("jobs", []) if isinstance(raw_signals, dict) else []
raw_job_count = len(raw_jobs)
model_roles = sum(st.session_state["xray"].hiring_by_dept.values()) if st.session_state.get("xray") else 0
display_jobs_count = raw_job_count if raw_job_count > 0 else model_roles

jobs_breakdown = raw_signals.get("jobs_breakdown", {}) if isinstance(raw_signals, dict) else {}
li_count = jobs_breakdown.get("linkedin_jobs_count", 0)
gjobs_count = jobs_breakdown.get("google_jobs_count", 0)
ats_count = jobs_breakdown.get("ats_count", 0)

firmographics = raw_signals.get("firmographics", {}) if isinstance(raw_signals, dict) else {}
company_size = firmographics.get("company_size") or "Unverified"
industry = firmographics.get("industry") or "Unverified"
headquarters = firmographics.get("headquarters") or "Unverified"

stocks_data = raw_signals.get("stocks", {}) if isinstance(raw_signals, dict) else {}
stock_status = stocks_data.get("status") or "Status Unverified"
stock_price = stocks_data.get("price") or "Quote unavailable"
stock_exchange = stocks_data.get("exchange") or "Unverified"
stock_movement = stocks_data.get("price_movement", "")
if str(stock_status).startswith("Publicly Traded") and stock_price not in ("", "Quote unavailable"):
    stock_html = _e(str(stock_price)) + (
        f' <span style="font-size:0.85rem; font-weight:600;">({_e(str(stock_movement))})</span>' if stock_movement else ""
    )
else:
    stock_html = _e(str(stocks_data.get("status") or "Not publicly listed"))
_sub = [f"Exchange: {stock_exchange}"] if stock_exchange and stock_exchange != "Unverified" else []
if stocks_data.get("symbol"):
    _sub.append(str(stocks_data["symbol"]))
if str(stocks_data.get("resolved_via", "")).startswith(("parent", "user")):
    _sub.append(f"listed as {stocks_data.get('listed_as', '?')} via {stocks_data['resolved_via']}")
if stocks_data.get("as_of"):
    _sub.append(f"as of {str(stocks_data['as_of']).replace('T', ' ')} UTC")
stock_sub = _e(" • ".join(_sub)) or "No listed ticker found"

scrape_char_count = len(raw_signals.get("scrape", "")) if isinstance(raw_signals.get("scrape"), str) else 0
shopping_skus = raw_signals.get("google_shopping", []) if isinstance(raw_signals, dict) else []
sku_count = len(shopping_skus) if isinstance(shopping_skus, list) else 0

news_items = raw_signals.get("news", []) if isinstance(raw_signals, dict) else []
news_count = len(news_items) if isinstance(news_items, list) else (sum(len(t.live_news_used) for t in st.session_state.get("wargame_history", [])))
complaints_items = raw_signals.get("complaints", []) if isinstance(raw_signals, dict) else []
complaints_count = len(complaints_items) if isinstance(complaints_items, list) else (len(st.session_state["xray"].top_pain_points) if st.session_state.get("xray") else 0)

is_xray_ready = st.session_state.get("xray") is not None

pipe1, pipe2, pipe3, pipe4, pipe5 = st.columns(5)

with pipe1:
    status_text = (
        f"✓ {display_jobs_count} Roles (LI:{li_count} • G:{gjobs_count} • ATS:{ats_count})"
        if is_xray_ready
        else "Ready to crawl (3 portals)"
    )
    st.markdown(
        f"""
        <div class="pipe-card">
            <div>
                <span class="pipe-endpoint">GET /google_jobs + /jobs</span>
                <div class="pipe-title">1. Full-Coverage Jobs</div>
                <div class="pipe-desc">Multi-portal crawl across LinkedIn, Google Jobs & ATS (Greenhouse/Lever).</div>
            </div>
            <div class="pipe-status">{status_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with pipe2:
    status_text = (
        f"✓ {str(industry)[:14]} • {str(company_size)[:14]}"
        if is_xray_ready
        else "Ready to extract"
    )
    st.markdown(
        f"""
        <div class="pipe-card">
            <div>
                <span class="pipe-endpoint">GET /profile</span>
                <div class="pipe-title">2. Firmographics</div>
                <div class="pipe-desc">Headcount scale, followers, global headquarters and verified specialties.</div>
            </div>
            <div class="pipe-status">{status_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with pipe3:
    if is_xray_ready:
        if stock_status == "Publicly Traded":
            status_text = f"✓ {stock_price}" + (f" ({stock_movement})" if stock_movement else "") + f" • {stock_exchange}"
        else:
            status_text = f"✓ {stocks_data.get('status') or 'Not publicly listed'}"
    else:
        status_text = "Ready to scan"
    st.markdown(
        f"""
        <div class="pipe-card">
            <div>
                <span class="pipe-endpoint">GET /google_finance</span>
                <div class="pipe-title">3. Market & Stocks</div>
                <div class="pipe-desc">Real-time public quotes, daily movements & stats or private VC backing.</div>
            </div>
            <div class="pipe-status">{status_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with pipe4:
    status_text = (
        f"✓ {scrape_char_count:,} Chars (JS MD) • {sku_count} SKUs"
        if (is_xray_ready and (scrape_char_count > 0 or sku_count > 0))
        else ("✓ Specs Loaded" if is_xray_ready else "Ready to scrape")
    )
    st.markdown(
        f"""
        <div class="pipe-card">
            <div>
                <span class="pipe-endpoint">GET /scrape + /shopping</span>
                <div class="pipe-title">4. JS Pricing & SKUs</div>
                <div class="pipe-desc">Dynamic JS scrape of pricing tiers, plan limits & Google Shopping SKUs.</div>
            </div>
            <div class="pipe-status">{status_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

with pipe5:
    status_text = (
        f"✓ {news_count} News • {complaints_count} Reviews"
        if is_xray_ready
        else "Ready to stream"
    )
    st.markdown(
        f"""
        <div class="pipe-card">
            <div>
                <span class="pipe-endpoint">GET /google_news + /google</span>
                <div class="pipe-title">5. News & Unfiltered Reviews</div>
                <div class="pipe-desc">Breaking industry headlines & unfiltered user complaints from Reddit, Trustpilot & MouthShut.</div>
            </div>
            <div class="pipe-status">{status_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# 8. Strict 3-Step Flow: Tabs
# ---------------------------------------------------------------------------
tab1, tab2, tab3 = st.tabs(
    [
        "1. X-Ray",
        "2. Test a Move",
        "3. Battlecard",
    ]
)

xray: CompetitorXRay | None = st.session_state["xray"]

# ===========================================================================
# TAB 1: 1. X-Ray
# ===========================================================================
with tab1:
    if xray is None:
        st.info(
            "No competitor X-Ray loaded yet. Enter a company and domain, then click **Analyze Competitor** in the sidebar "
            "(or load sample data below)."
        )
        if st.button("⚡ Load Sample X-Ray (demo data)", type="primary"):
            st.session_state["demo_mode"] = True
            st.session_state["raw_signals"] = get_mock_raw_signals(company_input or "Sample Co", domain_input or "sample.com")
            st.session_state["xray"] = get_mock_xray(company_input or "Sample Co", domain_input or "sample.com")
            st.rerun()
    else:
        if st.session_state.get("demo_mode"):
            st.warning("DEMO DATA: this X-Ray is bundled sample data, not live intelligence.")
        if xray.generation_mode == "degraded":
            st.warning(
                "The analysis model failed, so this X-Ray shows only raw scraped facts (no AI-inferred bets or vulnerabilities). "
                f"Reason: {xray.generation_note}"
            )
        elif xray.generation_note:
            st.caption(f"ℹ️ {xray.generation_note}")
        _rs = st.session_state.get("raw_signals", {}) or {}
        if isinstance(_rs, dict) and _rs.get("fetched_at"):
            st.caption(f"🕒 Live data fetched {_rs['fetched_at'].replace('T', ' ')} UTC"
                       + (" (cache bypassed)" if _rs.get("forced_refresh") else " (cached pillars refresh on their own TTL)"))
            _diag = _rs.get("diagnostics", {}) or {}
            _errs = [f"**{k}**: {e}" for k, v in _diag.items() if isinstance(v, dict) for e in v.get("errors", [])]
            if _errs:
                with st.expander(f"⚠️ {len(_errs)} data-source problem(s) in this run", expanded=False):
                    for line in _errs:
                        st.markdown(f"- {line}")
        # Key Metric Cards
        raw_signals = st.session_state.get("raw_signals", {}) or {}
        raw_jobs = raw_signals.get("jobs", []) if isinstance(raw_signals, dict) else []
        raw_job_count = len(raw_jobs)
        model_roles = sum(xray.hiring_by_dept.values())
        total_roles = raw_job_count if raw_job_count > 0 else model_roles
        hiring_data = dict(xray.hiring_by_dept)

        if hiring_data and any(hiring_data.values()):
            top_dept = max(hiring_data.items(), key=lambda x: x[1])[0]
        else:
            top_dept = "N/A"

        initiatives = list(xray.predicted_rd_initiatives)

        # ---------------------------------------------------------------------------
        # Firmographics & Market Health Intelligence Banner (Pillars 2 & 3)
        # ---------------------------------------------------------------------------
        st.markdown(
            f"""
            <div style="background:#FFFFFF; border:1px solid #FECDD3; border-radius:10px; padding:0.9rem 1.25rem; margin-bottom:1.15rem; box-shadow:0 1px 3px rgba(225,29,72,0.04); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:1rem;">
                <div>
                    <div style="font-size:0.72rem; text-transform:uppercase; letter-spacing:0.08em; color:#475569; font-weight:700;">🏢 Company Firmographics</div>
                    <div style="font-size:1.02rem; font-weight:700; color:#1E293B;">{industry} • {company_size}</div>
                    <div style="font-size:0.83rem; color:#64748B;">Headquarters: {headquarters}</div>
                </div>
                <div>
                    <div style="font-size:0.72rem; text-transform:uppercase; letter-spacing:0.08em; color:#475569; font-weight:700;">📈 Market Health & Valuation</div>
                    <div style="font-size:1.02rem; font-weight:700; color:#E11D48;">{stock_html}</div>
                    <div style="font-size:0.83rem; color:#64748B;">{stock_sub}</div>
                </div>
                <div>
                    <div style="font-size:0.72rem; text-transform:uppercase; letter-spacing:0.08em; color:#475569; font-weight:700;">🌐 Multi-Portal Job Sourcing</div>
                    <div style="font-size:0.98rem; font-weight:700; color:#1E293B;">{total_roles} Total Roles</div>
                    <div style="font-size:0.83rem; color:#64748B;">LinkedIn: {li_count} | Google: {gjobs_count} | ATS: {ats_count}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-label">Target Competitor</div>
                    <div class="metric-value">{xray.company_name}</div>
                    <div class="metric-sub">{xray.domain}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-label">Open Hiring Velocity</div>
                    <div class="metric-value">{total_roles} Roles</div>
                    <div class="metric-sub">Top: {top_dept}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c3:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-label">Predicted R&D Bets</div>
                    <div class="metric-value">{len(initiatives)}</div>
                    <div class="metric-sub">{"Inferred from " + str(total_roles) + " job specs" if total_roles > 0 else "Based on signals"}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with c4:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div class="metric-label">Core Vulnerabilities</div>
                    <div class="metric-value" style="color:#E11D48;">{len(xray.core_vulnerabilities)}</div>
                    <div class="metric-sub" style="color:#BE123C;">Twin hard constraints</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("<br>", unsafe_allow_html=True)

        # 7. Hiring Chart (or Graceful Empty State) + Predicted R&D Initiatives
        col_left, col_right = st.columns([1.15, 1])

        with col_left:
            st.subheader("📊 Hiring Velocity by Department")
            if total_roles == 0 or not hiring_data or sum(hiring_data.values()) == 0:
                st.markdown(
                    """
                    <div class="empty-card">
                        ℹ️ <strong>No open roles found on public job boards for this query</strong><br>
                        The competitor may not currently have active public listings on LinkedIn Jobs or uses unlisted recruiting channels.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                sorted_depts = sorted(hiring_data.items(), key=lambda x: x[1])
                depts = [d[0] for d in sorted_depts]
                counts = [d[1] for d in sorted_depts]

                fig = go.Figure(
                    go.Bar(
                        x=counts,
                        y=depts,
                        orientation="h",
                        marker=dict(
                            color=counts,
                            colorscale=[[0, "#FB7185"], [1, "#E11D48"]],
                            line=dict(color="#E11D48", width=1),
                        ),
                        text=counts,
                        textposition="outside",
                        textfont=dict(color="#1E293B"),
                    )
                )
                fig.update_layout(
                    template="plotly_white",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(255,255,255,0.7)",
                    font=dict(color="#1E293B", size=12),
                    margin=dict(l=10, r=35, t=15, b=15),
                    height=340,
                    xaxis=dict(title="Open Roles", gridcolor="#FECDD3", zeroline=False),
                    yaxis=dict(title="", gridcolor="#FECDD3"),
                )
                st.plotly_chart(fig, use_container_width=True)
                st.caption(
                    f"✓ Sourced across: **LinkedIn Jobs** ({li_count} roles) • "
                    f"**Google Jobs** ({gjobs_count} roles) • "
                    f"**Greenhouse/Lever ATS** ({ats_count} roles)"
                )

        with col_right:
            st.subheader("🔬 Predicted R&D Initiatives")
            if not initiatives:
                st.markdown(
                    """
                    <div class="empty-card">
                        ℹ️ <strong>Insufficient public hiring specs to infer R&D bets</strong><br>
                        R&D bets are synthesized from active engineering and product job descriptions.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                for idx, initiative in enumerate(initiatives, 1):
                    st.markdown(
                        f"""
                        <div class="tactical-card">
                            <strong style="color:#E11D48;">R&D Bet #{idx}</strong><br>
                            <span style="color:#1E293B; font-size:0.92rem;">{_e(initiative)}</span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            with st.expander("💰 Pricing, JS Markdown & Google Shopping Footprint", expanded=False):
                st.markdown(f"**Pricing Model Summary:**\n{xray.pricing_summary}")
                
                # Dynamic JS Pricing Scrape preview
                scrape_md = raw_signals.get("scrape") or raw_signals.get("pricing_scrape") or ""
                if scrape_md and isinstance(scrape_md, str) and len(scrape_md.strip()) > 50:
                    st.markdown("**Captured Dynamic JS Pricing Table (First 1,200 chars):**")
                    st.code(scrape_md[:1200] + ("..." if len(scrape_md) > 1200 else ""), language="markdown")
                
                # Google Shopping SKU pricing
                if shopping_skus and isinstance(shopping_skus, list):
                    st.markdown("**Google Shopping SKU Pricing:**")
                    for sku in shopping_skus[:4]:
                        title = sku.get("title", "SKU")
                        price = sku.get("price", "N/A")
                        st.markdown(f"- **{title}**: `{price}`")

                st.markdown("**Recent SEO Pages:**")
                if xray.recent_seo_pages:
                    for url in xray.recent_seo_pages:
                        st.markdown(f"- `{url}`")
                else:
                    st.caption("No recent SEO index pages captured.")

        st.divider()

        # Customer Pain Points + Core Vulnerabilities
        p_col, v_col = st.columns(2)

        with p_col:
            st.subheader("💬 Customer Pain Points & Evidence")
            if not xray.top_pain_points:
                st.caption("No customer pain points captured.")
            else:
                for pp in xray.top_pain_points:
                    st.markdown(
                        f"""
                        <div class="pain-card">
                            <div class="pain-cat">{_e(pp.category)}</div>
                            <div class="pain-summary">{_e(pp.summary)}</div>
                            <div class="pain-quote">&ldquo;{_e(_quote_text(pp.evidence_quote))}&rdquo;{_src_html(pp)}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                with st.expander("🔍 Unfiltered Forum Citations (Reddit / Trustpilot / MouthShut)", expanded=False):
                    unfiltered = raw_signals.get("complaints", [])
                    if unfiltered and isinstance(unfiltered, list):
                        for rev in unfiltered[:5]:
                            t = rev.get("title", "Review Citation")
                            s = rev.get("snippet", "")
                            lnk = rev.get("link", "")
                            st.markdown(f"**{t}**")
                            if s:
                                st.caption(f'"{s}"')
                            if lnk:
                                st.markdown(f"[Source Link]({lnk})")
                            st.markdown("---")
                    else:
                        st.caption("No external forum citations found.")

        with v_col:
            st.subheader("🚨 Core Vulnerabilities (Red Alerts)")
            if not xray.core_vulnerabilities:
                st.caption("No critical vulnerabilities detected.")
            else:
                for idx, vuln in enumerate(xray.core_vulnerabilities, 1):
                    st.markdown(
                        f"""
                        <div class="vuln-alert">
                            <div class="vuln-tag">⚠️ Vulnerability #{idx}</div>
                            {_e(vuln)}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )


# ===========================================================================
# TAB 2: 2. Test a Move
# ===========================================================================
with tab2:
    if xray is None:
        st.warning("Run **Analyze Competitor** first to initialize the Rival CEO Digital Twin.")
    else:
        st.subheader(f"♟️ Simulate Strategic Moves Against {xray.company_name}'s AI Twin")
        st.caption(
            "Test offensive plays against a rival CEO twin powered by Groq (Llama 3.3 70B), "
            "constrained by real hiring, unit economics, and live market news."
        )

        # 5. Company-Matched Presets (Zero hardcoded delivery/kirana)
        target_name = xray.company_name
        st.markdown(f"**Quick-Click Preset Moves for {target_name}:**")
        _pain = xray.top_pain_points[0] if xray.top_pain_points else None
        _vuln = xray.core_vulnerabilities[0] if xray.core_vulnerabilities else None
        _pain_ref = (f"the {_pain.category.lower()} complaint (\"{_pain.summary[:70]}\")" if _pain
                     else f"the gaps customers report about {target_name}")
        preset_moves = [
            ("💥 Undercut on Pain Point", f"Launch a lower-priced offer that directly fixes {_pain_ref} at {target_name}."),
            ("🎯 Exploit Weakness",
             f"Run a targeted campaign built on this weakness: {_vuln}" if _vuln
             else f"Run a targeted campaign aimed at {target_name}'s most dissatisfied customers."),
            ("🚀 Frictionless Switch",
             f"Offer free, guided switching with a satisfaction guarantee for dissatisfied {target_name} customers."),
        ]
        p_cols = st.columns(3)
        for col, (label, move_text) in zip(p_cols, preset_moves):
            with col:
                if st.button(label, use_container_width=True):
                    with st.spinner("AI Twin calculating 48-hour counter-move..."):
                        turn = execute_wargame_move(
                            xray=xray,
                            history=st.session_state["wargame_history"],
                            user_move=move_text,
                            use_demo=use_demo_cache,
                        )
                        if turn is not None:
                            st.session_state["wargame_history"].append(turn)
                            st.rerun()

        # Custom Strategic Move Input
        with st.form("custom_move_form", clear_on_submit=True):
            custom_move = st.text_area(
                "Or enter a custom strategic move:",
                placeholder=f"e.g., Launch an aggressive enterprise package to poach {target_name}'s highest-value accounts...",
                height=85,
            )
            f_col1, f_col2 = st.columns([4, 1])
            with f_col1:
                submit_move = st.form_submit_button(
                    "🚀 Execute Strategic Move",
                    type="primary",
                    use_container_width=True,
                )
            with f_col2:
                reset_wargame = st.form_submit_button("🗑️ Reset", use_container_width=True)

        if reset_wargame:
            st.session_state["wargame_history"] = []
            st.session_state["battlecard"] = None
            st.rerun()

        if submit_move and custom_move.strip():
            with st.spinner("AI Twin analyzing live news & constraints..."):
                turn = execute_wargame_move(
                    xray=xray,
                    history=st.session_state["wargame_history"],
                    user_move=custom_move.strip(),
                    use_demo=use_demo_cache,
                )
                if turn is not None:
                    st.session_state["wargame_history"].append(turn)
                    st.rerun()

        st.divider()

        history: list[WargameTurn] = st.session_state["wargame_history"]
        if not history:
            st.info("No turns played yet. Click a preset move above or enter your own strategic play.")
        else:
            # Show newest turn first so latest counter-move is immediately visible
            for turn in reversed(history):
                if turn.threat_level >= 7:
                    badge_cls, badge_lbl = "threat-high", f"THREAT {turn.threat_level}/10 • CRITICAL"
                elif turn.threat_level >= 4:
                    badge_cls, badge_lbl = "threat-med", f"THREAT {turn.threat_level}/10 • ELEVATED"
                else:
                    badge_cls, badge_lbl = "threat-low", f"THREAT {turn.threat_level}/10 • CONTAINED"

                st.markdown(
                    f"""
                    <div class="tactical-card">
                        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.5rem;">
                            <span style="font-weight:700; color:#E11D48; font-size:1.05rem;">
                                TURN #{turn.turn_number}
                            </span>
                            <span class="threat-badge {badge_cls}">{badge_lbl}</span>
                        </div>
                        <div style="color:#1E293B; margin-bottom:0.5rem;">
                            <strong>Your Move:</strong> {_e(turn.user_move)}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # 6. Explain Threat Score Rationale (Zero Unexplained Numbers)
                primary_constraint = (
                    xray.core_vulnerabilities[0]
                    if xray.core_vulnerabilities
                    else "unit economic constraints"
                )
                news_context = (
                    f"live market headlines ('{turn.live_news_used[0]}')"
                    if turn.live_news_used
                    else "current operational headcount allocation"
                )
                st.markdown(
                    f"""
                    <div class="why-score-card">
                        <strong style="color:#E11D48; font-size:0.83rem; text-transform:uppercase; letter-spacing:0.06em;">
                            💡 Why this Threat Score ({turn.threat_level}/10)?
                        </strong><br>
                        <span style="font-size:0.88rem; color:#1E293B;">
                            This threat score reflects {xray.company_name}'s ability to mount a retaliatory defense. 
                            The AI Twin evaluated your move against their known vulnerability (<em>{_e(primary_constraint)}</em>) 
                            and correlated it with {news_context}. 
                            {f"High threat indicates your move directly challenges their core revenue engine." if turn.threat_level >= 7 else "Moderate-to-low threat indicates their current organizational inertia prevents an immediate lethal counter."}
                        </span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                # Live news headlines cited
                if turn.live_news_used:
                    st.markdown("**📰 Live News Headlines Cited:**")
                    for headline in turn.live_news_used:
                        st.markdown(f"- {headline}")

                # Expandable Rival CEO Internal Monologue
                with st.expander(f"🧠 Rival CEO Internal Monologue (Turn #{turn.turn_number})", expanded=False):
                    st.write(turn.twin_internal_monologue)

                # 48-Hour Counter-Move
                st.markdown(
                    f"""
                    <div class="counter-move-box">
                        <strong style="color:#7E22CE;">⚡ 48-Hour Counter-Move:</strong><br>
                        {_e(turn.twin_counter_move)}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown("<br>", unsafe_allow_html=True)


# ===========================================================================
# TAB 3: 3. Battlecard
# ===========================================================================
with tab3:
    if xray is None:
        st.warning("Run **Analyze Competitor** first before generating a Battlecard.")
    else:
        b_col1, b_col2 = st.columns([3, 1])
        with b_col1:
            st.subheader(f"🏆 Post-Wargame Winning Battlecard — {xray.company_name}")
            st.caption(
                f"Synthesizes X-Ray vulnerabilities with {len(st.session_state['wargame_history'])} "
                "simulated wargame turn(s) via Groq (Llama 3.3 70B)."
            )
        with b_col2:
            if st.button("⚡ Generate Battlecard", type="primary", use_container_width=True):
                with st.spinner("Synthesizing Winning Battlecard..."):
                    card = build_battlecard(
                        xray=xray,
                        history=st.session_state["wargame_history"],
                        use_demo=use_demo_cache,
                    )
                    if card is not None:
                        st.session_state["battlecard"] = card

        card: Battlecard | None = st.session_state["battlecard"]
        if card is None:
            st.info("Click **Generate Battlecard** to synthesize your winning playbook.")
        else:
            st.divider()

            # Gauge + Executive Verdict + 6. Why This Score Breakdown
            g_col, v_col = st.columns([1.1, 1.9])
            with g_col:
                gauge_fig = go.Figure(
                    go.Indicator(
                        mode="gauge+number",
                        value=card.win_probability,
                        number={"suffix": "%", "font": {"color": "#1E293B", "size": 42}},
                        title={"text": "Win Probability", "font": {"color": "#475569", "size": 16}},
                        gauge={
                            "axis": {"range": [0, 100], "tickcolor": "#94A3B8"},
                            "bar": {"color": "#E11D48"},
                            "bgcolor": "#FFFFFF",
                            "borderwidth": 1,
                            "bordercolor": "#FECDD3",
                            "steps": [
                                {"range": [0, 45], "color": "#FFF1F2"},
                                {"range": [45, 70], "color": "#FEF3C7"},
                                {"range": [70, 100], "color": "#ECFDF5"},
                            ],
                        },
                    )
                )
                gauge_fig.update_layout(
                    template="plotly_white",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(255,255,255,0.7)",
                    font={"color": "#1E293B"},
                    height=240,
                    margin=dict(l=15, r=15, t=35, b=10),
                )
                st.plotly_chart(gauge_fig, use_container_width=True)

                # 6. "Why this score?" Breakdown Box
                top_vuln = (
                    xray.core_vulnerabilities[0]
                    if xray.core_vulnerabilities
                    else "documented customer pain points"
                )
                pains_count = len(xray.top_pain_points)
                sim_turns = len(st.session_state["wargame_history"])

                st.markdown(
                    f"""
                    <div class="why-score-card">
                        <strong style="color:#E11D48; font-size:0.83rem; text-transform:uppercase; letter-spacing:0.06em;">
                            🎯 Why this {card.win_probability}% Score?
                        </strong>
                        <div style="font-size:0.84rem; color:#1E293B; margin-top:0.4rem; line-height:1.45;">
                            <strong>Advantage Drivers (+):</strong>
                            <ul style="margin:0.2rem 0 0.4rem 1.1rem; padding:0;">
                                <li>Directly exploits verified vulnerability: <em>{top_vuln}</em></li>
                                <li>Targets {pains_count} verified customer complaint categories from live OSINT.</li>
                            </ul>
                            <strong>Rival Defenses (-):</strong>
                            <ul style="margin:0.2rem 0 0 1.1rem; padding:0;">
                                <li>Competitor counter-response capability verified across {sim_turns} simulation turn(s).</li>
                                <li>Rival's active hiring buffer ({display_jobs_count} open roles) provides defense against rapid encroachment.</li>
                            </ul>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with v_col:
                st.markdown("### 📋 Executive Verdict")
                st.markdown(
                    f"""
                    <div class="tactical-card" style="border-left:4px solid #E11D48; font-size:1rem;">
                        {card.executive_verdict}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown("### 🪝 Landing Page Hook")
                st.markdown(
                    f'<div class="hook-box">{card.landing_page_hook}</div>',
                    unsafe_allow_html=True,
                )

            st.divider()

            # Blind Spots & Copyable Counter-Ad Headlines
            left_b, right_b = st.columns(2)
            with left_b:
                st.markdown("### 🎯 Exploitable Blind Spots")
                for spot in card.exploitable_blind_spots:
                    st.markdown(
                        f"""
                        <div class="vuln-alert" style="background-color:#FFF1F2; border-color:#FECDD3; border-left-color:#E11D48; color:#1E293B;">
                            {spot}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            with right_b:
                st.markdown("### 📣 Copyable Counter-Ad Headlines")
                st.caption("Click the copy icon on the right of any headline:")
                for headline in card.counter_ad_headlines:
                    st.code(headline, language=None)

                st.markdown("### 🚀 Immediate Next Steps")
                for idx, step in enumerate(card.immediate_next_steps, 1):
                    st.markdown(f"**{idx}.** {step}")

            st.divider()
            md_content = battlecard_to_markdown(xray, card)
            safe_slug = xray.company_name.lower().replace(" ", "_")
            st.download_button(
                label="⬇️ Download Battlecard (.md)",
                data=md_content,
                file_name=f"{safe_slug}_battlecard.md",
                mime="text/markdown",
                type="primary",
            )
