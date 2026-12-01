"""Live OSINT engine (5 concurrent pillars). Everything is fetched at request time.

What changed vs. the old version (see FIXES.md for the full list)
  * No hardcoded ticker map: the listing is resolved dynamically (Yahoo search ->
    optional Groq "who is the listed parent?" hint -> verified by a live Yahoo quote).
  * Live price + REAL day-over-day % change (Scrapingdog's google_finance returns
    percentage=null and value==price, which is what produced "$295.16 (N/A)").
  * Job results are filtered to the target company (LinkedIn/ATS keyword search returns
    other companies' postings) and de-duplicated by title+location, not title only.
  * Review search query was malformed (un-parenthesised OR/site:) and returned nothing,
    which made the old code fall back to fabricated quotes. Now two proper queries.
  * LinkedIn slug is discovered (domain label, then name) instead of assuming domain==slug.
  * Responses carry `fetched_at` and per-pillar `diagnostics`; nothing fails silently.
  * `force_refresh=True` bypasses the TTL cache.
"""
from __future__ import annotations

import concurrent.futures as cf
import logging
import os
import re
import threading
import time
from datetime import datetime, timezone
from difflib import SequenceMatcher
from typing import Any, Callable, Optional
from urllib.parse import urlparse

import httpx
from dotenv import load_dotenv

from cache_manager import get_cached_response, save_cached_response, scrub

load_dotenv()
log = logging.getLogger("scraper_engine")

SD = "https://api.scrapingdog.com"
YAHOO_SEARCH = "https://query2.finance.yahoo.com/v1/finance/search"
YAHOO_CHART = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
BROWSER_UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def _get_api_key() -> str:
    return os.getenv("SCRAPINGDOG_API_KEY", "")


# ---------------------------------------------------------------------------
# Alias dict (unchanged behaviour: lets old code keep using signals["reviews"] etc.)
# ---------------------------------------------------------------------------
class SignalsDict(dict):
    _ALIASES = {
        "seo_results": "seo", "seo_data": "seo", "recent_seo_pages": "seo",
        "reviews": "complaints", "reviews_complaints": "complaints", "complaints_data": "complaints",
        "unfiltered_reviews": "complaints", "reddit_reviews": "complaints",
        "linkedin_jobs": "jobs", "jobs_data": "jobs", "all_jobs": "jobs",
        "website": "scrape", "website_content": "scrape", "scrape_data": "scrape",
        "pricing_markdown": "scrape", "profile": "firmographics", "company_profile": "firmographics",
        "market_health": "stocks", "finance": "stocks", "stock_data": "stocks",
        "shopping": "google_shopping", "skus": "google_shopping",
    }

    def _resolve(self, key):
        if dict.__contains__(self, key):
            return key
        alias = self._ALIASES.get(key) if isinstance(key, str) else None
        return alias if alias and dict.__contains__(self, alias) else None

    def __getitem__(self, key):
        r = self._resolve(key)
        return dict.__getitem__(self, r if r is not None else key)

    def get(self, key, default=None):
        r = self._resolve(key)
        return dict.get(self, r, default) if r is not None else default

    def __contains__(self, key):
        return self._resolve(key) is not None


# ---------------------------------------------------------------------------
# HTTP + cache
# ---------------------------------------------------------------------------
# Scrapingdog rate-limits bursts (HTTP 429). Cap how many of OUR requests to it are in flight at once.
# Override with SCRAPINGDOG_CONCURRENCY in .env if your plan allows more.
_SD_SLOTS = threading.BoundedSemaphore(max(1, int(os.getenv("SCRAPINGDOG_CONCURRENCY", "3"))))
_RETRY_STATUS = (429, 500, 502, 503, 504)
_MAX_ATTEMPTS = 4
# Scrapingdog also reports transient upstream failures as HTTP 400 ("Something went wrong, please try again").
_TRANSIENT_400 = ("went wrong", "try again", "please try")


def _request(url: str, params: dict, headers: Optional[dict] = None, expect: str = "json"):
    """GET with retries (exponential backoff, honours Retry-After) on timeouts / 429 / 5xx.
    Scrapingdog calls are throttled by a semaphore. Returns (data, error_str|None)."""
    is_sd = url.startswith(SD)
    last_err = None
    for attempt in range(_MAX_ATTEMPTS):
        wait = 1.5 * (2 ** attempt)  # 1.5s, 3s, 6s, 12s
        try:
            if is_sd:
                with _SD_SLOTS:  # released before any sleep so other threads can proceed
                    r = httpx.get(url, params=params, headers=headers, timeout=60.0, follow_redirects=True)
            else:
                r = httpx.get(url, params=params, headers=headers, timeout=45.0, follow_redirects=True)
            if r.status_code == 200:
                return (r.json() if expect == "json" else r.text), None
            last_err = f"HTTP {r.status_code}: {r.text[:140].replace(chr(10), ' ')}"
            transient_400 = (is_sd and r.status_code == 400 and "/scrape" not in url  # /scrape has its own fallbacks
                             and any(m in r.text.lower() for m in _TRANSIENT_400))
            if r.status_code not in _RETRY_STATUS and not transient_400:
                break
            try:
                wait = max(wait, min(float(r.headers.get("Retry-After", 0)), 20.0))
            except (TypeError, ValueError):
                pass
        except Exception as exc:  # network / JSON decode
            last_err = f"{type(exc).__name__}: {exc}"
        if attempt < _MAX_ATTEMPTS - 1:
            time.sleep(wait)
    return None, last_err


def _fetch(url: str, params: dict, *, expect="json", headers=None, force=False, diag: Optional[dict] = None, label=""):
    cached = get_cached_response(url, params, force_refresh=force)
    if cached is not None:
        return cached
    data, err = _request(url, params, headers, expect)
    if err:
        log.warning("%s failed: %s", label or url, scrub(err))
        if diag is not None:
            diag.setdefault("errors", []).append(f"{label or url.rsplit('/', 1)[-1]}: {scrub(err)}")
        return [] if expect == "json" else ""
    save_cached_response(url, params, data)
    return data


def _sd_json(path, params, force, diag, label):
    return _fetch(f"{SD}/{path}", {"api_key": _get_api_key(), **params}, force=force, diag=diag, label=label)


def _scrape_page(url: str, force: bool, diag: dict, label: str, optional: bool = False) -> str:
    """Scrape a page as markdown. Scrapingdog answers HTTP 400 when a dynamic render fails (or the page
    doesn't exist), so fall back to a static fetch, then stealth mode. Nothing is cached unless it succeeded.
    `optional=True` (e.g. /pricing, which many sites don't have) records a note instead of an error."""
    base = {"api_key": _get_api_key(), "url": url, "markdown": "true"}
    attempts = ({"dynamic": "true"}, {"dynamic": "false"}, {"dynamic": "false", "stealth_mode": "true"})
    errors: list[str] = []
    for extra in attempts:
        scratch: dict = {}
        out = _fetch(f"{SD}/scrape", {**base, **extra}, expect="text", force=force, diag=scratch, label=label)
        if out:
            return out
        errors += scratch.get("errors", [])
        # only 400-class failures benefit from a different render mode; rate limits were already retried
        if not any("HTTP 400" in e for e in scratch.get("errors", [])):
            break
    if errors:
        key = "notes" if optional else "errors"
        diag.setdefault(key, []).append(errors[-1] if not optional else f"{label}: page not available ({url})")
    return ""


# ---------------------------------------------------------------------------
# Small text helpers
# ---------------------------------------------------------------------------
_STOP = {"inc", "incorporated", "ltd", "limited", "llc", "plc", "corp", "corporation", "co", "company",
         "holdings", "group", "pvt", "private", "class", "a", "b", "c", "ordinary", "shares", "the", "com"}


def _tokens(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (s or "").lower()) if t not in _STOP}


def names_match(a: str, b: str) -> bool:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    if ta <= tb or tb <= ta:
        return True
    return SequenceMatcher(None, " ".join(sorted(ta)), " ".join(sorted(tb))).ratio() >= 0.84


def normalize_domain(domain: str) -> str:
    d = (domain or "").strip().lower()
    d = re.sub(r"^https?://", "", d)
    d = d.split("/")[0]
    return re.sub(r"^www\.", "", d)


def _domain_label(domain: str) -> str:
    return normalize_domain(domain).split(".")[0]


def _clean_job_title(raw: str) -> str:
    if not raw:
        return ""
    t = re.sub(r"\s*[-|–]\s*(Greenhouse|Lever|Workday|Indeed|Glassdoor|LinkedIn|Careers).*", "", raw, flags=re.I)
    t = re.sub(r"\s+at\s+.*", "", t, flags=re.I)
    return t.strip()


def _first_list(obj: Any, *keys: str) -> list:
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in keys:
            v = obj.get(k)
            if isinstance(v, list):
                return v
    return []


def _host(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Pillar 3 — dynamic listing resolution + live quote
# ---------------------------------------------------------------------------
_YAHOO_TO_GOOGLE_EXCH = {"NMS": "NASDAQ", "NGM": "NASDAQ", "NCM": "NASDAQ", "NYQ": "NYSE", "PCX": "NYSEARCA",
                         "ASE": "NYSEAMERICAN", "NSI": "NSE", "BSE": "BOM", "LSE": "LON", "TOR": "TSE",
                         "HKG": "HKG", "JPX": "TYO", "GER": "ETR", "FRA": "FRA", "PAR": "EPA", "AMS": "AMS"}
_CURRENCY = {"USD": "$", "INR": "₹", "EUR": "€", "GBP": "£", "JPY": "¥", "CNY": "¥", "KRW": "₩", "CAD": "C$", "AUD": "A$"}


def _yahoo_equities(query: str, force: bool, diag: dict) -> list[dict]:
    data = _fetch(YAHOO_SEARCH, {"q": query, "quotesCount": 8, "newsCount": 0}, headers=BROWSER_UA,
                  force=force, diag=diag, label="yahoo_search")
    return [q for q in _first_list(data, "quotes") if isinstance(q, dict) and q.get("quoteType") == "EQUITY"]


def _pick_equity(equities: list[dict], *names: str) -> Optional[dict]:
    for q in equities:
        label = f"{q.get('longname', '')} {q.get('shortname', '')}"
        if any(n and names_match(label, n) for n in names):
            return q
    return None


def _parent_hint(company_name: str, domain: str) -> Optional[str]:
    """Optional: ask the LLM which LISTED company owns this brand (e.g. Google -> Alphabet).
    The answer is only a search hint; it is verified against a live Yahoo quote afterwards."""
    try:
        from agents import suggest_parent_company  # lazy import avoids a circular dependency
        return suggest_parent_company(company_name, domain)
    except Exception:
        return None


def resolve_listing(company_name: str, domain: str, force=False, diag=None, ticker_override: str = "") -> Optional[dict]:
    diag = diag if diag is not None else {}
    if ticker_override.strip():
        sym = ticker_override.strip()
        return {"yahoo_symbol": sym, "name": company_name, "how": "user override"}
    label = _domain_label(domain)
    for query in dict.fromkeys([company_name, label]):
        hit = _pick_equity(_yahoo_equities(query, force, diag), company_name, label)
        if hit:
            return {"yahoo_symbol": hit["symbol"], "name": hit.get("longname") or hit.get("shortname"),
                    "yahoo_exch": hit.get("exchange"), "how": "name match"}
    parent = _parent_hint(company_name, domain)
    if parent:
        hit = _pick_equity(_yahoo_equities(parent, force, diag), parent)
        if hit:
            return {"yahoo_symbol": hit["symbol"], "name": hit.get("longname") or hit.get("shortname"),
                    "yahoo_exch": hit.get("exchange"), "how": f"parent company ({parent})"}
    return None


def _money(value: float, currency: str) -> str:
    sym = _CURRENCY.get((currency or "").upper(), f"{currency} " if currency else "")
    return f"{sym}{value:,.2f}"


def _yahoo_quote(symbol: str, force: bool, diag: dict) -> Optional[dict]:
    data = _fetch(YAHOO_CHART.format(symbol=symbol), {"range": "5d", "interval": "1d"}, headers=BROWSER_UA,
                  force=force, diag=diag, label="yahoo_chart")
    try:
        res = data["chart"]["result"][0]
        meta = res["meta"]
        price = float(meta["regularMarketPrice"])
        closes = [c for c in (res["indicators"]["quote"][0].get("close") or []) if c is not None]
        prev = closes[-2] if len(closes) >= 2 else meta.get("chartPreviousClose")
        pct = ((price - float(prev)) / float(prev) * 100) if prev else None
        ts = meta.get("regularMarketTime")
        return {
            "price_value": price, "currency": meta.get("currency", ""), "change_pct": pct,
            "exchange_name": meta.get("fullExchangeName") or meta.get("exchangeName"),
            "as_of": datetime.fromtimestamp(ts, tz=timezone.utc).isoformat(timespec="minutes") if ts else "",
            "name": meta.get("longName") or meta.get("shortName"),
        }
    except Exception:
        return None


def _pillar_stocks(company_name: str, domain: str, force: bool, diag: dict, ticker_override: str = "") -> dict:
    listing = resolve_listing(company_name, domain, force, diag, ticker_override)
    if not listing:
        return {"status": "Not publicly listed", "price": "", "price_movement": "", "exchange": "",
                "note": "No listed equity matched this brand. Enter a ticker in the sidebar to override.", "key_stats": {}}

    sym = listing["yahoo_symbol"]
    quote = _yahoo_quote(sym, force, diag)
    google_exch = _YAHOO_TO_GOOGLE_EXCH.get(listing.get("yahoo_exch", ""), "")
    out = {"status": "Publicly Traded", "symbol": sym, "listed_as": listing.get("name"),
           "resolved_via": listing["how"], "key_stats": {}}

    if quote:
        pct = quote["change_pct"]
        out.update(
            price=_money(quote["price_value"], quote["currency"]),
            price_value=quote["price_value"], currency=quote["currency"],
            price_movement=("" if pct is None else f"{'Up' if pct >= 0 else 'Down'} {abs(pct):.2f}%"),
            change_pct=None if pct is None else round(pct, 2),
            exchange=quote["exchange_name"] or google_exch, as_of=quote["as_of"], source="Yahoo Finance",
        )
        return out

    # Fallback: Scrapingdog Google Finance (only price is reliable there; movement is NOT)
    if google_exch:
        base = sym.split(".")[0]
        gf = _sd_json("google_finance", {"query": f"{base}:{google_exch}"}, force, diag, "google_finance")
        summary = gf.get("summary") if isinstance(gf, dict) else None
        if isinstance(summary, dict) and summary.get("price"):
            out.update(price=str(summary["price"]), price_movement="", exchange=summary.get("exchange") or google_exch,
                       as_of=datetime.now(timezone.utc).isoformat(timespec="minutes"), source="Google Finance")
            return out
    out.update(status="Publicly Traded (live quote unavailable)", price="Quote unavailable", price_movement="",
               exchange=google_exch or "")
    return out


# ---------------------------------------------------------------------------
# Pillar 2 — firmographics with LinkedIn slug discovery
# ---------------------------------------------------------------------------
_RICH_FIELDS = ("headquarters", "industry", "company_size", "about", "website", "tagline", "founded")


def _richness(prof: dict) -> int:
    """How many meaningful fields a LinkedIn profile actually has (stub/wrong pages have almost none)."""
    return sum(1 for k in _RICH_FIELDS if prof.get(k))


def _followers(prof: dict) -> int:
    try:
        return int(prof.get("followers") or re.sub(r"[^0-9]", "", str(prof.get("follower_count") or "")) or 0)
    except (TypeError, ValueError):
        return 0


def _discover_linkedin_slugs(company_name: str, domain: str, force: bool, diag: dict) -> list[str]:
    """Find the real linkedin.com/company/<slug> pages via a Google search (e.g. brand != slug)."""
    label = _domain_label(domain)
    slugs: list[str] = []
    for q in (f'site:linkedin.com/company "{company_name}"', f"site:linkedin.com/company {label}"):
        raw = _sd_json("google", {"query": q}, force, diag, "linkedin_search")
        for it in _first_list(raw, "organic_results", "results"):
            if not isinstance(it, dict):
                continue
            m = re.search(r"linkedin\.com/company/([A-Za-z0-9_%.\-]+)", it.get("link", "") or "")
            blob = f"{it.get('title', '')} {it.get('snippet', '')}".lower()
            if m and (company_name.lower() in blob or label in blob or label in m.group(1).lower()):
                slugs.append(m.group(1).lower())
        if slugs:
            break
    return list(dict.fromkeys(slugs))


def _pillar_profile(company_name: str, domain: str, force: bool, diag: dict) -> dict:
    slug_name = re.sub(r"[^a-z0-9]+", "", company_name.lower())
    hyphen = re.sub(r"[^a-z0-9]+", "-", company_name.lower()).strip("-")
    tried: set[str] = set()
    best: list = []  # [(richness, followers), slug, profile]

    def try_slug(slug: str) -> None:
        if not slug or slug in tried:
            return
        tried.add(slug)
        raw = _sd_json("profile", {"type": "company", "id": slug}, force, diag, f"profile:{slug}")
        prof = raw[0] if isinstance(raw, list) and raw and isinstance(raw[0], dict) else (raw if isinstance(raw, dict) else {})
        if not prof or not (prof.get("company_name") or prof.get("universal_name_id")):
            return
        score = (_richness(prof), _followers(prof))
        if not best or score > best[0]:
            best[:] = [score, slug, prof]

    for slug in dict.fromkeys([_domain_label(domain), slug_name, hyphen]):
        try_slug(slug)
        if best and best[0][0] >= 3:  # a complete page was found; stop guessing
            break
    # The guessed slug often points at an empty stub / a different page (brand slug != domain label).
    if not best or best[0][0] < 3:
        for slug in _discover_linkedin_slugs(company_name, domain, force, diag)[:3]:
            try_slug(slug)

    if best:
        _, slug, prof = best
        verified = best[0][0] >= 3 and names_match(str(prof.get("company_name", "")), company_name)
        return _shape_profile(prof, company_name, slug, verified=verified)
    return _shape_profile({}, company_name, "", verified=False)


def _shape_profile(prof: dict, company_name: str, slug: str, verified: bool) -> dict:
    size = prof.get("company_size") or prof.get("staff_count") or prof.get("size")
    li = prof.get("company_size_on_linkedin")
    return {
        "company_name": prof.get("company_name") or company_name,
        "company_size": size or (f"{li} on LinkedIn" if li else "Unverified"),
        "followers": prof.get("follower_count") or prof.get("followers") or "Unverified",
        "headquarters": prof.get("headquarters") or prof.get("location") or "Unverified",
        "industry": prof.get("industry") or prof.get("industries") or prof.get("company_type") or "Unverified",
        "specialties": prof.get("specialties") or prof.get("speciality") or [],
        "tagline": prof.get("tagline") or prof.get("about") or prof.get("description") or "",
        "linkedin_slug": slug, "profile_verified": verified and bool(prof),
    }


# ---------------------------------------------------------------------------
# Pillar 1 — jobs (company-filtered, de-duplicated)
# ---------------------------------------------------------------------------
_GENERIC_TITLES = ("careers at", "working at", "jobs at", "open positions", "search jobs", "job search",
                   "join us", "work at", "life at", "careers |", "all jobs", "job openings")
_ATS_HOSTS = ("greenhouse.io", "lever.co", "myworkdayjobs.com", "ashbyhq.com", "smartrecruiters.com", "workable.com")


def _merge_jobs(company_name: str, domain: str, g_raw, li_raw, ats_raw) -> tuple[list[dict], dict]:
    seen: set[tuple[str, str]] = set()
    merged: list[dict] = []
    counts = {"google_jobs_count": 0, "linkedin_jobs_count": 0, "ats_count": 0}
    label = _domain_label(domain)

    def add(title, loc, company, source, via, link="", count_key=""):
        clean = _clean_job_title(str(title))
        if not clean:
            return
        counts[count_key] += 1
        k = (clean.lower(), (loc or "").lower().strip())
        if k in seen:
            return
        seen.add(k)
        merged.append({"job_position": clean, "source": source, "company_name": company or company_name,
                       "location": loc or "", "via": via, "link": link})

    def company_ok(c):
        return (not c) or names_match(str(c), company_name) or label in re.sub(r"[^a-z0-9]", "", str(c).lower())

    for j in _first_list(g_raw, "jobs_results", "jobs", "data"):
        if isinstance(j, dict) and company_ok(j.get("company_name")):
            t = j.get("job_position") or j.get("title") or j.get("job_title") or j.get("position")
            if t:
                add(t, j.get("location"), j.get("company_name"), "Google Jobs", j.get("via", "Google Jobs"),
                    j.get("link") or j.get("job_link") or "", "google_jobs_count")

    for j in _first_list(li_raw, "jobs", "results"):
        if isinstance(j, dict) and company_ok(j.get("company_name")):
            t = j.get("job_position") or j.get("title") or j.get("position")
            if t:
                add(t, j.get("job_location"), j.get("company_name"), "LinkedIn Jobs", "LinkedIn",
                    j.get("job_link") or "", "linkedin_jobs_count")

    for it in _first_list(ats_raw, "organic_results", "results"):
        if not isinstance(it, dict):
            continue
        raw_t, link = it.get("title", ""), it.get("link", "")
        host = _host(link)
        if any(g in raw_t.lower() for g in _GENERIC_TITLES):
            continue
        if not (label in host or any(h in host for h in _ATS_HOSTS)):
            continue
        if any(h in host for h in _ATS_HOSTS) and label not in link.lower() and not names_match(raw_t, company_name) \
                and company_name.lower() not in (it.get("snippet", "") + raw_t).lower():
            continue
        if len(_clean_job_title(raw_t)) > 3:
            add(raw_t, "", company_name, "Direct Careers & ATS", "ATS Portal", link, "ats_count")

    counts["total_jobs_count"] = len(merged)
    return merged, counts


# ---------------------------------------------------------------------------
# Compact result shaping (keeps LLM prompts small and UI fields predictable)
# ---------------------------------------------------------------------------
def _compact_news(items: list) -> list[dict]:
    out = []
    for i in items:
        if not isinstance(i, dict):
            continue
        title = i.get("title") or ""
        src = i.get("source")
        src = src.get("name") if isinstance(src, dict) else src
        if title:
            out.append({"title": title, "source": src or _host(i.get("link", "")), "date": i.get("date") or i.get("lastUpdated") or "",
                        "snippet": (i.get("snippet") or "")[:240], "link": i.get("link", "")})
    return out


def _compact_reviews(items: list, company_name: str, domain: str) -> list[dict]:
    label, out, seen = _domain_label(domain), [], set()
    for i in items:
        if not isinstance(i, dict):
            continue
        link, title, snip = i.get("link", ""), i.get("title", ""), i.get("snippet", "")
        blob = f"{title} {snip} {link}".lower()
        if not snip or link in seen or not (company_name.lower() in blob or label in blob):
            continue
        seen.add(link)
        out.append({"title": title, "snippet": snip, "link": link, "source": _host(link), "date": i.get("date", "")})
    return out


def _compact_shopping(items: list) -> list[dict]:
    return [{"title": i.get("title", ""), "price": i.get("price", ""), "source": i.get("source", "")}
            for i in items if isinstance(i, dict) and i.get("title")]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def fetch_all_competitor_signals(domain: str, company_name: str, force_refresh: bool = False,
                                 ticker_override: str = "") -> dict:
    """Fetch every pillar concurrently. Never returns mock data; failures show up in `diagnostics`."""
    domain = normalize_domain(domain)
    company_name = company_name.strip()
    diag: dict[str, dict] = {k: {} for k in ("jobs", "firmographics", "stocks", "pricing", "news", "reviews", "seo")}
    f = force_refresh

    with cf.ThreadPoolExecutor(max_workers=12) as ex:
        sub = ex.submit
        f_gj = sub(_sd_json, "google_jobs", {"query": f"{company_name} jobs"}, f, diag["jobs"], "google_jobs")
        f_li = sub(_sd_json, "jobs", {"field": company_name, "geoid": "92000000", "page": "1"}, f, diag["jobs"], "linkedin_jobs")
        f_ats = sub(_sd_json, "google", {"query": f'(site:{domain}/careers OR site:{domain}/jobs OR site:boards.greenhouse.io '
                                                   f'OR site:jobs.lever.co OR site:myworkdayjobs.com) "{company_name}"'},
                    f, diag["jobs"], "ats_search")
        f_prof = sub(_pillar_profile, company_name, domain, f, diag["firmographics"])
        f_stock = sub(_pillar_stocks, company_name, domain, f, diag["stocks"], ticker_override)
        f_home = sub(_scrape_page, f"https://{domain}", f, diag["pricing"], "scrape_home")
        f_price = sub(_scrape_page, f"https://{domain}/pricing", f, diag["pricing"], "scrape_pricing", True)
        f_shop = sub(_sd_json, "google_shopping", {"query": f"{company_name} pricing"}, f, diag["pricing"], "shopping")
        f_news = sub(_sd_json, "google_news", {"query": company_name}, f, diag["news"], "google_news")
        f_rev1 = sub(_sd_json, "google", {"query": f'"{company_name}" (complaints OR problems OR refund OR "customer support" OR "bad experience") site:reddit.com'},
                     f, diag["reviews"], "reviews_reddit")
        f_rev2 = sub(_sd_json, "google", {"query": f'"{company_name}" reviews (site:trustpilot.com OR site:mouthshut.com OR site:g2.com OR site:capterra.com)'},
                     f, diag["reviews"], "reviews_portals")
        f_seo = sub(_sd_json, "google", {"query": f"site:{domain}"}, f, diag["seo"], "seo")

    def safe(fut, default, key):
        try:
            return fut.result()
        except Exception as exc:
            diag[key].setdefault("errors", []).append(f"{type(exc).__name__}: {exc}")
            return default

    jobs, jb = _merge_jobs(company_name, domain, safe(f_gj, [], "jobs"), safe(f_li, [], "jobs"), safe(f_ats, [], "jobs"))
    firmo = safe(f_prof, _shape_profile({}, company_name, "", False), "firmographics")
    stocks = safe(f_stock, {"status": "Status Unverified", "price": "", "price_movement": "", "exchange": "", "key_stats": {}}, "stocks")

    home, price_md = safe(f_home, "", "pricing"), safe(f_price, "", "pricing")
    scrape_md = ""
    if home:
        scrape_md += f"### Homepage ({domain}):\n{home[:6000]}\n\n"
    if price_md:
        scrape_md += f"### Pricing & Plans ({domain}/pricing):\n{price_md[:8000]}\n\n"

    shopping = _compact_shopping(_first_list(safe(f_shop, [], "pricing"), "shopping_results", "products"))
    news = _compact_news(_first_list(safe(f_news, [], "news"), "news_results", "news"))
    reviews = _compact_reviews(
        _first_list(safe(f_rev1, [], "reviews"), "organic_results", "results")
        + _first_list(safe(f_rev2, [], "reviews"), "organic_results", "results"), company_name, domain)
    seo_items = _first_list(safe(f_seo, [], "seo"), "organic_results", "results")
    seo = [i.get("link") or i.get("url") or i.get("title") for i in seo_items if isinstance(i, dict) and (i.get("link") or i.get("url") or i.get("title"))]

    payload = {
        "company_name": company_name, "domain": domain,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "forced_refresh": bool(force_refresh),
        "jobs": jobs, "jobs_breakdown": jb,
        "firmographics": firmo, "stocks": stocks,
        "scrape": scrape_md, "google_shopping": shopping,
        "news": news, "complaints": reviews, "seo": seo,
        "diagnostics": {
            "jobs": {"count": len(jobs), **diag["jobs"]}, "firmographics": {"verified": firmo.get("profile_verified"), **diag["firmographics"]},
            "stocks": {"status": stocks.get("status"), **diag["stocks"]}, "pricing": {"chars": len(scrape_md), "skus": len(shopping), **diag["pricing"]},
            "news": {"count": len(news), **diag["news"]}, "reviews": {"count": len(reviews), **diag["reviews"]},
            "seo": {"count": len(seo), **diag["seo"]},
        },
    }
    for k in ("finance", "market_health"):  # legacy aliases kept for older UI code
        payload[k] = stocks
    payload["pricing_scrape"] = scrape_md
    payload["pillar1_jobs"], payload["pillar2_firmographics"], payload["pillar3_stocks"] = jobs, firmo, stocks
    return SignalsDict(scrub(payload))


def fetch_live_market_news(query: str, force_refresh: bool = False, limit: int = 8) -> list[dict]:
    """Fresh headlines (30-min cache). `query` should be SHORT (company + topic), not a full sentence."""
    query = " ".join(query.split()[:8])
    raw = _sd_json("google_news", {"query": query}, force_refresh, None, "google_news")
    return _compact_news(_first_list(raw, "news_results", "news"))[:limit]
