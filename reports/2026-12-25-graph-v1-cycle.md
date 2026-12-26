# Graph V1 canonical cycle & continuity checkpoint — 2026-12-25

## Implemented

- MathGraph V1 tables/commands: `math concept`, `math assertion add|revise`, `math proof add`, `math accept`, `math v1 list|show`; `Concept / Assertion / ProofRecord / AcceptanceRecord` with revisions and content hashes.
- Scientific Graph V1 tables/commands: `sci work/version/snapshot/passage/stance/citation add`, `sci list|show`; Work vs WorkVersion identity, OpenAlex alias not PK, locator/hash, candidate stance with required `decision_delta`, citation displayed separately.
- Typed cross-domain links: generic `object_link` registry extended to `mg_*` and `sci_*`; `graph lineage`, `graph impact`, `graph conflicts`; `link validate`; relations `has_proof`, `tested_by`, `evidenced_by`, `contradicts`.
- First canonical cycle in the test DB: `math object a-f018` → Lean `ProofRecord p-f018` (Mathlib tag v4.35.0, checked) → `experiment_spec:x-big` → `run_manifest:runId` → SciGraph `evidence_passage:p-c007` → `a-f018` revised to revision 2; contradictions remain visible.
- Backup state recorded in `backup_state`; health reports backup age, orphan CAS, missing artifacts, freshness counts and event-chain validity.
- Cold-start benchmark: `evals/cold-start-recovery.ps1` — 6/6 checks, explicit tier/token truncation (`omitted_sections`), event cursor matches health event head.
- Deterministic verification: `graph digest` covers V1 tables + registry/links; backup→restore round-trip digest PASS; `event replay --check` reconstructs all V1 graph tables from `graph.v1.row` events plus `object_link`, compares canonical rows. Provider metadata adapters: Crossref live-smoked for L-042 DOI; offline fixtures pass. `sci passage verify` checks quote hash + structural locator.

## Verification

- Workbench tests: **248**; role scenarios: **60**; stress: **85** = **393 PASS**.
- `scripts/verify-workbench.ps1` also confirms `GOAL-QUEUE.md` matches the DB projection.
- Lean pilots: DEF-11 (Lean 4.35.0, `[propext, Quot.sound]`), F-018/F-013 (Mathlib v4.35.0, `[propext, Classical.choice, Quot.sound]`); see [DEF-11 report](2026-12-25-def11-lean-pilot.md) and [F-018/F-013 report](2026-12-25-f018-f013-lean-pilot.md).

## Explicit boundaries

- Provider adapters are metadata-only and store hashed snapshots; no unlicensed PDFs/full text are copied. OpenAlex/arXiv/DataCite paths are implemented, only Crossref was live-smoked.
- Legacy v0 `math_node`/`publication_work` projections are not reconstructed by the V1 event replay; legacy tables are a separate layer and some legacy CLI commands can still write them (not read-only).
- Europe PMC/OpenCitations remain disabled pending benchmark coverage; external harnesses remain after the single-agent phase.











