"""Scrapingdog Intelligence Engine (5 Concurrent OSINT Pillars).

Executes 5 live intelligence pillars concurrently via ThreadPoolExecutor:
1. Full-Coverage Jobs (Google Jobs + LinkedIn Jobs + ATS / Direct Career search)
2. Company Firmographics (Profile: size, followers, HQ, industry, tagline)
3. Stocks & Market Health (Google Finance: price, movement, exchange, stats)
4. JS-Rendered Pricing & Positioning (/scrape dynamic markdown + Google Shopping SKUs)
5. Breaking News & Unfiltered Reviews (Google News + Reddit/G2/Trustpilot reviews)
"""

from __future__ import annotations

import concurrent.futures
import os
import re
from typing import Any
import httpx
from dotenv import load_dotenv

from cache_manager import get_cached_response, save_cached_response

load_dotenv()

SCRAPINGDOG_API_KEY = os.getenv("SCRAPINGDOG_API_KEY", "")


def _get_api_key() -> str:
    return os.getenv("SCRAPINGDOG_API_KEY") or SCRAPINGDOG_API_KEY


class SignalsDict(dict):
    """Dictionary supporting alias lookups for all competitor signals across 5 pillars."""

    _ALIASES = {
        "seo_results": "seo",
        "seo_data": "seo",
        "recent_seo_pages": "seo",
        "reviews": "complaints",
        "reviews_complaints": "complaints",
        "complaints_data": "complaints",
        "unfiltered_reviews": "complaints",
        "reddit_reviews": "complaints",
        "linkedin_jobs": "jobs",
        "jobs_data": "jobs",
        "all_jobs": "jobs",
        "website": "scrape",
        "website_content": "scrape",
        "scrape_data": "scrape",
        "pricing_scrape": "scrape",
        "pricing_markdown": "scrape",
        "profile": "firmographics",
        "company_profile": "firmographics",
        "market_health": "stocks",
        "finance": "stocks",
        "stock_data": "stocks",
        "shopping": "google_shopping",
        "skus": "google_shopping",
    }

    def __getitem__(self, key: str) -> Any:
        if super().__contains__(key):
            return super().__getitem__(key)
        if key in self._ALIASES and super().__contains__(self._ALIASES[key]):
            return super().__getitem__(self._ALIASES[key])
        return super().__getitem__(key)

    def get(self, key: str, default: Any = None) -> Any:
        if super().__contains__(key):
            return super().get(key, default)
        if key in self._ALIASES and super().__contains__(self._ALIASES[key]):
            return super().get(self._ALIASES[key], default)
        return default

    def __contains__(self, key: object) -> bool:
        return super().__contains__(key) or (
            isinstance(key, str)
            and key in self._ALIASES
            and super().__contains__(self._ALIASES[key])
        )


def _fetch_json(endpoint: str, params: dict) -> list | dict:
    """Fetch JSON with sqlite3 caching, 30s timeout, and empty-job cache prevention."""
    cached = get_cached_response(endpoint, params)
    if cached is not None:
        return cached

    try:
        response = httpx.get(endpoint, params=params, timeout=30.0)
        if response.status_code == 200:
            data = response.json()
            # Never cache empty [] job lists so transient empty responses never get stuck
            is_empty_jobs = (
                any(j in endpoint for j in ["/jobs", "/google_jobs"])
                and isinstance(data, list)
                and len(data) == 0
            )
            if not is_empty_jobs:
                save_cached_response(endpoint, params, data)
            return data
        return []
    except Exception:
        return []


def _fetch_scrape(endpoint: str, params: dict) -> str:
    """Fetch scraped web content (dynamic JS markdown/HTML) with caching."""
    cached = get_cached_response(endpoint, params)
    if cached is not None:
        return cached if isinstance(cached, str) else str(cached)

    try:
        response = httpx.get(endpoint, params=params, timeout=30.0)
        if response.status_code == 200:
            text = response.text
            if text and len(text.strip()) > 0:
                save_cached_response(endpoint, params, text)
            return text
        return ""
    except Exception:
        return ""


def _detect_ticker_query(company_name: str, domain: str) -> str:
    """Map known major company names/domains to exact exchange tickers or Private status."""
    ticker_map = {
        "amazon": "AMZN:NASDAQ",
        "microsoft": "MSFT:NASDAQ",
        "apple": "AAPL:NASDAQ",
        "google": "GOOGL:NASDAQ",
        "alphabet": "GOOGL:NASDAQ",
        "meta": "META:NASDAQ",
        "facebook": "META:NASDAQ",
        "tesla": "TSLA:NASDAQ",
        "netflix": "NFLX:NASDAQ",
        "zomato": "ZOMATO:NSE",
        "swiggy": "SWIGGY:NSE",
        "uber": "UBER:NYSE",
        "salesforce": "CRM:NYSE",
        "shopify": "SHOP:NYSE",
        "snowflake": "SNOW:NYSE",
        "flipkart": "Private",
        "zepto": "Private",
        "figma": "Private",
        "databricks": "Private",
        "stripe": "Private",
    }
    c_key = company_name.lower().strip()
    d_key = domain.split(".")[0].lower().strip()

    if c_key in ticker_map:
        return ticker_map[c_key]
    if d_key in ticker_map:
        return ticker_map[d_key]

    return f"{company_name} stock"


def _clean_job_title(raw_title: str) -> str:
    """Strip ATS markers, company suffixes, and portal tags from job titles."""
    if not raw_title:
        return ""
    cleaned = re.sub(r"\s*[-|–]\s*(Greenhouse|Lever|Workday|Indeed|Glassdoor|LinkedIn|Careers).*", "", raw_title, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+at\s+.*", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def fetch_all_competitor_signals(domain: str, company_name: str) -> dict:
    """Fetch competitor signals executing all 5 Scrapingdog Intelligence Pillars concurrently.

    Pillar 1: Full-Coverage Jobs (Google Jobs + LinkedIn Jobs + ATS / Direct Career search)
    Pillar 2: Company Firmographics (Profile: size, followers, HQ, industry, tagline)
    Pillar 3: Stocks & Market Health (Google Finance: price, movement, exchange, stats)
    Pillar 4: JS-Rendered Pricing & Positioning (/scrape dynamic markdown + Google Shopping)
    Pillar 5: Breaking News & Unfiltered Reviews (Google News + Reddit/G2/Trustpilot reviews)
    """
    key = _get_api_key()
    company_id = domain.split(".")[0].lower()
    ticker_query = _detect_ticker_query(company_name, domain)

    # ---------------------------------------------------------------------------
    # Concurrently launch all 11 Scrapingdog API requests
    # ---------------------------------------------------------------------------
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as executor:
        # Pillar 1 — Full-Coverage Jobs (3 Concurrent Calls)
        f_google_jobs = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/google_jobs",
            {"api_key": key, "query": f"{company_name} jobs"},
        )
        f_linkedin_jobs = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/jobs",
            {"api_key": key, "field": company_name, "geoid": "92000000", "page": "1"},
        )
        f_ats_jobs = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/google",
            {
                "api_key": key,
                "query": (
                    f'(site:{domain}/careers OR site:{domain}/jobs OR site:boards.greenhouse.io '
                    f'OR site:jobs.lever.co OR site:myworkdayjobs.com) "{company_name}"'
                ),
            },
        )

        # Pillar 2 — Company Firmographics
        f_profile = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/profile",
            {"api_key": key, "type": "company", "id": company_id},
        )

        # Pillar 3 — Stocks & Market Health
        f_finance = (
            executor.submit(
                _fetch_json,
                "https://api.scrapingdog.com/google_finance",
                {"api_key": key, "query": ticker_query},
            )
            if ticker_query != "Private"
            else None
        )

        # Pillar 4 — JS-Rendered Pricing & Positioning (dynamic=true, markdown=true)
        f_scrape_home = executor.submit(
            _fetch_scrape,
            "https://api.scrapingdog.com/scrape",
            {"api_key": key, "url": f"https://{domain}", "dynamic": "true", "markdown": "true"},
        )
        f_scrape_pricing = executor.submit(
            _fetch_scrape,
            "https://api.scrapingdog.com/scrape",
            {"api_key": key, "url": f"https://{domain}/pricing", "dynamic": "true", "markdown": "true"},
        )
        f_shopping = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/google_shopping",
            {"api_key": key, "query": f"{company_name} pricing"},
        )

        # Pillar 5 — Breaking News & Unfiltered Reviews (Reddit, G2, Trustpilot)
        f_news = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/google_news",
            {"api_key": key, "query": f"{company_name}"},
        )
        f_reviews = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/google",
            {
                "api_key": key,
                "query": f'"{company_name}" complaints OR reviews site:reddit.com OR site:g2.com OR site:trustpilot.com',
            },
        )

        # Organic SEO Footprint
        f_seo = executor.submit(
            _fetch_json,
            "https://api.scrapingdog.com/google",
            {"api_key": key, "query": f"site:{domain}"},
        )

    # ---------------------------------------------------------------------------
    # Collect Results Safely
    # ---------------------------------------------------------------------------
    raw_google_jobs = f_google_jobs.result()
    raw_linkedin_jobs = f_linkedin_jobs.result()
    raw_ats_jobs = f_ats_jobs.result()
    raw_profile = f_profile.result()
    raw_finance = f_finance.result() if f_finance is not None else {}
    scrape_home = f_scrape_home.result()
    scrape_pricing = f_scrape_pricing.result()
    raw_shopping = f_shopping.result()
    raw_news = f_news.result()
    raw_reviews = f_reviews.result()
    raw_seo = f_seo.result()

    # ---------------------------------------------------------------------------
    # Process Pillar 1: Merge & Deduplicate Jobs by lowercased job_position
    # ---------------------------------------------------------------------------
    seen_roles: set[str] = set()
    merged_jobs: list[dict[str, Any]] = []
    google_jobs_count = 0
    linkedin_jobs_count = 0
    ats_count = 0

    # 1. Google Jobs
    g_list = (
        raw_google_jobs
        if isinstance(raw_google_jobs, list)
        else (
            raw_google_jobs.get("jobs_results")
            or raw_google_jobs.get("jobs")
            or raw_google_jobs.get("data")
            or []
        )
    )
    for j in g_list:
        if isinstance(j, dict):
            t = j.get("job_position") or j.get("title") or j.get("job_title") or j.get("position")
            if t:
                clean_t = _clean_job_title(str(t))
                if clean_t:
                    google_jobs_count += 1
                    norm = clean_t.lower()
                    if norm not in seen_roles:
                        seen_roles.add(norm)
                        merged_jobs.append(
                            {
                                "job_position": clean_t,
                                "source": "Google Jobs (Portals & Glassdoor)",
                                "company_name": j.get("company_name", company_name),
                                "location": j.get("location", ""),
                                "via": j.get("via", "Career Portals"),
                            }
                        )

    # 2. LinkedIn Jobs
    li_list = (
        raw_linkedin_jobs
        if isinstance(raw_linkedin_jobs, list)
        else (raw_linkedin_jobs.get("jobs") or raw_linkedin_jobs.get("results") or [])
    )
    for j in li_list:
        if isinstance(j, dict):
            t = j.get("job_position") or j.get("title") or j.get("position")
            if t:
                clean_t = _clean_job_title(str(t))
                if clean_t:
                    linkedin_jobs_count += 1
                    norm = clean_t.lower()
                    if norm not in seen_roles:
                        seen_roles.add(norm)
                        merged_jobs.append(
                            {
                                "job_position": clean_t,
                                "source": "LinkedIn Jobs",
                                "company_name": j.get("company_name", company_name),
                                "location": j.get("job_location", ""),
                                "via": "LinkedIn",
                            }
                        )

    # 3. Direct Careers & ATS (Greenhouse, Lever, Workday)
    ats_items = (
        raw_ats_jobs
        if isinstance(raw_ats_jobs, list)
        else (
            raw_ats_jobs.get("organic_results")
            or raw_ats_jobs.get("results")
            or []
        )
    )
    for item in ats_items:
        if isinstance(item, dict):
            raw_t = item.get("title", "")
            if any(skip in raw_t.lower() for skip in ["careers at", "working at", "jobs at", "open positions"]):
                continue
            clean_t = _clean_job_title(raw_t)
            if clean_t and len(clean_t) > 3:
                ats_count += 1
                norm = clean_t.lower()
                if norm not in seen_roles:
                    seen_roles.add(norm)
                    merged_jobs.append(
                        {
                            "job_position": clean_t,
                            "source": "Direct Careers & ATS (Greenhouse/Lever)",
                            "company_name": company_name,
                            "link": item.get("link", ""),
                            "via": "ATS Portal",
                        }
                    )

    # ---------------------------------------------------------------------------
    # Process Pillar 2: Firmographics
    # ---------------------------------------------------------------------------
    prof = (
        raw_profile[0]
        if isinstance(raw_profile, list) and len(raw_profile) > 0 and isinstance(raw_profile[0], dict)
        else (raw_profile if isinstance(raw_profile, dict) else {})
    )
    firmographics = {
        "company_name": prof.get("company_name") or company_name,
        "company_size": (
            prof.get("company_size")
            or prof.get("company_size_on_linkedin")
            or prof.get("staff_count")
            or prof.get("size")
            or "Growth Venture"
        ),
        "followers": prof.get("follower_count") or prof.get("followers") or "Active Community",
        "headquarters": prof.get("headquarters") or prof.get("location") or "Global Headquarters",
        "industry": prof.get("industry") or prof.get("industries") or prof.get("company_type") or "Technology & Commerce",
        "specialties": prof.get("specialties") or prof.get("speciality") or [],
        "tagline": prof.get("tagline") or prof.get("about") or prof.get("description") or "",
        "raw_profile": prof,
    }

    # ---------------------------------------------------------------------------
    # Process Pillar 3: Stocks & Market Health
    # ---------------------------------------------------------------------------
    stocks_data: dict[str, Any] = {}
    if ticker_query != "Private" and isinstance(raw_finance, dict):
        summary = raw_finance.get("summary", {}) if isinstance(raw_finance.get("summary"), dict) else {}
        price = (
            summary.get("price")
            or raw_finance.get("price")
            or raw_finance.get("stock_price")
        )
        exchange = (
            summary.get("exchange")
            or raw_finance.get("exchange")
            or raw_finance.get("stock_exchange")
        )
        movement_raw = (
            summary.get("price_movement")
            or summary.get("movement")
            or raw_finance.get("price_movement")
            or raw_finance.get("change")
        )
        if isinstance(movement_raw, dict):
            pct = movement_raw.get("percentage")
            val = movement_raw.get("value")
            mov = movement_raw.get("movement") or ""
            if pct is not None:
                movement = f"{mov} {pct}%".strip()
            elif val is not None:
                movement = f"{mov} {val}".strip()
            else:
                movement = mov or "+0.00%"
        else:
            movement = str(movement_raw or "+0.00%")

        key_stats = summary.get("key_stats") or raw_finance.get("key_stats") or {}

        if price:
            stocks_data = {
                "status": "Publicly Traded",
                "price": str(price),
                "price_movement": str(movement or "+0.00%"),
                "exchange": str(exchange or (ticker_query.split(":")[-1] if ":" in ticker_query else "Global Exchange")),
                "key_stats": key_stats,
                "raw": raw_finance,
            }
        else:
            stocks_data = {
                "status": "Private Company / No Public Ticker",
                "price": "Private Venture",
                "price_movement": "Private Valuation",
                "exchange": "Private / VC-Backed",
                "key_stats": {"funding_status": "Private Growth Venture"},
            }
    else:
        stocks_data = {
            "status": "Private Company / No Public Ticker",
            "price": "Private Venture",
            "price_movement": "Private Valuation",
            "exchange": "Private / VC-Backed",
            "key_stats": {"funding_status": "Private Growth Venture"},
        }

    # ---------------------------------------------------------------------------
    # Process Pillar 4: JS-Rendered Pricing & Positioning
    # ---------------------------------------------------------------------------
    combined_pricing_md = ""
    if scrape_home:
        combined_pricing_md += f"### Homepage ({domain}):\n{scrape_home[:6000]}\n\n"
    if scrape_pricing:
        combined_pricing_md += f"### Pricing & Plans ({domain}/pricing):\n{scrape_pricing[:8000]}\n\n"
    if not combined_pricing_md:
        combined_pricing_md = scrape_home or scrape_pricing or ""

    shopping_items = (
        raw_shopping
        if isinstance(raw_shopping, list)
        else (raw_shopping.get("shopping_results") or raw_shopping.get("products") or [])
    )

    # ---------------------------------------------------------------------------
    # Process Pillar 5: Breaking News & Unfiltered Reviews
    # ---------------------------------------------------------------------------
    news_items = (
        raw_news
        if isinstance(raw_news, list)
        else (raw_news.get("news_results") or raw_news.get("news") or [])
    )
    reviews_items = (
        raw_reviews
        if isinstance(raw_reviews, list)
        else (raw_reviews.get("organic_results") or raw_reviews.get("results") or [])
    )
    seo_items = (
        raw_seo
        if isinstance(raw_seo, list)
        else (raw_seo.get("organic_results") or raw_seo.get("results") or [])
    )

    # ---------------------------------------------------------------------------
    # Return Unified Signals Dictionary with Full Aliasing
    # ---------------------------------------------------------------------------
    return SignalsDict(
        {
            "company_name": company_name,
            "domain": domain,
            # Pillar 1
            "jobs": merged_jobs,
            "jobs_breakdown": {
                "google_jobs_count": google_jobs_count,
                "linkedin_jobs_count": linkedin_jobs_count,
                "ats_count": ats_count,
                "total_jobs_count": len(merged_jobs),
            },
            # Pillar 2
            "firmographics": firmographics,
            # Pillar 3
            "stocks": stocks_data,
            "finance": stocks_data,
            "market_health": stocks_data,
            # Pillar 4
            "scrape": combined_pricing_md,
            "pricing_scrape": combined_pricing_md,
            "google_shopping": shopping_items,
            # Pillar 5
            "news": news_items,
            "complaints": reviews_items,
            # SEO
            "seo": [
                (item.get("link") or item.get("url") or item.get("title") if isinstance(item, dict) else str(item))
                for item in seo_items
                if item
            ],
            # Direct Pillar Access
            "pillar1_jobs": merged_jobs,
            "pillar2_firmographics": firmographics,
            "pillar3_stocks": stocks_data,
            "pillar4_pricing": {
                "markdown_length": len(combined_pricing_md),
                "shopping_skus_count": len(shopping_items),
            },
            "pillar5_news_reviews": {
                "news_count": len(news_items),
                "reviews_count": len(reviews_items),
            },
        }
    )


def fetch_live_market_news(query: str) -> list[dict]:
    """Fetch real-time market news articles matching query from Scrapingdog Google News."""
    key = _get_api_key()
    endpoint = "https://api.scrapingdog.com/google_news"
    params = {"api_key": key, "query": query}

    cached = get_cached_response(endpoint, params)
    if cached is not None:
        if isinstance(cached, list):
            return cached
        if isinstance(cached, dict):
            news_items = cached.get("news_results") or cached.get("news") or []
            if isinstance(news_items, list):
                return news_items
        return []

    try:
        response = httpx.get(endpoint, params=params, timeout=30.0)
        if response.status_code == 200:
            data = response.json()
            save_cached_response(endpoint, params, data)
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                news_items = data.get("news_results") or data.get("news") or []
                if isinstance(news_items, list):
                    return news_items
            return []
        return []
    except Exception:
        return []
