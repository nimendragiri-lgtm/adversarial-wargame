import hashlib
import json
import os
import sqlite3
from pathlib import Path
from typing import Optional

DB_PATH = os.environ.get("CACHE_DB_PATH") or str(Path(__file__).resolve().parent / "cache.db")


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
    """Generate a hash for (endpoint, clean_params) excluding api_key."""
    clean_params = {k: v for k, v in (params or {}).items() if k != "api_key"}
    sorted_json_str = json.dumps((endpoint, clean_params), sort_keys=True)
    return hashlib.sha256(sorted_json_str.encode("utf-8")).hexdigest()


# Helper alias
get_cache_key = compute_hash


def get_cached_response(endpoint: str, params: dict) -> dict | list | None:
    """Retrieve a cached response for the given endpoint and params if available."""
    cache_key = compute_hash(endpoint, params)
    try:
        with _get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT response FROM cache WHERE key = ?", (cache_key,))
            row = cursor.fetchone()
            if row and row[0] is not None:
                return json.loads(row[0])
    except Exception:
        return None
    return None


def save_cached_response(endpoint: str, params: dict, response: dict | list) -> None:
    """Save a response in cache indexed by hash of (endpoint, clean_params)."""
    if response is None:
        return
    # Avoid caching empty [] job lists so transient empty responses never get stuck
    if any(j in endpoint for j in ["/jobs", "/google_jobs"]) and isinstance(response, list) and len(response) == 0:
        return
    cache_key = compute_hash(endpoint, params)
    clean_params = {k: v for k, v in (params or {}).items() if k != "api_key"}
    try:
        with _get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT OR REPLACE INTO cache (key, cache_key, endpoint, params, response)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    cache_key,
                    cache_key,
                    endpoint,
                    json.dumps(clean_params, sort_keys=True),
                    json.dumps(response),
                ),
            )
            conn.commit()
    except Exception:
        pass
