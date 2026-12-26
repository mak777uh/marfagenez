# Queue audit triage — three reviews of SCIENTIFIC-CONTOUR-CONTINUATION-QUEUE

**Date:** 2026-12-26  
**Artifact reviewed:** `spec/SCIENTIFIC-CONTOUR-CONTINUATION-QUEUE.md` at `4527067c2a6714584736a257749a8db1ff815f6e` (with the actual main goal DB, `GOAL-QUEUE.md`, `environment-manifest.json`, `cycle1-rehearsal.ps1`, and committed rehearsal JSON checked directly).  
**Binding rules used for triage:** [`DECISIONS.md`](../DECISIONS.md), [`spec/GRAPH-V1-MINIMAL-DOD.md`](../spec/GRAPH-V1-MINIMAL-DOD.md), [`audits/2026-12-26-external-audit-009-response.md`](2026-12-26-external-audit-009-response.md), and [`reports/2026-12-26-cycle1-rehearsal-staging.md`](../reports/2026-12-26-cycle1-rehearsal-staging.md).  
**Method:** each auditor claim is either verified from repository/DB/code evidence, accepted as a recommendation consistent with the binding decisions, deferred because it conflicts with an explicit deferred decision, or rejected as unsupported/unsafe. Audit prose is never treated as authority by itself.

## 1. Verdict by auditor

| Auditor | Identity in this triage | Overall verdict | Confidence | Reason |
|---|---|---|---|---|
| A | Long structured review starting “Нужна корректировка перед исполнением” (scores 8/10 etc.) | **Accept with corrections** | High | Most findings are concrete and independently verified; the main corrections are priority splitting and avoiding new mandatory process where audit 009 does not require it. |
| B | Short-form delta “Вердикт коротко” with findings A1–C3 and executable defects | **Accept as high-value delta** | High | Independently confirms concrete script/JSON/DAG defects; the core is excellent. Strong blinded-review/calibration, a new `sci closeout` command, and a pre/post benchmark are optional improvements, not all binding audit requirements. |
| C | Long pseudo-styled review “Анализ очереди…” with parallelization, live providers, new exit metrics and rename proposals | **Reject concrete prescriptions; retain only generic caution** | Low | Several concrete proposals directly contradict accepted audit decisions (Q-034 live providers deferred, Q-047 benchmark separate/not blocker, Q-046 migration after sign-off) or add unsupported gates. Its generic warning against endless process is valid as a scheduling caution only. |

No new architectural rewrite is accepted from any auditor. The accepted outcome is a **targeted correction of queue data, evidence packaging, and priority classification**, not another system expansion.

## 2. Findings verified directly in the repository / DB

These are facts, not opinions. They were checked on 2026-12-26:

1. **Main goal dependencies are inconsistent with the queue prose and DAG intent.**
   - `goal list` in main DB: `g-sci-graph-dod` has `deps_json: []`, priority 15;
   - `g-sci-main-launch` has `deps_json: ["g-sci-independent-review"]` only.
   - Queue prose says launch ends with closing `g-sci-graph-dod`, and says `g-sci-graph-dod` closes only after launch. That is a soft cycle in prose and an empty dependency edge in the DB.
   - Also `g-eval-coding-continuity` has `deps_json: []` while the queue describes a post-DoD operational gate.

2. **`cycle1-rehearsal.ps1` has concrete defects.**
   - `roots = @(..., 'run:' + $runId)` produced in committed JSON:
     `"math:rehearsal-theorem-zero", "math:rehearsal-definition", "sci:rehearsal-work-1", "run:", "r-cf90796d"`.
     The `run:` and run ID are split by PowerShell comma precedence; the intended typed ref is malformed.
   - `if ($health.v1_scientific_status.assertions_candidate_or_unadmitted -lt 0)` is vacuous: a count cannot be negative.
   - Default `-BackupDir` is a fixed historical backup (`20261226-audit009-recovery-drill`), not a fresh backup verified by age/hash/digest.
   - Script never measures main DB before/after; “main untouched” is asserted by code path/prose, not measured by digest.
   - Summary JSON lacks `head_commit`, executable SHA, schema version, toolchain, full manifest evidence and backup identity.
   - `event replay --check` output is parsed by regex instead of JSON.
   - Script has no negative branch (wrong source/hash/locator, revoked rights, unauthorized actor, prompt injection) and only proves the happy path.
   - `-Cleanup` removes `$work`, including the source file and CAS artifacts; committed summary `source_file` points to a deleted path (`Test-Path = False`) and contains hashes without bytes/artifacts.
   - `roots` cannot be resolved against retained evidence after cleanup.

3. **The rehearsal is an integration demonstration, not the final scientific canary.**
   - It uses `n + 0 = n`, a self-authored CC0 note written to support that theorem, and a `cmd.exe` `2+2=4` run. It proves plumbing and role/evidence mechanics, not independent literature support of a real mathematical claim.
   - The summary's `literature_axis=supported` is a fixture-state test, not evidence of independent real-world corroboration. This must be labelled synthetic/disposable and must not be used as final canary evidence.

4. **Outer Source provenance is incomplete for reproducible evidence.**
   - Official source is a temporary file under the staging directory and is deleted by cleanup.
   - ProviderSnapshot/WorkVersion typed binding is not implemented, while every passage creation currently requires a snapshot; the rehearsal creates an artificial `local-owner-authored` provider snapshot. Audit Q-024 makes binding optional only for a controlled local source **without** a provider snapshot; it must not become a fake provider snapshot without provenance.

5. **Committed provider/notice/decision/conflict P1 items remain as queue planned but incomplete.**
   - Actual code has basic V1 counts/conflict support/refute counts in `V1Observability`; full Q-048 fields (by kind, revoked acceptances, proof/invalid/missing artifact, MathEdge current/stale by relation/status, notices, passage structural-only/candidate/reviewed, rights unknown, freshness last refresh, both conflict sides) are not all present.
   - `sci conflicts` command and typed `before_ref`/`after_ref` (including `decision:` refs from Q-036) are not implemented; `ValidateDecisionDeltaV1` currently accepts optional strings without reference existence checks.

6. **Missing queue coverage confirmed.**
   - Q-060 closeout artifact (15 mandatory items) is not named in the queue.
   - Q-019 clean-cache launch proof run, Q-005 contract SHA-256 manifest, Q-055 docs-consistency gate, and the Q-058 full prompt-injection test matrix are not explicit queue tasks. A policy document and one Workbench quote fixture exist, but not the full metadata/audit/PDF/role/secret/exfiltration matrix.
   - Q-046 denominator (“20 valid + separate negative control” vs “20 including control”) remains an owner decision, not yet frozen.

7. **Environment manifest inconsistency confirmed.**
   - `environment-manifest.json` contains `toolchain.science = "CPython 3.14 x64"` and `science_profiles.core.required_by_kernel = true`, while local Win11 rehearsal/doctor says CPython 3.14 is not installed and not needed for the first math/literature canary.
   - This is a planning/known-limitations wording defect; fix manifest/profile description or implement Python worker only at its post-signoff trigger.

## 3. Disposition matrix

Verdicts: **ACCEPT** = adopt as queue/evidence fix; **ACCEPT PARTIAL** = core valid, scope narrowed; **DEFER** = valid only after a gate; **REJECT** = conflicts with binding decision or unsupported; **OPTIONAL** = useful but not mandatory.

| ID | Claim / proposal | Source | Verdict | Rule / evidence and required action |
|---|---|---|---|---|
| T-01 | Add edge `g-sci-main-launch → g-sci-graph-dod` in actual DB; make graph-dod wait for launch | A, B | **ACCEPT — P0 queue fix** | Verified `g-sci-graph-dod.deps_json=[]`. Add explicit dependency edit/update support or controlled Workbench operation; write test/linter that a gate in prose is also in DB. Do not use direct SQL as an unaudited workaround. |
| T-02 | Remove “g-sci-graph-dod closed” from `g-sci-main-launch` exit condition; order launch done → DoD done; avoid cycle | B | **ACCEPT — P0** | Acyclic order: independent-review → launch → DoD sign-off. |
| T-03 | `g-eval-coding-continuity` should not depend on DoD/launch and is not a scientific blocker | A, B | **ACCEPT — documentation/DB clarity** | Q-047: separate evaluation, not canary blocker. Actual deps `[]`; update queue wording to “separate evaluation; schedule by owner; no DoD gate”. Do not add dependency to main-launch. |
| T-04 | Add dependency `g-eval-coding-continuity → g-sci-main-launch` | C | **REJECT** | Directly contradicts Q-047 and independent evaluation goal; would delay benchmark unnecessarily. |
| T-05 | Rehearsal `roots` PowerShell comma bug | B | **ACCEPT — P0 evidence script** | Verified committed JSON split `"run:"` and `"r-cf90796d"`. Fix parentheses; add JSON-schema/ref resolver test. |
| T-06 | Vacuous `assertions_candidate_or_unadmitted -lt 0` check | B | **ACCEPT — P0** | Replace with exact expected counts/whole `v1_counts` manifest. |
| T-07 | Fixed old `BackupDir` default; require fresh backup + record digest | A, B | **ACCEPT — P0 official evidence** | Make fresh backup/age/hash/digest explicit; record backup identity. Current rehearsal remains demo only. |
| T-08 | Measure main DB digest before/after; don't assert untouched in prose | B | **ACCEPT — P0** | Capture `graph digest` and V1 counts before/after; assert equality; include in summary. |
| T-09 | Emit durable evidence pack (CAS blobs, events, canonical rows, manifest, commit/exe/schema/toolchain) and preserve allowed source bytes | A, B | **ACCEPT — P0/P1 evidence** | Q-060 exact artifacts and Task H reproducibility. For owner-authored CC0 include source bytes in evidence artifact/CAS; for third-party respect rights (no full text without permission), store controlled path/URL/metadata/hash/locator. Do not delete evidence with staging. |
| T-10 | No negative branch in official canary evidence | A, B | **ACCEPT — P0** | Add wrong hash/locator, revoked rights→stale, wrong role/system, prompt-injection fixture; assert no unauthorized rows/events and expected stale/UNKNOWN. Negative tests staged only. |
| T-11 | Prompt-injection full test matrix missing | A, B, C related | **ACCEPT PARTIAL — P0 test** | Q-058 requires source/metadata/PDF/audit fixtures not executing role/secret/acceptance actions. Current policy+one quote fixture is baseline only; add markdown/JSON/source tests and document agent-boundary procedure. No automatic sanitizer claim. |
| T-12 | ProviderSnapshot→WorkVersion binding / local-source path | A, B | **ACCEPT PARTIAL — P1/conditional P0** | Q-024 explicitly conditional. Either (a) enforce typed snapshot binding before using provider snapshots, or (b) add an explicit local source artifact path that does not masquerade as a provider snapshot while preserving immutable identity, hash, rights and provenance. Do not simply drop provenance. Plan needs one chosen design before official canary. |
| T-13 | Source file deleted by cleanup; durable source path | A, B | **ACCEPT — P0 evidence** | Keep allowed source in documented owner-controlled durable path/evidence pack; test missing-file → UNKNOWN, changed hash fails; no copyrighted text in CAS without rights. |
| T-14 | Independent review needs explicit independence level + frozen/blinded package | A, B | **ACCEPT PARTIAL — P0 protocol, optional calibration** | Q-007/Q-043/Q-060 require explicit level and exact artifacts. Blinded bundle/rubric/planted-defect calibration is a good improvement but not explicitly mandatory in audit 009 response; do not turn it into unapproved mandatory gate without owner decision. At minimum freeze artifact hashes, record reviewer inputs/level, and state limitations. |
| T-15 | Q-060 closeout checklist artifact (15/15) missing | B | **ACCEPT — P0 before sign-off** | Add `reports/...cycle1-launch-signoff.md` with every item, exact links/hashes; any missing item keeps DoD open. A new `sci closeout` command is OPTIONAL implementation detail, not required if checked artifact + decision exist. |
| T-16 | Schema v21 digest/rebuild table-list checklist missing | B | **ACCEPT — mandatory when v21 is implemented** | If v21 adds binding table, include in `GRAPH-V1-MINIMAL-DOD §2` table list, digest, event rebuild, migration fixture v20→v21, negative control “missing table from list must fail parity”. No v21 yet, so not a current code defect. |
| T-17 | Q-019 clean-cache launch proof run; Q-005 contract manifest; Q-055 docs consistency gate | B | **ACCEPT — add explicit tasks; defer where audit says P1** | Q-019 P1, P0 if existing evidence is cache-only; Q-005 P1; Q-055 docs gate P1. Add to queue, avoid treating as all P0 blockers unless canary evidence depends on them. |
| T-18 | Q-046 20-claim denominator ambiguity | B | **ACCEPT — owner decision before migration** | Audit Q-046 permits 20 valid + separate negative control only if documented before selection. Freeze denominator/selection manifest before running migration; do not change after seeing results. |
| T-19 | `environment-manifest.json` Python contradiction | A | **ACCEPT — P1 clarity** | Correct manifest/profile wording: Python 3.14 optional/later worker, not `required_by_kernel`; keep CPython installation behind post-signoff trigger. |
| T-20 | Split `g-sci-p1-hardening` into P0/P1; actor matrix P0, elan pin P1, general waiver/pin refresh P1, minimal canary currentness P0 | A | **ACCEPT — priority correction** | Audit Task A P0 is authorization/no-system; Q-053 pin P1; Q-015/waiver refresh P1; minimal currentness needed for canary evidence. Keep P1 backlog visible, do not let CI supply-chain work block canary without evidence it is required for Lean verification. |
| T-21 | Q-036 typed decision_delta should include `decision:` and only validate `before_ref`/`after_ref` when present | A | **ACCEPT — P1 correction** | Align schema/tests with Q-036; do not silently omit `decision:` or force optional fields. `sci conflicts` should show accepted MathEdge `contradicts`/`refutes` plus supports/refutes stances with candidate/accepted/stale states; never auto-resolve. Full conflict command may be P1 after minimal visibility. |
| T-22 | Clean up `sci_work` notices/test typed source-ref later | A | **ACCEPT PARTIAL — P1** | Required only when retraction/erratum/correction/withdrawal is used; canary may include revocation negative test but not full notice ecosystem. Keep typed ref test before production notices. |
| T-23 | B's T0: start external reviewer/source search in parallel now | A, B | **ACCEPT scheduling recommendation** | No code work needed; owner can identify reviewer and approve rights-cleared source in parallel with Gate 1. Does not change canary fact/evidence requirements. |
| T-24 | Schema-first ordering: 1.2 v21 design before 1.1/1.3 shared-file edits; 1.4 last integration | B | **ACCEPT as execution order** | Single Main agent + shared `GraphV1.cs`/`Program.cs`; avoid parallel write conflicts and repeat v21 migrations. Parallelize only independent investigation/tests, not conflicting code edits. |
| T-25 | C: parallel 1.1–1.4 implementation | C | **REJECT as blanket instruction; ACCEPT only non-overlapping work** | Shared files and schema migration; audit method says one task per branch. Parallel read-only analysis / role-matrix test drafting is fine; concurrent writes are not. |
| T-26 | C: allow live OpenAlex/Europe PMC read-only in Gate 2 | C | **REJECT for Cycle 1** | Q-034 explicitly defers live providers; no keys/rate limits/rights/raw policy; use approved local/rights-cleared source. Revisit only after DoD sign-off and explicit owner/legal policy. |
| T-27 | C: add “unexpected scientific finding” as Gate 2 exit criterion | C | **REJECT as mandatory gate; optional observation** | First canary is a narrow correctness/safety test; pre-registering novelty as exit condition is unverifiable and could encourage post hoc storytelling. Canary report may record observations/limitations; not a blocker. |
| T-28 | C: run dry-run migration in parallel with Gate 1 / rename graph-dod | C | **REJECT / DEFER** | Q-046 migration waits for canary sign-off; owner may freeze selection/denominator offline, but no migration implementation/execution in Gate 1. Goal IDs are referenced in DB/docs; do not rename IDs; add dependency/closeout instead. |
| T-29 | C: “deferred 8 capabilities are critical scientific debt”, allow one live expansion now | C | **REJECT framing; keep DEFERRED** | Audit Q-034/Q-038–Q-042 explicitly defer providers/PDF/OCR/Python/MCP/concurrency. Need not prove more than first canary; no scope creep. |
| T-30 | C: every code change runs mini-canary on 5 claims | C | **REJECT mandatory; targeted regression tests suffice** | Existing fast verify/role/stress/CI plus targeted new tests already cover changes; full micro-canary on every commit adds cost without audit requirement. Canary only at designated gates. |
| T-31 | B: pre/post benchmark baseline before/after Gate 1 | B | **OPTIONAL outside current audit requirement** | Q-047 says benchmark separate/not canary blocker; if owner wants paired measurement, prereg/fixture must stay unchanged and sealed; do not block canary or change threshold after results. |
| T-32 | B: calibration/blinded reviewer rubric with planted defects | B | **OPTIONAL/ACCEPT as reviewer-quality improvement** | Core independence/level/scope is P0; planted-defect calibration is useful quality control for external review, but audit 009 response does not make it a mandatory scientific gate. If adopted, pre-register rubric and report recall; don't let it replace semantic review. |
| T-33 | B: `sci closeout` command | B | **OPTIONAL implementation; artifact mandatory** | Q-060 requires recorded artifact; does not explicitly require a CLI command. A checked markdown/JSON report linked to `decision:<id>` satisfies; command can be added later if automation needed. |
| T-34 | B: closeout/owner sign-off & no SQL DELETE; preserve history | A, B | **ACCEPT — already compatible** | Keep backup/restore/discard staging rule; no in-place row deletion; record pre/post backup and digest. |
| T-35 | C: blind/renamed goal / “feedbacks look like waterfall” generic critique | C | **REJECT/ignore as vague; note caution** | Keep gate discipline for first canary; add only targeted feedback tests from real failures. No evidence that additional process rewrite helps; avoid audit-of-audit infinite loop. |

## 4. Net accepted changes to make before execution

These are the substantive edits to the queue and artifacts supported by the triage; implementation should follow once this triage is accepted:

### 4.1 Queue / DB (P0 small, no new scientific expansion)
1. Add DB dependency `g-sci-graph-dod → g-sci-main-launch` (acyclic); provide safe Workbench goal-dependency update mechanism or controlled migration, with test; update `GOAL-QUEUE.md`/`SYSTEM-BRIEF.md`.
2. Rewrite `g-sci-main-launch` exit condition to end with DoD sign-off after launch; remove circular wording.
3. Change `g-eval-coding-continuity` in plan/DB to an independent evaluation; remove the misleading post-DoD gate; record optional pre/post baseline as owner choice only.
4. Split `g-sci-p1-hardening` into P0 canary blockers (actor matrix/no-system, minimal currentness, prompt-injection tests, evidence cleanup, rehearsal fixes) and P1 backlog (broad waiver/pin refresh, full snapshot binding/local-source design, typed decision refs/conflicts, notice source-refs, elan pin, Q-005/Q-019/Q-055/Q-060 automation where optional). Keep P1 goals visible; do not block canary without a specific dependency.
5. Add explicit closeout artifact Q-060 (15/15) to Gate 2/launch; add owner decision for 20-claim denominator/selection (before migration, not now).
6. Fix manifest Python wording (`required_by_kernel` false for first canary / optional profile).

### 4.2 Rehearsal/evidence script fixes (P0 before treating as official evidence)
- Fix `roots` parentheses and assert every root resolves to a retained object/artifact.
- Replace vacuous count assertion with exact expected `v1_counts` and axes assertions.
- Require fresh backup identity/digest or make `-BackupDir` mandatory; measure main digest before/after.
- Summary schema fields: audited commit, executable SHA-256, schema version, toolchain, manifest hashes, backup SHA/digest, timestamp, all IDs/hashes; parse `event replay --check` as JSON.
- Preserve allowed source bytes/evidence artifacts in durable `EvidenceDir` (owner-authored CC0 can be kept as artifact; third-party full text only with rights; otherwise metadata + controlled path/hash/locator).
- Add negative branch and prompt-injection fixtures; verify expected non-zero/stale/UNKNOWN and absence of unauthorized rows/events.
- Keep synthetic rehearsal explicitly labelled as an integration demo; create separate official canary evidence from a real/rights-cleared source and frozen package.

### 4.3 Gate 2/launch additions
- Independent review records exact input bundle hashes, reviewer model/session/human identity, independence level, limitations; any material object change invalidates review.
- Add Q-060 closeout report with all 15 checklist items and resolvable refs; no missing item = DoD remains open.
- If schema v21 is introduced: design all schema deltas first, update minimal DoD table list/digest/rebuild/fixture/smoke tests; verify negative control excludes new table fails parity.
- Add clean-cache launch proof run (Q-019), contract bundle SHA manifest (Q-005) and docs-consistency gate (Q-055) at their audit-defined P1/pre-closeout gates; record clean/incremental cache policy in run manifest.
- Add Q-058 full prompt-injection fixture matrix before canary; preserve suspicious source as data, never execute it.

## 5. Decisions still needed from owner (not invented by implementation)

1. **Official canary source and object IDs**: approve exact source rights/ownership and canary object set; DEF-11 is recommended by audit Q-044 if current statement/mapping check passes. Staging self-authored note is not a substitute for a real canary.
2. **Independent review level**: cross-model with calibrated protocol versus human expert; either must be honestly recorded; human expert not available is a limitation, not silently upgraded.
3. **20-claim denominator**: 20 valid claims + separate negative control (recommended as audit Q-046 permits) or 20 including control; freeze before migration, not now.
4. **Optional benchmark baseline**: schedule separate benchmark after sign-off; pre/post comparison only if owner wants paired measurement and prereg remains unchanged.
5. **Provider/PDF/OCR/Python/live MCP**: keep deferred until post-signoff trigger plus owner/legal/API approval.

## 6. Final triage verdict

- **Auditor A:** accepted in majority; its “need correction before execution” verdict is correct. The correction is mainly priority separation, not a new architecture.
- **Auditor B:** accepted as the best concrete defect finder; its verified rehearsal/evidence/DAG defects should be fixed before any official canary evidence. Its extra blinded-calibration, closeout CLI, and paired-benchmark ideas are optional beyond binding audit decisions.
- **Auditor C:** concrete recommendations are largely rejected because they contradict accepted decisions and add unsupported scope; only the generic warning not to let process become a substitute for scientific evidence is retained as a management note.

**Net result:** the existing queue architecture remains valid, but it must be corrected before execution according to the accepted items above. No live provider/PDF/OCR/Python/mutating MCP expansion is authorized by this triage, and `g-sci-graph-dod` remains open and main DB V1 tables remain empty.
