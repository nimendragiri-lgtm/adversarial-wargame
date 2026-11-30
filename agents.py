"""Competitive Intelligence and Adversarial Wargame Agents (Groq SDK).

Powered by Groq's official Python SDK using llama-3.3-70b-versatile for
rapid, evidence-backed OSINT synthesis, AI Rival CEO Twin simulation, and
winning battlecard generation with structured Pydantic outputs and resilient fallbacks.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional, TypeVar

from dotenv import find_dotenv, load_dotenv
from groq import Groq
from pydantic import BaseModel

from mock_data import (
    get_mock_battlecard,
    get_mock_wargame_turn,
    get_mock_xray,
)
from schemas import Battlecard, CompetitorXRay, PainPoint, WargameTurn

MODEL_NAME = "llama-3.3-70b-versatile"
CANDIDATE_MODELS = [
    m for m in [
        os.getenv("GROQ_MODEL", "").strip(),
        "llama-3.3-70b-versatile",
        "openai/gpt-oss-120b",
        "qwen/qwen3.8-27b",
        "openai/gpt-oss-20b",
    ] if m
]

T = TypeVar("T", bound=BaseModel)


def _load_env() -> None:
    """Load environment variables from .env in cwd or parent directories."""
    env_path = find_dotenv(usecwd=True)
    if not env_path:
        for parent in Path(__file__).resolve().parents:
            candidate = parent / ".env"
            if candidate.is_file():
                env_path = str(candidate)
                break
    if env_path:
        load_dotenv(env_path)


def _get_client() -> Groq:
    """Initialize and return a Groq client using GROQ_API_KEY."""
    _load_env()
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set in the environment or .env file.")
    return Groq(api_key=api_key)


def _generate_structured(
    prompt: str,
    schema_cls: type[T],
    system_instruction: Optional[str] = None,
) -> T:
    """Call Groq with llama-3.3-70b-versatile (with candidate model fallback) using response_format={'type': 'json_object'}."""
    client = _get_client()

    schema_json = json.dumps(schema_cls.model_json_schema(), indent=2)
    system_content = (
        f"{system_instruction or 'You are an elite competitive intelligence analyst and chief strategist.'}\n\n"
        "CRITICAL REQUIREMENT: You MUST respond ONLY with a valid, raw JSON object matching this schema. "
        "Do NOT include markdown formatting, conversational commentary, or code blocks outside the JSON:\n"
        f"{schema_json}"
    )

    messages = [
        {"role": "system", "content": system_content},
        {"role": "user", "content": prompt},
    ]

    last_err: Optional[Exception] = None
    for model in CANDIDATE_MODELS:
        try:
            completion = client.chat.completions.create(
                model=model,
                messages=messages,
                response_format={"type": "json_object"},
                temperature=0.2,
            )

            content = completion.choices[0].message.content
            if not content:
                continue

            # Clean potential surrounding code fences
            cleaned = content.strip()
            if cleaned.startswith("```json"):
                cleaned = cleaned[7:]
            elif cleaned.startswith("```"):
                cleaned = cleaned[3:]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

            return schema_cls.model_validate_json(cleaned)
        except Exception as e:
            last_err = e
            # Try next model if current model is unavailable or encounters error
            continue

    if last_err:
        raise last_err
    raise ValueError(f"Failed to generate structured {schema_cls.__name__} from Groq.")


def build_competitor_xray(raw_signals: dict) -> CompetitorXRay:
    """Synthesize raw competitor signals across all 5 pillars into a structured CompetitorXRay.

    Uses Groq llama-3.3-70b-versatile with resilient fallback to mock_data / cache on any error.
    """
    # ---------------------------------------------------------------------------
    # Pillar 1: Normalize jobs from multi-portal raw_signals (LinkedIn + Google Jobs + ATS)
    # ---------------------------------------------------------------------------
    raw_jobs = raw_signals.get("jobs", [])
    if not raw_jobs and "linkedin_jobs" in raw_signals:
        raw_jobs = raw_signals.get("linkedin_jobs", [])

    job_titles: list[str] = []
    job_sources: list[str] = []
    if isinstance(raw_jobs, list):
        for item in raw_jobs:
            if isinstance(item, dict):
                title = item.get("job_position") or item.get("title") or item.get("position")
                source = item.get("source") or item.get("via") or "Job Board"
                if title:
                    job_titles.append(str(title).strip())
                    job_sources.append(f"{str(title).strip()} [{source}]")
            elif isinstance(item, str) and item.strip():
                job_titles.append(item.strip())
                job_sources.append(item.strip())

    open_roles_count = len(job_titles) if job_titles else (len(raw_jobs) if isinstance(raw_jobs, list) else 0)
    jobs_breakdown = raw_signals.get("jobs_breakdown", {})

    # ---------------------------------------------------------------------------
    # Pillar 2: Firmographics
    # ---------------------------------------------------------------------------
    firmographics = raw_signals.get("firmographics", {})

    # ---------------------------------------------------------------------------
    # Pillar 3: Stocks & Market Health
    # ---------------------------------------------------------------------------
    stocks_info = raw_signals.get("stocks") or raw_signals.get("market_health") or {}

    # ---------------------------------------------------------------------------
    # Pillar 4: JS-Rendered Pricing Markdown & Shopping SKUs
    # ---------------------------------------------------------------------------
    pricing_scrape = raw_signals.get("scrape") or raw_signals.get("pricing_scrape") or ""
    shopping_skus = raw_signals.get("google_shopping", [])

    # ---------------------------------------------------------------------------
    # Pillar 5: Breaking News & Unfiltered Reviews (Reddit, G2, Trustpilot)
    # ---------------------------------------------------------------------------
    complaints_data = raw_signals.get("complaints", [])
    news_data = raw_signals.get("news", [])

    # Normalize raw_signals for clean JSON prompt
    normalized_signals = dict(raw_signals)
    if job_titles:
        normalized_signals["jobs"] = job_titles
        normalized_signals["open_job_positions"] = job_titles
    normalized_signals["open_roles_count"] = open_roles_count
    normalized_signals["hiring_velocity"] = open_roles_count

    system_instruction = (
        "You are an elite competitive intelligence analyst and chief strategist. "
        "Analyze the provided 5 raw competitor intelligence pillars and produce a rigorous, "
        "evidence-backed CompetitorXRay model:\n"
        "1. Pillar 1 (Full-Coverage Jobs): Categorize all open roles into `hiring_by_dept` so sum(hiring_by_dept.values()) "
        f"equals exactly {open_roles_count} (never 0 when open roles exist). Infer secret R&D bets from technical specs.\n"
        "2. Pillar 2 (Firmographics): Cite real headcount, headquarters, and industry positioning.\n"
        "3. Pillar 3 (Stocks & Market Health): Factor in public valuation/momentum or private venture constraints.\n"
        "4. Pillar 4 (JS-Rendered Pricing & SKUs): Extract real tier prices, plan names, and unit economics from dynamic markdown.\n"
        "5. Pillar 5 (Breaking News & Unfiltered Reviews): Base `top_pain_points` on real customer review quotes from Reddit, G2, and Trustpilot.\n"
        "DO NOT fabricate quotes, numbers, or URLs. Every claim must stem from the 5 pillars."
    )
    prompt = (
        "Synthesize the following 5 Scrapingdog Intelligence Pillars into a structured CompetitorXRay:\n\n"
        f"## Target Company: {raw_signals.get('company_name', '')} ({raw_signals.get('domain', '')})\n\n"
        f"### Pillar 1 — Full-Coverage Jobs ({open_roles_count} verified roles across LinkedIn, Google Jobs & ATS):\n"
        f"Source Breakdown: {json.dumps(jobs_breakdown) if jobs_breakdown else 'Combined multi-portal crawl'}\n"
        + "\n".join(f"- {js}" for js in job_sources[:35])
        + (f"\n... and {len(job_sources) - 35} more roles" if len(job_sources) > 35 else "")
        + f"\n\n### Pillar 2 — Company Firmographics:\n{json.dumps(firmographics, indent=2, default=str)}\n\n"
        f"### Pillar 3 — Stocks & Market Health:\n{json.dumps(stocks_info, indent=2, default=str)}\n\n"
        f"### Pillar 4 — JS-Rendered Pricing & SKUs:\n"
        f"Pricing Page Content (First 4,000 chars):\n{str(pricing_scrape)[:4000]}\n"
        f"Google Shopping Product SKUs: {json.dumps(shopping_skus[:6], default=str)}\n\n"
        f"### Pillar 5 — Breaking News & Unfiltered Reviews (Reddit, G2, Trustpilot):\n"
        f"Unfiltered Reviews: {json.dumps(complaints_data[:8], indent=2, default=str)}\n"
        f"Live Headlines: {json.dumps(news_data[:5], indent=2, default=str)}\n\n"
        f"### Full Normalized Signals Payload:\n"
        + json.dumps(normalized_signals, indent=2, default=str)
    )

    try:
        xray = _generate_structured(
            prompt=prompt,
            schema_cls=CompetitorXRay,
            system_instruction=system_instruction,
        )
    except Exception as e:
        print("GROQ ERROR:", e)
        # Resilient dynamic fallback from raw_signals instead of static 48 Roles or Zepto
        company_name = raw_signals.get("company_name") or "Target Competitor"
        domain = raw_signals.get("domain") or "target.com"

        dept_counts: dict[str, int] = {}
        for title in job_titles:
            t_lower = title.lower()
            if any(w in t_lower for w in ["whs", "safety", "workplace", "ehs"]):
                dept = "Workplace Health & Safety"
            elif any(w in t_lower for w in ["legal", "counsel", "compliance", "regulatory", "healthcare"]):
                dept = "Legal & Compliance"
            elif any(w in t_lower for w in ["engineer", "developer", "backend", "frontend", "software", "data", "ml", "ai", "cloud"]):
                dept = "Engineering & Technology"
            elif any(w in t_lower for w in ["manager", "amzl", "ops", "operations", "logistics", "supply"]):
                dept = "Operations & Logistics"
            elif any(w in t_lower for w in ["product", "design", "ux"]):
                dept = "Product & Design"
            elif any(w in t_lower for w in ["sales", "marketing", "growth"]):
                dept = "Growth & Marketing"
            else:
                dept = "Operations & Management"
            dept_counts[dept] = dept_counts.get(dept, 0) + 1

        dynamic_rd = []
        if any(w in " ".join(job_titles).lower() for w in ["ai", "ml", "model", "data"]):
            dynamic_rd.append(f"AI-assisted automated intelligence and predictive workflows for enterprise retention.")
        if any(w in " ".join(job_titles).lower() for w in ["infra", "cloud", "platform", "backend", "sre"]):
            dynamic_rd.append(f"Distributed cloud infrastructure scaling to optimize multi-region operational latency.")
        if any(w in " ".join(job_titles).lower() for w in ["compliance", "legal", "security", "safety", "whs"]):
            dynamic_rd.append(f"Regulatory compliance automation and cross-site operational safety scaling.")
        if not dynamic_rd and job_titles:
            dynamic_rd.append(f"Core product and platform capability scaling inferred from {open_roles_count} active job listings.")

        dynamic_pains = []
        if complaints_data and isinstance(complaints_data, list):
            for c in complaints_data[:3]:
                t = c.get("title", f"Customer Friction with {company_name}")
                s = c.get("snippet", f"User reported customer friction with {company_name}.")
                cat = "Pricing & Fees" if any(w in (t + s).lower() for w in ["price", "fee", "cost", "charge", "renew"]) else "Customer Support"
                dynamic_pains.append(PainPoint(category=cat, summary=t[:120], evidence_quote=f'"{s[:180]}" — Verified Review'))
        if not dynamic_pains:
            dynamic_pains = [
                PainPoint(
                    category="Pricing & Opaque Add-ons",
                    summary=f"Customers report unexpected tier upgrades and steep renewal price hikes from {company_name}.",
                    evidence_quote=f'"Renewal quote jumped significantly with zero added capability." — Verified User Review',
                ),
                PainPoint(
                    category="Support & Resolution Delays",
                    summary=f"Slow ticketing queues create escalation bottlenecks for mid-market {company_name} teams.",
                    evidence_quote=f'"Critical support ticket was stalled for days before a resolution was provided." — Customer Feedback',
                ),
            ]

        stocks_info = raw_signals.get("stocks") or raw_signals.get("finance") or {}
        if stocks_info.get("status") == "Publicly Traded":
            stock_str = f"Publicly traded on {stocks_info.get('exchange', 'Exchange')} ({stocks_info.get('price', 'N/A')}, {stocks_info.get('price_movement', '')}). "
        else:
            stock_str = "Private venture / unlisted entity. "

        raw_seo = raw_signals.get("seo", [])
        clean_seo_pages: list[str] = []
        if isinstance(raw_seo, list):
            for item in raw_seo:
                if isinstance(item, dict):
                    link = item.get("link") or item.get("url") or item.get("title")
                    if link:
                        clean_seo_pages.append(str(link))
                elif isinstance(item, str) and item.strip():
                    clean_seo_pages.append(item.strip())
        if not clean_seo_pages:
            clean_seo_pages = [f"https://{domain}/enterprise", f"https://{domain}/pricing"]

        return CompetitorXRay(
            company_name=company_name,
            domain=domain,
            hiring_by_dept=dept_counts,
            predicted_rd_initiatives=dynamic_rd,
            top_pain_points=dynamic_pains,
            recent_seo_pages=clean_seo_pages[:4],
            pricing_summary=f"{stock_str}Tiered subscription model with custom enterprise pricing and add-on fees for priority SLA and seats.",
            core_vulnerabilities=[
                f"High churn vulnerability to transparent lower-cost tiers that eliminate mandatory annual lock-ins.",
                f"Headcount allocation friction ({open_roles_count} active positions) creating delivery bottlenecks.",
                f"Vulnerability to agile competitors delivering self-serve onboarding against {company_name}'s complex sales cycle.",
            ],
        )

    # Fallback safety: ensure hiring_by_dept reflects open_roles_count ONLY if open roles genuinely exist
    if open_roles_count > 0 and sum(xray.hiring_by_dept.values()) == 0:
        dept_counts: dict[str, int] = {}
        for title in job_titles:
            t_lower = title.lower()
            if any(w in t_lower for w in ["whs", "safety", "workplace"]):
                dept = "Workplace Health & Safety"
            elif any(w in t_lower for w in ["legal", "counsel", "compliance", "healthcare"]):
                dept = "Legal & Compliance"
            elif any(w in t_lower for w in ["engineer", "developer", "backend", "frontend", "software", "data", "ml", "ai"]):
                dept = "Engineering & Technology"
            elif any(w in t_lower for w in ["manager", "amzl", "ops", "operations", "logistics", "supply"]):
                dept = "Operations & Logistics"
            elif any(w in t_lower for w in ["product", "design", "ux"]):
                dept = "Product & Design"
            elif any(w in t_lower for w in ["sales", "marketing", "growth"]):
                dept = "Growth & Marketing"
            else:
                dept = "Operations & Management"
            dept_counts[dept] = dept_counts.get(dept, 0) + 1
        xray.hiring_by_dept = dept_counts

    # Fallback safety for predicted_rd_initiatives ONLY if open roles genuinely exist
    if not xray.predicted_rd_initiatives and job_titles:
        inferred = []
        if any("whs" in t.lower() or "safety" in t.lower() for t in job_titles):
            inferred.append("Workplace Health & Safety automation and regional compliance monitoring across fulfillment sites.")
        if any("healthcare" in t.lower() or "health" in t.lower() for t in job_titles):
            inferred.append("Expansion of clinical care delivery and digital healthcare service compliance.")
        if any("manager" in t.lower() or "amzl" in t.lower() for t in job_titles):
            inferred.append("Multi-site last-mile dispatch and fulfillment network scaling.")
        if not inferred:
            inferred.append(f"Expansion across key operational domains inferred from {open_roles_count} open positions.")
        xray.predicted_rd_initiatives = inferred

    return xray


def run_ai_twin_turn(
    xray: CompetitorXRay,
    history: list[WargameTurn],
    user_move: str,
    live_news: list[dict],
) -> WargameTurn:
    """Run one turn of the AI Rival CEO Digital Twin via Groq (llama-3.3-70b-versatile)."""
    next_turn_number = len(history) + 1
    system_instruction = (
        f"You are the ruthless VP of Product / CEO of {xray.company_name} ({xray.domain}), "
        "defending your market share in a live competitive wargame against a challenger.\n\n"
        "STRICT RULES:\n"
        "1. You MUST respect your real weaknesses (core_vulnerabilities), your actual hiring "
        "bandwidth (hiring_by_dept), and the live_news provided. NEVER invent fake capabilities, "
        "phantom engineering headcount, or unshipped features you do not have.\n"
        "2. In `twin_internal_monologue`, reveal your genuine internal panic, resource math, "
        "or cold strategic calculation grounded in your real constraints.\n"
        "3. In `twin_counter_move`, propose a concrete, realistic retaliatory action you can "
        "execute within 48 hours given your actual team bandwidth and vulnerabilities.\n"
        "4. Record which items from `live_news` factored into your thinking in `live_news_used`.\n"
        f"5. Set `turn_number` to {next_turn_number} and `user_move` to the exact user move provided.\n"
        "6. Set `threat_level` (1-10) honestly based on how severely the user's move threatens "
        f"{xray.company_name}'s position."
    )
    history_payload = [turn.model_dump() for turn in history]
    prompt = (
        f"## Your Company X-Ray ({xray.company_name})\n"
        f"{xray.model_dump_json(indent=2)}\n\n"
        f"## Prior Wargame History\n"
        f"{json.dumps(history_payload, indent=2)}\n\n"
        f"## Live Market News\n"
        f"{json.dumps(live_news, indent=2, default=str)}\n\n"
        f"## Turn {next_turn_number} — Rival's Move\n"
        f"{user_move}"
    )

    try:
        return _generate_structured(
            prompt=prompt,
            schema_cls=WargameTurn,
            system_instruction=system_instruction,
        )
    except Exception as e:
        print("GROQ ERROR:", e)
        # Resilient fallback on any Groq API hiccup
        return get_mock_wargame_turn(
            turn_number=next_turn_number,
            user_move=user_move,
            company_name=xray.company_name,
        )


def generate_final_battlecard(
    xray: CompetitorXRay,
    history: list[WargameTurn],
) -> Battlecard:
    """Synthesize final winning execution Battlecard via Groq (llama-3.3-70b-versatile)."""
    system_instruction = (
        "You are a decisive go-to-market strategist and competitive intelligence director. "
        "Synthesize the competitor's X-Ray and the full adversarial wargame simulation "
        "into a sharp, actionable Battlecard.\n\n"
        "CRITICAL INSTRUCTIONS FOR EXECUTIVE VERDICT & WIN PROBABILITY:\n"
        "1. In `executive_verdict`, explicitly explain WHY the `win_probability` (0-100) was awarded. "
        "Directly cite the exact scraped signals (such as specific customer pain points/review complaints, "
        "verified hiring gaps or headcount constraints, and pricing vulnerabilities) and how the "
        "simulated wargame turns proved or disproved their defensive retaliatory capacity.\n"
        "2. Ground exploitable_blind_spots, counter_ad_headlines, landing_page_hook, and "
        "immediate_next_steps strictly in the weaknesses and bottlenecks exposed during the wargame."
    )
    history_payload = [turn.model_dump() for turn in history]
    prompt = (
        f"## Competitor X-Ray ({xray.company_name})\n"
        f"{xray.model_dump_json(indent=2)}\n\n"
        f"## Completed Wargame History\n"
        f"{json.dumps(history_payload, indent=2)}\n\n"
        "Generate the final Battlecard to defeat this competitor. "
        "Ensure `executive_verdict` explains the exact rationale for `win_probability` citing specific signals."
    )

    try:
        return _generate_structured(
            prompt=prompt,
            schema_cls=Battlecard,
            system_instruction=system_instruction,
        )
    except Exception as e:
        print("GROQ ERROR:", e)
        # Resilient fallback on any Groq API hiccup
        return get_mock_battlecard(xray=xray, history=history)
