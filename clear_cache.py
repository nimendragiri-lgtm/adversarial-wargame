"""Cache maintenance.  Usage:
    python clear_cache.py --scrub           # remove leaked api_key values from existing rows (run once!)
    python clear_cache.py --expired         # drop rows older than their TTL
    python clear_cache.py --match swiggy    # drop rows whose params/endpoint contain 'swiggy'
    python clear_cache.py --all             # wipe everything
"""
import argparse

import cache_manager as cm

ap = argparse.ArgumentParser()
ap.add_argument("--scrub", action="store_true")
ap.add_argument("--expired", action="store_true")
ap.add_argument("--match", metavar="TEXT")
ap.add_argument("--all", action="store_true")
a = ap.parse_args()

if not any([a.scrub, a.expired, a.match, a.all]):
    ap.print_help()
if a.scrub:
    print("Scrubbed rows:", cm.scrub_existing_rows())
if a.expired:
    print("Expired rows deleted:", cm.purge_expired())
if a.match:
    print("Matching rows deleted:", cm.purge_matching(a.match))
if a.all:
    print("All rows deleted:", cm.purge_all())
