# Scientific Contour — Main continuation queue, triggers and gates

**Date:** 2026-12-26  
**Role owner:** Main (`cab-main`) as lead developer and queue owner  
**Current main code commit:** `cb1e6476caaf29bbc8a7d90a96f0d957b3b6029f`  
**Status:** engineering baseline verified; formal launch and sign-off are still gated. Main DB V1 scientific tables remain empty.

This document is the operational continuation plan after audit 008, audit 009 and the post-audit hardening. It is a plan, not evidence that the listed pending work has already been done. The durable source of truth for decisions is `DECISIONS.md` plus `spec/GRAPH-V1-MINIMAL-DOD.md`; detailed entry decisions and answer rationale live in `audits/2026-12-26-external-audit-009-response.md`.

## 1. How Main works in this queue

Main is both the coordinator and an active developer. Main may:

- create and maintain goals and work items;
- write code, tests, scripts, specs and reports;
- run builds, full tests, staging rehearsals and disposable recovery drills;
- revert or fix regressions and update manifest/docs;
- make technical implementation decisions consistent with accepted decisions.

Main must **not**:

- present its own review as an independent semantic expert review;
- use `--system` or `MZF_ACTOR=system` for V1 scientific mutations;
- write canary/scientific data into the main DB without the explicit launch gate in §5;
- use direct SQL `DELETE` as history cleanup;
- mark `g-sci-graph-dod` done before the acceptance evidence exists;
- run live provider capture, PDF/OCR, Python lab or mutating MCP merely because they are convenient; those are trigger-gated in §6.

Role separation (`cab-math` / `cab-lit` / `cab-lab` / `cab-main`) is an authority boundary, not evidence of independent scientific thought. Independence levels are recorded explicitly: `role_separated_review`, `cross_model_review`, `human_expert_review`.

## 2. Current verified baseline

Already present and pushed on `master` and `plan/agent-first-20261224`:

- schema v20, strict V1 actor guard, fail-closed source verification, versioned math edge provenance/currentness, V1 health/ContextBundle visibility;
- zero-axiom constructive Lean fixture and real Lean export/replay; manifest SHA mandatory for Lean proofs (raw + canonical JSON hashes in artifact);
- practical multi-role staging rehearsal on a restored disposable copy:
  - concept/definition/theorem/real zero-axiom proof/formalization/approval/acceptance;
  - owner-authored CC0 local source/rights/passage verify `--record`/passage review/stance review;
  - lab governed deterministic run with input hash/env/seeds/typed run result;
  - readback `admission_status=admitted`, `formal_axis=lean_checked`, `assumption_axis=unconditional`, `formalization_axis=approved`, `literature_axis=supported`, `empirical_axis=not_tested`, `truth_claimed=false`;
  - post-rehearsal backup → restore → event rebuild → digest parity on non-empty V1 rows;
  - staging directory cleaned; main DB unchanged (V1 scientific rows 0);
- `verify-full` exit 0: 308 Workbench + 60 role + 85 stress checks; real Lean checker, zero-axiom checker, external replay, seven Mathlib targets;
- `smoke-role-matrix.ps1` 37 PASS; `smoke-role-e2e.ps1` 68 PASS;
- latest tested code CI green on `cb1e6476c` (run `51941744208`, Windows native contract); earlier runs on `336c1fcbe`, `4c8a56844`, `53d169c18` also green.

This baseline proves the engineering behavior and staging rehearsal, not the final production canary. The main DB is intentionally still clean.

## 3. Queue overview (ordered)

The main DB goals were added/reordered to match this plan. Priorities are lower = earlier.

| Order | Goal ID | Priority | Dependencies | Trigger to start | Exit artifact / done condition |
|---:|---|---:|---|---|---|
| 0 | `g-sci-p1-hardening` | 11 | none | now (first action after this plan is committed) | P1 tasks 1.1–1.4 complete, tests/verify-full/CI green, report committed |
| 1 | `g-sci-canary-cycle-1` | 12 | `g-sci-p1-hardening` | Gate 1 exit + fresh main backup + approved staging/real source | Official staging evidence pack: script exit 0, JSON summary, artifact hashes, recovery parity, main untouched |
| 2 | `g-sci-independent-review` | 13 | `g-sci-canary-cycle-1` | Canary evidence pack committed and frozen | Independent reviewer report with explicit independence level, findings, limitations and accept/reject; `decision:<id>` |
| 3 | `g-sci-main-launch` | 14 | `g-sci-independent-review` | Review accepted + explicit owner approval + fresh backup | Narrow main-DB Cycle-1 canary, non-empty V1 rows, post-canary recovery parity, owner sign-off, `g-sci-graph-dod` closed |
| 4 | `g-sci-mathgraph-migrate` | 20 | `g-sci-graph-dod` | DoD closed and migration selection approved | Deterministic 20-claim V1 migration report + negative control + CAS/event digest |
| 5 | `g-sci-stance-rights` | 30 | `g-sci-graph-dod` | DoD closed and rights-cleared source agreed | Rights-verified stance pilot beyond rehearsal with stale propagation, verification IDs and provenance audit |
| 6 | `g-eval-coding-continuity` | 40 | operational gate: after DoD sign-off | Owner schedules benchmark; do not start merely because DB deps are empty | Run preregistration unchanged, raw evidence, failure taxonomy, ledger entry |
| 7 | deferred expansions | — | DoD closed + explicit need/trigger in §6 | See trigger table | Each has its own acceptance and owner/legal approval where applicable |

`g-sci-graph-dod` remains open; it is a parent/sign-off goal, not an independent coding task. Its priority was moved to 15 so `goal next` points at actionable work first. After `g-sci-main-launch` evidence is accepted, Main may mark it done; until then it is not done.

## 4. Gate 1 — remaining technical hardening (`g-sci-p1-hardening`)

Start immediately. These are not new architecture expansions; they close known correctness/audit gaps so the canary evidence pack is defensible.

### 1.1 Currentness and stale diagnostics for proofs/waivers/pins
- **Files:** `src/Marfagenez.Workbench/GraphV1.cs`, `ProofVerifier.cs`, `Waiver.cs`, tests in `tests/Marfagenez.Workbench.Tests/Program.cs`.
- Add explicit axes/`stale_flags` for:
  - waiver revoked/expired or no longer covering the proof's unknown axioms;
  - toolchain/Mathlib pin mismatch versus recorded proof/toolchain file;
  - verification artifact missing from CAS or verification target revision/hash stale;
  - formalization revision/content changed after approval.
- Add a bounded `math v1 validate <assertion-id>` command that lists checks and fails non-zero when current scientific use is unsafe; no broad analytics engine.
- Tests: revoke waiver → stale flag; missing artifact → stale; target revision change → stale; current accepted zero-axiom proof → no stale flags; candidate hypothesis stays visible but not admitted.
- **Trigger/exit:** blocked work stops here; exit only when all flags are deterministic, read-only, and `verify-full` + role suites pass.

### 1.2 ProviderSnapshot ↔ WorkVersion typed binding and notice/source-ref validation
- **Files:** `Program.cs` migration (schema **v21** if a new table is needed), `GraphV1.cs`, `SciReview.cs`, tests, `DECISIONS.md`/schema notes.
- Add an explicit binding so a snapshot used by a passage is tied to that passage's `work_id`/`version_id`; `sci passage add` must refuse an unbound/mismatched snapshot unless a legacy fixture flag is explicit. Do not use arbitrary snapshot payload text as authority.
- `sci work notice add` source-ref must be a typed reference to an existing artifact/passage/official source record (or reject unknown refs); notice kinds remain retraction/erratum/correction/withdrawal.
- `sci show`/health must surface notices/citations clearly; tests prove revoked rights and retraction stale the right records without deleting history.
- **Trigger:** before official canary evidence pack; staging rehearsal must be repeated after schema v21 if migration changes schema version.
- **Exit:** migration fixture from v20→v21, negative snapshot mismatch tests, notice validation tests, full role/E2E + verify-full green.

### 1.3 Typed `decision_delta` references and `sci conflicts`
- **Files:** `GraphV1.cs` (`ValidateDecisionDeltaV1`, SciShow/axes), tests.
- `before_ref`/`after_ref` must be typed references (`assertion:`, `passage:`, `work:`, `artifact:`, `verification:`) and must resolve to existing objects; unknown kind/object rejected at write/review.
- Add bounded `sci conflicts <assertion-id>` output that shows simultaneous verified `supports` and `refutes`, source passages/versions/verifications/rights state, and current/stale flags. Never auto-select a winning position.
- **Exit:** exact positive/negative tests, no fabricated conflict resolution, ContextBundle/health still show conflicts separately from legacy `object_link` conflicts.

### 1.4 Actor/capability matrix completion and CI supply-chain pin
- **Files:** `scripts/verify-role-matrix.ps1` / `smoke-role-matrix.ps1` / `smoke-role-e2e.ps1`, `.github/workflows/*.yml`, relevant scripts.
- Enumerate every V1 mutation and its allowed role; test allowed role, every wrong role, missing cabinet, `--system`, `MZF_ACTOR=system`, conflicting selectors and no row/event on denial. Include explicit tests that V1 scripts do not set `MZF_ACTOR=system`.
- Pin the official elan installer version and SHA-256 (take the exact hash from the official release artifact; never invent a hash); update deprecated Node20 Actions if a compatible pinned update is available. Record whether any remaining warning is non-blocking.
- **Exit:** role matrix checks green, `verify-full` green, CI green on code commit, `g-sci-p1-hardening` evidence report committed.

### Gate 1 exit checklist
- [ ] 1.1 currentness/stale diagnostics implemented and tested.
- [ ] 1.2 snapshot binding + typed notices implemented and migration tested.
- [ ] 1.3 typed decision refs + conflicts view implemented and tested.
- [ ] 1.4 actor matrix + elan pin/CI hygiene complete.
- [ ] `verify-full` exit 0 after all changes; fresh green CI on the code commit.
- [ ] `g-sci-p1-hardening` marked done with report path/artifact SHA and trigger to `g-sci-canary-cycle-1` recorded.

## 5. Gate 2 — official Cycle-1 canary, review and launch

### 2.1 `g-sci-canary-cycle-1` (staging evidence pack)
**Trigger:** Gate 1 exit checklist complete + fresh backup of main DB + selected source approved (owner-authored CC0 text or rights-cleared real source; no copyrighted PDF/full text without rights).

Steps:
1. Restore a fresh disposable copy from the fresh main backup.
2. Run `scripts/cycle1-rehearsal.ps1` with `-Cleanup` on a fresh `C:\MarfagenezData\cycle1-rehearsal-*` WorkDir and a committed `reports/` JSON path (or extend script for any Gate 1 features).
3. Verify: real Lean proof zero-axiom/Mathlib artifact, formalization review, acceptance, rights, passage `--record`, passage review, stance review, typed work results, lab governed run, V1 axes, health/ContextBundle visibility, event replay.
4. Run post-rehearsal backup → restore → event rebuild → digest parity with non-empty V1 rows.
5. Clean staging directory; confirm main DB V1 rows remain 0; commit report JSON + narrative; record `goal done g-sci-canary-cycle-1`.
6. **No owner approval is required just to run this disposable staging pack**; it is evidence preparation. Main may run it autonomously after Gate 1.

### 2.2 `g-sci-independent-review`
**Trigger:** staging evidence pack committed and immutable for review.
- Reviewer must be independent of author path: separate external model/session or human expert; record exact level (`cross_model_review` or `human_expert_review`), reviewer identity/model/session metadata, prompt/inputs, and no-access-to-author-conclusion condition.
- Scope: formalization semantic match (informal statement vs Lean proposition; assumptions/witness meaning), source rights/ownership, exact quote/locator, stance interpretation, stale/conflict behavior, recovery evidence, prompt-injection policy, limits of claims.
- Output: `reports/...-independent-review.md` + `decision:<id>` linked to the canary goal. A rejection returns to Gate 1/2; `g-sci-graph-dod` stays open.
- `role_separated_review` from `cab-main`/`cab-math` alone is **not** sufficient for this goal.

### 2.3 `g-sci-main-launch`
**Trigger:** independent review accepted + explicit owner approval + fresh backup immediately before launch.
1. Record owner approval/decision with the exact source, formalization, scope and known limitations.
2. Perform one narrow, approved Cycle-1 chain in main DB using only explicit existing cabinets; no `--system`, no broad migration, no live providers/PDF/OCR/Python/MCP expansion.
3. Verify accepted/current V1 rows and axes in main DB; confirm no false `truth_claimed`.
4. Take fresh post-canary backup and run `scripts/recovery-drill.ps1` (or equivalent) on a restored copy with non-empty scientific rows; compare digests and event/rebuild integrity.
5. Update `environment-manifest.json`, reports, `GOAL-QUEUE.md`, `SYSTEM-BRIEF.md`; commit/push.
6. Only after evidence and owner sign-off record `decision:<id>`, mark `g-sci-graph-dod` done, and mark the launch goal done. Update the existing `g-sci-canary-cycle-1` wording/result with final production evidence if owner chooses main canary as official one.

## 6. Post-sign-off queue and deferred capability triggers

Existing goals `g-sci-mathgraph-migrate`, `g-sci-stance-rights`, `g-eval-coding-continuity` remain open. Do not prematurely mark them done from staging rehearsal alone.

### 6.1 `g-sci-mathgraph-migrate` (after `g-sci-graph-dod`)
- Trigger: DoD closed; migration selection rule and IDs frozen.
- Execute exactly 20 claims from pinned archive `marfagenez1` commit `6cacb8f7d13f7c2675c3c529e033e4782a521ccb` using deterministic stratified selection; carry provenance, never inherit old truth/status; include malformed-locator negative control that becomes UNKNOWN/quarantined; dry-run then migration; report per-item accounting + CAS/event digest; Main review.
- If no V1 migration command exists yet, implement it as a bounded script/CLI test path with fixture DB first; do not bypass V1 actor guards.

### 6.2 `g-sci-stance-rights` (after `g-sci-graph-dod`)
- Trigger: DoD closed and a rights-cleared source approved (not merely staging local fixture).
- Run rights-bound source → passage record → review → stance → review; test rights revoke → stale propagation; preserve evidence IDs; no copyrighted full text without permission; produce audit report.

### 6.3 `g-eval-coding-continuity`
- Trigger: after DoD sign-off and owner schedules the benchmark. Existing DB goal has no dependency edge, so Main must enforce this operational gate manually in the queue.
- Run `evals/coding-agent-continuity-prereg.md` unchanged; record environment, baseline score, raw output and failure taxonomy; no threshold redefinition after seeing results.

### 6.4 Trigger-gated expansions (not needed for Cycle 1)

| Capability | Trigger to begin | Required preconditions | Explicit non-goal until trigger |
|---|---|---|---|
| Live OpenAlex/Crossref/Europe PMC providers | Post-sign-off and owner approves live capture/keys/license policy | provider contract, rate-limit/retry, raw retention and revocation policy, typed snapshot binding already done, secrets excluded from repo | no live network calls during canary |
| PDF/OCR/translation parsing | Post-sign-off and a real required source cannot be represented as verbatim local text | rights for PDF/storage, page/bbox/OCR quality contract, explicit UNKNOWN path, tests for non-verbatim rejection | no OCR/translation `--record` until trigger |
| Python lab worker | Post-sign-off first experiment that genuinely needs Python | install pinned CPython 3.14 (currently absent), worker entrypoint, env/dependency pinning, allowlist, resource/output limits, provenance | no Python claim in staging cycle |
| Mutating MCP parity | After CLI/V1 canary stable and a real second client needs writes | mirror CLI schemas/guards; parity tests; read-only MCP remains | no mutating MCP expansion now |
| New math relations/impact/conflicts analytics | After 20-claim migration shows a needed relation or query | spec change, negative tests, no automatic conflict resolver | current five relations only |
| General background expiry scheduler | Only if explicit `freshness refresh` proves operationally insufficient | measured evidence, idempotency/audit design | keep explicit refresh/review now |
| Multi-cabinet concurrent writers | After single-writer canary and real need for parallel actors | concurrency stress, lease/fencing tests, recovery drill | no multi-writer stress now |
| Cross-platform infrastructure | Only if a real non-Windows operator target is approved | build/test/recovery parity on target OS; pins | Win11 + Lean 4.35.0 target now |

## 7. Trigger cheat-sheet (what happens, when)

1. **Plan commit done** → Main starts `g-sci-p1-hardening` immediately; no owner input.
2. **All P1 tasks done + verify-full + diverse role tests + CI green** → Main runs `g-sci-canary-cycle-1` on a fresh disposable staging copy; no owner input needed.
3. **Canary report committed + staging cleaned + main still empty** → Main requests independent review; owner helps provide/authorize reviewer if external human/model is needed.
4. **Independent review says reject** → return to Gate 1/2, fix concrete findings, rerun staging; no main DB writes.
5. **Independent review accepted + owner explicitly approves launch** → Main takes fresh backup, runs narrow main-DB canary, post-canary recovery drill with real rows, updates manifest/reports, and only then closes `g-sci-graph-dod`.
6. **`g-sci-graph-dod` done** → Main starts 20-claim migration and rights-verified stance pilot in order, then schedules benchmark; deferred expansions only when their table trigger plus owner/legal approval exists.
7. **Any code change during any gate** → rerun relevant tests, at minimum fast verify; before a gate claim run `verify-full`; require fresh green CI for code changes (docs-only changes may use ancestor snapshot per Q-052); update reports and push immediately.

## 8. Main DB / cleanup rules for every future run

- Main DB scientific mutations only at the explicitly approved production canary/launch step. Until then, main V1 tables must remain empty; `C:\MarfagenezData\cycle1-rehearsal-*` and recovery-drill workspaces are disposable.
- Do not delete histories with SQL `DELETE`; clean by discarding staging or restoring a backup into a clean directory. Preserve backup paths and digests in reports.
- Before any main DB mutation: fresh `backup`; after mutation: fresh backup + restore/rebuild/digest drill; record manifest snapshot.
- All V1 mutations use explicit cabinets/roles; `--system` is only for bootstrap/cabinet creation and legacy fixture paths, never V1 scientific work.
- Every report must separate: implemented/verified, observed evidence, unverified assumptions, deferred items and owner decisions.

## 9. Immediate next 7-day-style execution checklist (Main)

- [ ] Commit this queue + updated `GOAL-QUEUE.md` / `SYSTEM-BRIEF.md` / manifest evidence; push both `master` and `plan/agent-first-20261224`.
- [ ] Work `g-sci-p1-hardening` task 1.1 stale/currentness diagnostics and tests.
- [ ] Work 1.2 schema v21 snapshot binding + notice source-ref validation (fixture migration v20→v21).
- [ ] Work 1.3 typed decision refs + `sci conflicts`.
- [ ] Work 1.4 actor matrix + elan hash pin/CI hygiene.
- [ ] Run `run.ps1 verify-full`, role matrix/E2E, fresh CI; record evidence; mark `g-sci-p1-hardening` done.
- [ ] Run fresh disposable `g-sci-canary-cycle-1` on the final code and commit the official staging evidence pack.
- [ ] Request independent semantic review; do not write scientific rows to main DB yet.

## 10. Owner decision points (only when the reachable trigger arrives)

1. Stage 4 main-DB Cycle-1 canary: choose/approve exact source, formalization, launch authorization and owner sign-off.
2. Independent reviewer: provide/authorize a human expert or external model/session if required; confirm independence level is acceptable for final launch.
3. Any post-sign-off live provider/PDF/OCR/Python/legal decision; no need now.
4. If owner prefers the disposable staging run to be the official canary instead of writing main DB, record an explicit decision before closing `g-sci-graph-dod`; default plan is main-DB canary after staging evidence + independent review.

*Until these gates pass, `g-sci-graph-dod` stays open and the scientific contour is not declared launched.*
