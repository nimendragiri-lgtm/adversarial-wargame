import json
import os
from pathlib import Path
from typing import Any, Optional, TypeVar

from dotenv import find_dotenv, load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel

from schemas import Battlecard, CompetitorXRay, WargameTurn

MODEL_NAME = "gemini-2.5-flash"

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


def _get_client() -> genai.Client:
    """Initialize and return a Google GenAI client using GEMINI_API_KEY with v1beta."""
    _load_env()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set in the environment or .env file.")
    return genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})


def _clean_schema(schema: Any) -> Any:
    """Recursively strip additionalProperties to satisfy SDK restrictions on dict types."""
    if isinstance(schema, dict):
        return {
            k: _clean_schema(v)
            for k, v in schema.items()
            if k not in ("additionalProperties", "additional_properties")
        }
    if isinstance(schema, list):
        return [_clean_schema(v) for v in schema]
    return schema


def _generate_structured(
    prompt: str,
    schema_cls: type[T],
    system_instruction: Optional[str] = None,
) -> T:
    """Call Gemini with structured JSON output and return a validated Pydantic model."""
    client = _get_client()
    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        response_mime_type="application/json",
        response_schema=schema_cls,
    )
    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=config,
        )
    except ValueError:
        # Fallback for schemas with dict fields (e.g. dict[str, int]) where
        # google-genai's response_schema rejects additionalProperties.
        config = types.GenerateContentConfig(
            system_instruction=system_instruction,
            response_mime_type="application/json",
            response_schema=_clean_schema(schema_cls.model_json_schema()),
        )
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=config,
        )
    if response.parsed is not None:
        if isinstance(response.parsed, schema_cls):
            return response.parsed
        if isinstance(response.parsed, dict):
            return schema_cls.model_validate(response.parsed)
    if not response.text:
        raise ValueError(f"Empty response from Gemini when generating {schema_cls.__name__}.")
    return schema_cls.model_validate_json(response.text)


def build_competitor_xray(raw_signals: dict) -> CompetitorXRay:
    # Normalize jobs from raw_signals
    raw_jobs = raw_signals.get("jobs", [])
    if not raw_jobs and "linkedin_jobs" in raw_signals:
        raw_jobs = raw_signals.get("linkedin_jobs", [])

    job_titles: list[str] = []
    if isinstance(raw_jobs, list):
        for item in raw_jobs:
            if isinstance(item, dict):
                title = item.get("job_position") or item.get("title") or item.get("position")
                if title:
                    job_titles.append(str(title).strip())
            elif isinstance(item, str) and item.strip():
                job_titles.append(item.strip())

    open_roles_count = len(job_titles) if job_titles else (len(raw_jobs) if isinstance(raw_jobs, list) else 0)

    # Normalize raw_signals for clean JSON prompt
    normalized_signals = dict(raw_signals)
    if job_titles:
        normalized_signals["jobs"] = job_titles
        normalized_signals["open_job_positions"] = job_titles
    normalized_signals["open_roles_count"] = open_roles_count
    normalized_signals["hiring_velocity"] = open_roles_count

    system_instruction = (
        "You are an elite competitive intelligence analyst. "
        "Analyze the provided raw competitor signals and produce a rigorous, "
        "evidence-backed CompetitorXRay. Base every claim strictly on the supplied "
        "signals—do not fabricate quotes, headcount numbers, pricing, or URLs. "
        f"CRITICAL REQUIREMENT: The company has exactly {open_roles_count} verified open job roles: "
        f"{', '.join(job_titles) if job_titles else 'None'}. "
        f"You MUST categorize all {open_roles_count} roles into `hiring_by_dept` (Department name -> count) "
        f"so that sum(hiring_by_dept.values()) equals {open_roles_count} (never 0 when open roles exist). "
        "Infer predicted_rd_initiatives from these specific job positions and hiring patterns, "
        "and identify core_vulnerabilities that expose real operational or product weaknesses."
    )
    prompt = (
        "Synthesize the following raw competitor signals into a structured CompetitorXRay:\n\n"
        f"Target Company: {raw_signals.get('company_name', '')} ({raw_signals.get('domain', '')})\n"
        f"Open Roles Count / Hiring Velocity: {open_roles_count}\n"
        f"Extracted Job Positions ({open_roles_count} roles):\n"
        + "\n".join(f"- {title}" for title in job_titles)
        + "\n\nFull Signals JSON:\n"
        + json.dumps(normalized_signals, indent=2, default=str)
    )
    xray = _generate_structured(
        prompt=prompt,
        schema_cls=CompetitorXRay,
        system_instruction=system_instruction,
    )

    # Fallback safety: ensure hiring_by_dept reflects open_roles_count if LLM returned 0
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

    # Fallback safety for predicted_rd_initiatives if empty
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
    next_turn_number = len(history) + 1
    system_instruction = (
        f"You are the ruthless VP of Product / CEO of {xray.company_name} ({xray.domain}), "
        "defending your market share in a live competitive wargame.\n\n"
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
    return _generate_structured(
        prompt=prompt,
        schema_cls=WargameTurn,
        system_instruction=system_instruction,
    )


def generate_final_battlecard(
    xray: CompetitorXRay,
    history: list[WargameTurn],
) -> Battlecard:
    system_instruction = (
        "You are a decisive go-to-market strategist and competitive intelligence director. "
        "Synthesize the competitor's X-Ray and the full adversarial wargame simulation "
        "into a sharp, actionable Battlecard. Ground win_probability (0-100), "
        "exploitable_blind_spots, counter_ad_headlines, landing_page_hook, and "
        "immediate_next_steps in the weaknesses and bottlenecks exposed during the wargame."
    )
    history_payload = [turn.model_dump() for turn in history]
    prompt = (
        f"## Competitor X-Ray ({xray.company_name})\n"
        f"{xray.model_dump_json(indent=2)}\n\n"
        f"## Completed Wargame History\n"
        f"{json.dumps(history_payload, indent=2)}\n\n"
        "Generate the final Battlecard to defeat this competitor."
    )
    return _generate_structured(
        prompt=prompt,
        schema_cls=Battlecard,
        system_instruction=system_instruction,
    )
