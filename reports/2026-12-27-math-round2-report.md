# Math continuation round 2 — 2026-12-27

**Owner direction:** continue remaining mathematical work autonomously; no new experiments/lab requests; no foreign research lane.

## New Lean results (real proofs, accepted in main DB)

### Finite-horizon maintenance — `MaintenanceDynamics.lean`
- `iterateStock n stock income maintenance loss` applies `nextStock` repeatedly for n steps with constant income/maintenance/loss.
- **Accepted `lemma_maintenance_multi_step_nondecreasing`** (`Medium.COT.maintenance_multi_step_nondecreasing`):
  if `maintenance + loss <= income`, then `stock <= iterateStock n stock income maintenance loss` **for every finite n**.
- Concrete counterexamples: `maintenance_two_step_decay_example`, `maintenance_finite_extinction_example` (deficit crosses zero after two steps).
- Real proof artifact SHA-256 `5415b7fa7720121dbf92630a823ac463ba45ef7b386918ebf76d9760f774ba7d`.
- Limit: constant income/maintenance/loss per step, explicit discrete Int model; not real-valued kinetics, not full dynamic engine, not universal biological law.

### Expanded lineage accounting — `LineageExpanded.lean`
- `faithfulBirthsFrom grossBirths copyErrors = grossBirths - copyErrors`
- `effectiveDamage grossDamage repair = grossDamage - repair`
- `lineageNetModel grossBirths copyErrors reproductionCost deaths grossDamage repair` expands the net balance.
- **Accepted `lemma_lineage_expanded_persistence_condition`** (`Medium.COT.lineage_expanded_persistence_condition`): assuming `copyErrors <= grossBirths` and `repair <= grossDamage`,
  `0 <= lineageNetModel ... ↔ reproductionCost + deaths + grossDamage <= grossBirths - copyErrors + repair`.
- Also proved `reproduction_cost_ceiling`, positive example `lineage_expanded_positive_example`, and `lineage_expanded_can_decline` counterexample.
- Real proof artifact SHA-256 `f544bb2865d1f5e8723a5083db596a155ca4b270a4db35f6f4debc06a0db3539`.
- Limit: integer-count accounting identities; `copyErrors` is not yet a probability/fidelity rate, repair is static subtraction, not repair dynamics; does not prove stochastic extinction or F-013; no empirical claim; L3 NO-GO.

Manifest guard covers all new declarations via `KnowledgeAll.lean`; all proof artifacts verified by the Workbench Lean checker and axiom guard (allowed axioms only).

## Graph state / notes

- Updated `note-l1-maintenance-inequality` and `note-lineage-persistence-inequality` with new lemmas and exact limits; linked via `knowledge link add`.
- Decision recorded in main DB; pending note followups closed; board stays WIP 0, stale 0.
- Next open mathematical obligations: probability/fidelity/repair dynamics for faithful births; multi-dimensional maintenance flux; boundary/surplus/recovery archive laws; real-valued LP/Theorem 1; stochastic F-013 bridge; L3 NO-GO.

## Verification / backup

- Backup: `C:\MarfagenezData\backups\20261227-post-math-round2`; DB SHA in final report.
- `run.ps1 verify`: tests + Lean manifest guard pass (see final report).
