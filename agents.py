"""Groq-powered analysis agents.

What changed vs. the old version
  * ROOT CAUSE of the fake "Final checkout price jumped..." quotes and the generic
    "mandatory annual lock-ins" vulnerabilities: build_competitor_xray() sent a prompt that
    embedded the whole signals payload twice (14k+ chars of markdown + raw profile + ...),
    the Groq call failed (413/429 request-too-large or validation error), the exception was
    swallowed and a *hardcoded* fallback silently replaced the analysis.
    Now: prompts are compacted and auto-shrink on size errors, validation errors get one
    repair attempt, and if the LLM still fails we return a clearly-labelled DEGRADED x-ray
    built only from real scraped data (no invented quotes, no boilerplate vulnerabilities).
  * Evidence quotes are verified against the scraped reviews; unsupported ones are dropped.
  * hiring_by_dept is validated to sum to the real role count (deterministic classifier fallback).
  * Wargame / battlecard never fall back to mock data; they raise, and the UI shows the error.
  * Model list is discovered from Groq at runtime (the old list contained an id that does not exist).
  * Every prompt carries today's date so the model reasons about recency.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional, TypeVar

from dotenv import find_dotenv, load_dotenv
from groq import Groq
from pydantic import BaseModel

from schemas import Battlecard, CompetitorXRay, PainPoint, WargameTurn

T = TypeVar("T", bound=BaseModel)

PREFERRED_MODELS = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "openai/gpt-oss-20b", "llama-3.1-8b-instant"]
MODEL_NAME = PREFERRED_MODELS[0]  # kept for backwards compatibility

BUSINESS_MODEL_RULE = (
    "BUSINESS-MODEL RULE: First infer from the firmographics and pricing content whether the company is B2C consumer, "
    "B2B/SaaS, a marketplace, or a platform. Use only that model's vocabulary. NEVER mention annual contracts, sales "
    "cycles, enterprise/mid-market customers, SLAs or G2 unless they appear in the provided data."
)


def _today() -> str:
    return datetime.now().strftime("%B %d, %Y")


# ---------------------------------------------------------------------------
# Client / model discovery
# ---------------------------------------------------------------------------
def _load_env() -> None:
    env_path = find_dotenv(usecwd=True)
    if not env_path:
        for parent in Path(__file__).resolve().parents:
            if (parent / ".env").is_file():
                env_path = str(parent / ".env")
                break
    if env_path:
        load_dotenv(env_path)


def _get_client() -> Groq:
    _load_env()
    key = os.getenv("GROQ_API_KEY")
    if not key:
        raise ValueError("GROQ_API_KEY is not set in the environment or .env file.")
    return Groq(api_key=key)


_models_cache: dict = {"at": 0.0, "ids": []}


def _candidate_models(client: Groq) -> list[str]:
    """Env override first, then preferred models that Groq says are actually available."""
    if time.time() - _models_cache["at"] > 3600:
        try:
            _models_cache["ids"] = [m.id for m in client.models.list().data]
            _models_cache["at"] = time.time()
        except Exception:
            _models_cache["ids"] = []
    available = set(_models_cache["ids"])
    ordered = [os.getenv("GROQ_MODEL", "").strip()] + PREFERRED_MODELS
    picked = [m for m in dict.fromkeys(ordered) if m and (not available or m in available)]
    return picked or PREFERRED_MODELS


class LLMError(RuntimeError):
    pass


def _strip_fences(text: str) -> str:
    t = text.strip()
    t = re.sub(r"^```(?:json)?", "", t).strip()
    return re.sub(r"```$", "", t).strip()


def _schema_for_prompt(schema_cls: type[BaseModel]) -> str:
    schema = schema_cls.model_json_schema()
    for hidden in ("generation_mode", "generation_note"):
        schema.get("properties", {}).pop(hidden, None)
    return json.dumps(schema)


def _generate_structured(prompt_for_scale: Callable[[float], str], schema_cls: type[T], system_instruction: str,
                         scales: tuple[float, ...] = (1.0, 0.6, 0.35)) -> T:
    """Call Groq; shrink the prompt on 'too large' errors; try next model on other errors;
    give invalid JSON one repair attempt. Raises LLMError with every failure listed."""
    client = _get_client()
    system = (f"{system_instruction}\n\nToday's date: {_today()}.\n\nRespond ONLY with one raw JSON object matching this "
              f"JSON schema (no markdown, no commentary):\n{_schema_for_prompt(schema_cls)}")
    errors: list[str] = []

    for scale in scales:
        prompt = prompt_for_scale(scale)
        too_large = False
        for model in _candidate_models(client):
            messages = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
            for attempt in range(2):  # 2nd attempt = JSON repair
                try:
                    comp = client.chat.completions.create(
                        model=model, messages=messages, temperature=0.2, max_tokens=3500,
                        response_format={"type": "json_object"},
                    )
                    content = comp.choices[0].message.content or ""
                    try:
                        return schema_cls.model_validate_json(_strip_fences(content))
                    except Exception as ve:
                        errors.append(f"{model} validation: {str(ve)[:160]}")
                        messages += [{"role": "assistant", "content": content[:6000]},
                                     {"role": "user", "content": f"That JSON failed validation: {str(ve)[:400]}. Return the corrected JSON only."}]
                        continue
                except Exception as exc:
                    msg = str(exc)
                    errors.append(f"{model}: {msg[:160]}")
                    if any(s in msg.lower() for s in ("413", "too large", "reduce your", "context length", "tokens per minute")):
                        too_large = True
                    break
            if too_large:
                break
    raise LLMError(" | ".join(errors[-6:]) or "No response from Groq")


@lru_cache(maxsize=256)
def suggest_parent_company(company_name: str, domain: str) -> Optional[str]:
    """Used only as a *search hint* for ticker resolution (verified later against a live quote)."""
    try:
        client = _get_client()
        comp = client.chat.completions.create(
            model=_candidate_models(client)[0], temperature=0, max_tokens=80,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content":
                       f'Brand: "{company_name}" ({domain}). If this brand is owned by, or is a division of, a publicly '
                       'listed company and you are CERTAIN, answer {"listed": true, "name": "<legal name of the listed '
                       'company>"}. Otherwise answer {"listed": false, "name": ""}. JSON only.'}],
        )
        data = json.loads(_strip_fences(comp.choices[0].message.content or "{}"))
        return data.get("name") if data.get("listed") and data.get("name") else None
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Deterministic helpers (used for validation / degraded mode — never to invent insight)
# ---------------------------------------------------------------------------
_DEPT_RULES: list[tuple[str, str]] = [
    ("Workplace Safety & Facilities", r"\b(whs|ehs|safety|facilit\w*|workplace|environmental)\b"),
    ("Legal, Risk & Compliance", r"\b(legal|counsel|complian\w*|regulat\w*|privacy|risk|audit\w*|policy)\b"),
    ("Engineering & Software", r"\b(engineer\w*|develop\w*|software|backend|frontend|full[- ]?stack|devops|sre|architect\w*|sdet|firmware|android|ios|platform|infrastructure|security)\b"),
    ("Data & AI", r"\b(data|machine learning|ml|ai|scien\w*|analy\w*|research\w*)\b"),
    ("Product & Design", r"\b(product|design\w*|ux|ui)\b"),
    ("Sales & Partnerships", r"\b(sales|account executive|business development|partner\w*|revenue|solutions)\b"),
    ("Marketing & Growth", r"\b(market\w*|growth|brand|content|seo|communications|pr)\b"),
    ("Customer Support & Success", r"\b(support|customer|success|service|care)\b"),
    ("Finance & Accounting", r"\b(financ\w*|account\w*|controller|tax|treasury|fp&a)\b"),
    ("People & Recruiting", r"\b(recruit\w*|talent|hr|people|human resources)\b"),
    ("Operations & Supply Chain", r"\b(operat\w*|ops|logistic\w*|supply|fulfil\w*|warehouse|delivery|procurement|store|site)\b"),
    ("Leadership & Management", r"\b(director|head of|vp|vice president|chief|manager|lead)\b"),
]


def classify_department(title: str) -> str:
    t = (title or "").lower()
    for dept, pattern in _DEPT_RULES:
        if re.search(pattern, t):
            return dept
    return "Other"


def _count_by_dept(titles: list[str]) -> dict[str, int]:
    out: dict[str, int] = {}
    for t in titles:
        d = classify_department(t)
        out[d] = out.get(d, 0) + 1
    return out


def _words(s: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9']+", (s or "").lower()) if len(w) > 2]


def _quote_core(q: str) -> str:
    q = re.split(r"\s+[—–-]\s+(?=[A-Z][a-z]+ ?[A-Za-z ]*$)", q.strip())[0]
    return q.strip(" \"'“”")


def _evidence_supported(quote: str, corpus_words: set[str]) -> bool:
    w = _words(_quote_core(quote))
    return len(w) >= 4 and sum(x in corpus_words for x in w) / len(w) >= 0.8


_PAIN_CATEGORIES = [
    ("Pricing & Fees", r"price|pricing|fee|charge|cost|expensive|surcharge|renew|subscription|refund"),
    ("Delivery & Fulfillment", r"deliver|shipping|late|delay|order|package|missing"),
    ("Customer Support", r"support|service|agent|ticket|response|resolution|complain"),
    ("Product Quality & Reliability", r"bug|crash|slow|quality|broken|glitch|app"),
]


def _guess_category(text: str) -> str:
    for cat, pat in _PAIN_CATEGORIES:
        if re.search(pat, text.lower()):
            return cat
    return "General Customer Friction"


# ---------------------------------------------------------------------------
# X-Ray
# ---------------------------------------------------------------------------
def _clean_md(text: str, limit: int) -> str:
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text or "")
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", "", text)
    return re.sub(r"\n{2,}|[ \t]{2,}", "\n", text).strip()[:limit]


def _job_lines(raw_signals: dict) -> list[tuple[str, str]]:
    out = []
    for j in raw_signals.get("jobs", []) or []:
        if isinstance(j, dict):
            title = j.get("job_position") or j.get("title") or j.get("position")
            if title:
                loc = f", {j['location']}" if j.get("location") else ""
                out.append((str(title).strip(), f"{str(title).strip()} [{j.get('source', 'Job Board')}{loc}]"))
        elif isinstance(j, str) and j.strip():
            out.append((j.strip(), j.strip()))
    return out


def _xray_prompt(raw: dict, job_lines: list[tuple[str, str]], scale: float) -> str:
    firmo = {k: v for k, v in (raw.get("firmographics") or {}).items() if k not in ("raw_profile",)}
    stocks = {k: v for k, v in (raw.get("stocks") or {}).items() if v not in ("", None, {}, [])}
    reviews = [{k: r.get(k) for k in ("title", "snippet", "link", "source")} for r in (raw.get("complaints") or [])[: max(2, int(8 * scale))]]
    news = [{k: n.get(k) for k in ("title", "source", "date")} for n in (raw.get("news") or [])[: max(2, int(6 * scale))]]
    skus = [{k: s.get(k) for k in ("title", "price")} for s in (raw.get("google_shopping") or [])[: max(1, int(5 * scale))]]
    cap = max(8, int(60 * scale))
    return (
        f"## Target: {raw.get('company_name', '')} ({raw.get('domain', '')}) — data fetched {raw.get('fetched_at', 'just now')}\n\n"
        f"### Pillar 1 — Open roles ({len(job_lines)} total; breakdown {json.dumps(raw.get('jobs_breakdown', {}))}):\n"
        + "\n".join(f"- {line}" for _, line in job_lines[:cap])
        + (f"\n... plus {len(job_lines) - cap} more roles (still count them)" if len(job_lines) > cap else "")
        + f"\n\n### Pillar 2 — Firmographics:\n{json.dumps(firmo, default=str)}\n\n"
        f"### Pillar 3 — Market data:\n{json.dumps(stocks, default=str)}\n\n"
        f"### Pillar 4 — Pricing / positioning page text (cleaned):\n{_clean_md(raw.get('scrape', ''), int(3500 * scale)) or '(none captured)'}\n"
        f"Shopping SKUs: {json.dumps(skus, default=str)}\n\n"
        f"### Pillar 5 — Unfiltered reviews (the ONLY allowed source of evidence_quote):\n{json.dumps(reviews, default=str)}\n"
        f"Headlines: {json.dumps(news, default=str)}\n"
    )


def build_competitor_xray(raw_signals: dict) -> CompetitorXRay:
    job_lines = _job_lines(raw_signals)
    titles = [t for t, _ in job_lines]
    n_roles = len(titles)
    company = raw_signals.get("company_name") or "Target"

    system = (
        "You are an elite competitive-intelligence analyst. Build a CompetitorXRay strictly from the provided data.\n\n"
        f"{BUSINESS_MODEL_RULE}\n\n"
        "EVIDENCE RULE: every evidence_quote must be copied VERBATIM from a Pillar 5 review snippet (set source_url to that review's link). "
        "If fewer than 3 real quotes exist, return fewer pain points — an empty list is acceptable. Never pad.\n"
        "VULNERABILITY RULE: each core_vulnerability must cite a specific pain point, hiring pattern or pricing fact from the data. "
        "No generic boilerplate. If the data supports none, return an empty list.\n"
        f"HIRING RULE: hiring_by_dept values must sum to exactly {n_roles}. Use specific department names (not a catch-all 'Operations & Management').\n"
        "R&D RULE: predicted_rd_initiatives must be inferred from specific job titles/specs; name the titles that support each. Empty list if unsupported.\n"
        "PRICING RULE: pricing_summary must quote real plan names/prices found on the page; otherwise say 'Pricing not published on the scraped pages.'\n"
        "recent_seo_pages: copy URLs only from the data (max 4); empty list if none.\n"
        "Never fabricate quotes, numbers or URLs."
    )

    try:
        xray = _generate_structured(lambda s: _xray_prompt(raw_signals, job_lines, s), CompetitorXRay, system)
    except Exception as exc:
        print("GROQ ERROR (x-ray):", exc)
        return _degraded_xray(raw_signals, titles, f"Analysis model unavailable: {str(exc)[:220]}")

    xray.company_name, xray.domain = company, raw_signals.get("domain") or xray.domain
    xray.generation_mode, xray.generation_note = "llm", ""

    # 1) hiring must reconcile with the scraped role count
    if n_roles and sum(xray.hiring_by_dept.values()) != n_roles:
        xray.hiring_by_dept = _count_by_dept(titles)
        xray.generation_note = "Department split computed by rule-based classifier (model counts did not reconcile)."
    elif not n_roles:
        xray.hiring_by_dept = {}

    # 2) drop evidence the reviews do not actually contain
    corpus = " ".join(f"{r.get('title', '')} {r.get('snippet', '')}" for r in (raw_signals.get("complaints") or []))
    corpus_words = set(_words(corpus))
    links = {r.get("link") for r in (raw_signals.get("complaints") or [])}
    kept = []
    for pp in xray.top_pain_points:
        if _evidence_supported(pp.evidence_quote, corpus_words):
            if pp.source_url and pp.source_url not in links:
                pp.source_url = ""
            kept.append(pp)
    dropped = len(xray.top_pain_points) - len(kept)
    xray.top_pain_points = kept
    if dropped:
        xray.generation_note = (xray.generation_note + f" {dropped} unverifiable pain point(s) removed.").strip()
    return xray


def _degraded_xray(raw: dict, titles: list[str], reason: str) -> CompetitorXRay:
    """Built ONLY from scraped facts. No invented quotes, bets or boilerplate vulnerabilities."""
    pains = []
    for r in (raw.get("complaints") or [])[:4]:
        snip = (r.get("snippet") or "").strip()
        if snip:
            pains.append(PainPoint(category=_guess_category(f"{r.get('title', '')} {snip}"),
                                   summary=(r.get("title") or "Customer feedback")[:140],
                                   evidence_quote=snip[:300], source_url=r.get("link", "")))
    stocks = raw.get("stocks") or {}
    stock_line = ""
    if str(stocks.get("status", "")).startswith("Publicly Traded") and stocks.get("price"):
        stock_line = f"Publicly traded ({stocks.get('symbol', '')}) at {stocks['price']} {stocks.get('price_movement', '')}. ".strip() + " "
    return CompetitorXRay(
        company_name=raw.get("company_name") or "Target", domain=raw.get("domain") or "",
        hiring_by_dept=_count_by_dept(titles), predicted_rd_initiatives=[], top_pain_points=pains,
        recent_seo_pages=[s for s in (raw.get("seo") or []) if isinstance(s, str)][:4],
        pricing_summary=f"{stock_line}AI pricing analysis unavailable — raw pricing page text is available in the expander.",
        core_vulnerabilities=[], generation_mode="degraded", generation_note=reason,
    )


# ---------------------------------------------------------------------------
# Wargame
# ---------------------------------------------------------------------------
def _xray_brief(xray: CompetitorXRay) -> str:
    return xray.model_dump_json(indent=1, exclude={"recent_seo_pages", "generation_mode", "generation_note"})


def _history_brief(history: list[WargameTurn]) -> str:
    return json.dumps([{"turn": t.turn_number, "user_move": t.user_move, "counter_move": t.twin_counter_move,
                        "threat": t.threat_level, "monologue": t.twin_internal_monologue[:300]} for t in history[-4:]])


def run_ai_twin_turn(xray: CompetitorXRay, history: list[WargameTurn], user_move: str, live_news: list[dict]) -> WargameTurn:
    n = len(history) + 1
    headlines = [x.get("title", "") for x in live_news if isinstance(x, dict) and x.get("title")]
    system = (
        f"You are the ruthless CEO of {xray.company_name} ({xray.domain}) defending market share in a live wargame.\n\n"
        f"{BUSINESS_MODEL_RULE}\n\n"
        "RULES:\n1. Respect your real weaknesses (core_vulnerabilities), real hiring bandwidth (hiring_by_dept) and the live news. "
        "Never invent capabilities, headcount or shipped features.\n"
        "2. twin_internal_monologue: genuine resource math and strategic calculation grounded in those constraints.\n"
        "3. twin_counter_move: one concrete, realistic action executable within 48 hours.\n"
        "4. live_news_used: copy the EXACT headline text of items that influenced you (empty list if none did).\n"
        f"5. turn_number = {n}; user_move = the exact move provided.\n"
        f"6. threat_level 1-10 reflects how severely the move threatens {xray.company_name}."
        + ("\n7. The X-ray has no verified vulnerabilities; reason only from hiring, pricing and news and say so." if not xray.core_vulnerabilities else "")
    )

    def prompt(scale: float) -> str:
        news = [{k: x.get(k) for k in ("title", "source", "date", "snippet")} for x in live_news[: max(3, int(8 * scale))]]
        return (f"## Your company X-ray\n{_xray_brief(xray)}\n\n## Prior turns\n{_history_brief(history)}\n\n"
                f"## Live market news (fetched now)\n{json.dumps(news, default=str)}\n\n## Turn {n} — rival's move\n{user_move}")

    turn = _generate_structured(prompt, WargameTurn, system)
    turn.turn_number, turn.user_move = n, user_move
    low = [h.lower() for h in headlines]
    turn.live_news_used = [h for h in turn.live_news_used if any(h.lower() in x or x in h.lower() for x in low)]
    return turn


def generate_final_battlecard(xray: CompetitorXRay, history: list[WargameTurn]) -> Battlecard:
    system = (
        f"You are a decisive go-to-market strategist advising the CHALLENGER (the user) on defeating the RIVAL, {xray.company_name}.\n\n"
        f"{BUSINESS_MODEL_RULE}\n\n"
        "POV RULE: everything in the X-ray (hiring, roles, R&D bets) belongs to the RIVAL. Never tell the user to deploy the rival's staff; "
        "write next steps from the challenger's side (e.g. recruit from the rival's understaffed teams, exploit their bottlenecks).\n"
        "1. executive_verdict must explain WHY win_probability (0-100) was awarded, citing specific scraped signals and how the wargame turns "
        "proved or disproved the rival's ability to retaliate.\n"
        "2. Ground blind spots, headlines, landing_page_hook and next steps ONLY in weaknesses exposed in the data or the wargame. "
        "If the evidence is thin, say so and keep win_probability moderate."
    )

    def prompt(scale: float) -> str:
        return (f"## RIVAL: {xray.company_name} (not the user's company)\n{_xray_brief(xray)}\n\n"
                f"## Wargame history\n{_history_brief(history) if scale < 1 else json.dumps([t.model_dump() for t in history[-6:]])}\n\n"
                "Generate the final Battlecard.")

    return _generate_structured(prompt, Battlecard, system)
