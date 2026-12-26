# Schema v21 native formulas + first archived body entries — 2026-12-26

**Owner direction applied:** long-lived clean formula identity (not an extensions workaround); work freely in V1, freeze only control packages/schemas; build a compact body of the most important laws from accumulated experiments, scientific graph and human science; private local full texts allowed, public repo only rights-cleared/open material.

## Schema v21

- `math_assertion_v1.kind` now includes native `formula` (alongside definition/theorem/lemma/proposition/...); formula remains an Assertion, not a duplicate table.
- Native formula context requires non-empty `formula_lean`; optional `extensions` for units/legacy/provenance metadata.
- `formula` uses the same strict acceptance path as theorem: real verified Lean proof + approved compatible formalization + Main acceptance; axes must show `formal_axis=lean_checked`, `formalization_axis=approved`.
- Migration `v20 -> v21` rebuilds the assertion table with the new CHECK while preserving all rows and digest. Verified on a disposable copy of main before migration; main digest unchanged `9e9299bf8fbde19e14dd1036aca9823b99b3792c4bff52fd7be7b97169136e4b` across migration.
- Fresh backup after migration: `C:\MarfagenezData\backups\20261226-post-schema21`.

## First body entries migrated to native `formula`

Both use existing archived Mathlib Lean pilot `pilots/f018-f013-lean` and strict real verification (Lean 4.35.0, Mathlib rev `56a005855ea17e0b0958f73ec801ae140b0a1679`, axioms `[propext, Classical.choice, Quot.sound]`):

1. `f018_linear_channel_ratio` (legacy **F-018**)
   - Formula: `∀ (a b ε x x8 : ℝ), 0 < ε → 0 < a + b → (a+b)*x = ε → (a+b)*x8 = 8*ε → x8 = 8*x`.
   - Meaning: two linear removal channels act by adding coefficients; response scales linearly (exponent 1), not by channel count `1/(m+1)`.
   - Declaration: `Medium.twoLinearChannels_ratio` in `ChannelExponents.lean`.
   - Proof `p-f018-linear-ratio`; artifact `44f6f31ce1337e378b0facd1a797bc265cd02241437cec139866a8531e3aaf89`; formalization `f-f018-linear-ratio`.
2. `f013_birth_death_median` (legacy **F-013**)
   - Formula: `∀ (ρ : ℝ) (m : ℕ), 0 < ρ → ρ < 1 → (ρ^(m+1) = 1/2 ↔ ρ = (1/2)^(1/((m:ℝ)+1)))`.
   - Meaning: geometric stationary birth–death chain with lower reflecting wall; median boundary `F(m)=1/2` gives `ρ = 2^(-1/(m+1))` and `p* = ρ/(1+ρ)` later.
   - Declaration: `Medium.geom_median_rho` in `BirthDeath.lean`.
   - Proof `p-f013-geom-median`; artifact `cab848ec5369649666dd31451b110644df5d290e13e1973f8726add227915528`; formalization `f-f013-geom-median`.

Both assertions are `admitted`, `formal_axis=lean_checked`, `assumption_axis=unconditional`, `formalization_axis=approved`, `literature_axis=unknown`, `empirical_axis=not_tested`, `stale_flags=[]`. Their legacy provenance is recorded in `extensions`; no literature rights/stance was promoted without verified source text. This starts `g-sci-body-assembly`; it is deliberately compact and importance-first, not a dump of all 36 archive formulas.

## Source storage policy applied

- Added `spec/SOURCE-STORAGE-POLICY.md` and `DECISIONS.md` DEC-0024: public repo/graph/evidence gets only open/permissive or permitted metadata/quotes; private research full texts stay outside Git/CAS.
- Local private copy of L-042 stored only at `C:\MarfagenezData\private-sources\L-042\L-042-arxiv-0501016.pdf` (PDF SHA-256 `729aafad73a495e7dbd8f9b3ef7a18e55b103d80cce60abd44e7f0fcfb629391`) with README; not committed and not copied into public CAS/evidence.

## Health and backup

- Main health: `status=ok`, schema v21, 8 accepted assertions, 7 checked proofs current, 7 proof artifacts, 0 missing/orphan, event chain valid.
- Durable post-body backup: `C:\MarfagenezData\backups\20261226-post-body-formulas`; DB SHA-256 `cd106ceb88d458ae6347282b73740d24ab8b0c47686efb2f233e5740f4243840`; 7 proof artifacts + CAS; manifest copied to `reports/evidence/post-body-formulas-backup-20261226/manifest.json`.
- Machine report: `reports/2026-12-26-archived-formulas-body.json`; goal `g-sci-body-assembly` remains open as ongoing, work item `w-body-formulas-1` done/accepted.
- Tests: Workbench 317 PASS (including native formula context validation and v21 migration path); schema21 backup restore+replay verified `ok=true` with digest equal to main; fast verify run after final projection sync.
