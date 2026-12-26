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

- Added Workbench regressions for formalization self-review rejection, axiom witness policy, goal remap cycle/update, runner reserved env rejection, real env/seeds application through cmd.exe, and output-limit fail-closed. Workbench suite now **272 PASS**; full `run.ps1 verify` exit 0: **272+60+85=434 PASS**, 238 broker + 15 MCP + 111 ACP.
- Added `scripts/verify-environment-manifest.ps1` and wired it into fast verify; refreshed manifest records Lean 4.35.0, Mathlib pin 56a005..., and confirmed CI run 51794625074 snapshot.
- Added `run.ps1 verify-full`: ran successfully end-to-end: fast verify + real Lean proof checker export/replay + Mathlib pilot smoke (F-018, F-013, BirthDeath, refutations, geom-median, p-star; all PASS).
- Remaining before final report: streaming audit of ProofVerifier/ArtifactReplay/ArtifactCommand, optional Job Object for LabRunner, health warning for unmet goal dependencies, optional CI verify-full workflow, docs final alignment and completion report.



## Round 76 self-audit and full role E2E

- Self-audit found/fixed: ContextBundle section_meta now reflects actual selected/delivered sections (omitted limited section returns_count=0, has_more honest) and next_event_cursor null if events omitted; goal remap-deps requires explicit --deps option; ArtifactPut re-hashes temp copy to reject mutation during copy; stance review checks rights still current for the selected passage verification. Regression tests: Workbench **275 PASS**.
- Added `scripts/smoke-role-e2e.ps1` — all-role end-to-end synthetic scenario with real roles via `--cabinet`: Main goal/dependency/decision/review/accept/rights; Math real Lean def11 proof verify + formalization + typed proof result + axiom witness + self-review/cross-role denials; Literature fixture snapshot, bound rights, recorded line verification, passage/stance review, revoke/stale refresh idempotence, typed passage result; Lab resource/plan/governed cmd.exe run with env/seeds/input hash/typed run result; all four context bundles, event verify/validate/rebuild. **68 PASS**; run cleans its temp DB/CAS/workspaces in finally.


## Round 79 external audit 007 response

- P0-1: `run.ps1 code mcp` changed to one incremental build + direct exe passthrough (no buffering); engine MCP smoke now requires initialize response while stdin is open — PASS.
- P0-2: manifest snapshot updated to efd108fa / CI run 51908413213; manifest gate checks snapshot ancestry of HEAD + non-pending local rehearsal instead of literal note word.
- P0-3: main DB backed up to C:/MarfagenezData/backups/20261226-before-science-goals; four scientific/evaluation goals with DoD/source added; GOAL-QUEUE (25 goals) and SYSTEM-BRIEF regenerated; first next = g-sci-graph-dod. Health warn reflects 2 dependent goals waiting for graph-dod.
- P0-4: local Windows 11 rehearsal report added (doctor exit0, verify exit0 275+60+85=420, verify-full exit0, role matrix 37, role E2E 68, continuity PASS, cold-start 6/6); manifest local validation marked verified.
- P0-5: .gitattributes pins LF for active /evals/**, /pilots/**, /science/** (archive untouched).
- P1: CI fixture DB projection checks added to verify-workbench; doctor checks data-root NTFS/write/free-space and Lean 4.35.0, CPython 3.14 WARN; verify-full checks status via \True and child scripts explicit exit 0; full-verify workflow honestly named manual/weekly.
- Full disposition: audits/2026-12-26-external-audit-007-response.md; local rehearsal: reports/2026-12-26-local-win11-rehearsal.md.

## Audit 008 brief prepared

- Created [audits/2026-12-26-external-audit-008-graph-dod-brief.md](../audits/2026-12-26-external-audit-008-graph-dod-brief.md): detailed open questions Q-01..Q-31 and risks R-01..R-23 for the minimal Graph V1 scientific DoD, with code/spec map, verified state, and agent decisions (CLI-first control plane; read-only MCP optional; CPython 3.14 installed on demand for first Python lab worker).
- Key implementation/spec gaps documented for audit: V1 specs labeled frozen while V1 relation store/views and proposer provenance are incomplete; V0/V1 coexist; SciGraph lacks stored creator for reviewer != proposer and cross-graph stale propagation; page/PDF locators remain unverified; health does not yet surface Sci stale counts.


## Audit 008 hardening (round 80)

- Schema v20: creator/reviewer provenance, stance target revision/hash, rights revoked_at, sci_work_update_v1, math_edge_v1, unique active acceptance index; event rebuild and graph digest share table list.
- Hardened math proof/acceptance: checked-at-add forbidden, source/module + declaration binding, multi-line axioms, zero-axiom support, live waiver expiry, typed assertion context/canonical semantic hash, acceptance matrix, duplicate active acceptance reject, proof acceptance revocation on revision, math edge add/accept/list with depends_on cycle rejection.
- Hardened SciGraph: target-kind assertion only, strict decision_delta, created_by/reviewer independence, case-sensitive verbatim locators + LF/NFC line/char/multiline, passage/stance review transitions, immediate atomic stale on rights revoke preserving original expiry, per-stance verification rights on freshness, work notice retraction/update command.
- Fixed CI shallow-coat ancestry failure by fetch-depth 0 in workflows + explicit shallow-repository gate error. Added DEC-0023 + spec/GRAPH-V1-MINIMAL-DOD.md; demoted V1 docs to design baseline.
- Main DB backed up raw before v20 and after-v20 backup created; main projected files regenerated; Workbench tests 289 PASS; fast verify exit0 (289+60+85=434). Remaining: real canary + external semantic audit, full no-system actor enforcement, full computed views/health visibility, provider snapshot typed binding, page/PDF/OCR, source LF canonical hashing, mutating MCP/Python lab.

### Final hardening verification

- CI root cause fixed: workflows use fetch-depth: 0; proof source hashing canonical LF/NFC via scripts/canonical-file-hash.ps1 and ProofVerifier/ArtifactReplay; hardcoded pilot hashes updated. GitHub Actions run 51920809809 on code commit 0fa3018e5 passed all jobs (export, replay, Windows native contract).
- Local verify-full after fix: exit 0; Workbench 289, role 60, stress 85; external Lean replay + Mathlib 7/7. Final docs/manifest commit follows 0fa; manifest snapshot updated to 0fa/run 51920809809.
