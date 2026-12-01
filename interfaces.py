from schemas import CompetitorXRay, WargameTurn, Battlecard

# --- LAPTOP 1: scraper_engine.py ---
def fetch_all_competitor_signals(domain: str, company_name: str, force_refresh: bool = False, ticker_override: str = "") -> dict:
    raise NotImplementedError

def fetch_live_market_news(query: str, force_refresh: bool = False, limit: int = 8) -> list[dict]:
    raise NotImplementedError

# --- LAPTOP 2: agents.py ---
def build_competitor_xray(raw_signals: dict) -> CompetitorXRay:
    raise NotImplementedError

def run_ai_twin_turn(
    xray: CompetitorXRay,
    history: list[WargameTurn],
    user_move: str,
    live_news: list[dict]
) -> WargameTurn:
    raise NotImplementedError

def generate_final_battlecard(
    xray: CompetitorXRay,
    history: list[WargameTurn]
) -> Battlecard:
    raise NotImplementedError