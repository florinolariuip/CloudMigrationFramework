"""
Table VII regeneration (Extreme and Balanced Pareto Solutions, 18-component scenario).

The original script/notebook that produced the manuscript's published Table VII
numbers (480.15 / 974.68 / 1195.77, labeled "CMOv3 Run") is not present anywhere
in this repository's git history (checked via `git grep` across every commit),
so those exact figures cannot be reproduced or audited. This script regenerates
an equivalent table from scratch, on the same 18-component / $5000 budget /
150ms latency / 3-provider scenario used by multi_run_experiment.py (Table II),
using today's surcharge-free cost code and current (fallback) pricing snapshot,
and extracts the min-cost, min-latency and a balanced point from CMOv4's own
full Pareto frontier.
"""
import sys, os, json
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import collections, collections.abc
for _n in ('Mapping', 'MutableMapping', 'Sequence', 'Callable'):
    if not hasattr(collections, _n):
        setattr(collections, _n, getattr(collections.abc, _n))

from backend.models import Constraints
from backend.cmov4.optimizer import optimize_architecture

arch = {
    'components': [
        {'name': 'api_gateway',         'type': 'web',                'instance_count': 1,  'dependencies': ['application_server'], 'tech_stack': {}},
        {'name': 'application_server',  'type': 'compute',            'instance_count': 4,  'dependencies': ['database', 'nosql_database', 'cache'], 'tech_stack': {}},
        {'name': 'database',            'type': 'database',           'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'nosql_database',      'type': 'nosql',              'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'cache',               'type': 'cache',              'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'storage',             'type': 'storage',            'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'cdn',                 'type': 'cdn',                'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'load_balancer',       'type': 'load_balancer',      'instance_count': 1,  'dependencies': ['application_server'], 'tech_stack': {}},
        {'name': 'message_queue',       'type': 'message_queue',      'instance_count': 1,  'dependencies': ['application_server'], 'tech_stack': {}},
        {'name': 'event_streaming',     'type': 'event_streaming',    'instance_count': 1,  'dependencies': ['monitoring'],         'tech_stack': {}},
        {'name': 'serverless_compute',  'type': 'serverless_compute', 'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'monitoring',          'type': 'monitoring',         'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'backup',              'type': 'backup',             'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'encryption',          'type': 'encryption',         'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'containers',          'type': 'containers',         'instance_count': 1,  'dependencies': ['application_server'], 'tech_stack': {}},
        {'name': 'analytics',           'type': 'analytics',          'instance_count': 1,  'dependencies': ['nosql_database'],     'tech_stack': {}},
        {'name': 'identity_management', 'type': 'identity',           'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
        {'name': 'iot_platform',        'type': 'iot',                'instance_count': 1,  'dependencies': [],                    'tech_stack': {}},
    ],
    'architecture_pattern': 'microservices',
    'multi_tenancy': False,
}

constraints = Constraints(maxBudget=5000, maxLatency=150, maxProviders=3)
constraint_dict = {'maxBudget': 5000, 'maxLatency': 150, 'maxProviders': 3}

result = optimize_architecture(arch, constraint_dict)
pf = result.get('pareto_frontier', [])

print(f"Pareto frontier size: {len(pf)}")
print(f"Hypervolume: {result.get('hypervolume')}")
print(json.dumps(pf, indent=2, default=str)[:4000])

if pf:
    min_cost = min(pf, key=lambda s: s['cost'])
    min_lat  = min(pf, key=lambda s: s['latency'])
    # balanced: closest to normalized midpoint of cost/latency range (knee-ish)
    costs = [s['cost'] for s in pf]
    lats  = [s['latency'] for s in pf]
    cmin, cmax = min(costs), max(costs)
    lmin, lmax = min(lats), max(lats)
    def norm_dist(s):
        nc = (s['cost'] - cmin) / (cmax - cmin) if cmax > cmin else 0
        nl = (s['latency'] - lmin) / (lmax - lmin) if lmax > lmin else 0
        return (nc**2 + nl**2) ** 0.5
    balanced = min(pf, key=norm_dist)

    print("\n=== TABLE VII (regenerated from scratch, today's snapshot) ===")
    for label, s in [('Min-cost', min_cost), ('Balanced', balanced), ('Min-latency', min_lat)]:
        print(f"{label:12s} {s['cost']:8.2f}  {s['latency']:8.2f}  providers={s.get('providers')}")

    with open('experiments/results/pareto_extremes_18comp.json', 'w') as f:
        json.dump({
            'scenario': '18-component enterprise, budget=5000, latency<=150ms, providers<=3',
            'snapshot_date': '2026-12-17',
            'pareto_size': len(pf),
            'hypervolume': result.get('hypervolume'),
            'min_cost': min_cost, 'balanced': balanced, 'min_latency': min_lat,
            'all_pareto': pf,
        }, f, indent=2, default=str)
    print("\nSaved: experiments/results/pareto_extremes_18comp.json")
else:
    print("NO PARETO SOLUTIONS FOUND - investigate before using any numbers.")
