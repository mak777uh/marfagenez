# Infrastructure completion report (2026-12-26)

The approved plan was executed on the Workbench/broker/literature infrastructure side. Main DB was backed up after the v19 migration to `C:/MarfagenezData/backups/20261226-after-v19`; its V1 scientific tables remain empty, and no first scientific claim was written.

## Completed engineering scope

### Proof and acceptance integrity

- Exact Lean toolchain pin `X.Y.Z`, exact `leanprover/lean4:v<version>` toolchain file and exact parsed `Lean (version X.Y.Z, ...)` output; no substring pins.
- Lean/lake/leanchecker runs use `ProcessStartInfo.ArgumentList`, pinned direct `.exe`, validated module/declaration names.
- `work accept` requires a typed resolver result reference (`artifact|proof|verification|assertion|passage|sci_work|lit_work|run`), re-hashes artifact CAS bytes at acceptance, and rejects opaque strings.
- Formalization add/review records `created_by`/`reviewed_by` and rejects same non-system creator/reviewer.
- `axiom`/`assumption` acceptance requires a non-empty witness or justification in current assertion context; theorem path remains fail-closed Lean.
- Goal `remap-deps` exists (main-only), rejects self/cycle/missing deps and writes an event; `health`/`SystemBrief` now report `unmet_goal_dependencies` for missing/non-done dependencies (including `superseded`).

### Durability, memory and transport

- Schema v19 migration adds run process identity, formalization authorship/review, rights binding, passage/stance review fields and `sci_passage_verification_v1`; EventRebuild includes the new V1 table.
- `ContextBundle` reports per-section returned/total/has_more, `truncated_sections`, `next_event_cursor`; top-level `complete` is false when SQL limits truncate data.
- Message idempotency is per-sender via composite key storage and legacy lookup fallback; changed body/recipient/type/thread conflicts explicitly.
- Checkpoint add requires current owner/running work item or Main; foreign/finished work checkpoints fail.
- Large-file I/O in backup, restore, artifact audit/put/verify, proof verifier/replay and LabRunner is streamed; restore copies only manifest `cas_files` closure and checks NTFS first.
- `experiment reconcile` marks old/dead running manifests `interrupted` and plan failed, records PID/start-time, and is idempotent.

### LabRunner (trusted local runner, not a proven sandbox)

- Stdout/stderr stream to temp files and CAS; bounded output (`--max-output-bytes`) kills the process on overflow.
- Child environment is cleared to an explicit Windows whitelist and then validated string-only env-json overrides; `MZF_SEEDS_JSON` is reserved and carries seeds.
- `--input-hashes-json` validates relative paths inside working dir and exact SHA-256 before and after execution.
- Runner PID/process-start/command file recorded; Windows Job Object with kill-on-close is assigned/verified using the same `WindowsJob` implementation as ACP.
- Still not a security boundary: memory/CPU quotas, filesystem/network confinement and independent threat-model audit remain outside claims.

### Literature V1

- `sci rights add` supports `--work-version`/`--document-sha`; main-only `sci rights revoke` expires a record and emits an event.
- `sci passage verify --record` writes `sci_passage_verification_v1` only with full_text/pdf rights bound to passage work-version and exact document SHA, valid quote, and supported semantic locator (`line` or `char_start`/`char_end`); page-only/abstract locator remains unverified.
- Main-only `sci passage review` requires a matching successful verification and current rights.
- Stance add validates target existence; main-only `sci stance review` requires a verified passage and records the verification id.
- `sci freshness refresh [--now ISO]` propagates stale passage/stance status deterministically and idempotently. Automatic external provider/page semantics and HTTP freshness remain outside this scope.

### Verification lanes

- Fast `run.ps1 verify` remains deterministic.
- `run.ps1 verify-full` runs fast verify + real Lean proof export + artifact replay on a fresh process + Mathlib pilot smoke (7 declarations across F-018, F-013, BirthDeath and refutations/median/p-star).
- `.github/workflows/windows-full-verify.yml` provides manual/weekly full verification with pinned Lean 4.35.0.
- `environment-manifest.json` refreshed to Lean 4.35.0 and Mathlib pilot pin `56a005855ea17e0b0958f73ec801ae140b0a1679`; `scripts/verify-environment-manifest.ps1` wired into fast verify.

## Verification evidence

- Workbench regression suite: **275 PASS**.
- Role scenarios: **60 PASS**; role-matrix smoke: **37 PASS**; task-continuity process smoke: PASS.
- Fast `run.ps1 verify`: **exit 0** — **289 Workbench + 60 role + 85 stress = 434 PASS**; **238 broker + 15 MCP + 111 ACP assertions PASS**; graph pilot/import/replay, registry and overflow checks PASS.
- `run.ps1 verify-full`: **exit 0** on the final code state (fast verify + real Lean export + fresh-process artifact replay + all seven Mathlib pilot targets: F-018, F-013, BirthDeath, F-018-refute, F-013-refute, BirthDeath-median, BirthDeath-pstar).
- Schema v19 fixture/migration, event verify/validate/rebuild checks PASS; main DB post-migration backup schema 19 confirmed; SYSTEM-BRIEF and GOAL-QUEUE drift checks pass.

## Honest boundaries and remaining external work

- V0 workbench tables and legacy V0/non-V1 object links remain snapshot/backup-restore only; not event-sourced.
- Frozen Broker/ACP live DSH named-pipe integration is not claimed; only independent broker/gateway/ACP suites are green.
- Main DB has no V1 scientific rows or artifacts; first pilot intake and all mathematical/scientific claims are intentionally untouched.
- Independent semantic Lean/formalization audit, literature content audit, and independent Windows security/sandbox audit remain external.
- Main DB final health: `ok`, schema v19, `event_hash_chain_valid: true`, `open_goals: []`, `missing_artifacts: 0`, backup `C:/MarfagenezData/backups/20261226-after-v19`. The final pushed commit SHA is in the handoff message.



## Final all-role E2E and self-audit (round 78)

- Added `scripts/smoke-role-e2e.ps1`: real Main, Mathematician, Literature and Lab actors through `--cabinet`, covering real Lean def11 proof verify, formalization self-review denial, axiom witness path, typed proof result + Main acceptance; fixture provider snapshot, rights binding/revocation, recorded semantic line verification, passage/stance review, stale propagation and idempotent refresh; governed LabRunner real cmd.exe with env/seeds/input hash, typed run result and acceptance; context bundles for all four cabinets, health goal-dependency warning/closing, event verify/validate/rebuild. **68 PASS**; temp DB/CAS/workspaces cleaned in finally.
- Self-audit fixes: ContextBundle section_meta reflects selected/delivered data (omitted limited sections report returned_count=0), goal remap requires explicit --deps, ArtifactPut re-hashes copied temp to reject source mutation during copy, stance review rechecks current rights. Workbench suite **275 PASS**; fast verify **275+60+85=434 PASS**.



## Post-audit 007 fixes (2026-12-26 late)

- See [external audit 007 response](../audits/2026-12-26-external-audit-007-response.md) and [local Windows 11 rehearsal](2026-12-26-local-win11-rehearsal.md).
- Live code MCP entrypoint unbuffered; manifest snapshot/gate semantics repaired; main DB goal queue populated with 4 scientific/evaluation goals after backup; local Win11 rehearsal recorded; EOL LF attributes extended; CI projection fixture, doctor data-root/Lean checks and verify-full status handling improved.

