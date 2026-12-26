# Cycle-1 launch sign-off — Q-060 template (Rev4)

**Status:** template only; NOT a signed launch. Fill with real artifacts at the owner-approved main launch. Any missing mandatory item keeps `g-sci-graph-dod` open. This document is not itself independent review.

**Audited HEAD / code commit:** `TBD`  
**Schema version:** `20`  
**Frozen package:** `H_input = TBD`, `H_evidence = TBD`  
**Owner approval decisions:** `TBD`  
**Reviewer identity / independence level:** `TBD` (role_separated is not sufficient)

## Mandatory Q-060 checklist (15/15)

- [ ] **1. Audited HEAD and code commit.** Record full commit SHA and verify worktree clean; attach CI run ID.
- [ ] **2. Fresh green CI** on that code commit (or allowed verified-ancestor policy per Q-052); record workflow/run URL and conclusion.
- [ ] **3. Local `verify` and `verify-full` outputs.** Record command, exit code, test counts, real Lean export/replay/Mathlib results, and date.
- [ ] **4. Role matrix and no-system V1 negative tests.** Record `smoke-role-matrix.ps1`, `smoke-role-e2e.ps1`, system/`MZF_ACTOR=system`/missing-cabinet/wrong-role denials and no row/event on denial.
- [ ] **5. Zero-axiom fixture and actual canary Lean verification artifact.** Cite `math proof verify` retained CAS artifact SHA + EvidenceDir export; never cite a deleted `verify-full` temp bundle.
- [ ] **6. Exact Concept/Definition/assertion IDs, revisions and content hashes.** List all values from frozen `H_input` manifest.
- [ ] **7. Formalization review record with independence level.** Include mapping, assumptions/witness, reviewer, review level and limitations.
- [ ] **8. Local source / WorkVersion / rights record / document hash.** Include source path/retention, ownership/license evidence, document SHA, work version ID and independence classification.
- [ ] **9. Exact quote and locator verification record.** Include verbatim quote kind, line/char locator, verification ID, source hash and `recorded_semantic_verified` status.
- [ ] **10. Stance ID, target revision/hash, review level and currentness.** Include supports/refutes/other relation, decision delta and review status.
- [ ] **11. Negative tests.** Missing source, wrong source hash, wrong quote/locator, stale revision, expired/revoked rights, unauthorized actor/system, self-review attempt, prompt injection, failed/corrupted recovery/replay. State expected non-zero/stale/UNKNOWN and no unauthorized rows/events.
- [ ] **12. Pre- and post-canary backup / restore / rebuild / digest evidence.** Include backup paths, manifest/database SHA, graph digest triple parity, event rebuild integrity and CAS closure. Failed launch: quarantine failed DB+CAS as incident artifact before restore; VOID recorded; no SQL DELETE.
- [ ] **13. Periodic external audit feedback (if any) and unresolved limits.** Record external-model audit reports/feedback, triage/fixes/rejections and bundle hashes; audits are non-blocking course correction, not an acceptance gate. Role-separated review is not called independent expertise.
- [ ] **14. Main recorded sign-off.** Main records approval of this frozen package/scope (`decision:main-launch-approval` or closeout decision bound to package hash); no per-step owner permission gate; periodic audits remain optional feedback.
- [ ] **15. UNKNOWN / BLOCKED / DEFERRED items.** Explicit list (e.g. no live providers/PDF-OCR/Python/mutating MCP; owner-authored CC0 fallback literature axis UNKNOWN/self-authored; human expert absent if applicable) and statement that these do not invalidate the narrow canary or why they do.

## Resolution rule

- Every mandatory item must contain an exact artifact path/hash or decision reference that resolves.
- Any missing mandatory item → `g-sci-graph-dod` remains open.
- Any material source/formalization/artifact change after freeze invalidates prior approval/review; re-freeze and re-review before launch.
- A failed launch is preserved as an incident artifact (quarantine) before any restore; never silently heal or delete evidence.
