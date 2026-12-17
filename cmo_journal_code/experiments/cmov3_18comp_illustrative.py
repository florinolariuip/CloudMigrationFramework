"""
Illustrative CMOv3 run on the 18-component architecture (Section tab:cmov3 /
"Illustrative CMOv3 Run" in the manuscript) -- mirrors run_netflix_scenario.py's
raw CSP->Rules->Pareto pipeline (not the CMOv4 optimizer wrapper), so the
manuscript's pipeline-timing breakdown (CSP ms / rules ms / pareto ms) and
hypervolume/pruning-rate narrative can be reported accurately against today's
snapshot.
"""
import sys, os, time, collections, collections.abc
for _n in ("Mapping", "MutableMapping", "Sequence", "Callable"):
    if not hasattr(collections, _n):
        setattr(collections, _n, getattr(collections.abc, _n))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.models import Constraints
from backend.engines.constraints import generate_feasible_solutions
from backend.engines.rules import evaluate_solutions_normalized
from backend.engines.pareto import calculate_pareto_frontier, calculate_pareto_metrics, get_extreme_solutions
from backend.services.pricing import get_service_options

COMPONENTS_18 = [
    "api_gateway","application_server","database","nosql_database","cache",
    "storage","cdn","load_balancer","message_queue","event_streaming",
    "serverless_compute","monitoring","backup","encryption","containers",
    "analytics","identity_management","iot_platform",
]

options = get_service_options()
total_combinations = 1
for c in COMPONENTS_18:
    total_combinations *= len(options.get(c, []))

constraints = Constraints(maxBudget=5000, maxLatency=150, maxProviders=3,
                           selected_components=COMPONENTS_18)
setattr(constraints, "performanceMetric", "avg_latency")

t0 = time.time()
feasible = generate_feasible_solutions(constraints)
csp_ms = (time.time() - t0) * 1000

pruning_rate = (1 - len(feasible) / total_combinations) * 100

prefs_weights = {"cost": 0.30, "latency": 0.20, "reliability": 0.20, "security": 0.15, "vendor_risk": 0.10, "scalability": 0.05}
t1 = time.time()
scored_result = evaluate_solutions_normalized(feasible, prefs_weights)
scored = scored_result[0] if isinstance(scored_result, tuple) else scored_result
rules_ms = (time.time() - t1) * 1000

t2 = time.time()
pareto = calculate_pareto_frontier(scored)
pareto_ms = (time.time() - t2) * 1000
metrics = calculate_pareto_metrics(scored, pareto)
extremes = get_extreme_solutions(pareto)

sorted_pareto = sorted(pareto, key=lambda s: s.cost)
min_cost_sol = sorted_pareto[0]
max_cost_sol = sorted_pareto[-1]
balanced_sol = sorted(pareto, key=lambda s: s.score, reverse=True)[0]

print(f"total_combinations: {total_combinations}")
print(f"feasible: {len(feasible)}  pruning_rate_pct: {pruning_rate:.1f}")
print(f"csp_ms: {csp_ms:.2f}  rules_ms: {rules_ms:.2f}  pareto_ms: {pareto_ms:.2f}  total_ms: {csp_ms+rules_ms+pareto_ms:.2f}")
print(f"pareto_size: {len(pareto)}  hypervolume: {metrics.get('hypervolume'):.2f}  coverage_pct: {len(pareto)/len(feasible)*100:.1f}")
print(f"score range: {min(s.score for s in scored)}-{max(s.score for s in scored)}")
print(f"min-cost: cost={min_cost_sol.cost:.2f} lat={min_cost_sol.latency:.2f} providers={min_cost_sol.providers}")
print(f"max-cost(balanced by score): cost={balanced_sol.cost:.2f} lat={balanced_sol.latency:.2f} providers={balanced_sol.providers} score={balanced_sol.score}")
print(f"min-latency: cost={max_cost_sol.cost:.2f} lat={min(s.latency for s in pareto):.2f}")
for s in sorted(pareto, key=lambda s: s.latency):
    print(f"  pareto point: cost={s.cost:.2f} lat={s.latency:.2f} providers={s.providers} score={s.score}")
