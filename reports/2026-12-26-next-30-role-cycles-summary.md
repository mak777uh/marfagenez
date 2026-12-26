# Second 30 role-cycles summary — 2026-12-26

**Roles:** Main (`cab-main`), Mathematician (`cab-math`), Literature (`cab-lit`). `cab-lab` and worker were not impersonated: 4 external lab handoff messages remain visible as `external_handoff_messages=4`; internal `unacked_messages=0`.

**Journal:** `reports/role-cycles/2026-12-26-next-30/cycle-01.md` … `cycle-30.md`.

## Improvements over the first 30 cycles

- Queue hygiene: removed conceptual/duplicate pending tasks; final health reports `pending/in_progress` only for active proof/source work and active lab handoffs.
- Added `mzf knowledge note classify` so auto-generated notes can be assigned goal level and significance through events; classified both auto notes; test covers unclassified note creation and classification score.
- Separated external lab handoffs from internal unacked warnings in `mzf health`/`SYSTEM-BRIEF`; health is now `ok` with `external_handoff_messages=4` instead of `warn` for external dependency.
- Cycles now produced concrete artifacts: a second native formula, formal proof obligation, derivation hypothesis, and open-source candidate logs for both COT/FBA/maintenance and L2 lineage.

## Scientific output

- **Accepted native formula:** `def11_formula_mass_maintaining_empty` — real Lean proof `Medium.COT.mass_maintaining_empty` (no axioms), formalization approved and accepted. It proves the empty-carrier boundary case of L-042 Definition 6 (`∀ N, (∀ r∈N.rxn, ¬ r.Enabled []) → MassMaintaining N []`). **Not** LP feasibility or a nontrivial flux result.
- **Proof obligation recorded (not accepted):** `note-mass-maintaining-implies-selfmaintaining` — candidate `MassMaintaining N C → SelfMaintaining N C`; requires Lean proof/edge-case check before any formula acceptance.
- **Conditional derivation:** `note-maintenance-balance-derivation` — from `dX/dt = income − maintenance − loss` with `loss = dr·rc`, nondecreasing maintenance conditionally implies `income − maintenance ≥ dr·rc`; not a Lean theorem; boundary/surplus/recovery remain empirical hypotheses.
- **L2 candidate:** `note-lineage-persistence-inequality` — reproduction cost/copy fidelity vs damage/error/repair; linked to F-013 median formula; hypothesis only.
- **Literature candidates (rights/passage pending, no Work/Stance fabricated):**
  - COT/FBA/maintenance: Microbial Maintenance review (Springer `10.1007/s00248-006-9049-5`, index says Open access; live fetch returned HTTP 503 so license/locator unverified); COT chapter/PDF rights unverified; Royal Society Pirt 1965 restricted access.
  - L2 lineage: PMC1289388 (Quasispecies Made Simple), PMC4243282 (Repair rather than segregation...), arXiv `cond-mat/0306224` (Error and Repair Catastrophes), PLOS Comp Biol `10.1371/journal.pcbi.1008314` (damage repair/retention in lineages). Candidate metadata only; license/passage verification is next step.
- External lab requests remain 4 handoff messages: open-system mass-maintaining flux, maintenance/boundary, F-013 median, L2 lineage; none executed or fabricated.

## Final state

- Health: `status=ok`, schema v22, **event_count 781**, `unacked_messages=0`, `external_handoff_messages=4`.
- Scientific: **10 assertions total / 10 accepted**, **9 checked proofs**, **20 knowledge notes**, **38 links**, **7 pending/in-progress tasks** at health level, `formulas_without_knowledge_note=0`.
- Task groups: lab_decision cancelled=14, done=1, in_progress=5; literature_search blocked=13, done=5, in_progress=2; math_feedback done=3; note_followup done=8.
- Tests: **326 Workbench checks PASS**, 60 role checks, 85 stress checks; `run.ps1 verify` **exit 0**.
- Final durable backup: `C:\MarfagenezData\backups\20261226-post-next-30-role-cycles`; DB SHA-256 `35492269a12ede3355bd3d57cf7381e262e96b4734863235db8a4c5f32ce4106`; manifest copied to `reports/evidence/post-next-30-role-cycles-backup-20261226/`.

## Honest limits

- Source rights/passages for candidate literature are not yet verified; no Work/Version/Passage/Stance was created from them. Scientific citation work is explicitly queued, not claimed.
- The mass-maintaining implication is a proof obligation, not a theorem; nontrivial LP feasibility and COT Theorem 1 remain open.
- Lab results depend on external `cab-lab`; the system correctly leaves handoffs in progress/external.
- Improvement in process is real, but new empirical science remains modest: one provable boundary formula and several sharpened hypotheses/candidates; no new empirical laws accepted.
