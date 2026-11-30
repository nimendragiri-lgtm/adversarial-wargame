import json
import os
from pathlib import Path
from typing import Optional, TypeVar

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
    """Initialize and return a Google GenAI client using GEMINI_API_KEY."""
    _load_env()
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY is not set in the environment or .env file.")
    return genai.Client(api_key=api_key)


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
            response_json_schema=schema_cls.model_json_schema(),
        )
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt,
            config=config,
        )
    if response.parsed is not None and isinstance(response.parsed, schema_cls):
        return response.parsed
    if not response.text:
        raise ValueError(f"Empty response from Gemini when generating {schema_cls.__name__}.")
    return schema_cls.model_validate_json(response.text)


def build_competitor_xray(raw_signals: dict) -> CompetitorXRay:
    system_instruction = (
        "You are an elite competitive intelligence analyst. "
        "Analyze the provided raw competitor signals and produce a rigorous, "
        "evidence-backed CompetitorXRay. Base every claim strictly on the supplied "
        "signals—do not fabricate quotes, headcount numbers, pricing, or URLs. "
        "Infer predicted_rd_initiatives from hiring patterns and job descriptions, "
        "and identify core_vulnerabilities that expose real operational or product weaknesses."
    )
    prompt = (
        "Synthesize the following raw competitor signals into a structured CompetitorXRay:\n\n"
        f"{json.dumps(raw_signals, indent=2, default=str)}"
    )
    return _generate_structured(
        prompt=prompt,
        schema_cls=CompetitorXRay,
        system_instruction=system_instruction,
    )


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
