# MARFAGENEZ — English mirror

**Russian README is the source of truth** (`README.md`); this file is a mirror for non-Russian readers.

Marfagenez is a research bench, not a product: an executable Rust model of a
finite system that must reproduce, through its own interdependent processes,
the conditions of its own existence — plus Lean 4 proofs, independent Python
checks, and a document corpus where every claim carries a provenance level
and a named reproduction team.

## Where to look

| question | file |
|---|---|
| what are we trying to understand | `GOAL.md` |
| current scientific state | `docs/agent/RESEARCH-STATE.md` |
| current board / queue | `docs/agent/MAIN-BOARD.md` |
| role contracts (impact per role) | `docs/agent/ROLE-IMPACT-CONTRACTS.md` |
| elephant parts from code facts | `docs/ELEPHANT-TABLE.md` (generated, `tools/elephant_table.py`) |
| environment lock | `docs/ENV-LOCK.md` (generated, `checks/env_lock.py`) |
| gate / instrumentation | `run.sh preflight` |

## Governance

- Strategic Review (§26 of `lab/MAIN.md`): every cycle main answers six
  questions — the main unknown, 3–5 discriminating actions, justification.
- Score `V = I·U·R·P/C` is an **input** to the reasoning, never a verdict.
- Admission contract: no task without `goal_link` + `decision_delta`
  (both branches non-empty) or an explicit `harness_reason`.
- Every instrument is two-sided: clean tree green, planted defect red.
- `MISSING_LIMIT`, `SILENT_LIMIT`, `DEBT_LIMIT` — ratchets, only down.

## Status snapshot (2026-12-06)

- Gate: 155 checks, all green; 0 sorry in the Lean tree.
- FINDINGs: 398 (08.12); unfed-into-ELIMINATED: 33 of 51 sources (ceiling 33, only down —
  the rule is the file's own verdict, not the word `failed` anywhere in the text).
- Closure World: CW1 (structural) implemented as a design spec; CW2–CW5 — the
  causal ladder, next scientific step.
