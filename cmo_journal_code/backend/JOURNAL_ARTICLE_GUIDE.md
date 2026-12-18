# Journal Article Guide

An earlier version of this file was a drafting template that contained example result tables (a user study, baseline cost tables, deployment counts). Those numbers were placeholders and were **never measured**; they have been removed so they cannot be mistaken for results.

## Where the real results are

- The manuscript (`manuscript_revised.tex`) reports the measured results.
- `experiments/results/` holds the result files: multi-run statistics, statistical tests, exact dynamic-programming frontiers, the sensitivity run, and the frozen pricing snapshot (17 Dec 2026).
- `backend/tests/` holds the test suite (33 tests, 10 subtests).

## What the work does and does not claim

- The pipeline is not an optimality-seeking method: on the 18-component scenario its recommendation is 2.8% above the exact minimum cost.
- Its contribution is an auditable decision trail: constraint checks of the returned solution, a rule trace, a decision path, an MCDA explanation, and the non-dominated alternatives.
- No user study has been conducted; no claim is made that the artefacts improve human decisions.
- Costs are estimates under the pricing snapshot, not current prices.
