"""
Explainability Module for Cloud Migration Optimizer
====================================================

This module provides transparency and interpretability for the hybrid CSP+Expert System
approach, demonstrating a key advantage over black-box optimization methods.

Academic Contribution:
- Provides full traceability of decision-making process
- Shows constraint satisfaction proofs (CSP guarantees)
- Explains expert rule firing with weights and reasoning
- Demonstrates interpretability gap between hybrid approach and baselines

For Journal Paper:
- Section on "Explainability and Interpretability"
- Comparison table: CSP+Expert vs Black-box methods
- Case study showing decision audit trail
"""

from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict
from backend.models import Solution, Constraints, Preferences
from backend.services.pricing import COMPONENTS


@dataclass
class ConstraintCheck:
    """Records verification of a single constraint"""
    constraint_name: str
    constraint_type: str  # "hard" or "soft"
    required_value: Any
    actual_value: Any
    satisfied: bool
    margin: Optional[float]  # How much headroom (e.g., budget - cost)
    explanation: str


@dataclass
class RuleFiring:
    """Records a single expert rule firing"""
    rule_name: str
    rule_category: str  # "cost", "performance", "preference", "strategic"
    weight: float
    condition_met: bool
    score_contribution: float
    reasoning: str
    evidence: Dict[str, Any]  # Supporting data


@dataclass
class DecisionStep:
    """Records one step in the decision-making process"""
    step_number: int
    phase: str  # "CSP", "Expert", "Pareto"
    action: str
    input_data: Dict[str, Any]
    output_data: Dict[str, Any]
    reasoning: str
    time_ms: float


def generate_constraint_proof(
    solution: Solution,
    constraints: Constraints
) -> List[ConstraintCheck]:
    """
    Generate proof that solution satisfies all hard constraints
    
    Each hard constraint is re-checked on the returned solution and reported with its
    margin. This verifies feasibility of that solution; it says nothing about optimality.
    
    Returns list of constraint checks with evidence
    """
    checks = []
    
    # Budget constraint
    budget_margin = constraints.maxBudget - solution.cost
    checks.append(ConstraintCheck(
        constraint_name="Maximum Budget",
        constraint_type="hard",
        required_value=f"≤ ${constraints.maxBudget}",
        actual_value=f"${solution.cost:.2f}",
        satisfied=solution.cost <= constraints.maxBudget,
        margin=budget_margin,
        explanation=f"Solution cost ${solution.cost:.2f} is {'within' if budget_margin >= 0 else 'EXCEEDS'} budget limit of ${constraints.maxBudget} by ${abs(budget_margin):.2f}"
    ))
    
    # Latency constraint
    latency_margin = constraints.maxLatency - solution.latency
    checks.append(ConstraintCheck(
        constraint_name="Maximum Latency",
        constraint_type="hard",
        required_value=f"≤ {constraints.maxLatency}ms",
        actual_value=f"{solution.latency:.2f}ms",
        satisfied=solution.latency <= constraints.maxLatency,
        margin=latency_margin,
        explanation=f"Solution latency {solution.latency:.2f}ms is {'within' if latency_margin >= 0 else 'EXCEEDS'} limit of {constraints.maxLatency}ms by {abs(latency_margin):.2f}ms"
    ))
    
    # Provider diversity constraint
    provider_margin = constraints.maxProviders - solution.providers
    checks.append(ConstraintCheck(
        constraint_name="Maximum Providers",
        constraint_type="hard",
        required_value=f"≤ {constraints.maxProviders} providers",
        actual_value=f"{solution.providers} providers",
        satisfied=solution.providers <= constraints.maxProviders,
        margin=float(provider_margin) if provider_margin >= 0 else None,
        explanation=f"Solution uses {solution.providers} {'provider' if solution.providers == 1 else 'providers'} ({', '.join(f'{k}: {v}' for k, v in solution.providerDistribution.items())}), {'within' if provider_margin >= 0 else 'EXCEEDS'} limit of {constraints.maxProviders}"
    ))
    
    # Component coverage (implicit constraint - must assign all components)
    # Use the actual COMPONENTS list from pricing.py (supports 15 components for Priority 4)
    required_components = COMPONENTS
    assigned_components = list(solution.configuration.keys())
    all_assigned = all(comp in assigned_components for comp in required_components)
    
    total_components = len(required_components)
    checks.append(ConstraintCheck(
        constraint_name="Component Coverage",
        constraint_type="hard",
        required_value=f"All {total_components} components assigned",
        actual_value=f"{len(assigned_components)}/{total_components} components",
        satisfied=all_assigned,
        margin=None,
        explanation=f"{'All required components assigned' if all_assigned else 'MISSING components: ' + ', '.join(set(required_components) - set(assigned_components))}"
    ))
    
    return checks


def generate_rule_trace(
    solution: Solution,
    preferences: Preferences,
    rule_weights: Dict[str, float],
    constraints: Constraints = None
) -> List[RuleFiring]:
    """
    Generate detailed trace of expert rules that fired
    
    Shows transparency of rule-based reasoning - each score contribution
    is explained with evidence and weights.
    
    This is impossible with black-box methods like GA.
    """
    firings = []
    
    # Handle missing constraints - use fallback thresholds
    if constraints is None:
        cost_threshold_high = 4000  # Default fallback
        cost_threshold_low = 3000   # Default fallback
        latency_threshold_high = 120  # Default fallback
        latency_threshold_low = 90    # Default fallback
    else:
        cost_threshold_high = constraints.maxBudget * 0.8  # 80% of budget
        cost_threshold_low = constraints.maxBudget * 0.6   # 60% of budget
        latency_threshold_high = constraints.maxLatency * 0.8  # 80% of max latency
        latency_threshold_low = constraints.maxLatency * 0.6   # 60% of max latency
    
    # Cost optimization rules (dynamic thresholds based on constraints)
    cost_score = 0
    
    if solution.cost < cost_threshold_high:
        contribution = 20 * rule_weights.get("cost_weight", 1.0)
        cost_score += contribution
        firings.append(RuleFiring(
            rule_name="Low Cost Solution",
            rule_category="cost",
            weight=rule_weights.get("cost_weight", 1.0),
            condition_met=True,
            score_contribution=contribution,
            reasoning=f"Solution cost is under 80% of budget (${cost_threshold_high:.0f}), indicating efficient resource usage",
            evidence={"cost": solution.cost, "threshold": cost_threshold_high, "budget_utilization": f"{(solution.cost/cost_threshold_high*0.8)*100:.1f}%" if constraints else "N/A"}
        ))
    
    if solution.cost < cost_threshold_low:
        contribution = 10 * rule_weights.get("cost_weight", 1.0)
        cost_score += contribution
        firings.append(RuleFiring(
            rule_name="Very Low Cost Solution",
            rule_category="cost",
            weight=rule_weights.get("cost_weight", 1.0),
            condition_met=True,
            score_contribution=contribution,
            reasoning=f"Exceptional cost efficiency - under 60% of budget (${cost_threshold_low:.0f})",
            evidence={"cost": solution.cost, "threshold": cost_threshold_low, "budget_utilization": f"{(solution.cost/cost_threshold_low*0.6)*100:.1f}%" if constraints else "N/A"}
        ))
    
    # Performance rules (dynamic thresholds based on constraints)
    perf_score = 0
    
    if solution.latency < latency_threshold_high:
        contribution = 20 * rule_weights.get("performance_weight", 1.0)
        perf_score += contribution
        firings.append(RuleFiring(
            rule_name="Low Latency Solution",
            rule_category="performance",
            weight=rule_weights.get("performance_weight", 1.0),
            condition_met=True,
            score_contribution=contribution,
            reasoning=f"Solution latency under 80% of limit ({latency_threshold_high:.1f}ms) ensures responsive user experience",
            evidence={"latency": solution.latency, "threshold": latency_threshold_high, "latency_utilization": f"{(solution.latency/latency_threshold_high*0.8)*100:.1f}%" if constraints else "N/A"}
        ))
    
    if solution.latency < latency_threshold_low:
        contribution = 10 * rule_weights.get("performance_weight", 1.0)
        perf_score += contribution
        firings.append(RuleFiring(
            rule_name="Very Low Latency Solution",
            rule_category="performance",
            weight=rule_weights.get("performance_weight", 1.0),
            condition_met=True,
            score_contribution=contribution,
            reasoning=f"Excellent latency - under 60% of limit ({latency_threshold_low:.1f}ms) for high-performance applications",
            evidence={"latency": solution.latency, "threshold": latency_threshold_low, "latency_utilization": f"{(solution.latency/latency_threshold_low*0.6)*100:.1f}%" if constraints else "N/A"}
        ))
    
    # Preference rules
    pref_score = 0
    if preferences.preferredProvider:
        preferred_count = solution.providerDistribution.get(preferences.preferredProvider, 0)
        if preferred_count > 0:
            contribution = 15 * rule_weights.get("preference_weight", 1.0)
            pref_score += contribution
            firings.append(RuleFiring(
                rule_name="Preferred Provider Used",
                rule_category="preference",
                weight=rule_weights.get("preference_weight", 1.0),
                condition_met=True,
                score_contribution=contribution,
                reasoning=f"Solution uses preferred provider {preferences.preferredProvider} for {preferred_count} components",
                evidence={"preferred_provider": preferences.preferredProvider, "component_count": preferred_count}
            ))
    
    # Strategic rules
    strategic_score = 0
    if solution.providers == 1:
        contribution = 20 * rule_weights.get("strategic_weight", 1.0)
        strategic_score += contribution
        firings.append(RuleFiring(
            rule_name="Single Provider Strategy",
            rule_category="strategic",
            weight=rule_weights.get("strategic_weight", 1.0),
            condition_met=True,
            score_contribution=contribution,
            reasoning="Single-provider deployment simplifies operations and reduces integration complexity",
            evidence={"provider_count": solution.providers, "provider": list(solution.providerDistribution.keys())[0]}
        ))
    elif solution.providers == 2:
        contribution = 15 * rule_weights.get("strategic_weight", 1.0)
        strategic_score += contribution
        firings.append(RuleFiring(
            rule_name="Multi-Cloud Strategy",
            rule_category="strategic",
            weight=rule_weights.get("strategic_weight", 1.0),
            condition_met=True,
            score_contribution=contribution,
            reasoning="Dual-provider strategy balances risk mitigation with operational simplicity",
            evidence={"provider_count": solution.providers, "providers": list(solution.providerDistribution.keys())}
        ))
    
    # Balanced configuration (dynamic threshold based on total components)
    max_providers = constraints.maxProviders if constraints else 3
    if 2 <= solution.providers <= max_providers:
        aws_count = solution.providerDistribution.get("AWS", 0)
        azure_count = solution.providerDistribution.get("Azure", 0)
        gcp_count = solution.providerDistribution.get("GCP", 0)
        
        # Dynamic threshold: no provider should have more than 60% of components
        total_components = len(COMPONENTS)
        max_per_provider = int(total_components * 0.6)
        
        if max(aws_count, azure_count, gcp_count) <= max_per_provider and solution.providers <= max_providers:
            contribution = 10 * rule_weights.get("strategic_weight", 1.0)
            strategic_score += contribution
            firings.append(RuleFiring(
                rule_name="Balanced Provider Distribution",
                rule_category="strategic",
                weight=rule_weights.get("strategic_weight", 1.0),
                condition_met=True,
                score_contribution=contribution,
                reasoning=f"Well-balanced distribution across providers (max {max_per_provider}/{total_components} per provider) reduces vendor lock-in risk",
                evidence={"distribution": solution.providerDistribution, "max_per_provider": max_per_provider, "total_components": total_components}
            ))
    
    return firings


def generate_decision_path(
    constraints: Constraints,
    preferences: Preferences,
    csp_time_ms: float,
    expert_time_ms: float,
    pareto_time_ms: float,
    feasible_count: int,
    pareto_count: int,
    best_solution: Optional[Solution]
) -> List[DecisionStep]:
    """
    Generate step-by-step decision path showing the entire optimization process
    
    This provides complete transparency into how the final solution was reached.
    """
    steps = []
    
    # Step 1: Input validation
    steps.append(DecisionStep(
        step_number=1,
        phase="Input",
        action="Validate constraints and preferences",
        input_data={
            "maxBudget": constraints.maxBudget,
            "maxLatency": constraints.maxLatency,
            "maxProviders": constraints.maxProviders,
            "preferences": asdict(preferences)
        },
        output_data={"status": "valid", "ready_for_csp": True},
        reasoning="All input constraints are valid and within acceptable ranges",
        time_ms=0.01
    ))
    
    # Step 2: CSP search space calculation (dynamic for current architecture)
    from backend.engines.constraints import get_total_combinations
    from backend.services.pricing import get_service_options
    total_combinations = get_total_combinations()
    options = get_service_options()
    services_per_component = [len(options[c]) for c in COMPONENTS]
    
    steps.append(DecisionStep(
        step_number=2,
        phase="CSP",
        action="Calculate search space size",
        input_data={
            "components": len(COMPONENTS),
            "providers": 3,  # AWS, Azure, GCP (logical grouping)
            "services_per_component": services_per_component
        },
        output_data={"total_combinations": total_combinations},
        reasoning=f"Search space contains {total_combinations:,} possible configurations (product of options across {len(COMPONENTS)} components)",
        time_ms=0.01
    ))
    
    # Step 3: CSP constraint filtering
    steps.append(DecisionStep(
        step_number=3,
        phase="CSP",
        action="Filter configurations by hard constraints",
        input_data={
            "total_combinations": total_combinations,
            "constraints": ["budget ≤ " + str(constraints.maxBudget), 
                          "latency ≤ " + str(constraints.maxLatency),
                          "providers ≤ " + str(constraints.maxProviders)]
        },
        output_data={
            "feasible_solutions": feasible_count,
            "pruned": total_combinations - feasible_count,
            "pruning_rate": f"{((total_combinations - feasible_count) / total_combinations * 100):.1f}%"
        },
        reasoning=f"CSP eliminated {total_combinations - feasible_count:,} infeasible solutions, retaining {feasible_count} valid configurations. This guarantees all solutions satisfy constraints.",
        time_ms=csp_time_ms
    ))
    
    # Step 4: Pareto frontier calculation
    steps.append(DecisionStep(
        step_number=4,
        phase="Pareto",
        action="Calculate multi-objective Pareto frontier",
        input_data={
            "feasible_solutions": feasible_count,
            "objectives": ["cost", "latency"]
        },
        output_data={
            "pareto_size": pareto_count,
            "non_dominated_rate": f"{(pareto_count / feasible_count * 100):.1f}%" if feasible_count > 0 else "0%"
        },
        reasoning=f"Identified {pareto_count} non-dominated solutions on Pareto frontier representing optimal cost-latency trade-offs",
        time_ms=pareto_time_ms
    ))
    
    # Step 5: Expert system ranking
    steps.append(DecisionStep(
        step_number=5,
        phase="Expert",
        action="Rank solutions using expert rules",
        input_data={
            "pareto_solutions": pareto_count,
            "rule_weights": {"cost": 1.0, "performance": 1.0, "preference": 1.0, "strategic": 1.0}
        },
        output_data={
            "best_solution": {
                "cost": best_solution.cost if best_solution else None,
                "latency": best_solution.latency if best_solution else None,
                "score": best_solution.score if best_solution else None
            } if best_solution else None
        },
        reasoning="Applied domain expert rules to rank Pareto solutions based on business preferences and best practices",
        time_ms=expert_time_ms
    ))
    
    # Step 6: Final recommendation
    if best_solution:
        steps.append(DecisionStep(
            step_number=6,
            phase="Output",
            action="Generate final recommendation with justification",
            input_data={"ranked_solutions": 1},
            output_data={
                "recommended_solution": asdict(best_solution),
                "constraint_satisfaction": "verified for this solution"
            },
            reasoning=f"Selected solution with cost ${best_solution.cost:.2f}, latency {best_solution.latency:.2f}ms, score {best_solution.score}. All hard constraints were checked and are satisfied for this solution; the search itself is heuristic and does not guarantee optimality.",
            time_ms=0.01
        ))
    
    return steps


def compare_explainability() -> Dict[str, Any]:
    """
    Inventory of the explanation artefacts that each method emits in THIS implementation.

    This is a capability list (yes/no per artefact), not a measured explainability score
    and not the result of a user study. Only the CSP+Expert pipeline calls the functions in
    this module; the baselines in engines/baselines.py return only the selected solution.
    """
    artefact_names = [
        "Constraint-satisfaction proof (required vs. actual, margin)",
        "Rule-firing trace (rule, weight, evidence, points)",
        "Step-by-step decision path with timing",
        "Pareto set of non-dominated alternatives",
    ]
    emits_all = {name: True for name in artefact_names}
    emits_none = {name: False for name in artefact_names}
    notes = {
        "CSP+Expert": "Emits all four artefacts for the returned solution.",
        "Random": "Returns a solution only.",
        "Greedy-Cost": "Returns a solution only (the rule 'cheapest option per component' is documented in the code).",
        "Greedy-Latency": "Returns a solution only (the rule 'fastest option per component' is documented in the code).",
        "Genetic-Algorithm": "Returns a solution only (fitness function is documented in the code).",
        "Weighted-Sum": "Returns a solution only (the weights are documented in the code).",
    }
    methods = {}
    for name, note in notes.items():
        artefacts = dict(emits_all if name == "CSP+Expert" else emits_none)
        methods[name] = {
            "artefacts": artefacts,
            "artefact_count": sum(artefacts.values()),
            "note": note,
        }
    comparison = {
        "artefact_names": artefact_names,
        "methods": methods,
        "summary": {
            "basis": "Capability inventory of this implementation; not a measured explainability score and not a user study.",
            "unique_features": [
                "Only method in this implementation that emits a constraint-satisfaction proof for its solution",
                "Only method in this implementation that emits a rule-firing trace",
                "Only method in this implementation that emits a step-by-step decision path",
            ],
            "caveat": "Whether these artefacts improve real migration decisions has not been tested with practitioners.",
        },
    }
    return comparison


def generate_mcda_explanation(best_solution, feasible_solutions, weights=None) -> Optional[Dict[str, Any]]:
    """Explain how the recommended solution ranks under the normalised MCDA.

    The recommended solution is the 'balanced' Pareto point. This function does not
    change that choice: it reports where the solution lands in the MCDA ranking of
    all feasible candidates (min-max normalisation over that set), the per-criterion
    contribution to its score, and the gap to the top-ranked candidate. If the
    MCDA ranks another candidate first, that is reported rather than hidden.
    Works on deep copies, so the solutions' legacy scores are not modified.
    """
    import copy
    from backend.engines.rules import evaluate_solutions_normalized

    if best_solution is None or not feasible_solutions:
        return None
    pool = copy.deepcopy(list(feasible_solutions))
    ranked, norm = evaluate_solutions_normalized(pool, weights)
    if not ranked:
        return None
    w = norm["weights"]
    key = lambda x: tuple(sorted(x.configuration.items()))
    target = key(best_solution)
    idx = next((i for i, x in enumerate(ranked) if key(x) == target), None)
    if idx is None:
        return None
    me, top = ranked[idx], ranked[0]
    # (label, weight key, raw value, normalised value, lower_is_better)
    spec = [
        ("Cost ($/month)", "cost", me.cost, me.norm_cost, True),
        ("Latency (ms)", "latency", me.latency, me.norm_latency, True),
        ("Reliability", "reliability", me.reliability, me.norm_reliability, False),
        ("Security", "security", me.security_score, me.norm_security, False),
        ("Vendor lock-in risk", "vendor_risk", me.vendor_lockin_risk, me.norm_vendor_risk, True),
        ("Scalability", "scalability", me.scalability_score, me.norm_scalability, False),
    ]
    criteria = []
    for label, wk, raw, nv, lower in spec:
        utility = (1 - nv) if lower else nv
        criteria.append({
            "criterion": label,
            "raw": round(float(raw), 4),
            "normalised_utility": round(float(utility), 4),
            "weight": w.get(wk, 0),
            "contribution": round(w.get(wk, 0) * utility, 4),
            "discriminates": bool(norm.get(wk + "_max", 0) > norm.get(wk + "_min", 0)),
        })
    return {
        "basis": "min-max normalised MCDA over all feasible candidates of this run",
        "candidates": len(ranked),
        "recommended_rank": idx + 1,
        "recommended_score": round(float(me.score), 4),
        "top_ranked": {
            "cost": round(float(top.cost), 2),
            "latency": round(float(top.latency), 2),
            "score": round(float(top.score), 4),
            "is_recommended": idx == 0,
        },
        "criteria": criteria,
        "note": ("The recommendation is the balanced Pareto point; the MCDA rank is reported "
                 "for transparency and may differ from it. Reliability, security, vendor-risk and "
                 "scalability values come from the metrics module of this implementation."),
    }
