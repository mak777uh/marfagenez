# Math continuation report — 2026-12-27

**Owner direction:** finish mathematics first; no new experiments/new lab requests; revisit old experiments before new ones; no MAVI/foreign research lane.

## 1. Old experiments reconciled

See `reports/2026-12-27-old-experiments-reconciliation.md` for the full matrix. Key conclusions:
- Covered/do not repeat: DEF-11/L-042 static COT results; F-013 as stochastic anchor; C-007/F-018 refuted/checked (C-007 count-law is separate from `mass_maintaining_not_closed`); Lean static theorems/boundary/equality/witness; COT arXiv and PMC/PLOS verified sources.
- Still open empirical/model results: C-052 dynamic closure in flow; C-053 mass/energy bookkeeping engine defect; C-056 damage recovery threshold; C-057 inherited description/repair lineage; C-061…C-068 negative selection/structure results (L3 NO-GO).
- Maintenance archive laws 176/177/178/192/194: only the conditional one-step inequality has now a Lean arithmetic model; boundary, surplus and recovery remain unformalized hypotheses.

## 2. New Lean results (real proofs, accepted in main DB)

Both live in separate new files so prior proof source SHAs stay intact:

### Maintenance time-step lemma — `MaintenanceTime.lean`
- `nextStock stock income maintenance loss = stock + income - maintenance - loss`
- `damageCost dr rc = dr * rc`
- `maintenance_nondecreasing_iff`: `stock <= nextStock ... ↔ maintenance + loss <= income`
- **accepted `lemma_maintenance_inequality_time_model`** (`Medium.COT.maintenance_inequality_nondecreasing`): if `maintenance + damageCost dr rc <= income`, then `stock <= nextStock stock income maintenance (damageCost dr rc)`.
- Counterexamples: `maintenance_growth_example`; `maintenance_deficit_not_universal`; `maintenance_can_break_viability` (stock can cross zero if condition fails).
- Proof artifact SHA-256 `4810c51cfa4b37eb7a735d56c593658a073068581b5e661060a45a52fe4dc4f2`.
- **Limit:** explicit discrete Int accounting model; not real-valued kinetics, not a universal biological law, not full derivation of archive maintenance laws.

### Lineage accounting lemma — `LineagePersistence.lean`
- `lineageNet faithfulBirths reproductionCost deaths damage = faithfulBirths - reproductionCost - deaths - damage`
- **accepted `lemma_lineage_persistence_condition`** (`Medium.COT.lineage_persistence_condition`):
  `0 <= lineageNet ... ↔ reproductionCost + deaths + damage <= faithfulBirths`.
- Positive/negative examples: `lineage_positive_example`, `lineage_can_decline`.
- Proof artifact SHA-256 `a11a99a412a48f3966683c9df8b09c7eb88aadb53c8bbc01fda46246d28b6f0b`.
- **Limit:** `faithfulBirths` is already after copy fidelity; does not derive it from offspring count/fidelity/repair/reproduction cost, does not prove stochastic extinction or F-013; L3 remains NO-GO.

Manifest guard (`knowledge-theorems.txt` + `KnowledgeAll.lean` + `verify-lean-knowledge.ps1`) covers all declarations; `run.ps1 verify` passes.

## 3. Graph state

- Before math continuation (after audit-010 triage): 19 assertions / 14 accepted, 13 proofs; after: **21 assertions / 16 accepted, 15 checked proofs**, stale proofs 0.
- Knowledge notes 21, links 52, evidence works 5 / verified passages 5 / verified stances 5, blocked 7 documented gaps, WIP active 0, stale_blocked 0, health `ok`.
- New links: maintenance note → maintenance lemma, derivation note → lemma, lineage note → lineage lemma, lineage lemma `related_to` F-013 (adjacent, not proof).
- No new manual notes created; notes revised with exact scope/limits; followup tasks closed.
- No new lab requests; 4 external handoff messages / 5 external lab tasks remain external.

## 4. MAVI cleanup status

Owner correction executed: `research/visual-screen-language/` removed from current master tree; erroneous audit-010 files and baseline packet removed; MAVI references absent from tracked current tree; DB correction decision `d-3d8ffe8d` records the erroneous attribution and retracts prior decisions only as to MAVI/audit-010 scope. Old commits remain in shared git history; no force-rewrite was done.

## 5. Honest next obligations

1. **L2:** define `faithfulBirths` explicitly via offspring, copy fidelity, reproduction cost, damage/repair; derive a richer persistence inequality or counterexample. Current lemma is an accounting identity only.
2. **L1 maintenance:** multi-step/multidimensional flow; boundary `max(s/dr, min(K*s, capacity+s))`, surplus `s=regrow*available-maintenance`, recovery `T=epsilon*a/b` remain hypotheses/obligations.
3. **Real-valued LP/Theorem 1:** deferred separately; integer-flux DEF-11 limitation remains explicit.
4. **Empirical axis:** untouched and `not_tested`; no experiments launched per owner direction.

## 6. Backup / verification

- Backup: `C:\MarfagenezData\backups\20261227-post-math-old-experiments`; DB SHA-256 `a875d0546fed88fa1cba469d405810daed9d9b2e14e5e05878ef2e666c47ab97`.
- `run.ps1 verify` exit 0 (Workbench checks, role/stress checks, Lean knowledge manifest guard).
- Commit/push: master branch; final commit SHA recorded in final report.
