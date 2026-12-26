# Plan execution progress (2026-12-26)

Approved plan work started from commit `164431f05` / `ffdac4e64` lineage. This report records the schema-v19 milestone; it is not the final completion report.

## Completed in this milestone

- `CurrentSchemaVersion` raised to **19**; v19 migration adds:
  - `math_formalization_v1.created_by`, `reviewed_by`;
  - `run_manifest.runner_pid`, `runner_process_start_utc`, `command_file`;
  - `sci_rights_record_v1.work_version_id`, `document_sha256`;
  - `sci_evidence_passage_v1.reviewed_by`, `reviewed_at`, `review_rationale`;
  - `sci_stance_edge_v1.reviewed_by`, `reviewed_at`, `review_rationale`, `passage_verification_id`;
  - new `sci_passage_verification_v1` table (added to EventRebuild projection list).
- `math formalization add` records `created_by`; `review` records `reviewed_by` and rejects same non-system creator/reviewer.
- `math accept assertion` for `axiom`/`assumption` now requires non-empty `witness` or `justification` in assertion context; definitions and Lean-checked theorem path unchanged.
- New main-only `goal remap-deps <goal-id> --deps id1,id2`: validates existence, self-dependency and cycles, writes `goal.deps.remapped`.
- Per-sender message idempotency from prior milestone retained.

## Verification so far

- Build succeeds; Workbench tests **248 PASS** on schema v19 (migration fixtures v8/v10/v13/v16 still upgrade; schema assertions currently still print old v18 labels — to be renamed when v19 fixture is added).
- Main DB **not opened with v19 binary**; it remains at schema v18 and requires backup + copy migration test before first v19 access per plan.

## Pending from approved plan

Streaming I/O; LabRunner env/seeds/input/output and reconcile; full-text rights binding/passage verification review/stance review/staleness; `verify-full`; environment manifest; explicit v18→v19 fixture and new-feature regression tests; final main DB backup/migration decision and completion report.

## Round 71-72 additions

- Streaming file SHA/copy helpers; artifact audit, backup and restore hashing/copy are streamed; restore copies only manifest cas_files closure and checks local NTFS first.
- New `experiment reconcile [--run ID] [--grace-seconds N]` marks dead/old running manifests interrupted and plan failed; validates interrupted status; idempotent.
- Added Workbench regression tests for unlisted backup CAS exclusion, stale-run reconcile and idempotence. Workbench suite: **250 PASS**.


## Round 72-73 additions

- LabRunner rewritten for bounded streaming stdout/stderr to CAS, cleaned environment whitelist + validated env-json strings, reserved MZF_SEEDS_JSON injection, input hash pre/post verification inside working dir, max-output-bytes limit, PID/start-time/command_file recorded in run_manifest, and real process timeout/kill handling.
- Stress runner fixture updated to provide a real input file hash; stress suite passes real cmd.exe run.
- Schema v19 was first opened on main DB by verify's brief-drift check (before a fresh pre-v19 backup); existing pre-v19 backup manifest schema was 14; post-migration backup created at C:/MarfagenezData/backups/20261226-after-v19 (schema 19) and SYSTEM-BRIEF regenerated. Main DB V1 counts unchanged; health ok.


## Round 74 additions: Wave B literature core

- `sci rights add` supports optional `--work-version` and `--document-sha`; new main-only `sci rights revoke` sets expiry and logs event; list/show include binding fields.
- `sci passage verify --record` requires full_text/pdf rights bound to passage work_version and exact document SHA; verifies quote hash/substring and semantic locator (line or char_start/char_end); writes `sci_passage_verification_v1` row + V1 row + event. Diagnostic (no --record) remains read-only and page-only locator stays unverified.
- New main-only `sci passage review --status verified|rejected --verification ID` validates successful verification and current rights before marking passage verified.
- New main-only `sci stance review --status verified|rejected` requires passage verified and persists passage_verification_id; stance add now checks target existence (assertion/hypothesis/question in math_assertion_v1; claim in math_node).
- New `sci freshness refresh [--now ISO]` marks passages stale when verification/rights no longer valid and verified stances stale when supporting passage/verification not current; idempotent events/V1 row logs.
- Workbench tests grew 250 -> **260 PASS** covering bound rights, record verification, verified review, stance review, rights revoke, staleness and refresh idempotence.




## Round 75 updates

- Added Workbench regressions for formalization self-review rejection, axiom witness policy, goal remap cycle/update, runner reserved env rejection, real env/seeds application through cmd.exe, and output-limit fail-closed. Workbench suite now **272 PASS**; full `run.ps1 verify` exit 0: **272+60+85=420 PASS**, 238 broker + 15 MCP + 111 ACP.
- Added `scripts/verify-environment-manifest.ps1` and wired it into fast verify; refreshed manifest records Lean 4.35.0, Mathlib pin 56a005..., and confirmed CI run 51794625074 snapshot.
- Added `run.ps1 verify-full`: ran successfully end-to-end: fast verify + real Lean proof checker export/replay + Mathlib pilot smoke (F-018, F-013, BirthDeath, refutations, geom-median, p-star; all PASS).
- Remaining before final report: streaming audit of ProofVerifier/ArtifactReplay/ArtifactCommand, optional Job Object for LabRunner, health warning for unmet goal dependencies, optional CI verify-full workflow, docs final alignment and completion report.



## Round 76 self-audit and full role E2E

- Self-audit found/fixed: ContextBundle section_meta now reflects actual selected/delivered sections (omitted limited section returns_count=0, has_more honest) and next_event_cursor null if events omitted; goal remap-deps requires explicit --deps option; ArtifactPut re-hashes temp copy to reject mutation during copy; stance review checks rights still current for the selected passage verification. Regression tests: Workbench **275 PASS**.
- Added `scripts/smoke-role-e2e.ps1` — all-role end-to-end synthetic scenario with real roles via `--cabinet`: Main goal/dependency/decision/review/accept/rights; Math real Lean def11 proof verify + formalization + typed proof result + axiom witness + self-review/cross-role denials; Literature fixture snapshot, bound rights, recorded line verification, passage/stance review, revoke/stale refresh idempotence, typed passage result; Lab resource/plan/governed cmd.exe run with env/seeds/input hash/typed run result; all four context bundles, event verify/validate/rebuild. **68 PASS**; run cleans its temp DB/CAS/workspaces in finally.

