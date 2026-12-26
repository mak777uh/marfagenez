# Cycle-1 staging rehearsal — practical multi-role scientific work with cleanup

**Date:** 2026-12-26  
**Status:** staging rehearsal passed and cleaned up; main DB scientific tables remain empty; this is not the signed-off production Cycle-1 canary.

## Setup

- Restored a disposable copy from main backup `C:\MarfagenezData\backups\20261226-audit009-recovery-drill` into `C:\MarfagenezData\cycle1-rehearsal-20261226-d`.
- Used existing cabinets in the restored copy: `cab-main` (main), `cab-math` (mathematician), `cab-lit` (literature), `cab-lab` (lab).
- Script: `scripts/cycle1-rehearsal.ps1` (fresh WorkDir required; optional restricted `-Cleanup` removes only `C:\MarfagenezData\cycle1-rehearsal-*` staging dirs).
- Machine-readable evidence: `reports/2026-12-26-cycle1-rehearsal-staging.json`.

## Work performed across roles

### Main creates governed work
- goal `g-cycle1-rehearsal`: “Cycle-1 rehearsal: constructive identity and source-supported theorem”
- work items `w-rehearsal-math`, `w-rehearsal-lit`, `w-rehearsal-lab`.

### Mathematician (`cab-math`)
- concept `rehearsal-natural-identity`: constructive additive identity on natural numbers;
- assertion `rehearsal-definition` (definition → concept): right additive identity `n + 0 = n` on Nat;
- assertion `rehearsal-theorem-zero` (theorem): `For every natural number n, n + 0 = n.`;
- proof `rehearsal-proof-zero`: real `math proof verify` against `pilots/zero-axiom-lean` with pinned Lean 4.35.0, zero axioms, `exit_code:0`, `recheck_exit_code:0`;
- formalization `rehearsal-formal-zero` (`proves`, module `ZeroAxiom`, declaration `zero_axiom_nat_add_zero`);
- completed math work item with typed `proof:rehearsal-proof-zero`.

Verification artifact SHA: `674798d09525b1f93fbccc56d47e10ea007792f7e8f7d6cd58e19d6b966262a3`.

### Main (`cab-main`) review and acceptance
- approved formalization `rehearsal-formal-zero` (reviewer ≠ creator; creator `cab-math`);
- accepted assertions `rehearsal-theorem-zero` and `rehearsal-definition`;
- accepted math and literature and lab work results.

### Literature (`cab-lit`) and Main rights/reviews
- work `rehearsal-work-1`, version `rehearsal-version-1`, snapshot `rehearsal-snapshot-1`;
- owner-authored CC0 rehearsal note `sources/rehearsal-note.txt` (no external copyrighted full text):
  - line 2 quote: `The identity n + 0 = n holds constructively for every natural number n by definitional reduction.`
- Main added full-text rights `rehearsal-rights-1` tied to version and document SHA, CC0 URI, owner-authored ownership basis, future expiry;
- passage `rehearsal-passage-1` with exact `{"line_start":2,"line_end":2}` locator;
- `sci passage verify --record` → `status: recorded_semantic_verified`, `recorded:true`, `source_verified:true`, `locator_verified:true`, verification ID `pv-56340321c71e`;
- Main verified passage `rehearsal-passage-1` with recorded verification;
- stance `rehearsal-stance-1` `supports` target `rehearsal-theorem-zero` with strict decision delta (`kind:prediction`, explanation);
- Main verified stance `rehearsal-stance-1`;
- completed literature work item with typed `passage:rehearsal-passage-1`.

### Laboratory (`cab-lab`) governed experiment
- resource `cpu-rehearsal` (small local CPU);
- experiment `x-rehearsal`, plan `p-969f6ee5` (`cmd`, deterministic bounded run);
- input `lab-input.txt` hashed; env and seeds recorded;
- command `cmd.exe /c "set /a 2+2 & echo MZF_REHEARSAL=%MZF_REHEARSAL% MZF_SEED=%MZF_SEED%"` → stdout `4MZF_REHEARSAL=n+0=n MZF_SEED=7`, run `r-cf90796d`;
- completed lab work item with typed `run:r-cf90796d`; Main accepted work.

## Semantic axes readback

`math v1 show rehearsal-theorem-zero` returned:

```json
{
  "admission_status": "admitted",
  "formal_axis": "lean_checked",
  "assumption_axis": "unconditional",
  "formalization_axis": "approved",
  "literature_axis": "supported",
  "empirical_axis": "not_tested",
  "stale_flags": [],
  "truth_claimed": false
}
```

Health V1 summary showed: 2 assertions, 2 current accepted, 1 checked current proof, 1 verified current stance, 0 objects needing review. `event replay --check` passed. This demonstrates distinct axes: admitted is not truth; literature support is not proof; empirical axis remains not tested.

## Recovery drill after rehearsal (non-empty V1 rows)

Before cleanup, on the staging copy:

- backup → restore in clean directory → `event rebuild` → triple digest comparison;
- events: **124**;
- source digest: `58f411e1bfbe051db8c48bd783d0cb0c2f64b47dac9e60a5a877bd96f26233ac`;
- restored digest: same;
- rebuilt digest: same;
- event rebuild source/target digest: both `ae83353c33cd0e57c23c692b72e4e42522dd49b2c15de79156d343085865089d`;
- `object_link_mismatch:false`, `integrity_ok:true`, `foreign_key_problems:0`;
- rebuilt V1 counts included 1 concept, 2 assertions, 2 acceptances, 1 proof, 1 verification, 1 formalization, 1 work/version/snapshot/passage/stance/rights/verification — i.e. non-empty scientific data survived restore and rebuild.

## Cleanup result and deletion policy

- `-Cleanup` removed `C:\MarfagenezData\cycle1-rehearsal-20261226-d`; `cleaned_up: true`.
- No staging `cycle1-rehearsal-*` directory remains.
- Main DB `C:\MarfagenezData\workbench.db` was never written by the rehearsal: its `math_assertion_v1` count remains **0** (V1 scientific tables empty).
- **Delete policy:** there is no supported command to delete scientific rows in-place from a live Workbench DB while preserving event-chain integrity and audit history. The safe cleanup is to run rehearsals/canaries on a restored disposable DB and discard the staging directory, or restore the pre-rehearsal main backup. Direct SQL `DELETE` is not an approved cleanup because it would desynchronize row events, graph digest, and event chain.

## Relation to launch gate

This is a practical multi-role staging rehearsal and a post-rehearsal recovery parity drill, not the final owner-sign-off Cycle-1 canary. Before closing `g-sci-graph-dod`, an independent semantic review and owner sign-off are still required; main DB remains clean.
