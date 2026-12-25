# Graph V1 canonical cycle & continuity checkpoint — 2026-12-25

## Implemented

- MathGraph V1 tables/commands: `math concept`, `math assertion add|revise`, `math proof add`, `math accept`, `math v1 list|show`; `Concept / Assertion / ProofRecord / AcceptanceRecord` with revisions and content hashes.
- Scientific Graph V1 tables/commands: `sci work/version/snapshot/passage/stance/citation add`, `sci list|show`; Work vs WorkVersion identity, OpenAlex alias not PK, locator/hash, candidate stance with required `decision_delta`, citation displayed separately.
- Typed cross-domain links: generic `object_link` registry extended to `mg_*` and `sci_*`; `graph lineage`, `graph impact`, `graph conflicts`; `link validate`; relations `has_proof`, `tested_by`, `evidenced_by`, `contradicts`.
- First canonical cycle in the test DB: `math object a-f018` → Lean `ProofRecord p-f018` (Mathlib tag v4.35.0, checked) → `experiment_spec:x-big` → `run_manifest:runId` → SciGraph `evidence_passage:p-c007` → `a-f018` revised to revision 2; contradictions remain visible.
- Backup state recorded in `backup_state`; health reports backup age, orphan CAS, missing artifacts, freshness counts and event-chain validity.
- Cold-start benchmark: `evals/cold-start-recovery.ps1` — 6/6 checks, explicit tier/token truncation (`omitted_sections`), event cursor matches health event head.

## Verification

- Workbench tests: **154**; role scenarios: **60**; stress: **85** = **299 PASS**.
- `scripts/verify-workbench.ps1` also confirms `GOAL-QUEUE.md` matches the DB projection.
- Lean pilots: DEF-11 (Lean 4.35.0, `[propext, Quot.sound]`), F-018/F-013 (Mathlib v4.35.0, `[propext, Classical.choice, Quot.sound]`); see [DEF-11 report](2026-12-25-def11-lean-pilot.md) and [F-018/F-013 report](2026-12-25-f018-f013-lean-pilot.md).

## Remaining before P2 close

- Real provider adapters (OpenAlex/Crossref/arXiv/DataCite) and full L-042 Work registration are not yet wired to network; current SciGraph commands validate and store explicit provider snapshots/metadata without copying unlicensed PDFs.
- Full graph projection rebuild from a clean DB is still limited to `object_link`; the table-level canonical cycle is tested on a clean temp DB.
- Freeze/implementation checks for stale propagation and full D8 suite continue in P2/P3.
