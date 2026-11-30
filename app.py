"""Adversarial Wargame & Competitive Intelligence War-Room (Streamlit UI)."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from agents import (
    build_competitor_xray,
    generate_final_battlecard,
    run_ai_twin_turn,
)
from mock_data import (
    get_mock_battlecard,
    get_mock_wargame_turn,
    get_mock_xray,
)
from schemas import Battlecard, CompetitorXRay, WargameTurn
from scraper_engine import (
    fetch_all_competitor_signals,
    fetch_live_market_news,
)

# ---------------------------------------------------------------------------
# Page Configuration & Dark War-Room Styling
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Adversarial Wargame | Competitive Intelligence",
    page_icon="⚔️",
    layout="wide",
    initial_sidebar_state="expanded",
)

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
        font-weight: 500 !important;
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

    /* War-Room Header Banner */
    .war-header {
        background: linear-gradient(135deg, #FFFFFF 0%, #FFF1F2 100%);
        border: 1px solid #FECDD3;
        border-left: 4px solid #E11D48;
        border-radius: 10px;
        padding: 1.1rem 1.4rem;
        margin-bottom: 1.25rem;
        box-shadow: 0 1px 3px rgba(225, 29, 72, 0.06);
    }
    .war-header-title {
        font-size: 1.55rem;
        font-weight: 700;
        color: #1E293B;
        margin: 0;
    }
    .war-header-sub {
        font-size: 0.9rem;
        color: #475569;
        margin-top: 0.25rem;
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
    div[data-testid="stCodeBlock"] code {
        color: #1E293B !important;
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
        "company_name": "Zepto",
        "target_domain": "zeptonow.com",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()


# ---------------------------------------------------------------------------
# Backend Dispatch Helpers (Demo Cache vs. Live Pipeline)
# ---------------------------------------------------------------------------
def run_competitor_analysis(company_name: str, domain: str, use_demo: bool) -> CompetitorXRay | None:
    """Fetch signals and build CompetitorXRay via demo cache or live modules."""
    if use_demo:
        try:
            st.session_state["raw_signals"] = {}
        except Exception:
            pass
        return get_mock_xray(company_name=company_name, domain=domain)

    try:
        raw_signals = fetch_all_competitor_signals(domain=domain, company_name=company_name)
        try:
            st.session_state["raw_signals"] = raw_signals
        except Exception:
            pass
        return build_competitor_xray(raw_signals)
    except Exception as exc:
        st.warning(
            f"API error in live pipeline ({exc}). Falling back to demo data."
        )
        try:
            st.session_state["raw_signals"] = {}
        except Exception:
            pass
        return get_mock_xray(company_name=company_name, domain=domain)


def execute_wargame_move(
    xray: CompetitorXRay,
    history: list[WargameTurn],
    user_move: str,
    use_demo: bool,
) -> WargameTurn | None:
    """Execute one wargame turn via demo cache or live AI Twin."""
    turn_num = len(history) + 1
    if use_demo:
        return get_mock_wargame_turn(turn_number=turn_num, user_move=user_move)

    try:
        live_news = fetch_live_market_news(f"{xray.company_name} {user_move}")
        return run_ai_twin_turn(
            xray=xray,
            history=history,
            user_move=user_move,
            live_news=live_news,
        )
    except Exception as exc:
        st.warning(
            f"API error in AI Twin turn ({exc}). Falling back to demo data."
        )
        return get_mock_wargame_turn(turn_number=turn_num, user_move=user_move)


def build_battlecard(
    xray: CompetitorXRay,
    history: list[WargameTurn],
    use_demo: bool,
) -> Battlecard | None:
    """Generate final Battlecard via demo cache or live agent."""
    if use_demo:
        return get_mock_battlecard(xray=xray, history=history)

    try:
        return generate_final_battlecard(xray=xray, history=history)
    except Exception as exc:
        st.warning(
            f"API error generating Battlecard ({exc}). Falling back to demo data."
        )
        return get_mock_battlecard(xray=xray, history=history)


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
    st.markdown("### ⚔️ War-Room Controls")
    company_input = st.text_input("Company Name", value=st.session_state["company_name"])
    domain_input = st.text_input("Target Domain", value=st.session_state["target_domain"])

    analyze_clicked = st.button(
        "🔍 Analyze Competitor",
        type="primary",
        use_container_width=True,
    )

    use_demo_cache = st.toggle(
        "Use Demo Cache (Zero Credits)",
        value=True,
        help="Uses realistic local Pydantic mock data without spending Scrapingdog or LLM credits.",
    )

    st.divider()
    raw_signals = st.session_state.get("raw_signals", {}) or {}
    raw_jobs = raw_signals.get("jobs", []) if isinstance(raw_signals, dict) else []
    raw_job_count = len(raw_jobs)
    model_jobs_count = sum(st.session_state["xray"].hiring_by_dept.values()) if st.session_state.get("xray") else 0
    display_jobs_count = max(model_jobs_count, raw_job_count)
    rd_count = len(st.session_state["xray"].predicted_rd_initiatives) if st.session_state.get("xray") else 0
    seo_count = len(st.session_state["xray"].recent_seo_pages) if st.session_state.get("xray") else (len(raw_signals.get("seo", [])) if isinstance(raw_signals, dict) else 0)
    pain_count = len(st.session_state["xray"].top_pain_points) if st.session_state.get("xray") else (len(raw_signals.get("complaints", [])) if isinstance(raw_signals, dict) else 0)
    scrape_len = len(raw_signals.get("scrape", "")) if isinstance(raw_signals.get("scrape"), str) else 0

    with st.expander("🔌 Scrapingdog Pipeline (4 Endpoints)", expanded=st.session_state.get("xray") is not None):
        st.markdown(
            f"""
            <div style="font-size:0.83rem; line-height:1.5;">
                <div style="background:#FFFFFF; border:1px solid #FECDD3; border-radius:6px; padding:0.5rem 0.7rem; margin-bottom:0.4rem;">
                    <strong>1. <code>GET /jobs</code> (LinkedIn Jobs)</strong><br>
                    <span style="color:#475569;">Captured:</span> <span style="color:#E11D48; font-weight:600;">{display_jobs_count} Roles</span> • <span style="color:#475569;">Inferred:</span> <span style="color:#E11D48; font-weight:600;">{rd_count} R&D Bets</span>
                </div>
                <div style="background:#FFFFFF; border:1px solid #FECDD3; border-radius:6px; padding:0.5rem 0.7rem; margin-bottom:0.4rem;">
                    <strong>2. <code>GET /google</code> (SEO Intelligence)</strong><br>
                    <span style="color:#475569;">Status:</span> <span style="color:#E11D48; font-weight:600;">{seo_count} Indexed Pages</span>
                </div>
                <div style="background:#FFFFFF; border:1px solid #FECDD3; border-radius:6px; padding:0.5rem 0.7rem; margin-bottom:0.4rem;">
                    <strong>3. <code>GET /google</code> (Customer Pain Points)</strong><br>
                    <span style="color:#475569;">Status:</span> <span style="color:#E11D48; font-weight:600;">{pain_count} Complaint Quotes</span>
                </div>
                <div style="background:#FFFFFF; border:1px solid #FECDD3; border-radius:6px; padding:0.5rem 0.7rem; margin-bottom:0.4rem;">
                    <strong>4. <code>GET /scrape</code> (Pricing & Tech Specs)</strong><br>
                    <span style="color:#475569;">Status:</span> <span style="color:#E11D48; font-weight:600;">{scrape_len:,} Chars Captured</span>
                </div>
                <div style="background:#FFFFFF; border:1px solid #FECDD3; border-radius:6px; padding:0.5rem 0.7rem;">
                    <strong>5. <code>GET /google_news</code> (AI Twin Turn News)</strong><br>
                    <span style="color:#475569;">Status:</span> <span style="color:#E11D48; font-weight:600;">Live on Turn Submit</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    if st.session_state["xray"] is not None:
        st.caption(
            f"Active Target: **{st.session_state['xray'].company_name}** "
            f"(`{st.session_state['xray'].domain}`)"
        )


if analyze_clicked:
    st.session_state["company_name"] = company_input
    st.session_state["target_domain"] = domain_input
    with st.spinner("Running Competitor X-Ray..."):
        result = run_competitor_analysis(company_input, domain_input, use_demo_cache)
        if result is not None:
            st.session_state["xray"] = result
            st.session_state["wargame_history"] = []
            st.session_state["battlecard"] = None


# ---------------------------------------------------------------------------
# Top War-Room Header
# ---------------------------------------------------------------------------
st.markdown(
    """
    <div class="war-header">
        <div class="war-header-title">⚔️ ADVERSARIAL WARGAME & COMPETITIVE X-RAY</div>
        <div class="war-header-sub">
            Live OSINT Signal Extraction • AI Rival CEO Digital Twin • Post-Wargame Battlecard Engine
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Main Tabs
# ---------------------------------------------------------------------------
tab1, tab2, tab3 = st.tabs(
    [
        "🩻 Competitor X-Ray",
        "♟️ AI Twin Wargame",
        "🏆 Winning Battlecard",
    ]
)

xray: CompetitorXRay | None = st.session_state["xray"]

# ===========================================================================
# TAB 1: Competitor X-Ray
# ===========================================================================
with tab1:
    if xray is None:
        st.info(
            "No competitor X-Ray loaded yet. Click **Analyze Competitor** in the sidebar "
            "or load the Zepto demo intelligence below."
        )
        if st.button("⚡ Load Zepto Demo X-Ray", type="primary"):
            st.session_state["xray"] = get_mock_xray(company_input, domain_input)
            st.rerun()
    else:
        raw_signals = st.session_state.get("raw_signals", {}) or {}
        raw_jobs = raw_signals.get("jobs", []) if isinstance(raw_signals, dict) else []
        raw_job_count = len(raw_jobs)
        model_roles = sum(xray.hiring_by_dept.values())
        total_roles = max(model_roles, raw_job_count)

        hiring_data = dict(xray.hiring_by_dept)
        if (not hiring_data or sum(hiring_data.values()) == 0) and raw_job_count > 0:
            dept_map: dict[str, int] = {}
            for j in raw_jobs:
                title = j.get("job_position") or j.get("title") if isinstance(j, dict) else str(j)
                t_low = str(title).lower()
                if any(w in t_low for w in ["whs", "safety", "workplace"]):
                    d = "Workplace Health & Safety (WHS)"
                elif any(w in t_low for w in ["legal", "counsel", "compliance", "healthcare"]):
                    d = "Legal & Healthcare Compliance"
                elif any(w in t_low for w in ["manager", "amzl", "ops", "operations", "logistics"]):
                    d = "Logistics & Site Operations"
                elif any(w in t_low for w in ["engineer", "developer", "data", "software"]):
                    d = "Engineering & Software"
                else:
                    d = "Operations & Management"
                dept_map[d] = dept_map.get(d, 0) + 1
            hiring_data = dept_map
            xray.hiring_by_dept = dept_map

        if hiring_data and any(hiring_data.values()):
            top_dept = max(hiring_data.items(), key=lambda x: x[1])[0]
        else:
            top_dept = "Operations & Logistics" if raw_job_count > 0 else "N/A"

        initiatives = list(xray.predicted_rd_initiatives)
        if not initiatives and raw_job_count > 0:
            initiatives = [
                f"Workplace health, safety & logistics automation (inferred from {total_roles} open operational & managerial roles).",
                "Clinical care delivery & healthcare compliance expansion.",
                "Multi-site fulfillment center scaling & operational throughput optimization.",
            ]
            xray.predicted_rd_initiatives = initiatives

        predicted_rd_count = max(len(initiatives), 1 if raw_job_count > 0 else 0)

        # Key Metric Cards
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
                    <div class="metric-value">{predicted_rd_count}</div>
                    <div class="metric-sub">Inferred from {total_roles} job specs</div>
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

        # Hiring Chart + Predicted R&D Initiatives
        col_left, col_right = st.columns([1.15, 1])

        with col_left:
            st.subheader("📊 Hiring Velocity by Department")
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

        with col_right:
            st.subheader("🔬 Predicted R&D Initiatives")
            for idx, initiative in enumerate(initiatives, 1):
                st.markdown(
                    f"""
                    <div class="tactical-card">
                        <strong style="color:#E11D48;">R&D Signal #{idx}</strong><br>
                        <span style="color:#1E293B; font-size:0.92rem;">{initiative}</span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            with st.expander("💰 Pricing & Recent SEO Footprint", expanded=False):
                st.markdown(f"**Pricing Model:** {xray.pricing_summary}")
                st.markdown("**Recent SEO Pages:**")
                for url in xray.recent_seo_pages:
                    st.markdown(f"- `{url}`")

        st.divider()

        # Customer Pain Points + Core Vulnerabilities
        p_col, v_col = st.columns(2)

        with p_col:
            st.subheader("💬 Customer Pain Points & Evidence")
            for pp in xray.top_pain_points:
                st.markdown(
                    f"""
                    <div class="pain-card">
                        <div class="pain-cat">{pp.category}</div>
                        <div class="pain-summary">{pp.summary}</div>
                        <div class="pain-quote">{pp.evidence_quote}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        with v_col:
            st.subheader("🚨 Core Vulnerabilities (Red Alerts)")
            for idx, vuln in enumerate(xray.core_vulnerabilities, 1):
                st.markdown(
                    f"""
                    <div class="vuln-alert">
                        <div class="vuln-tag">⚠️ Vulnerability #{idx}</div>
                        {vuln}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


# ===========================================================================
# TAB 2: AI Twin Wargame
# ===========================================================================
with tab2:
    if xray is None:
        st.warning("Run **Analyze Competitor** first to initialize the Rival CEO Digital Twin.")
    else:
        st.subheader(f"♟️ Simulate Strategic Moves Against {xray.company_name}'s AI Twin")
        st.caption(
            "Test offensive plays against a rival CEO constrained by their real hiring, "
            "unit economics, and live market news."
        )

        # 3 Quick-Click Preset Move Buttons
        st.markdown("**Quick-Click Preset Moves:**")
        preset_moves = [
            (
                "💥 Undercut Handling Fees",
                "Launch a zero-handling-fee, zero-rain-surge campaign targeting metro repeat buyers.",
            ),
            (
                "🥬 Freshness & Refund Guarantee",
                "Guarantee 100% cold-chain produce freshness with instant 1-click no-questions refunds.",
            ),
            (
                "🏪 Local Kirana Alliance",
                "Partner with neighborhood kiranas for zero-capex 20-minute scheduled basket delivery.",
            ),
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
                placeholder="e.g., Launch a ₹49/month loyalty pass with free 15-minute delivery on orders above ₹149...",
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
                            <strong>Your Move:</strong> {turn.user_move}
                        </div>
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
                        {turn.twin_counter_move}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                st.markdown("<br>", unsafe_allow_html=True)


# ===========================================================================
# TAB 3: Winning Battlecard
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
                "simulated wargame turn(s)."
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

            # Gauge + Executive Verdict
            g_col, v_col = st.columns([1, 1.8])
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
                    height=260,
                    margin=dict(l=20, r=20, t=40, b=10),
                )
                st.plotly_chart(gauge_fig, use_container_width=True)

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
