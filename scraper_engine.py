import os
from typing import Any
import httpx
from dotenv import load_dotenv

from cache_manager import get_cached_response, save_cached_response

load_dotenv()

SCRAPINGDOG_API_KEY = os.getenv("SCRAPINGDOG_API_KEY", "")


def _get_api_key() -> str:
    return os.getenv("SCRAPINGDOG_API_KEY") or SCRAPINGDOG_API_KEY


class SignalsDict(dict):
    """Dictionary supporting alias lookups for competitor signals."""

    _ALIASES = {
        "seo_results": "seo",
        "seo_data": "seo",
        "recent_seo_pages": "seo",
        "reviews": "complaints",
        "reviews_complaints": "complaints",
        "complaints_data": "complaints",
        "linkedin_jobs": "jobs",
        "jobs_data": "jobs",
        "website": "scrape",
        "website_content": "scrape",
        "scrape_data": "scrape",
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
    cached = get_cached_response(endpoint, params)
    if cached is not None:
        return cached

    try:
        response = httpx.get(endpoint, params=params, timeout=30.0)
        if response.status_code == 200:
            data = response.json()
            save_cached_response(endpoint, params, data)
            return data
        return []
    except Exception:
        return []


def _fetch_scrape(endpoint: str, params: dict) -> str:
    cached = get_cached_response(endpoint, params)
    if cached is not None:
        return cached if isinstance(cached, str) else str(cached)

    try:
        response = httpx.get(endpoint, params=params, timeout=30.0)
        if response.status_code == 200:
            text = response.text
            save_cached_response(endpoint, params, text)
            return text
        return ""
    except Exception:
        return ""


def fetch_all_competitor_signals(domain: str, company_name: str) -> dict:
    """Fetch competitor signals across SEO, complaints, LinkedIn jobs, and website scrape."""
    key = _get_api_key()

    seo_data = _fetch_json(
        "https://api.scrapingdog.com/google",
        {"api_key": key, "query": f"site:{domain}"},
    )

    complaints_data = _fetch_json(
        "https://api.scrapingdog.com/google",
        {"api_key": key, "query": f'"{company_name}" reviews OR complaints'},
    )

    jobs_data = _fetch_json(
        "https://api.scrapingdog.com/jobs",
        {"api_key": key, "field": company_name, "geoid": "92000000", "page": "1"},
    )

    scrape_data = _fetch_scrape(
        "https://api.scrapingdog.com/scrape",
        {"api_key": key, "url": f"https://{domain}", "dynamic": "false"},
    )

    return SignalsDict(
        {
            "company_name": company_name,
            "domain": domain,
            "seo": seo_data,
            "complaints": complaints_data,
            "jobs": jobs_data,
            "scrape": scrape_data,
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
