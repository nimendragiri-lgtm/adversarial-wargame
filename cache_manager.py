"""SQLite response cache with per-endpoint TTLs.

Why this exists / what changed vs. the old version
  * Entries now EXPIRE. Before, a response cached once was served forever, which is
    why you kept seeing yesterday's jobs, prices and news.
  * Error payloads, empty payloads and "no jobs" sentinels are never cached.
  * API keys / scrapingdog_link values are scrubbed BEFORE anything is written to disk.
  * Connections are closed properly (the old `with conn:` only commits, it never closes).
  * `force_refresh=True` bypasses the cache for a single call.
Env overrides:
  CACHE_DB_PATH        path to the sqlite file
  CACHE_DISABLED=1     never read or write the cache
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any, Optional

DB_PATH = os.environ.get("CACHE_DB_PATH") or str(Path(__file__).resolve().parent / "cache.db")

# Seconds a cached response stays fresh. First matching substring of the endpoint wins.
TTL_RULES: list[tuple[str, int]] = [
    ("finance.yahoo.com/v8", 5 * 60),        # live quotes
    ("google_finance", 5 * 60),
    ("google_news", 30 * 60),                # headlines
    ("finance.yahoo.com/v1/finance/search", 7 * 24 * 3600),  # ticker resolution
    ("google_jobs", 6 * 3600),
    ("/jobs", 6 * 3600),
    ("google_shopping", 12 * 3600),
    ("/scrape", 24 * 3600),                  # pricing pages
    ("/profile", 3 * 24 * 3600),             # firmographics
    ("/google", 6 * 3600),                   # organic search (reviews, SEO, ATS)
]
DEFAULT_TTL = 3600

_NO_RESULT_MARKERS = ("there are no jobs for this query", "no results found")


def ttl_for(endpoint: str) -> int:
    for needle, ttl in TTL_RULES:
        if needle in endpoint:
            return ttl
    return DEFAULT_TTL


def _disabled() -> bool:
    return os.environ.get("CACHE_DISABLED", "").strip() in {"1", "true", "yes"}


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cache (
            key TEXT PRIMARY KEY,
            cache_key TEXT,
            endpoint TEXT,
            params TEXT,
            response TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    return conn


def compute_hash(endpoint: str, params: Optional[dict] = None) -> str:
    """Hash of (endpoint, params minus api_key)."""
    clean = {k: v for k, v in (params or {}).items() if k != "api_key"}
    return hashlib.sha256(json.dumps((endpoint, clean), sort_keys=True).encode("utf-8")).hexdigest()


get_cache_key = compute_hash  # backwards-compatible alias


def scrub(data: Any) -> Any:
    """Recursively remove secrets: any `scrapingdog_link` key and any `api_key=...` substring."""
    if isinstance(data, dict):
        return {k: scrub(v) for k, v in data.items() if k not in ("scrapingdog_link", "api_key")}
    if isinstance(data, list):
        return [scrub(i) for i in data]
    if isinstance(data, str):
        return re.sub(r"api_key=[^&\s'\"]+&?", "", data)
    return data


def is_cacheable(endpoint: str, data: Any) -> bool:
    """False for empty / error / sentinel payloads that must never be pinned in the cache."""
    if data is None or data == [] or data == {} or data == "":
        return False
    if isinstance(data, str):
        return len(data.strip()) > 50 and "access denied" not in data.lower()[:300]
    if isinstance(data, dict):
        if data.get("success") is False or data.get("error"):
            return False
        for v in data.values():
            if isinstance(v, list) and v and all(
                isinstance(x, str) and x.strip().lower() in _NO_RESULT_MARKERS for x in v
            ):
                return False
        if "finance.yahoo.com/v8" in endpoint:
            try:
                if not data["chart"]["result"]:
                    return False
            except Exception:
                return False
        if "google_finance" in endpoint:
            summary = data.get("summary")
            if not (isinstance(summary, dict) and summary.get("price")):
                return False
    if isinstance(data, list) and all(
        isinstance(x, str) and x.strip().lower() in _NO_RESULT_MARKERS for x in data
    ):
        return False
    return True


def get_cached_response(
    endpoint: str, params: dict, ttl: Optional[int] = None, force_refresh: bool = False
) -> dict | list | str | None:
    """Return a cached response if it exists AND is younger than its TTL."""
    if force_refresh or _disabled():
        return None
    max_age = ttl if ttl is not None else ttl_for(endpoint)
    try:
        with closing(_get_connection()) as conn:
            row = conn.execute(
                "SELECT response FROM cache WHERE key = ? AND created_at >= datetime('now', ?)",
                (compute_hash(endpoint, params), f"-{int(max_age)} seconds"),
            ).fetchone()
        if row and row[0] is not None:
            return json.loads(row[0])
    except Exception:
        return None
    return None


def save_cached_response(endpoint: str, params: dict, response: Any) -> None:
    if _disabled() or not is_cacheable(endpoint, response):
        return
    key = compute_hash(endpoint, params)
    clean_params = {k: v for k, v in (params or {}).items() if k != "api_key"}
    try:
        with closing(_get_connection()) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO cache (key, cache_key, endpoint, params, response) VALUES (?,?,?,?,?)",
                (key, key, endpoint, json.dumps(clean_params, sort_keys=True), json.dumps(scrub(response))),
            )
            conn.commit()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Maintenance helpers (used by clear_cache.py)
# ---------------------------------------------------------------------------
def purge_expired() -> int:
    """Delete every row older than its endpoint TTL."""
    removed = 0
    with closing(_get_connection()) as conn:
        for key, endpoint in conn.execute("SELECT key, endpoint FROM cache").fetchall():
            age_ok = conn.execute(
                "SELECT 1 FROM cache WHERE key=? AND created_at >= datetime('now', ?)",
                (key, f"-{ttl_for(endpoint or '')} seconds"),
            ).fetchone()
            if not age_ok:
                conn.execute("DELETE FROM cache WHERE key=?", (key,))
                removed += 1
        conn.commit()
    return removed


def purge_matching(pattern: str) -> int:
    like = f"%{pattern.lower()}%"
    with closing(_get_connection()) as conn:
        n = conn.execute(
            "DELETE FROM cache WHERE lower(params) LIKE ? OR lower(endpoint) LIKE ?", (like, like)
        ).rowcount
        conn.commit()
    return n


def purge_all() -> int:
    with closing(_get_connection()) as conn:
        n = conn.execute("DELETE FROM cache").rowcount
        conn.commit()          # VACUUM cannot run inside an open transaction
        conn.execute("VACUUM")
    return n


def scrub_existing_rows() -> int:
    """One-off: remove leaked api_key values from rows written by the old version."""
    fixed = 0
    with closing(_get_connection()) as conn:
        for key, resp in conn.execute("SELECT key, response FROM cache WHERE response LIKE '%api_key=%'").fetchall():
            try:
                cleaned = json.dumps(scrub(json.loads(resp)))
            except Exception:
                conn.execute("DELETE FROM cache WHERE key=?", (key,))
                fixed += 1
                continue
            conn.execute("UPDATE cache SET response=? WHERE key=?", (cleaned, key))
            fixed += 1
        conn.commit()
        conn.execute("VACUUM")
    return fixed
