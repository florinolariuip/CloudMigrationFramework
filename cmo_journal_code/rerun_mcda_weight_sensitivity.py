"""
Seed backend.services.pricing.service_cache with the user's own real
live-pricing fetch (experiments/results/live_pricing_snapshot.json,
generated from his own Terminal, outside any Claude network proxy, with
the price-sanity-check enforcement fix applied), then run the full
experiment suite in-process so every experiment uses that exact snapshot
instead of attempting its own (proxy-blocked) live fetch.
"""
import sys, os, json, collections, collections.abc
from datetime import datetime

for _n in ('Mapping', 'MutableMapping', 'Sequence', 'Callable',
           'Iterator', 'Iterable', 'MutableSet', 'MutableSequence'):
    if not hasattr(collections, _n):
        setattr(collections, _n, getattr(collections.abc, _n))

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from backend.services.pricing import service_cache

SNAPSHOT_PATH = os.path.join(ROOT, "experiments", "results", "live_pricing_snapshot.json")
with open(SNAPSHOT_PATH) as f:
    snapshot = json.load(f)

fallback = service_cache.get_fallback_data()
costs = snapshot.get("costs") or snapshot.get("price_validation", {}).get("corrected_costs")
assert costs, "live_pricing_snapshot.json has no usable costs"

service_cache.cache = {
    "costs": costs,
    "latency": fallback["latency"],
    "options": service_cache._build_service_options(),  # FIX: not fallback["options"] (inconsistent, extra GCP Firestore entry for "database")
    "sources": {},
    "timestamp": snapshot.get("fetched_at"),
    "source": "live_fetch_2026-12-17_with_sanity_corrections",
    "pricing_sources": snapshot.get("pricing_sources", {}),
    "api_status": snapshot.get("api_status", {}),
    "price_validation": snapshot.get("price_validation", {}),
}
service_cache.last_updated = datetime.now()
service_cache.ttl_seconds = 24 * 3600  # don't let it expire / refetch mid-run

n_live = snapshot.get("pricing_sources", {}).get("live_services")
n_fallback = snapshot.get("pricing_sources", {}).get("fallback_services")
print(f"[SEEDED] service_cache populated from {SNAPSHOT_PATH}")
print(f"[SEEDED] {n_live} live-validated services, {n_fallback} services replaced by static baseline (see price_validation alerts)")
print(f"[SEEDED] snapshot fetched_at = {snapshot.get('fetched_at')}")


import runpy
runpy.run_path(os.path.join(ROOT, 'experiments', 'mcda_weight_sensitivity_experiment.py'), run_name='__main__')
