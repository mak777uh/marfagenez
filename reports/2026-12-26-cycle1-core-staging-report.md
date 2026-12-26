# Cycle-1 core-first official staging canary — 2026-12-26

**Result:** PASS — official staging only; main DB scientific tables remain empty; no production/main launch yet.  
**Code commit / audited HEAD:** `870f323e3a8caf89bd0a56a17eab4783f1284508` (pushed to both branches before the run).  
**Script:** `scripts/cycle1-core-canary.ps1`.  
**Report JSON:** `reports/2026-12-26-cycle1-core-staging.json`.  
**Retained evidence pack:** `reports/evidence/cycle1-core-canary-20261226/` (copied from durable local `C:\MarfagenezData\evidence\cycle1-core-canary-20261226-core2`).  
**Disposable staging directory:** `C:\MarfagenezData\cycle1-rehearsal-20261226-core2` — removed (`cleaned_up=true`).

## Core selected by Main

The project goal's L1 heart is minimal self-maintaining organization. First vertical core:

- Concept `organization_cot` — Chemical organization (closed and self-maintaining).
- Definition `def11_organization` — a molecule set is a chemical organization when it is closed and self-maintaining.
- Theorem `def11_organization_theorem` and real Lean proof `def11_proof` — DEF-11 `Medium.COT.organization_iff_organizationB`.
- Formalization `def11_formalization`, approved by Main (role-separated authority; not represented as independent audit).
- Source `work-L-042` / `L-042-arxiv-2005-v1`, Dittrich & Speroni di Fenizio, "Chemical organization theory: towards a theory of constructive dynamical systems", arXiv:q-bio/0501016v1; journal reference Bull. Math. Biol. 69(4):1199–1231, 2007, DOI 10.1007/s11538-006-9130-8.
- Rights `rights-L-042-abstract`: content_type `abstract` only; local source file is the public arXiv abstract/metadata page (no PDF/full text stored); license/terms URL `https://arxiv.org/licenses/assumed-1991-2003/`; scope limited to abstract-level short quotation and provenance.
- Passage `L-042-abstract-passage` — verbatim abstract sentence at locator `line:9`: "The theory consists of two parts. The first part introduces the concept of a chemical organization as a closed and mass-maintaining set of components." Verified by `pv-6a65422a4e54`.
- Stance `L-042-stance-def11` — relation **`mentions`**, not `supports`/`refutes`. L-042 supplies primary concept provenance/definitions; it does **not** prove the Lean equivalence theorem. Consequently `literature_axis=unknown` and `literature_source_independence=independent`; no false independent-support claim.

## Evidence hashes and readback

- `H_input = d5c04fba5081f8f5c9c8dcc30a100071f745be2fe5e314f7c0a8b1e748067537`
- `H_evidence = 65b4571d535b2b83859b4fdc67d74e9837ed45f930a925eb508f60fb7226f925`
- Proof artifact retained: `e8f2c11cb6da947f8781d70bc09da925caea69ee4fadb0cc78415a88dad00aa3`
- DEF-11 proof verified with real Lean (`exit_code=0`, `recheck_exit_code=0`), recorded axioms `[propext, Quot.sound]` (DEF-11 core proof; not zero-axiom fixture). Source SHA-256 `855897c1af284edf62db7e715f16e84f7ad24608b6d4548025229721c35564cb`; DEF-11 Lean source SHA-256 `1ee4b31f56d87148ba4fc5032ff7d8c6e49b180c4cb2d42e910d1dae88302b3f`.
- Axes before negative revocation:
  - `admission_status = admitted`
  - `formal_axis = lean_checked`
  - `assumption_axis = unconditional`
  - `formalization_axis = approved`
  - `literature_axis = unknown`
  - `literature_source_independence = independent`
  - `empirical_axis = not_tested`
  - `stale_flags = []`
  - `truth_claimed = false`
- V1 health: 2 assertions accepted/current, 1 current checked proof, 1 verified stance, 0 objects requiring review.
- `event replay --check`: ok.

## Negatives verified

- missing source file fails;
- wrong role / `--system` fails;
- self-review attempt by `cab-math` fails;
- revoking abstract rights makes literature axis `stale` with `literature_or_rights_stale`;
- removing DEF-11 proof artifact from copied CAS makes replay fail (no silent heal).

## Recovery and scope guard

- Post-staging backup → restore → event rebuild → digest parity; non-empty V1 rows; event rebuild `integrity_ok=true`, `object_link_mismatch=false`.
- Main V1 scientific digest unchanged (`main_v1_scientific_digest_unchanged=true`); staging evidence retained; staging removed.
- Main DB scientific tables remain empty; `g-sci-graph-dod` remains open.

## Next autonomous step

Main launch (`Main-approved main-DB Cycle-1 canary and recovery`): fresh main backup, record `decision:main-launch-approval` bound to `H_evidence` and `main-source-selection` bound to `H_input`, run the narrow same core slice through explicit cabinets on main, quarantine if failed, then post-canary backup/restore/rebuild parity, Q-060 15-item closeout and separate DoD closure. External-model audits remain periodic non-blocking feedback.
