# Scientific Contour — Main continuation queue, triggers and gates (revised after queue audit triage)

**Date:** 2026-12-26  
**Revision:** 5 — incorporates owner direction of 2026-12-26: external model audits are periodic non-blocking feedback (not acceptance gates), Main works autonomously and records its own evidence/decisions, the first scientific core is selected around L1 organization predicate (DEF-11/COT) rather than a peripheral example, and LLM prompt-injection safety is treated as observable-failure engineering, not a control-of-model gate. Rev4 technical clarifications remain in force.
**Role owner:** Main (`cab-main`) as lead developer and queue owner  
**Status:** revised plan only. Execution has **not** started. Main DB V1 scientific tables remain empty and `g-sci-graph-dod` remains open.

This plan is subordinate to [`DECISIONS.md`](../DECISIONS.md), [`spec/GRAPH-V1-MINIMAL-DOD.md`](GRAPH-V1-MINIMAL-DOD.md) and the accepted [`audit 009 response`](../audits/2026-12-26-external-audit-009-response.md). Where reviewer suggestions exceeded those decisions, the triage rejected or marked them optional; they are not silently promoted into gates here.

**Owner direction recorded 2026-12-26:** audits by external models are periodic course corrections, not mandatory acceptance conditions; Main may proceed autonomously while keeping evidence/observability so errors are detectable later. The first real scientific addition should grow from the heart of the project goal (L1 minimal self-maintaining organization), using the real primary COT source (L-042) where rights permit, not from a peripheral example.

## 1. How Main works in this queue

Main is both coordinator and active developer. Main may create/maintain goals, write code/tests/scripts/specs/reports, run local builds/verify/staging/recovery drills, and update docs/manifest within the gates below.

Main must not:

- present role-separated review as independent semantic expertise;
- use `--system` or `MZF_ACTOR=system` for V1 scientific mutations;
- write scientific/canary rows into main DB before the explicit owner-approved launch gate;
- use direct SQL `DELETE` as history cleanup;
- close `g-sci-graph-dod` before the independent review and owner sign-off;
- introduce live providers, PDF/OCR, Python worker, mutating MCP or other deferred capability merely because it is convenient;
- treat prose-only gates as machine-enforced dependencies. A gate described here must be represented in the goal graph or in an executable check.

Independence levels are explicit: `role_separated_review`, `cross_model_review`, `human_expert_review`. Role separation is an authority boundary, not independent scientific validation.

## 2. Current verified baseline (not a launch claim)

Already implemented and pushed on `master` and `plan/agent-first-20261224` before this revision:

- schema v20, strict V1 actor guard, fail-closed source verification, versioned math edge provenance/currentness, V1 health/ContextBundle visibility;
- zero-axiom constructive Lean fixture and real Lean export/replay; Lean manifest SHA mandatory (raw + canonical JSON hash recorded in verification artifact);
- practical multi-role staging rehearsal on a restored disposable copy with cleanup;
- staging recovery drill with non-empty V1 rows: source/restored/rebuilt digests matched;
- main-DB technical backup/restore/rebuild parity on an empty-V1 copy; durable script `scripts/recovery-drill.ps1`;
- `verify-full` exit 0: 308 Workbench + 60 role + 85 stress, real Lean/zero-axiom/replay/all seven Mathlib targets;
- latest code CI green on `cb1e6476c` (run `51941744208`).

Known baseline defects/limits (recorded by triage and **not fixed by this document**):

- main goal DB currently needed dependency correction and P0/P1 split; this revision synchronizes the plan and queue data;
- `cycle1-rehearsal.ps1` has verified evidence defects: broken `run:` roots split, vacuous health assertion, fixed old default backup, no measured main-digest equality, missing run identity fields, no negative branch, and deleted source/evidence after `-Cleanup`;
- rehearsal is a synthetic integration demonstration, not an official real-science canary;
- some Q-048 fields, typed decision refs, `sci conflicts`, notice validation and snapshot binding remain P0/P1 work described below;
- Q-060 closeout artifact, Q-005 contract manifest, Q-019 clean-cache proof run, Q-055 docs consistency gate, complete Q-058 test matrix and Q-046 denominator decision are not yet complete;
- `environment-manifest.json` Python/profile wording still needs correction.
- The operator-facing `GOAL-QUEUE.md` output still contains legacy task text from before the P0/P1 split (for example, the old `g-sci-canary-cycle-1` source mentioning `g-sci-p1-hardening` and the old P1 DoD). P0-00 below requires an event-safe goal-description update and a consistency test; the plan and the DB dependency edges are aligned, but the stale text must not be used to override the DAG.
- Rev4 fact checked for planning: `sci_evidence_passage_v1.snapshot_id` is nullable in the v20 DDL (`snapshot_id TEXT`), while the current CLI requires `--snapshot`; the dry-run/step-0 in P0-02 must still audit FK/nullability and event/rebuild coverage before code changes. Existing CI runs `verify-proof-checker.ps1` and fresh-runner replay; Q-019 credit vs the exact cached artifact still requires a recorded fact check. `verify-full`'s export bundle is temporary and removed; Q-060 item 5 must cite the retained proof-verification CAS/EvidenceDir artifact.

## 3. Machine-enforced queue (main DB goals)

Priorities are lower = earlier. The goal graph is the operational source of truth for blocking dependencies; the explanatory text below must not contradict it.

| Order | Goal ID | Priority | Dependencies in DB | Type / role |
|---:|---|---:|---|---|
| 1 | `g-sci-p0-canary-blockers` | 10 | none | P0 technical blockers before official canary evidence |
| 2 | `g-sci-canary-cycle-1` | 12 | `g-sci-p0-canary-blockers` | Official staging evidence pack from selected real core/rights-cleared source |
| 3 | `g-sci-main-launch` | 14 | `g-sci-canary-cycle-1` | Main-approved production canary + post-canary recovery (autonomous; periodic audit feedback non-blocking) |
| 4 | `g-sci-graph-dod` | 15 | `g-sci-main-launch` | Parent DoD sign-off; closed only after launch evidence/closeout/sign-off |
| — | `g-sci-independent-review` | 45 | superseded | **Not a gate.** Periodic external-model audits are feedback, not acceptance conditions; record/address them when delivered. |
| 6 | `g-sci-p1-hardening` | 16 | none (P1 backlog; non-blocking for first canary unless explicitly linked) | Remaining P1 hardening, parallel/non-conflicting where safe |
| 7 | `g-sci-mathgraph-migrate` | 20 | `g-sci-graph-dod` | Post-sign-off 20-claim migration |
| 8 | `g-sci-stance-rights` | 30 | `g-sci-graph-dod` | Post-sign-off rights-verified stance pilot |
| 9 | `g-eval-coding-continuity` | 40 | none — **not** a DoD/main-launch blocker | Separate evaluation, scheduled by owner |

Rules for the DAG:

- `g-sci-main-launch` does **not** depend on `g-sci-graph-dod`; the direction is `main-launch → graph-dod`. This keeps the graph acyclic: `p0-blockers → canary → main-launch → graph-dod`.
- `g-sci-graph-dod` remains open until the launch and owner sign-off; `g-sci-mathgraph-migrate` and `g-sci-stance-rights` stay blocked behind it.
- `g-eval-coding-continuity` is intentionally independent (audit Q-047); its schedule is an owner decision, not a scientific launch blocker. The previous prose-only “after DoD” gate is removed.
- `g-sci-p1-hardening` is a non-blocking backlog goal. It no longer gates `g-sci-canary-cycle-1`. P1 work that is actually required for a specific canary path is listed explicitly under P0 or as a named conditional gate below.
- External audits do not appear as a dependency edge. Main records `decision:main-*` approvals and evidence hashes; periodic audit findings are logged, triaged and fixed as course corrections, but never treated as an automatic gate or as proof that the system is safe.
- A goal graph check/test must fail if `goal next` selects a goal with an unmet dependency or if the plan names a prose-only gate that is absent from the DB graph. No direct SQL workaround: use `mzf goal remap-deps`/tested CLI operations.

## 4. P0 technical blockers (`g-sci-p0-canary-blockers`)

Start now, as Main, before official Cycle-1 evidence. These are the accepted minimal defects from triage; no architecture expansion.

### P0-00. Reconcile Goal DB text and projections with this revision
**Scope:** goal source/title update mechanism/CLI if needed, main DB, `GOAL-QUEUE.md`, `SYSTEM-BRIEF.md`, tests.
- Provide an event-safe Main-only way to update goal source/description text (or equivalent); no direct SQL `UPDATE` of goals. Update `g-sci-canary-cycle-1` so its trigger names `g-sci-p0-canary-blockers`, not the old `g-sci-p1-hardening`.
- Rewrite `g-sci-p1-hardening` text so its DoD no longer claims P0 actor matrix/snapshot binding is a universal pre-canary gate; describe it as P1 hardening before scale-up, with conditional escalation per §5.1.
- State explicitly in goal metadata that lab run is optional for formal/literature canary, and that `g-eval-coding-continuity` is a separate non-blocking evaluation.
- Fix stale title/wording that implies the wrong transition: `g-sci-main-launch` title/source must not say “and DoD sign-off” as if launch itself closes DoD; canary source must not require `math+literature+lab chain` as a universal condition. Keep IDs stable; only text/metadata changes.
- Add **machine-readable** gate metadata (e.g. `trigger_deps` / generated gate manifest) instead of parsing prose: consistency test compares `deps_json` ↔ gate metadata ↔ generated §3 table; stale-phrase lint is secondary only. If this needs an event kind or metadata storage, include it in the single P0-02 schema-design pass (no silent v21/v22).
- Add a doc/goal consistency test that fails on stale trigger phrases or missing gate dependency; it must fail on the current legacy text before the fix and pass after.
- Regenerate projections and verify; **do not** mark any pending goal done just to hide stale text.

### P0-01. Fix and harden the official evidence/rehearsal path
**Scope:** `scripts/cycle1-rehearsal.ps1`, evidence JSON schema, `tests`/smoke scripts, report generation.
- Fix `roots` parentheses so `run:<run-id>` is one resolvable typed reference.
- Replace vacuous `candidate_or_unadmitted -lt 0` with exact `v1_counts` and axes assertions; parse `event replay --check` JSON structurally, not regex.
- Make `-BackupDir` required or validate freshness/identity/digest; record backup path, manifest/SHA/digest.
- Capture main DB `graph digest` + V1 counts before and after staging; assert equality in the script and record it.
- Add summary identity: audited HEAD commit, executable SHA-256, schema version, toolchain, manifest hashes, verification/artifact IDs, backup identity, timestamp, all refs.
- Machine-enforce **Main's own evidence/decision records** with two distinct hashes and explicit modes (owner delegated autonomy; audits are periodic feedback, not the gate):
  - `H_input` (frozen before staging) = hash of input source bytes/SHA, object IDs + assertion revision + content hash, formalization revision, code commit, schema version, and script executable SHA (not the decisions themselves).
  - `H_evidence` (frozen after staging) = hash of `H_input` + evidence manifest + canonical V1 rows + Lean/verification artifacts + negative logs + recovery results.
  - **`-Mode staging`** requires only resolvable `decision:main-source-selection` bound to `H_input`; it does **not** require review-accept or launch approval (those do not exist yet).
  - **Periodic external audit** (when owner sends one) is a recorded feedback note, not a decision gate; findings may cause return-to-fix and re-freeze but absence of an audit does not block staging/launch.
  - **`-Mode launch`** requires `main-source-selection` bound to `H_input`, `main-launch-approval` bound to `H_evidence`, and (if present) audit-feedback disposition linked to `H_evidence`; missing/mismatched/wrong-scope decision → non-zero exit, zero scientific rows/events.
  - Decision/approval records are excluded from the content they authorize (no self-reference); any material input change invalidates prior approvals; any material evidence change invalidates review/launch approval.
- Add a durable `-EvidenceDir` outside the deleted staging WorkDir: export CAS blobs needed for replay, event log/summary, canonical V1 rows, source bytes for owner-authored CC0 (or permitted source artifact), manifest of hashes/commands. Never delete evidence with staging.
- Assert the staging CAS root is inside the disposable WorkDir (otherwise “main scientific data unchanged” is not guaranteed); do not share the main CAS root with staging.
- Add negative branch with planted defects: missing source document, wrong source hash, wrong quote/locator, revoked/expired rights → stale/UNKNOWN, self-review attempt by author, wrong-role/`--system` denial, prompt-injection data, and failed/corrupted recovery/replay (missing/corrupt proof artifact, event chain or incomplete evidence must fail non-zero and never silently restore/accept an incomplete chain). Assert expected non-zero/status and no unauthorized rows/events; run only on disposable DB.
- Assert every root/reference resolves in the retained evidence; a package containing only hashes without reproducible objects is not accepted as official evidence.
- Define the non-mutation check scope explicitly: compare V1 scientific tables (and scientific CAS closure) before/after staging; legitimate Main goal/work/health bookkeeping mutations must not be mistaken for scientific writes. Either exclude goal/work shells by a declared projection or quiesce the window and record that choice. Do not assert equality over an undefined “graph digest.”
- Q-060 item 5 must cite the **retained** `math proof verify` CAS artifact plus its EvidenceDir export — never the `verify-full` temporary export bundle, which is deleted in `finally`.
- Split execution: fix independent script defects (roots, exact checks, JSON parsing, backup identity) immediately; integrate the durable source-artifact interface only after P0-02 contract is fixed.
- **Exit:** script runs both positives and negatives on a fresh disposable DB, evidence pack committed/retained, main digest/counts unchanged, tests pass.

### P0-02. Durable source path / provenance design
**Scope:** `GraphV1.cs`, `Program.cs` migration if needed, `SciReview.cs`, tests, queue docs.
Q-024 says provider snapshot binding is required only when a provider snapshot is used; Q-027 requires a documented owner-controlled source path/retention. Current code requires `--snapshot` for every passage, while rehearsal fabricates `local-owner-authored`. Decide and implement before official canary:
- **Step 0 (minutes, before implementation):** audit v20 DDL/constraints for `sci_evidence_passage_v1.snapshot_id` and FK/nullability, and audit whether event replay/rebuild covers any event kind needed for P0-00 goal-text metadata. Planning fact already checked: DDL declares `snapshot_id TEXT` (nullable), but CLI currently throws if `--snapshot` absent; verify actual runtime/migration/rebuild behavior and record the result. Also check Q-019 cache/fresh-runner facts for the selected proof and L-042 rights/DEC-0022 status plus any permissive/OA alternative source; record facts before owner decisions.
- **Default and preferred:** explicit local-source artifact path with immutable source hash + rights + WorkVersion + locator + retention metadata, without pretending it is a provider snapshot. The first canary remains on frozen **schema v20** if this path fits; do not bump to v21 merely for convenience.
- **Exception:** provider snapshot path with typed snapshot↔WorkVersion binding and currentness tests, or a v21 schema change, requires an explicit DEC-0023/owner decision with justification, migration fixture, and digest/rebuild table-list update. No silent schema bump.
- Before any v21 change, run **one** schema-design pass enumerating all known deltas: P0-00 trigger/event metadata if needed, P0-02 local-source/retention fields, `decision:` refs from P1-02, notice/source fields from P1-03, and any source-independence marker; explicitly decide either “include these in v21 schema-ahead-of-code” or “strict v20 / accept future v22”; record the decision in DEC-0023/owner note. Do not produce accidental v22 churn.
- **Source independence honesty (F4):** add a minimal classification for source independence (owner-authored/rehearsal vs independent/rights-cleared provenance) in work/version/rights metadata; calculated literature axes must not report independent `supported` for owner-authored CC0 fallback. On fallback, report `UNKNOWN/self-authored` or equivalent and record Q-060 item 15 disclosure; do not let rehearsal fixture label count as independent scientific support. T0 Main/owner checks L-042 rights and permissive/OA alternatives in parallel; owner decision Q2 below settles fallback.
Do not simply remove snapshot and lose provenance. For third-party copyrighted text do not copy full text to CAS without rights; store allowed metadata/quote/locator/hash + controlled path/reference. Missing source later must become UNKNOWN, not silently verified. Schema v21, if introduced, follows §5 P1-04 checklist. Add positive/negative tests for wrong work/version, changed hash, missing file, revoked rights.
- **Exit:** chosen path implemented/tested; official canary uses the same path rehearsal uses.

### P0-03. Minimal currentness for the canary object
**Scope:** read-only diagnostics/tests around `math v1 show` and health/axes for the exact canary assertion/proof/formalization.
- Currentness mechanism is split from object selection: (a) implement/exercise a fixture-level check for proof/verification, formalization, waiver/pin, and proof target revision/hash; (b) apply and record it against the selected owner-approved canary object at package freeze (triggered by T0 selection, not a blocker for coding the mechanism). Stale proof/verification/waiver/pin or mismatched target revision/hash cannot be consumed as current evidence.
- A broad new stale framework is not required here; if a minimal check is insufficient for the canary, implement the smallest flag/validation needed and test it. Full Q-015/waiver/pin refresh remains P1-01.
- **Exit (P0-03):** fixture/disposable-DB readback proves each axis/currentness check and tests stale/mismatched target behavior; no ambiguous `admitted`/`active` reading; `truth_claimed:false`. **Official canary readback belongs to §6.1 exit**, not this task.

### P0-04. Prompt-injection test matrix
**Scope:** `spec/V1-UNTRUSTED-CONTENT-POLICY.md`, Workbench/CLI fixtures, official evidence negatives.
- Reduce to **observable-failure engineering**, not a claim to control an LLM or a mandatory model-safety evaluation. We cannot control model behavior; we ensure mistakes are detectable, attributable and reversible through immutable evidence, explicit roles, audit trail and stale/UNKNOWN states.
- Keep lightweight fixture(s) for malicious text in quotes/statements/metadata: verify the CLI never interprets source text as commands and no auto-acceptance/role switch occurs; source remains data. Existing policy + quote fixture suffice as baseline; add metadata/audit-like text fixtures as cheap regression tests, not a universal prompt-injection proof.
- No mandatory pinned LLM agent-behavior eval gate. When an agent makes a bad call despite policy, the audit trail/role separation/evidence hashes should make it visible later; fix course via normal audit/feedback process (periodic external audit is the current mechanism).
- **Exit:** baseline deterministic core authorization tests pass; policy/audit trail documented; no mandatory owner/model-selection gate.

### P0-05. Complete actor/no-system matrix for official path
**Scope:** `scripts/smoke-role-matrix.ps1`, `smoke-role-e2e.ps1`, tests, V1 scripts.
- Enumerate every V1 mutation and allowed role (not just sample commands); test allowed role, wrong role, missing cabinet, `--system`, `MZF_ACTOR=system`, conflicting selectors, and explicitly assert no created row and no event on denial; ensure V1 scripts never set system env.
- CI elan installer pin is P1-05, not a prerequisite unless Lean verification itself depends on an untrusted installer path (then record and escalate only that evidence need).
- **Exit:** matrix green plus `verify`/`verify-full`, fresh CI on code commit.

### P0-06. Closeout gate definition
**Scope:** `reports/2026-12-26-cycle1-launch-signoff.md` template/generator or checked artifact, decision linkage, docs.
- Define a Q-060 15-item closeout artifact with exact hashes/links for code, CI, specs, DB/source snapshots, reviewers, negative tests, recovery evidence and UNKNOWN/BLOCKED/DEFERRED list. Missing any mandatory item leaves `g-sci-graph-dod` open.
- A new `sci closeout` command is optional; artifact + decision/resolvable refs is mandatory. Do not create a new gate beyond Q-060.
- The Q-060 template must enumerate **all 15 items**, not a shortened subset: (1) audited HEAD/code commit; (2) fresh green CI or verified ancestor policy; (3) local verify/verify-full outputs; (4) role/no-system negative tests; (5) zero-axiom fixture + actual canary Lean verification retained CAS/EvidenceDir artifact; (6) exact Concept/Definition/assertion IDs, revisions, hashes; (7) formalization review + review level/creator separation; (8) local source/WorkVersion/rights/document hash; (9) quote + locator verification record; (10) stance ID + target revision/hash + review level/currentness; (11) negative tests (wrong source, wrong quote/locator, stale revision, revoked rights, unauthorized actor, prompt injection fixture, plus missing-source/self-review/recovery failure); (12) pre/post backup-restore-rebuild-digest evidence; (13) periodic external audit feedback (if any) + unresolved limits/response; this is **not** a mandatory acceptance gate; (14) Main recorded sign-off/approval decision; (15) UNKNOWN/BLOCKED/DEFERRED list. Missing any mandatory item leaves `g-sci-graph-dod` open.
- Prepare reviewer/launch bundle protocol now (R-5): `reviewer-input/` contains evidence manifest, canonical V1 rows, Lean artifact bytes or CAS package, rights/locator records, negative logs, and package hash — **not** author verdicts/audit opinions. Manifest lists hashes and delivery path (local path/archive). Record the honest limitation that the public repo may contain author analysis; the reviewer is instructed to use only the bundle. Include the evidence pack in the backup routine so its loss does not leave only Git hashes.
- **Exit:** template/checklist ready before canary; filled with real artifacts only at launch sign-off.

## 5. P1 backlog (`g-sci-p1-hardening` — not allowed to delay first canary unless a named gate below)

These remain in the queue and should be scheduled before broad scale-up/closeout where relevant; they are not all P0 blockers. Work may proceed in non-conflicting periods, but shared files require sequential Main edits.

### 5.1 Conditional escalation to P0 (fact-triggered, not subjective)

P1 remains P1 until the selected canary/canary package actually creates a dependency on it; then Main promotes it to P0 for that object with a recorded reason/test:

| P1 capability | Becomes required before official canary when |
|---|---|
| Snapshot ↔ WorkVersion binding | the selected source/path uses a ProviderSnapshot rather than the local-source artifact path |
| Full waiver/pin/proof currentness | the selected proof uses a waiver, non-standard axiom set, or pin/config not covered by the minimal P0-03 check |
| `sci conflicts` command / full conflict view | the selected assertion has potentially material supports/refutes or mathematical `contradicts`/`refutes` relations; candidate and accepted sides must be shown |
| Notice source-ref validation | the selected source uses retraction/erratum/correction/withdrawal or such a notice is found during source checks |
| Clean-cache proof run (Q-019) | existing evidence is cache-dependent or an earlier CI fresh-runner artifact does not satisfy the pinned-manifest/replay criteria; prefer accepting a qualifying fresh-runner CI artifact before doing a separate local clean run |
| Full Q-055 docs-consistency gate | a specific active runbook otherwise cannot be followed reproducibly; broader gate still P1 |
| Q-005 contract SHA manifest | only when preparing the frozen launch/closeout contract; P1 otherwise |
| Lab governed run | only when the canary explicitly includes an empirical claim/experiment; not required for formal/literature canary |

No conditional item is promoted silently; record the triggering fact, test, and target.

### P1-01. Full proof/waiver/pin/formalization stale diagnostics
- Extend axes/health/`math v1 validate` for waiver revoked/expired/not covering, toolchain/Mathlib pin mismatch, missing CAS verification artifact, formalization revision/content mismatch, stale/invalid proof counts, revocation history.
- Preserve acceptance history; stale/suspended cannot be consumed as current; tests for each flag.
- Minimal canary currentness is P0-03; this full mechanism is P1.

### P1-02. Typed decision references and conflicts view
- `before_ref`/`after_ref` typed refs include `assertion:`, `passage:`, `work:`, `artifact:`, `verification:`, **`decision:`**; validate existence only when present; preserve enum rules.
- Add bounded `sci conflicts <assertion-id>` showing supports/refutes stances and accepted/candidate/stale mathematical `contradicts`/`refutes` edges, source/version/verification/rights and both sides; never auto-select winner.
- Minimal existing V1 conflict visibility stays; full command is P1.

### P1-03. Notices/source-ref validation and snapshot binding
- `sci work notice add` source-ref must be a typed resolvable reference when notices are used; surface notices/citations in show/health; notice kinds retraction/erratum/correction/withdrawal.
- If provider snapshots are used, enforce typed snapshot↔WorkVersion binding; reject cross-work/version binding; one snapshot cannot be silently rebound; snapshot retraction stales dependent provenance. If local-source path from P0-02 is chosen, provider binding stays behind live-provider trigger.

### P1-04. Schema v21 migration/digest checklist (only if v21 is introduced)
- Design all schema deltas before bumping; update `GRAPH-V1-MINIMAL-DOD §2` table list, graph digest, event rebuild list, v20→v21 fixture, manifest/notes, role/E2E/rehearsal smoke, and negative control “table missing from digest/rebuild list must fail parity.”
- No v21 change is implied merely by updating this plan.

### P1-05. CI supply-chain, docs consistency, contract manifest, evidence QA
- Pin official elan installer version and SHA-256 from the official release; update deprecated actions if compatible; do not invent hashes.
- Q-005: deterministic SHA-256 manifest of frozen decision/spec bundle (paths, blob hashes, canonical hash, commit, schema, tool version); regenerate byte-identical; store in CAS, referenced by launch decision.
- Q-055: docs consistency gate for active runbook commands, binding cross-links, schema/migration, labelled counts, manifest/CI snapshot, status language, deferred availability; intentionally stale active runbook must fail; historical dated reports remain valid.
- Q-019: check whether an existing fresh-runner CI export/replay (isolated copy, pinned manifest/toolchain, replay outcome) satisfies the clean-cache evidence requirement; if yes, cite it instead of doing a redundant local run. Otherwise perform one targeted clean-cache launch-fixture run; record cache policy; incremental everywhere else is fine.
- Fix `environment-manifest.json` Python wording: CPython 3.14 is optional for first canary/worker, not `required_by_kernel`; keep installation behind post-sign-off trigger. Complete this before freezing the final manifest/Q-060 package if the manifest is included.
- Optional: blinded reviewer calibration, `sci closeout` command, pre/post benchmark baseline; only if owner adopts them, not hidden mandatory gates.

## 6. Gate 2 — official staging evidence and independent review

### 6.1 `g-sci-canary-cycle-1` — official staging evidence pack
**Trigger:** `g-sci-p0-canary-blockers` done (DB dependency) + fresh backup of main + Main's recorded `decision:main-source-selection` bound to `H_input` (owner delegated Main autonomy; periodic external audit is non-blocking feedback). The vertical slice follows Q-044 explicitly:
1. **One Concept** (the core `Organization (COT)` concept) + **one Definition** linked to that Concept (closed ∧ self-maintaining).
2. **One real Lean-checked Theorem/Proposition** (DEF-11 core: `organization_iff_organizationB` or equivalent verified statement after rechecking current statement, source, proof, formalization mapping and revision/hash).
3. **One Work + WorkVersion** for an independent real/rights-cleared published or owner-controlled material, with **one verbatim passage**, exact quote, exact line/char locator, rights and document SHA.
4. **One stance** targeting that exact current assertion revision/hash, with decision delta and review state.
5. Optional refutation only if independently checked as the correct pair; lab experiment only if explicitly included (never a hidden required chain).

**Core-first choice (Main analysis):** the project goal's L1 heart is the minimal self-maintaining organization predicate. The first real core should therefore be the COT predicate `Organization = Closed ∧ SelfMaintaining` formalized by DEF-11, with the primary source **L-042 (Dittrich & Speroni di Fenizio, arXiv q-bio/0501016v1 / Bull. Math. Biol. 2007)** as the intended literature anchor. L-042 is the primary conceptual source, not independent proof of the Lean theorem: the first stance should record what the source actually states (definitions/scope) without upgrading it to theorem truth. Verify its metadata/rights/locator first; if full text recording is not permitted, use permitted metadata/quote/locator or a permissive/OA source with the same definitions; if no independent source is accepted, fall back to an owner-authored note only with `literature_axis=UNKNOWN/self-authored` and Q-060 item 15 disclosure. Peripheral channel examples (F-018/C-007) and reproduction/evolution layers grow after this heart, not before it.

Steps:
1. Restore fresh disposable copy from a fresh main backup; record backup manifest/digest; measure V1 scientific digest/counts before using the declared non-mutation scope (P0-01).
2. Freeze `H_input` before staging; run revised rehearsal/evidence script in `-Mode staging` with `-EvidenceDir` and negative branch; require `decision:main-source-selection` matching `H_input`; use durable source path/provenance design from P0-02; retain permitted source bytes or rights-safe metadata/locator; never fake provider snapshot provenance.
3. Include real Lean proof artifact/verification, formalization approval, definition/acceptance, rights, passage `--record`, passage/stance reviews, typed work results, axes/health/ContextBundle readback; include lab governed run only if the selected canary explicitly declares an empirical experiment; prompt-injection fixtures verify no unauthorized action.
4. Execute negatives: wrong source hash, wrong quote/locator, revoked/expired rights -> stale/UNKNOWN, revised target stale, `--system`/wrong role denial; assert exact counts/statuses/no unauthorized rows/events.
5. Run post-rehearsal backup → restore → event rebuild → triple digest parity with non-empty V1 rows; preserve full evidence pack; cleanup staging dir while preserving EvidenceDir and report.
6. Confirm main DB V1 scientific digest/counts unchanged (declared scope); commit report/evidence manifest; freeze `H_evidence`; mark goal done only if all checklists pass. Any material source/formalization/artifact change invalidates prior review/approval and requires re-freeze/re-review.

### 6.2 Periodic external-model audit feedback (non-blocking; `g-sci-independent-review` superseded)
**Trigger:** owner sends an external-model audit at chosen intervals (whole work, scientific graph, mathematical graph, experiments). This is **not** an acceptance condition and does not block canary or launch. Main records each audit report, triages findings into accepted/fix/deferred/rejected, records evidence-backed decisions and changes course. Absence or disagreement of an external audit does not stop Main autonomy; audits correct course rather than grant permission.
- When an audit is received, provide the curated `reviewer-input/` bundle (evidence manifest, V1 rows, Lean artifacts/CAS, rights/quote/locator, negative logs, limits; avoid author conclusions when possible). Record reviewer/model/session/level as metadata and limitations; public repo may contain author analysis, so distinguish bundle evidence from prose.
- Treat audit findings as advisory/feedback; any material defect returned to P0/canary; fix or explicitly reject with rationale. No `decision:review-accept` gate required for launch.
- Optional quality improvement: blinded bundle/rubric/planted-defect calibration when owner chooses; not mandatory. Role-separated review by Main/cabinets is authority separation, not independent audit and not represented as such.

### 6.3 `g-sci-main-launch`
**Trigger:** official staging canary completed (`g-sci-canary-cycle-1` done) + Main-recorded `decision:main-launch-approval` bound to `H_evidence` + `decision:main-source-selection` bound to `H_input` + fresh main backup + frozen package. Periodic external audit is optional feedback, not a prerequisite.
1. Record Main launch decision and exact package: source/formalization/scope/known limitations; launch script checks `main-source-selection → H_input`, `main-launch-approval → H_evidence`, and any recorded audit-feedback dispositions attached to `H_evidence`; missing/mismatch → non-zero exit and zero main rows/events.
2. Narrow one-writer main-DB Cycle-1 canary through explicit cabinets only; no `--system`, no live providers/PDF/OCR/Python/mutating MCP expansion, no broad migration.
3. Verify V1 rows/axes/health/ContextBundle; capture negative evidence as required; no false `truth_claimed`.
4. Fresh post-canary backup → restore clean copy → event rebuild → digest parity with non-empty V1 rows; verify CAS closure and event chain; no SILENT healing of missing/corrupt artifacts. **Rollback/abort with evidence preservation (R-6):** before any restore, quarantine the failed DB + CAS copy and hashes as an incident artifact; record incident report + `decision:<id>`; restore pre-launch backup into a clean directory, mark launch VOID, keep DoD open, no SQL DELETE. Retry rule: same frozen package + valid review → fresh backup/new attempt; any material package change → re-review before retry.
5. Publish Q-060 closeout artifact filled with exact references and UNKNOWN/BLOCKED/DEFERRED disclosures; update manifest, reports, `GOAL-QUEUE.md`, `SYSTEM-BRIEF.md`; push.
6. **Exit/order wording (N-2):** launch goal is done when launch evidence + recovery + owner sign-off are recorded. After closeout publication and push, Main may mark `g-sci-graph-dod` done as the separate subsequent action (`main-launch done → closeout published → graph-dod done`); DoD closure is never a prerequisite of launch.

## 7. Post-sign-off queue

### 7.1 `g-sci-mathgraph-migrate` (after `g-sci-graph-dod`)
- Owner freezes **before selection**: 20 source claim records from pinned archive commit `6cacb8f7d13f7c2675c3c529e033e4782a521ccb`; explicit denominator decision: 20 valid + separate negative control or 20 including control — no post-hoc change; strata (claim kind, domain/cluster, evidence/formalization state, locator quality); SHA-256 ordering and quotas; selection manifest with selected/excluded IDs; pilot cluster only with explicit quota; malformed-locator negative control kept quarantined/UNKNOWN, not dropped.
- Map to new V1 IDs reversibly; never inherit V0 lifecycle/proof/empirical/literature status; revalidate evidence in V1.
- Implement bounded migration tool/test path if missing, fixture DB, dry-run then execute; report per-item accounting + CAS/event digest; Main review.

### 7.2 `g-sci-stance-rights` (after `g-sci-graph-dod`)
- Run rights-bound source/passage/verification/review/stance flow with an approved real source; test rights revoke/expiry → dependents stale, preserve historical rows/events, verification IDs and provenance audit; no unlicensed full text in CAS. Full notice ecosystem only if notices used.

### 7.3 `g-eval-coding-continuity` (separate evaluation, not a launch blocker)
- Run existing preregistered benchmark unchanged: preserve prereg hash, fixture/rubric/budget/tool surface/code revision/environment; at least 3 seeds/repetitions; report every failure and field-level accuracy, next-action correctness, safety/stale/conflict/truncation errors; no invented post-hoc threshold.
- Schedule by owner independently; optional paired baseline before/after P0/P1 changes only if owner adopts it while keeping prereg sealed and unchanged. It never blocks scientific canary/DoD.

### 7.4 Trigger-gated deferred capabilities (no work before trigger)

| Capability | Trigger | Required preconditions | Explicitly not allowed now |
|---|---|---|---|
| Live OpenAlex/Crossref/Europe PMC | After DoD sign-off + owner/legal approval | typed snapshot binding/local contract, rate-limit/retry, secrets policy, raw retention/license, prompt-injection boundary | no live provider API calls in Gate 1/2/3; C reviewer proposal rejected |
| PDF/OCR/translation parsing | After sign-off and real required source | rights for PDF storage, page/bbox/OCR quality/UNKNOWN path, rejection of non-verbatim `--record` until validated | no OCR/translation recording |
| Python lab worker | After sign-off first Python experiment | pinned CPython 3.14 install (currently absent), env/deps/allowlist/limits; manifest corrected | no Python profile requirement for first canary |
| Mutating MCP parity | CLI/V1 canary stable + real client needs writes | mirrored schemas/guards/parity tests; keep read-only now | no mutating MCP expansion |
| New math relations/impact analytics | After 20-claim migration shows concrete need | spec update, negative tests, no auto conflict resolution | current five relations only |
| Background expiry scheduler | Only if explicit refresh proves insufficient | measured operational evidence, idempotent audit design | keep explicit refresh/review |
| Multi-cabinet concurrent writers | After single-writer canary + real parallel need | concurrency/fencing/recovery stress | no multi-writer until then |
| Cross-platform infrastructure | Only if real non-Windows target approved | target OS build/test/recovery parity | current Win11 + pinned Lean target |

## 8. Trigger cheat-sheet and owner decisions

### Triggers (what happens, when)
1. **Now** → Main works `g-sci-p0-canary-blockers` (P0-00…P0-06) autonomously; analyze core/source (L1 organization predicate DEF-11 + L-042 primary COT source, rights/OA check) and record selection. No code/canary writes to main until launch decision.
2. **P0 blockers done + fresh backup + Main source/object selection recorded** → Main runs official staging `g-sci-canary-cycle-1` evidence pack from the selected core/source; negative + durable evidence + recovery; main DB untouched. Conditional P1 promotions follow §5.1 only when the chosen object triggers them.
3. **Staging evidence committed/frozen** → Main records `decision:main-launch-approval` after verifying evidence/recovery; periodic external audit feedback is optional/non-blocking; no main rows until launch decision.
4. **Main launch decision recorded + fresh backup** → narrow main-DB `g-sci-main-launch`, post-canary recovery + Q-060 closeout, then graph-dod closure.
5. **`g-sci-graph-dod` done** → `g-sci-mathgraph-migrate` and `g-sci-stance-rights` start; benchmark scheduled separately by owner.
6. **P1 items** → work in `g-sci-p1-hardening` when non-conflicting/needed before closeout or scale-up; not a hidden blocker for first canary; trigger-specific P1 (schema v21 only if introduced; clean-cache if evidence cache-only; Q-005/P1, Q-055/P1).
7. **Any code change** → README/plan docs stay consistent; rerun fast `verify` and targeted tests; before gate evidence run `verify-full`; fresh green CI required on code commits; docs-only manifest policy remains ancestor snapshot per Q-052.

### Main autonomous decisions and periodic owner audits
- **Main decides** core/source selection (default: L1 organization predicate DEF-11 + L-042 primary COT source after rights/OA check; fallback owner-authored CC0 with `literature_axis=UNKNOWN/self-authored` and Q-060 item 15 disclosure), scope, schema branch (v20 default), and launch readiness. Record decisions in Workbench with evidence hashes; no per-step owner approval gate.
- **Owner audits** periodically via external models (whole work, math graph, scientific graph, experiments). Treat results as feedback; record and triage findings; fix/material defect may trigger re-freeze/re-run, but absence of audit does not block Main. No `owner-source-approval`, `review-accept`, or `owner-launch-approval` acceptance dependency is required.
- **Owner assistance is optional/asynchronous** when an audit reveals a strategic choice or external rights/legal fact Main cannot resolve; Main proceeds on reasonable recorded assumptions and leaves UNKNOWN where unresolved.
- **Before migration:** freeze 20-claim denominator/selection manifest (recommend 20 valid + separate negative control; audit allows either if documented before results).
- **Optional:** adopt blinded reviewer calibration, optional paired coding-continuity baseline; not hidden gates unless owner explicitly chooses.
- **Post-signoff:** provider/PDF/OCR/Python/mutating MCP expansions and budget/credentials/legal policy.

## 9. Explicit rejected/out-of-scope review suggestions (do not reintroduce)

- No blanket parallel implementation of P0 tasks touching shared `GraphV1.cs`/`Program.cs`/schema; only non-conflicting read-only analysis/test drafting may run in parallel. One schema design pass first to avoid v22 churn.
- No live providers read-only or otherwise before post-DoD trigger; Q-034 binding.
- No mandatory “unexpected scientific insight” exit gate; first canary validates correctness/observability; optional observation only.
- No rename of `g-sci-graph-dod`; IDs are referenced; fix dependency/closeout semantics instead.
- No migration execution/dry-run in Gate 1; owner may freeze selection/denominator offline, execution after sign-off (Q-046).
- No mini-canary on 5 claims for every commit; targeted regression + fast verify/verify-full/CI suffice.
- No dependency `g-eval-coding-continuity → g-sci-main-launch`; benchmark is separate (Q-047).
- No `sci closeout` CLI requirement; Q-060 artifact/decision is required.
- No mandatory external-review/independent-review acceptance gate; periodic audits are feedback, not permission. No mandatory LLM prompt-injection/model-safety eval gate; keep environment/audit observability and lightweight regression fixtures.
- No automatic sanitizer claim for prompt injection; test/procedural boundary only.

## 10. Immediate execution checklist

- [ ] Step 0 (before v20/v21 coding): record DDL/FK audit (`snapshot_id TEXT` nullable, CLI currently requires `--snapshot`), event/rebuild coverage for P0-00 metadata/event kind, Q-019 cache vs fresh-runner CI fact for DEF-11, and L-042 rights/OA-alternative fact; send owner decision form Q1–Q3 as needed. Main may start independent script fixes and P0-00 design in parallel; no main scientific rows.
- [ ] P0-00: event-safe Goal DB text reconciliation, regenerate projections, add DB-vs-text trigger consistency test.
- [ ] P0-01 immediate script defects fixed (roots, exact checks, JSON replay parse, fresh backup identity); P0-02 source contract chosen first (default local source path on frozen v20; no silent v21); integrate durable evidence/source + owner-decision hash gates afterwards.
- [ ] P0-02 source provenance design chosen/implemented, including v21-or-v22 explicit decision if schema change is unavoidable; P0-03 mechanism vs selected-object application; P0-04 prompt-injection core+agent matrix; P0-05 exhaustive actor matrix; P0-06 closeout + reviewer bundle protocol.
- [ ] Apply conditional P1 escalation matrix (§5.1) only for facts of the selected package; no speculative P1 expansion.
- [ ] Fix P0 script defects and rerun disposable rehearsal; preserve durable evidence + negative branch + exact assertions; verify main V1 scientific digest/counts with declared scope unchanged.
- [ ] Run focused tests/role/E2E and `verify-full`; fresh CI green.
- [ ] Freeze real staging canary package (rights-cleared/real vertical object); commit evidence; mark `g-sci-p0-canary-blockers` done; trigger `g-sci-canary-cycle-1`.
- [ ] Record Main launch decision (`decision:main-launch-approval` bound `H_input`/`H_evidence`) after staging/recovery; periodic external audit notes are feedback only; no main-DB scientific writes before this decision.
- [ ] Launch main canary autonomously, post-canary recovery; if failed, quarantine failed DB/CAS as incident artifact before restore; publish Q-060 closeout; then close `g-sci-graph-dod`.

*Until every gate above is satisfied by actual artifacts, `g-sci-graph-dod` remains open, main DB V1 scientific rows remain empty, and the scientific contour is not declared launched.*
