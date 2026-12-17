"""
Exhaustive (oracle) enumeration of the Netflix 13-component search space.

Purpose: answer the reviewer request for an exact baseline. Enumerates ALL
3^13 = 1,594,323 configurations under exactly the same pricing snapshot, cost
function, latency function and hard constraints that the CMO CSP engine uses
(backend/engines/constraints.py), and reports the true feasible set size and
the true cost-latency Pareto frontier. No heuristic, no sampling, no timeout.

Usage (from cmo_journal_code/):  python3 experiments/netflix_exhaustive_oracle.py [metric]
metric: avg_latency (CMOv3, default)
"""
import sys, os, json, time, itertools, collections, collections.abc
from datetime import datetime

for _n in ('Mapping', 'MutableMapping', 'Sequence', 'Callable',
           'Iterator', 'Iterable', 'MutableSet', 'MutableSequence'):
    if not hasattr(collections, _n):
        setattr(collections, _n, getattr(collections.abc, _n))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from backend.services.pricing import service_cache, get_service_options
from backend.engines.constraints import (
    calculate_total_cost, calculate_performance, count_providers, check_dependencies)

# Seed the same live-pricing snapshot used by rerun_run_netflix_scenario.py
SNAPSHOT_PATH = os.path.join(ROOT, "experiments", "results", "live_pricing_snapshot.json")
snapshot = json.load(open(SNAPSHOT_PATH))
fallback = service_cache.get_fallback_data()
costs = snapshot.get("costs") or snapshot.get("price_validation", {}).get("corrected_costs")
assert costs
service_cache.cache = {
    "costs": costs,
    "latency": fallback["latency"],
    "options": service_cache._build_service_options(),
    "sources": {},
    "timestamp": snapshot.get("fetched_at"),
    "source": "live_fetch_2026-12-17_with_sanity_corrections",
    "pricing_sources": snapshot.get("pricing_sources", {}),
    "api_status": snapshot.get("api_status", {}),
    "price_validation": snapshot.get("price_validation", {}),
}
service_cache.last_updated = datetime.now()
service_cache.ttl_seconds = 24 * 3600

COMPONENTS = ["api_gateway", "identity_management", "analytics", "database",
              "application_server", "storage", "cache", "event_streaming", "cdn",
              "load_balancer", "monitoring", "containers", "nosql_database"]
BUDGET, LATENCY, PROVIDERS = 5000, 100, 3
metric = sys.argv[1] if len(sys.argv) > 1 else "avg_latency"
limit = int(sys.argv[2]) if len(sys.argv) > 2 else None   # for timing tests only

options = get_service_options()
opt_lists = [options[c] for c in COMPONENTS]
total = 1
for o in opt_lists:
    total *= len(o)
print(f"components={len(COMPONENTS)} option counts={[len(o) for o in opt_lists]} total={total}", flush=True)

feasible = []
n = 0
t0 = time.time()
for pick in itertools.product(*opt_lists):
    n += 1
    if limit and n > limit:
        break
    conf = dict(zip(COMPONENTS, pick))
    cost = calculate_total_cost(conf, None)
    if cost > BUDGET:
        continue
    perf = calculate_performance(conf, metric)
    if perf > LATENCY:
        continue
    prov = count_providers(conf)
    if prov > PROVIDERS:
        continue
    if not check_dependencies(conf):
        continue
    feasible.append((round(cost, 2), round(perf, 2), prov, pick))
    if n % 100000 == 0:
        print(f"  {n}/{total} enumerated, feasible so far {len(feasible)}, {time.time()-t0:.0f}s", flush=True)

elapsed = time.time() - t0
print(f"enumerated {n} in {elapsed:.1f}s; feasible={len(feasible)}", flush=True)

# exact Pareto frontier (minimise cost and latency)
pts = sorted(feasible, key=lambda x: (x[0], x[1]))
frontier, best_lat = [], float("inf")
for c, l, p, pick in pts:
    if l < best_lat - 1e-12:
        frontier.append((c, l, p, pick))
        best_lat = l

def as_dict(t):
    return {"cost": t[0], "latency": t[1], "providers": t[2],
            "configuration": dict(zip(COMPONENTS, t[3]))}

min_cost = min(feasible, key=lambda x: (x[0], x[1])) if feasible else None
min_lat = min(feasible, key=lambda x: (x[1], x[0])) if feasible else None
out = {
    "scenario": "Netflix 13-component, exhaustive oracle",
    "metric": metric,
    "constraints": {"budget": BUDGET, "latency_ms": LATENCY, "max_providers": PROVIDERS},
    "search_space": total,
    "enumerated": n,
    "feasible_count": len(feasible),
    "elapsed_s": round(elapsed, 1),
    "pareto_size": len(frontier),
    "min_cost": as_dict(min_cost) if min_cost else None,
    "min_latency": as_dict(min_lat) if min_lat else None,
    "pareto_frontier": [as_dict(t) for t in frontier],
    "pricing_snapshot": snapshot.get("fetched_at"),
}
dest = os.path.join(ROOT, "experiments", "results",
                    f"netflix_exhaustive_oracle_{metric}.json" if not limit else "_oracle_timing_test.json")
json.dump(out, open(dest, "w"), indent=2)
print("wrote", dest)
if min_cost:
    print("min cost:", min_cost[:3]); print("min lat :", min_lat[:3]); print("pareto size:", len(frontier))
