# Audit 009 P0 implementation progress (Rev4 execution, 2026-12-26)

**Scope:** autonomous Main implementation progress up to owner decisions. No scientific/canary rows were written to main DB; `g-sci-graph-dod` remains open.

## Step 0 facts

- Schema v20 DDL: `sci_evidence_passage_v1.snapshot_id` is nullable `TEXT`; no NOT NULL constraint seen. CLI previously required `--snapshot`; now supports a local-source path with `--source-sha` and no provider snapshot. No schema v21 bump was needed for this canary path; schema remains v20.
- Goal metadata/update: added event-safe `goal update` (Main-only, logs `goal.updated`) and applied it to main DB goal texts; removed stale P1 trigger/lab-required wording and DoD-in-launch wording. Metadata/consistency gate added as `spec/goal-gate-metadata.json` + `scripts/verify-goal-queue-consistency.ps1`, invoked by `verify-workbench.ps1` when main DB exists.
- Current CI workflow runs `verify-proof-checker.ps1 -ExportDir proof-artifact` and fresh-runner `verify-proof-artifact-replay.ps1`; CI fresh-runner artifact can be considered for Q-019 evidence once exact coverage is recorded. `verify-full` temporary export bundle is deleted; evidence now cites retained CAS/EvidenceDir artifacts.
- L-042 rights/DEC-0022 and independent/permissive OA source search remain an owner/source decision for the official canary; current rehearsal explicitly uses owner-authored CC0 and reports `literature_axis=unknown`, `literature_source_independence=self_authored_or_unknown`, not independent support.

## Implemented

### P0-00 Goal DB / consistency
- Added `goal update <id> [--title TEXT] [--source TEXT] [--type TYPE]` with event `goal.updated`.
- Updated main DB goal titles/sources for `g-sci-p0-canary-blockers`, `g-sci-canary-cycle-1`, `g-sci-independent-review`, `g-sci-main-launch`, `g-sci-graph-dod`, `g-sci-p1-hardening`, `g-eval-coding-continuity`.
- Added machine-readable `spec/goal-gate-metadata.json` with trigger_deps, mode decision binding, forbidden stale phrases; `verify-goal-queue-consistency.ps1` checks DB deps/priority/forbidden phrases against metadata. It is called from `verify-workbench.ps1` when a default DB exists.
- Regenerated `GOAL-QUEUE.md` and `SYSTEM-BRIEF.md`.

### P0-01 Rehearsal / evidence path
- Fixed `roots` to a single `run:<id>` ref; exact V1 counts asserted; `event replay --check` parsed as JSON; backup manifest DB SHA and freshness checked; main V1 scientific digest measured before/after; staging CAS isolated in disposable WorkDir; corrected error checks.
- Added `Mode` (`rehearsal|staging|launch`), `H_input` and `H_evidence` manifests/hashes; staging mode requires a resolvable `decision:owner-source-approval` linked to `H_input`; launch requires owner-source, review-accept, and owner-launch approvals bound to the respective hashes. `rehearsal` mode is explicitly exploratory and not owner-approved evidence.
- Added durable `EvidenceDir`: source file, input manifest, evidence manifest, CAS blobs, rehearsal DB, axes, health, graph digest, event validation.
- Added negative branch: missing source, wrong role, `--system`, self-review attempt, revoked rights → stale literature axis, and corrupted artifact replay failure.
- Post-rehearsal recovery: backup→restore→event rebuild→triple digest parity with non-empty V1 rows; staging cleanup leaves EvidenceDir and reports retained.
- Latest rehearsal run (rehearsal mode): exit 0; H_input `d02b276c17c3c652cd950866bc0195ac54d3d9bb73731118296e56d30a987a50`; H_evidence `742fff3dbf7e0bed4f6b7a434dd0b8534bd6061055205b27a5446777a705a754`; main V1 scientific digest unchanged; cleaned_up true. Evidence copy committed under `reports/evidence/cycle1-rehearsal-20261226/`.

### P0-02 Local source path / source independence
- `sci passage add` now accepts local-source `--source-sha` with optional snapshot; rejects when neither snapshot nor source-sha exists; existing snapshot path remains.
- `sci version add --source-independence independent|self_authored|unknown` stores marker in version `payload_json`; invalid values rejected.
- `math v1 show/list` axes use source independence: self-authored/unknown verified stances do not produce `literature_axis=supported`; they yield `unknown` and `literature_source_independence=self_authored_or_unknown`; active conflicts count only independent stances. Tests added for local-source passage record without snapshot, invalid marker, and self-authored non-support.
- ProviderSnapshot typed binding remains P1/conditional only when provider snapshots are used; no live providers enabled.

### P0-03 Minimal currentness
- Extended assertion axes stale flags to detect waiver malformed/stale, missing/failed verification, missing verification CAS artifact, verification toolchain mismatch, and proof revision mismatch; existing proof/acceptance/formalization/literature stale checks remain. Fixture/disposable readback is covered by tests/rehearsal; official readback remains staging gate.

### P0-06 Closeout / reviewer bundle
- Added `reports/2026-12-26-cycle1-launch-signoff-template.md` containing all 15 Q-060 items, exact artifact/decision requirements, unresolved limits, failed-launch quarantine rule.
- Plan contains reviewer-input bundle protocol; actual bundle built only at official staging evidence freeze.

## Verification

- Workbench tests: 313 PASS after P0 changes (before final rehearsal currentness changes; rerun pending in final verify).
- Revised rehearsal script: exit 0 in rehearsal mode with positive+negative flow, durable evidence, recovery parity and cleanup.
- Fast verify/CI/full verification to be rerun after final edits; results recorded in next commit/report.

## Owner direction applied 2026-12-26 (Rev5)

- External-model audits are periodic non-blocking course correction, not acceptance gates. `g-sci-independent-review` was changed to superseded; `g-sci-main-launch` now depends on `g-sci-canary-cycle-1`; Main records its own source-selection and launch-approval decisions bound to `H_input`/`H_evidence`. Audit reports are recorded/triaged when delivered, but absence does not block Main.
- The first core is chosen around L1 self-maintaining organization: DEF-11 `Closed ∧ SelfMaintaining` predicate with primary COT source L-042 (rights/OA check first); peripheral F-018/C-007/examples come after the heart. See `reports/2026-12-26-first-scientific-core-analysis.md`.
- P0-04 is reduced to observable-failure engineering: immutable evidence/audit trail, explicit roles, stale/UNKNOWN detectability and lightweight malicious-text regression fixtures. No mandatory LLM safety eval/model-selection gate; a bad model call should be detectable and correctable later via periodic audits.
- No owner decision is required to start official staging analysis; main launch is recorded by Main with evidence hashes and recoverable backup. Owner audits remain welcome asynchronous course correction.

## Remaining backlog

1. Official staging canary with selected DEF-11/L-042 core/source (current rehearsal is self-authored technical demo; rights/metadata check and real source locator remain).
2. P0-05 exhaustive actor matrix and lightweight prompt-injection fixture expansion (no agent-safety gate).
3. P1 backlog (full stale framework, typed decision refs/conflicts, notices/binding, elan pin, Q-005/Q-055, manifest Python wording, optional benchmark/calibration) only where conditional trigger applies.
4. No official staging evidence pack or production canary has been run; main DB V1 scientific tables remain empty; g-sci-graph-dod remains open.

## Verification results after final P0 edits

- Fast verify: exit 0; 313 Workbench + 60 role + 85 stress checks; projections and goal-queue consistency gate PASS.
- erify-proof-checker.ps1: exit 0 (real Lean DEF-11 + zero-axiom fixture).
- smoke-role-matrix.ps1: 37 PASS.
- smoke-role-e2e.ps1: 68 PASS.
- Revised cycle1-rehearsal.ps1: exit 0 in rehearsal mode; EvidenceDir retained and copied to reports/evidence/cycle1-rehearsal-20261226; main V1 digest unchanged; staging cleaned.
- Full erify-full (all seven Mathlib targets) not rerun after these P0 edits; required before official staging gate; previous full run is recorded in reports/2026-12-26-audit-009-recovery-and-zero-axiom.md.
