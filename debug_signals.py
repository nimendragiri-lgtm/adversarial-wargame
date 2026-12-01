"""Inspect what every pillar returns for any company (replaces debug_swiggy.py).
    python debug_signals.py swiggy.com Swiggy [--fresh] [--ticker SWIGGY.NS]
"""
import argparse, json
from dotenv import load_dotenv
load_dotenv()
from scraper_engine import fetch_all_competitor_signals

ap = argparse.ArgumentParser()
ap.add_argument("domain"); ap.add_argument("company")
ap.add_argument("--fresh", action="store_true"); ap.add_argument("--ticker", default="")
a = ap.parse_args()

s = fetch_all_competitor_signals(a.domain, a.company, force_refresh=a.fresh, ticker_override=a.ticker)
print("fetched_at:", s["fetched_at"])
print("\nFIRMOGRAPHICS:", {k: v for k, v in s["firmographics"].items() if k != "raw_profile"})
print("\nSTOCKS:", s["stocks"])
print("\nJOBS:", s["jobs_breakdown"])
for j in s["jobs"][:8]: print("  -", j["job_position"], "|", j["source"], "|", j.get("location", ""))
print("\nREVIEWS:", len(s["complaints"]))
for r in s["complaints"][:4]: print("  -", r["source"], "|", r["snippet"][:110])
print("\nNEWS:", len(s["news"]))
for n in s["news"][:4]: print("  -", n["date"], "|", n["title"][:100])
print("\nDIAGNOSTICS:"); print(json.dumps(s["diagnostics"], indent=2))
