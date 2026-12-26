# Queue rev3 review triage — accepted clarifications before execution

**Date:** 2026-12-26  
**Reviewed plan:** `spec/SCIENTIFIC-CONTOUR-CONTINUATION-QUEUE.md` rev3 at `4ad1a0130223cf59ce8afbcd0931185f359c845a`  
**Review inputs:** two external plan-level reviews (long-form section 1–6 and the F1–F7/F1–F7 delta review). These are plan reviews, not §6.2 independent canary review.  
**Method:** verify each factual claim against repository/DB; accept only clarifications that implement existing Q-044/Q-060/Q-007/Q-019/Q-024/Q-027/Q-046/Q-047 requirements without inventing new scientific gates or architecture. No code/DB scientific rows were changed.

## Verdict

**Accept plan revisions with F1–F7 clarifications.** They are mostly corrections to hash/authorization semantics, exact vertical-slice wording, deterministic vs agent-evaluation behavior, consistency evidence, and stale Goal-DB text. No new layer, no live providers, no schema change is authorized merely by this triage.

Confirmed facts:

- Rev3 DAG in main DB is already acyclic and corrected in dependencies (`g-sci-graph-dod → g-sci-main-launch`, canary → p0 blockers), but legacy source text in projected goals still mentions old P1 trigger/lab chain; P0-00 remains pending.
- `cycle1-rehearsal.ps1` still has the previously triaged defects (broken roots, vacuous count check, old fixed backup, no measured evidence bound, no durable EvidenceDir/negative branch).
- Actual `sci_evidence_passage_v1` DDL has nullable `snapshot_id TEXT` (no NOT NULL); CLI currently requires `--snapshot`. A local-source path can likely fit schema v20 with code/validation changes; exact behavior still needs step-0 audit before implementation.
- Current CI workflow runs `verify-proof-checker.ps1` and replay on fresh runners; Q-019 cache/fresh-runner credit must be verified against the exact artifact rather than assumed.
- `verify-full` export bundle is temporary and removed in its `finally`; Q-060 evidence must cite the retained proof verification CAS artifact/EvidenceDir export, never the temp bundle.

## Findings disposition

| ID | Finding | Verdict | Action folded into Rev4 |
|---|---|---|---|
| F1 | Three decision approvals cannot all be checked at staging; need InputHash vs EvidencePackageHash; decisions not inside their own hash | **ACCEPT — P0 plan correction** | Staging requires only `owner-source-approval` bound to `H_input`; review-accept bound to `H_evidence`; launch requires all three bound appropriately. |
| F2 | v20 feasibility and schema-design pass scope; future deltas must be enumerated once | **ACCEPT — P0 step-0** | Record DDL fact (`snapshot_id` nullable) and require audit of constraints/event-kind coverage; enumerate P0-00, P0-02, P1-02, P1-03 and local retention fields in one pass; v21 only with owner/DEC-0023 decision and single bounded migration. |
| F3 | P0-03 exit reads like official canary; separate fixture readback from official canary readback | **ACCEPT** | P0-03 exit = fixture/disposable readback; official readback remains §6.1 exit. |
| F4 | Owner-authored CC0 fallback must not compute independent literature support; Q-044 vertical slice structure must be explicit | **ACCEPT with owner decision** | Add exact Q-044 slice (Concept+Definition+real Lean theorem+rights-cleared Work/Version/quote/locator+stance on specific revision); add source-independence classification/minimal honesty mechanism; fallback literature axis = UNKNOWN/self-authored, not independent `supported`; T0 checks L-042 rights and permissive/OA alternatives in parallel. Owner Q2 remains open. |
| F5 | Agent-behavior prompt-injection tests are non-deterministic and belong in pinned eval evidence, not deterministic CI gate | **ACCEPT** | P0-04 splits deterministic CLI/core authorization CI matrix vs pinned model/session agent-behavior eval record in evidence pack, with honest limitations. |
| F6 | Prose-trigger consistency tests are brittle; use machine-readable goal metadata | **ACCEPT** | P0-00 uses `trigger_deps` metadata/generated §3 table and compares DB deps; stale-phrase lint secondary. Needs schema/event audit if metadata/event kind added. |
| F7 | Evidence scope, Q-060 item5 temp bundle, Q-019 cache fact, Q-060 all 15 items, local Lean pin, P0-00 title fixes | **ACCEPT** | Add CAS-root inside disposable WorkDir assertion; Q-060 item5 cites retained proof verify CAS/EvidenceDir; Q-019 check existing CI artifact; local pinned Lean means elan pin stays P1; P0-00 fixes launch title wording and lab wording; P0-06 checklist enumerates all 15 Q-060 items. |
| R-1..R-6 | Earlier reviewer clarifications (owner decisions machine bound, digest scope, split currentness, v20 freeze, reviewer bundle, VOID quarantine) | **ALREADY ACCEPTED in Rev3; reaffirmed** | Keep intact; F1 refines approval semantics; F2 adds step-0 evidence; F4/F5/F6/F7 refine criterion text. |
| Optional calibration / paired baseline / `sci closeout` command | Not required by audit 009 response | **OPTIONAL, NOT GATE** | Keep as owner-choice extras only. No hidden mandatory gate. |
| Live providers / parallel writes / novelty gate / rename / migration before signoff | Previously rejected in triage | **REJECT / KEEP DEFERRED** | Rev4 preserves §9 and deferred triggers. |

## Required Owner decisions (only those still needed before their triggers)

1. **Reviewer level:** cross-model with explicit “human expert absent” recording (recommended for narrow canary) vs waiting human expert vs hybrid.
2. **Source strategy for DEF-11:** check L-042 rights + permissive/OA alternative now; fallback owner-authored CC0 retains `literature_axis=UNKNOWN/self-authored`, not independent support.
3. **Schema only if step-0 shows v20 infeasible:** authorize one bounded v21 with all known deltas (and amend DEC-0023) vs strict v20 vs decide after step-0.
4. **Migration denominator (before migration, not now):** 20 valid + separate negative control (recommended) vs 20 including control.
5. **Calibration/paired benchmark:** defer (recommended) vs adopt now.

No reviewer or source selection is a reason to stop Main from starting P0-00/P0-01 script fixes once this Rev4 plan is committed. Live providers/PDF/OCR/Python/mutating MCP remain deferred.
