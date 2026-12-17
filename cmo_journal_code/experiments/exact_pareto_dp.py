"""
Exact cost-latency Pareto frontier by dynamic programming (no heuristic).

Valid for the configuration-level model used by the CSP engine's avg_latency
formulation and by every baseline (backend/engines/constraints.py):
  cost(conf)    = sum_i price(service_i) + transfer(provider set of conf)
  latency(conf) = mean_i latency(service_i) + penalty(provider set of conf)
Both are additive over components plus a term that depends only on the SET of
providers used. Hence, for each exact provider set (bitmask) the per-component
sums can be Pareto-pruned exactly, and the penalties added afterwards.
Dependency rules (SERVICE_DEPENDENCIES) are NOT part of the DP; they are checked
on every frontier point. If any frontier point violates them the run reports it
(the relaxation frontier is then not guaranteed exact).
Validation: with scenario 13 the result must equal the brute-force oracle.

Usage (from cmo_journal_code/): python3 experiments/exact_pareto_dp.py [13|18]
"""
import sys, os, json, time, collections, collections.abc
from datetime import datetime
for _n in ('Mapping','MutableMapping','Sequence','Callable','Iterator','Iterable','MutableSet','MutableSequence'):
    if not hasattr(collections,_n): setattr(collections,_n,getattr(collections.abc,_n))
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0,ROOT)
from backend.services.pricing import service_cache, get_service_options, COMPONENTS as ALL18, get_cost_for_service, get_latency_for_service
from backend.engines.constraints import (calculate_total_cost, calculate_performance,
    calculate_data_transfer_cost, calculate_cross_cloud_penalty, count_providers, check_dependencies)
snap=json.load(open(os.path.join(ROOT,"experiments","results","live_pricing_snapshot.json")))
fb=service_cache.get_fallback_data()
costs=snap.get("costs") or snap.get("price_validation",{}).get("corrected_costs")
service_cache.cache={"costs":costs,"latency":fb["latency"],"options":service_cache._build_service_options(),"sources":{},
  "timestamp":snap.get("fetched_at"),"source":"snapshot","pricing_sources":snap.get("pricing_sources",{}),
  "api_status":snap.get("api_status",{}),"price_validation":snap.get("price_validation",{})}
service_cache.last_updated=datetime.now(); service_cache.ttl_seconds=86400

N13=["api_gateway","identity_management","analytics","database","application_server","storage","cache",
     "event_streaming","cdn","load_balancer","monitoring","containers","nosql_database"]
scen=sys.argv[1] if len(sys.argv)>1 else "13"
COMP=N13 if scen=="13" else list(ALL18)
opts=get_service_options(); n=len(COMP)
PB={"AWS":1,"Azure":2,"GCP":4}
prov=lambda s:s.split(" ")[0]
space=1
for c in COMP: space*=len(opts[c])
print("scenario",scen,"components",n,"space",space,"option counts",[len(opts[c]) for c in COMP],flush=True)

def prune(states):
    # states: list of (cost,lat,pick) ; keep Pareto-minimal (cost,lat)
    states.sort(key=lambda x:(x[0],x[1])); out=[]; best=float("inf")
    for c,l,p in states:
        if l<best-1e-12: out.append((c,l,p)); best=l
    return out
t0=time.time()
dp={0:[(0.0,0.0,())]}
for comp in COMP:
    new=collections.defaultdict(list)
    for mask,sts in dp.items():
        for c,l,p in sts:
            for o in opts[comp]:
                new[mask|PB[prov(o)]].append((c+get_cost_for_service(o),l+get_latency_for_service(o),p+(o,)))
    dp={m:prune(s) for m,s in new.items()}
cand=[]
for mask,sts in dp.items():
    for c,l,p in sts:
        conf=dict(zip(COMP,p))
        tot=c+calculate_data_transfer_cost(conf,100); lat=l/n+calculate_cross_cloud_penalty(conf)
        cand.append((tot,lat,p))
# cross-check formula against the production functions on every candidate
for tot,lat,p in cand:
    conf=dict(zip(COMP,p))
    assert abs(tot-calculate_total_cost(conf,None))<1e-6 and abs(lat-calculate_performance(conf,"avg_latency"))<1e-6
front=prune(cand)
dep_ok=[check_dependencies(dict(zip(COMP,p))) for _,_,p in front]
print(f"DP done {time.time()-t0:.2f}s; frontier={len(front)}; dependency-satisfying={sum(dep_ok)}",flush=True)
res=[{"cost":round(c,2),"latency":round(l,2),"providers":count_providers(dict(zip(COMP,p))),
      "dependencies_ok":ok,"configuration":dict(zip(COMP,p))} for (c,l,p),ok in zip(front,dep_ok)]
for r in res: print(r["cost"],r["latency"],r["providers"],r["dependencies_ok"])
out={"scenario":f"{scen}-component exact Pareto by DP","search_space":space,"metric":"avg_latency",
     "frontier_size":len(res),"all_frontier_points_satisfy_dependencies":all(dep_ok),
     "pareto_frontier":res,"pricing_snapshot":snap.get("fetched_at")}
json.dump(out,open(os.path.join(ROOT,"experiments","results",f"exact_pareto_dp_{scen}comp.json"),"w"),indent=2)
