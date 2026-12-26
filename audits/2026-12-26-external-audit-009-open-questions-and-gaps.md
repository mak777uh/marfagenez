# External audit 009 — comprehensive open questions, gaps and risk brief

**Date:** 2026-12-26  
**Repository:** `mak777uh/marfagenez` (active root; `marfagenez1/` remains immutable historical archive)  
**Reference code commit:** `0fd823489c97d2eb78c4b23a4c69d3d3283edb70` (this brief is added in the next commit)  
**Purpose:** collect in one place every question that is still unclear, every remaining gap, the surrounding implementation context, and the decisions that the owner/external auditor should help resolve before the first real scientific cycle is declared launched.

This file supplements, and does not replace:

- [Audit 008 brief](https://github.com/mak777uh/marfagenez/blob/d1db83c7d9fa3acdc2e7cb3ed64ea2b9d564ca4e/audits/2026-12-26-external-audit-008-graph-dod-brief.md)
- [Audit 008 response](https://github.com/mak777uh/marfagenez/blob/master/audits/2026-12-26-external-audit-008-response.md)
- [DEC-0023](https://github.com/mak777uh/marfagenez/blob/master/DECISIONS.md)
- [GRAPH-V1-MINIMAL-DOD](https://github.com/mak777uh/marfagenez/blob/master/spec/GRAPH-V1-MINIMAL-DOD.md)

## 1. Current verified state (what is established, what is not)

### Engineering evidence observed on 2026-12-26

- Final code/CI evidence:
  - commit `82818d44f64dcf6ba4a5fe722cdc656bd5ee7f52` — schema v20 and hardening;
  - commit `67b12e37a0912ee5c06b51f2118368c0ebb2afe1` — canonical LF/NFC source hashing for CI/local parity;
  - commit `0fa3018e5b7f28901ca7518a041c62afffe9c014` — removed accidental verifier temp file;
  - commit `0fd823489c97d2eb78c4b23a4c69d3d3283edb70` — final docs/manifest state.
- Live GitHub Actions:
  - run [51920809809](https://github.com/mak777uh/marfagenez/actions/runs/51920809809) on `0fa3018e5` — **success** (Lean export, replay and Windows native contract);
  - run [51923362430](https://github.com/mak777uh/marfagenez/actions/runs/51923362430) on `0fd823489` — **success**.
- Local host (Windows 11 x64):
  - `run.ps1 verify`: exit 0 — **289 Workbench + 60 role + 85 stress = 434 PASS**; broker 238, MCP gateway 15, ACP 111 assertions PASS;
  - `run.ps1 verify-full`: exit 0 — fast verify + real Lean def11 export/replay + Mathlib pilot F-018, F-013, BirthDeath, F-018-refute, F-013-refute, BirthDeath-median, BirthDeath-pstar;
  - `smoke-role-matrix.ps1`: 37 PASS; `smoke-role-e2e.ps1`: 68 PASS; `smoke-task-continuity.ps1`: PASS; cold-start 6/6;
  - `doctor`: exit 0 with one deliberate warning — CPython 3.14 is not active on this host (the `python` command is a Store stub); no active Python worker exists yet.
- Main DB:
  - schema **v20**; health `warn` only because `g-sci-mathgraph-migrate` and `g-sci-stance-rights` honestly wait for `g-sci-graph-dod`;
  - four open goals: `g-sci-graph-dod`, `g-sci-mathgraph-migrate`, `g-sci-stance-rights`, `g-eval-coding-continuity`;
  - **V1 scientific tables are still empty; no scientific claim/source/stance/acceptance exists in the main DB**;
  - backups: raw pre-v20 copy `C:/MarfagenezData/backups/20261226-before-v20-raw`; post-v20 Workbench backup `C:/MarfagenezData/backups/20261226-after-v20-hardening` (schema 20, 0 artifacts).
- `environment-manifest.json` confirmed CI snapshot currently points to `0fa3018e5` / run `51920809809`; the final docs commit `0fd823489` is newer and covered by run `51923362430`. The manifest gate checks snapshot is an ancestor of HEAD and explicitly reports that HEAD may be ahead; see O-54.

### What is implemented and tested after audit 008

1. **Schema v20**: `created_by` on passages/stances; stance target revision/hash; rights `revoked_at`/`revoke_rationale`; `sci_work_update_v1`; `math_edge_v1`; active acceptance unique index. `event rebuild`/`graph digest` share the table list.
2. **Math hardening**:
   - `math proof add --status checked` rejected; only real `math proof verify` sets `checked`;
   - source path must match module, declaration short name must occur in source; zero-axiom proofs allowed; multi-line `#print axioms` parsed; live approved/current waiver checked at acceptance; fail-closed expiry parser;
   - assertion context typed (`scope` required; axiom/assumption need `justification` + `non_vacuity_witness`; optional `assumptions` must reference existing assertions);
   - canonical semantic hash (NFC/LF, sorted JSON, no `legacy_provenance`/IDs/timestamps);
   - acceptance matrix: definition requires Concept link; theorem/lemma/proposition/corollary/bound require strict Lean proof + verification artifact + approved compatible formalization; counterexample also requires accepted `refutes` edge; axiom/assumption admitted as assumption only; conjecture/hypothesis/observation rejected; duplicate active acceptance rejected;
   - revision revokes assertion and proof acceptances and stales dependent stances;
   - `math edge add|accept|list`: `defines`, `depends_on` (DAG), `qualifies`, `refutes`, `contradicts`; Candidate→Accepted requires Main + different creator.
3. **SciGraph hardening**:
   - stance target-kind only `assertion`; no V0 `claim`/math bypass; target definition/axiom rejected; target revision/hash stored and checked at review/freshness;
   - strict canonical `decision_delta` (supports/refutes require non-`none` kind + non-empty explanation);
   - `created_by` stored on passages/stances; reviewer must differ from creator; passage/stance review requires legal status and current verification/rights/target;
   - `sci passage verify`: literature role; case-sensitive verbatim matching; LF/NFC line, line_start/line_end, char_start/char_end locators; `--record false` does not record; translation cannot be recorded as verbatim-verified; page-only locator is still only structural diagnostic (see O-25);
   - `sci rights revoke` preserves original expiry, sets `revoked_at`, and atomically stales dependent passages/stances; `sci freshness refresh` checks each stance's own verification rights;
   - `sci work notice add` records retraction/erratum/correction/withdrawal and stales linked passages/stances;
   - provider `--store-raw` parses booleans and checks revoked/expiry/content type;
   - `WorkResultRefs` supports decision/formalization/stance/edge; verification CAS SHA check.
4. **CI/infrastructure**: `fetch-depth: 0` all checkouts; explicit shallow-clone error in manifest gate; canonical LF/NFC source hashing in ProofVerifier/ArtifactReplay and helper `scripts/canonical-file-hash.ps1`; `DEC-0023` + `GRAPH-V1-MINIMAL-DOD.md`; V1 specs demoted to design baseline/partially implemented.
5. **Docs**: audit 008 response, local Win11 rehearsal, main goals/queue regenerated, final CI/local evidence recorded.

### What is explicitly NOT yet done

No real Cycle-1 canary or independent semantic audit has been run. The goal `g-sci-graph-dod` is **open**. The remaining questions below are deliberately not silently resolved by us because they affect scientific semantics, authority, or launch acceptance.

## 2. Open questions (Q-001 … Q-060)

Each question has an ID for concise audit answers. If an item is a design choice, please state the recommended option and the minimum executable acceptance test.

### A. Authority, scope and launch contract

- **Q-001. What exact artifact set closes `g-sci-graph-dod`?** Current proposal in `GRAPH-V1-MINIMAL-DOD.md`: DEC-0023 + minimal DoD + schema v20 migration fixture + negative tests + clean-DB replay + `verify`/`verify-full` + green CI + real canary + independent semantic audit. Is every item mandatory? Should the goal close in two steps (v20 code contract first, canary second) or only once?
- **Q-002. Are `MATHGRAPH-V1.md` / `PUBLICATION-EVIDENCE-GRAPH-V1.md` now correctly classified?** We demoted them to design baseline / freeze-candidate / partially implemented. Is any part of those documents still intended as binding authority if it is not in `GRAPH-V1-MINIMAL-DOD.md`?
- **Q-003. What is the rule for V0 commands in the first-cycle runbook?** V0 tables/commands still work for legacy fixture tests, and some tests use `math add`/`lit` V0. Should V0 mutations be hard-disabled outside an explicit fixture flag (`--legacy-v0` / env) before launch? Which existing tests/scripts may keep V0 writes?
- **Q-004. Should `--system` be forbidden on all V1 scientific mutations?** Audit 008 requested it; current shared `RequireRoleActor` still lets `MZF_ACTOR=system` through for legacy test compatibility. Proposal: keep system only for bootstrap/rebuild/fixture import; move Workbench tests to explicit cabinet actors and reject system on V1 writes; estimate migration cost and any legitimate non-fixture uses.
- **Q-005. What is the minimum authoritative record of the frozen contract?** Is `DECISIONS.md` + `GRAPH-V1-MINIMAL-DOD.md` + git commit enough, or do you require a signed/digested artifact in CAS (`artifact put` of the DoD bundle) and a `decision:<id>` DB row? See `WorkResultRefs` support.
- **Q-006. What does "научный контур запущен" mean for the owner?** Current proposal: Stage 1 schema/negative tests/CI; Stage 2 real canary + backup-restore-rebuild + independent semantic audit; Stage 3 only then 20-claim migration/live providers/PDF/Python lab. Confirm or narrow.
- **Q-007. Who is the independent semantic reviewer?** We have no independent human/mathematical reviewer role in the system; Main review is structural/role separation. What independent check is required before canary sign-off, and can an external auditor/AI review count for the first gate without overstating it?

### B. MathGraph semantics and implementation gaps

- **Q-008. Is `conjecture|hypothesis|observation` being rejected by `math accept` correct?** Current implementation keeps them candidate/open; audit 008's final table said NO admission, while earlier discussion suggested accepted open hypotheses might be useful. Should there be a separate `admitted_open`/hypothesis record type, or remain candidate + WorkItem/evidence until Lean proof?
- **Q-009. Counterexample semantics.** We did not add `proof_link='refutes'`/`mapping_kind='refutes'` via table rebuild; instead a counterexample assertion needs a strict Lean proof of the counterexample assertion + approved formalization (`proves`/`proves_under_assumptions`) + accepted `math_edge_v1(rel='refutes')`. Is that scientifically sufficient, or must proof link itself carry `refutes`? What must be checked about the refuted target revision?
- **Q-010. Formalization compatibility.** We enforce proof_link `proves`↔mapping_kind `proves`, and `proves_under_assumptions`↔`proves_under_assumptions`; are there legitimate cases where `proves_under_assumptions` proof + `proves` mapping or vice versa should be allowed? How should `assumptions_json` be structurally validated against the Lean proof's actual assumptions?
- **Q-011. Axiom/assumption witness meaning.** Current `non_vacuity_witness` is only a non-empty string/object; it is not a checked artifact. Should the first DoD require a typed witness reference/artifact or is this intentionally a human/Main-reviewed declaration? How should assumption dependencies surface in the minimal `math v1` view?
- **Q-012. Minimal relation set.** `math_edge_v1` currently supports only `defines|depends_on|qualifies|refutes|contradicts`. Are `equivalent_to`, `supersedes`, `generalizes/specializes`, `implies` required before first canary, or can they stay deferred? How should `defines` relate to the existing `math_definition_v1` link (we currently maintain both; which is canonical)?
- **Q-013. Edge provenance/acceptance.** `math edge add` accepts optional `--provenance JSON` defaulting `{}`; acceptance requires Main + rationale + different creator, and validates source/target types/cycle. Is that sufficient "accepted-only-with-provenance", or must accepted edges require non-empty structured provenance/evidence-refs?
- **Q-014. Missing V1 query/views contract.** We only implemented `math edge add|accept|list`; we did not yet add computed SQL views/commands for `depends`, `impact`, `gaps`, `conflicts`, `validate`, active-vs-revoked acceptance presentation, or target/stale flags in `math v1 list|show`. Which exact views are mandatory for the first cycle, and what should their JSON contracts be?
- **Q-015. Acceptance state after waiver/pin invalidation.** Revoking a waiver or changing Lean/Mathlib pins currently blocks new `math accept`, but does not automatically mark already accepted assertions/proofs as stale in a view or health/brief. Should acceptance auto-become stale/suspended, or remain accepted with an explicit `stale_flags[]` that blocks usage? What command must recompute it?
- **Q-016. Acceptance revocation command.** Revision revokes acceptances; we did not add a standalone `math revoke <acceptance-id>`. Is an explicit Main-only revoke command required for the first DoD (and with what audit event)?
- **Q-017. `math formalization review` and waiver/proof provenance.** We enforce reviewer != creator and Main-only; should a formalization review require the verifier's public key/signature or an artifact binding beyond current actor/DB/event? Is formalization's `assumptions_json` free JSON acceptable for Cycle 1?
- **Q-018. Lean source hash and manifest hash hygiene.** Lean sources now use canonical LF/NFC hash; `lake-manifest.json` still uses raw-byte hash (pilot manifests are locally CRLF while `.gitattributes` pins LF for new checkouts). Is raw manifest hash acceptable, or must manifest hash also be canonicalized and recorded with both raw/canonical?
- **Q-019. Lean build/cache freshness.** `verify-proof-checker` runs `lake build`/leanchecker, but does not force clean cache or record a `lake clean`/cache provenance field. Do we require a clean-build/fresh cache policy for canary acceptance? How should replay artifact prove kernel check was not served from untrusted cache?
- **Q-020. Zero-axiom test coverage.** Code now permits empty axiom sets; Workbench unit tests include validity paths, but we did not add a real zero-axiom constructive Lean project to `verify-proof-checker.ps1`. Should this be a mandatory canary fixture before closing DoD?
- **Q-021. `math assertion` context schema version/extension.** Context is validated at write/acceptance, canonical JSON stored, but there is no declared JSON Schema file/discoverable `schema` field beyond semantic envelope. Do we freeze a JSON Schema artifact and add forward-compatible unknown-field policy? What about duplicate definitions/concepts mapping?
- **Q-022. Concept acceptance and definition lifecycle.** `math accept concept` currently allows Main acceptance with rationale (no deeper checks); definitions require Concept link at acceptance. Should Concept acceptance require something, and how should superseding definitions/concepts be represented before deferred `supersedes` relation exists?
- **Q-023. Math impact/conflict interpretation.** `math_edge_v1` conflict/impact views are absent; there is also V0 `graph lineage/impact/conflicts` using `object_link` and V0 `math_edge`. Should V1 conflict/impact be independent of V0 and what exact closure rules (accepted vs candidate edges, qualifications, assumptions) apply?

### C. Publication / Evidence Graph questions and gaps

- **Q-024. ProviderSnapshot ↔ WorkVersion binding.** Current `sci_provider_snapshot_v1` has no typed `work_id/version_id` link; passage add only checks snapshot id exists. Should we add a snapshot binding table (snapshot↔work/version/provider id), or make `sci version add --snapshot` mandatory? What should happen to a passage if its snapshot later belongs to another work/version?
- **Q-025. Verified locator scope.** Cycle 1 restricts semantic locator verification to local UTF-8/LF text `line`/`line_start`/`line_end`/`char_start`/`char_end`; page/PDF/OCR/translation remain deferred/unverified. Is this acceptable for the first canary? Should `sci passage verify` return a distinct non-zero or `UNKNOWN` status when `--source-file` is absent/page-only, instead of `ok:true` structural diagnostic?
- **Q-026. Normalization semantics.** We normalize LF/NFC and compare verbatim case-sensitively; for `ocr`/`translation` currently case-insensitive substring in some legacy path/diagnostic and `--record` rejects translation. What exact normalization/quote-kind rules should be frozen (NFC vs NFKC, whitespace trimming, Unicode punctuation, OCR confidence, char_start UTF-16 vs UTF-32)? Need a JSON contract for `details_json`.
- **Q-027. Local source storage/reproducibility.** `sci passage verify --record` hashes the local source file and stores quote metadata, but the full source text is not in CAS (DEC-0021 restricts storing it). Where is the controlled source file path/content kept for later replay? Is `rights.source` + document_sha256 + audit record sufficient, or must an owner-owned/permissive source be archived in CAS? How is a later missing source handled?
- **Q-028. Rights lifecycle.** `sci rights revoke` now preserves expiry and immediatelly stales dependent verified passages/stances; time-based expiry is handled by `sci freshness refresh`. Should expiry/revoke also trigger a background/event-driven stale immediately without an explicit refresh? Should accepted assertions referencing that passage be surfaced as `literature_axis=stale` even though Lean proof stays valid?
- **Q-029. `sci freshness refresh` semantics for candidate and stale records.** It currently stales verified passages/stances; target revision revision marks candidate/verified stances stale; passage review allows candidate/stale→verified with new verification; stance review allows candidate/stale→verified but requires stored target revision/hash to still equal current assertion. What is the intended flow for re-verifying stale stance after target revision (new stance record? new revision field?), and should candidate passages/stances be marked stale on rights expiry/retraction?
- **Q-030. `sci stance review` independence in single-agent mode.** We store `created_by` and reject reviewer == creator; Main review of a literature-cabinet creation is structurally independent. Is this enough to label `verified` for Cycle 1, given the same underlying agent may control both cabinets? What exact wording must UI/JSON use to avoid claiming independent human expertise?
- **Q-031. Target object kind restrictions.** We restrict stance target to `assertion` and reject `definition`/`axiom`; allow theorem/lemma/etc. Should empirical observations/hypotheses be targeted if `math accept` rejects them as admitted claims? How are empirical claims stored (in SciGraph as Work/Passage/Stance target? new table?) before a lab evidence can target them?
- **Q-032. Work notice completeness/validation.** `sci work notice add` requires Main + source-ref text + rationale, inserts `sci_work_update_v1`, logs event, stales linked passages/stances. Does source-ref need to reference an actual CAS artifact/snapshot? Must Work lifecycle change (retracted/withdrawn) or be computed view? How do withdrawal vs retraction differ for status and stale?
- **Q-033. Citation vs stance and contradictions.** `sci citation` remains separate; conflict view in `sci show`/CLI is incomplete (we did not add `sci conflicts` command or full both-sides display guarantee). What minimum conflicting-stances view is required before first canary, and must opposing `supports`+`refutes` stances on the same target revision be preserved visibly in health/context bundle?
- **Q-034. Provider capture policy.** `sci provider fetch` supports fixture/local file and live; `--store-raw` now requires recorded rights with content_type metadata/full_text/pdf, non-revoked/non-expired, but CAS write still occurs before the DB transaction (possible orphan on insert failure). Is provider capture part of Cycle 1 at all? If yes, which provider(s), URL/metadata policy, rate limits, retry/backoff, raw response retention/license and atomic CAS cleanup are required? (Audit 008 suggested deferring live providers.)
- **Q-035. Actor matrix for SciGraph.** We know `sci rights add/revoke`, passage/stance review and notice are Main-only; passage/stance/work/version/passage add require literature/main; `sci passage verify` now requires literature/main; `sci provider fetch`/some read paths role policy still needs a full matrix and tests. What exact role/capability table should be frozen (especially `sci provider fetch`, `sci freshness refresh`, verify, review, notice, import/migration)?
- **Q-036. `decision_delta` contract details.** Current strict validator requires object with kind + non-empty explanation; `supports/refutes` forbid `none`; optional `before_ref`/`after_ref` must be strings but are not validated as typed refs. Should `before_ref`/`after_ref` resolve to assertions/passages/decisions/artifacts? Should `uses/defines/mentions` allow `none` only with explanation? What is the final enum/storage schema?
- **Q-037. Rights record provenance.** Rights has `approved_by`/`approved_at`/`scope`/license/permission/ownership, `work_version_id`/`document_sha256`, now `revoked_at`/`revoke_rationale`; no `created_by` separate from approved_by; no license artifact/evidence field. Is more provenance needed for first canary (e.g. license snapshot/URL, approver cabinet id, permission evidence ref)? How do rights relate to main owner vs cabinet main?

### D. Actor/capability, MCP, Python and lab

- **Q-038. CLI-first assumption.** Agent execution is CLI-first (`mzf`/PowerShell) with read-only MCP optional; mutating MCP parity/live DSH restart is deferred. Is this acceptable as the launch interface, and what minimal read-only MCP exposure must exist for the first cycle? Do we need a mutating MCP smoke before the first canary or only after?
- **Q-039. CPython 3.14 installation/worker.** Not installed on host; no Python worker exists. Confirm install pinned CPython 3.14 x64 before any Python-lab task; what exact worker entry, dependency pins, and `environment-manifest` fields are required for the first Python experiment? Is a pure Lean/literature canary allowed without Python?
- **Q-040. LabRunner trust boundary.** `LabRunner` is a trusted local runner (Windows Job Object kill-on-close, cleared/whitelisted env, validated env/seeds, input hashes pre/post, bounded output, timeout); not an OS sandbox. What commands are allowed for Cycle 1, who approves them, which resource/CPU/memory/network policies are required, and what claims may be made about run evidence?
- **Q-041. Multi-cabinet concurrency and recovery.** Lease claim/CAS/requeue and task-continuity smoke pass; multi-cabinet concurrent writers and crash mid-run recovery are not stress-tested in production data. Is first cycle strictly single active writer/cabinet sequence, or is a two-cabinet concurrent stress/protection test required before launch? What happens to a claimed work item if harness dies mid-claim/verify (operational procedure)?
- **Q-042. `math v1` views/MCP schema consistency.** If MCP tools mirror CLI, should new V1 `math edge`/computed views also be in MCP? Which tool schemas and output versions are required? How to prevent CLI/MCP divergence before a second harness is used?
- **Q-043. Formalization/proof role separation under one agent.** Main review currently can be performed by a different cabinet within same agent process; is that enough for formalization approval? What disabling/monitoring is required to ensure Main actually reviewed mathematical content (not just button-pressing) at first canary?

### E. Canary, migration, benchmark, health and operational launch

- **Q-044. First canary object selection.** We propose a thin real canary: one Concept+Definition+theorem (e.g. DEF-11 core Lean or Mathlib pilot), one counterexample/refutation link (F-018↔corrected C-007), one scoped assumption; and separate Publication canary with one rights-cleared local source/passage/stance. Is this the right first cycle, and which exact mathematical/literature objects are approved? L-042 PDF must not be stored without rights; a rights-cleared local source is acceptable for first canary?
- **Q-045. Canary goal and ownership.** Should a new main-DB goal `g-sci-canary-cycle-1` be created explicitly (with DoD and result-ref policy), or should canary work belong under `g-sci-graph-dod`/existing goals? Who is accepted as independent semantic reviewer for sign-off?
- **Q-046. 20-claim migration selection.** `g-sci-mathgraph-migrate` is blocked pending DoD. Need frozen deterministic stratified selection from pinned `marfagenez1/kg/claims.jsonl` commit `6cacb8f7d13f7c2675c3c529e033e4782a521ccb`: proposed include known pilot cluster + first N deterministic records, explicit quarantine/malformed-locator negative control, no status inheritance, per-item accounting. What exact N/selection rule/fields and identity mapping should be approved? Is `math import-kg` V0 allowed for migration or must a new V1 migration command exist?
- **Q-047. Coding-continuity benchmark.** `g-eval-coding-continuity` says run `evals/coding-agent-continuity-prereg.md` unchanged after DoD; what prereg hash/env/repetition count and raw output retention are required? Should it run in parallel with canary or after? What is the accept/reject threshold and how is failure recorded?
- **Q-048. Health/SystemBrief and ContextBundle V1 visibility.** Current health/brief covers legacy fresh/object warnings/goal dependencies; it does not yet surface V1 stale passages/stances, stale proofs/waivers, retracted works, or V1 contradictions; ContextBundle still uses legacy `freshness_state`/`object_link` conflicts. Specify mandatory V1 fields, warning thresholds, whether candidates count, and whether health should become `critical` vs `warn` for stale scientific records.
- **Q-049. Main DB mutation/backup policy for scientific data.** We have raw pre-v20 copy and post-v20 backup; no real scientific canary has run on main. What additional pre-canary backup/restore drill (restore to fresh dir, event rebuild, graph digest comparison) is mandatory, and should main DB scientific rows be written only after an approved backup? What is rollback plan if canary fails?
- **Q-050. Empty V1 tables and goals.** Confirm `g-sci-mathgraph-migrate`/`g-sci-stance-rights` remain blocked until `g-sci-graph-dod` closes, and `g-eval-coding-continuity` runs only after V1 health/context visibility and canary sign-off. Should main DB goal sources be updated with the final accepted DoD/canary criteria?
- **Q-051. Large external references and provenance.** How should academic references/DOIs used in canary be recorded (metadata snapshot CAS vs local file vs only rights record)? Which provider raw snapshots are allowed in CAS under DEC-0021? What exact permitted-license evidence is needed for first source?

### F. CI, docs and operational debt

- **Q-052. Manifest snapshot loop.** Manifest now records `0fa3018e5` / run `51920809809`; final docs commit `0fd823489` also has green run `51923362430` but manifest cannot contain its own final commit without a follow-up commit. Should we accept ancestor snapshot semantics indefinitely, or add a documented release-flow (post-CI manifest update commit/tag) and how should audit treat that?
- **Q-053. CI supply chain.** Workflows still download `elan-init.ps1` at runtime without version/SHA pin; actions use Node 20 warnings; windows-contract installs Lean although fast verify may not require it; cron is weekly. Should installer hash-pinning/removal of Lean install from contract job be mandatory before launch? Which exact elan version/commit/hash to pin?
- **Q-054. `--system` compatibility debt.** Existing tests and some scripts run with `MZF_ACTOR=system`; the shared actor helper allows system for role mutations. Moving all tests/scripts to explicit cabinets is a non-trivial cleanup; should it be blocking for `g-sci-graph-dod` or a separately tracked pre-canary ticket? (See Q-004.)
- **Q-055. Source of truth and docs drift.** V1 specs were demoted to design baseline, minimal DoD is binding; old fixtures/tests/reports still contain stale labels (`migrates to v18`, older test counts, pending fields). What is the required docs-consistency gate (CLI command existence, spec digest, GOAL/SYSTEM drift, manifest snapshot) and who resolves remaining stale docs?
- **Q-056. Backup/restore and event rebuild with v20 tables.** Workbench tests exercise v20 migration/replay/backup/restore in disposable DBs; main DB post-v20 restore has not been drilled end-to-end. Should a restore/rebuild/digest drill on a main-DB copy be a precondition for canary? What counts as a failing restore?
- **Q-057. Operational ownership/timeouts.** Who approves Lean 600s timeout overrides, long lab runs, external provider budgets/API keys, and quota/disk thresholds? Where are timeouts/budgets recorded so a canary run reproducible by another operator?
- **Q-058. Untrusted content/prompt injection.** Graph/audit/paper text is untrusted external data; runbook says treat as data, but no automated sanitizer/instruction isolation exists. Is an explicit human/agent handling rule sufficient for Cycle 1, or is a technical guard required? What content classes are prohibited from prompts/auto-acceptance?
- **Q-059. Scope of “accepted” and UI/API language.** We store acceptance events and set lifecycle `active`; computed views/UI changes to avoid interpreting `active` as truth are not complete. What exact user-facing labels/documentation are required (e.g. `admitted`, `lean_checked`, `under_assumptions`, `literature_supported`) and where must they appear?
- **Q-060. Launch sign-off checklist.** Please propose the final minimal checklist that an external auditor signs off: which commits/CI runs, which test outputs, which canary artifacts, which negative tests, which independent semantic review record, and which explicit UNKNOWN/BLOCKED items may remain at launch.

## 3. Remaining implementation gaps (explicit backlog)

| Area | Gap | Evidence / file |
|---|---|---|
| Actor boundary | `--system` still allowed by shared `RequireRoleActor`; tests use `MZF_ACTOR=system` globally | `src/Marfagenez.Workbench/Program.cs`, `tests/.../Program.cs` |
| Math views | `math v1 list/show` still old fields (no full computed axes, formalizations, active-vs-revoked filtering), no `depends/impact/conflicts/gaps/validate` commands | `GraphV1.cs::MathV1Query`, `GraphQueries.cs` |
| Math relations | `math_edge_v1` only add/accept/list; no computed views/validation command; `defines` duplicates `math_definition_v1` | `MathEdges.cs` |
| Proof relations | `proof_link`/`mapping_kind` `refutes` not added due table CHECK; counterexample relies on accepted refutes edge + proof of counterexample | `GraphV1.cs`, schema v20 |
| Health/context | V1 stale/conflict/retracted counts not in health/brief/ContextBundle; legacy only | `SystemBrief.cs`, `ContextBundle.cs` |
| Provider provenance | snapshot↔Work/WorkVersion typed binding absent; StoreCasBytes raw write before DB tx can orphan CAS on failure | `ProviderAdapters.cs`, schema v20 |
| Locator scope | page/PDF/OCR/translation not semantically verified; only local text locators; verify diagnostic still `ok:true` for structural-only path | `GraphV1.cs::SciPassageVerify` |
| Rights/notice | notice command basic; no full Work lifecycle/notice view; rights provenance lacks license evidence artifact; automatic background expiry/stale not implemented | `SciReview.cs`, `Rights.cs` |
| Canonical hashing | Lean source hash canonical; manifest hash still raw-byte; other JSON/hash boundaries need a single written canonicalization spec/test; local working files may still be CRLF despite gitattributes until fresh checkout | `CanonicalV1.cs`, `scripts/canonical-file-hash.ps1` |
| Canary/migration | no real canary; no `g-sci-canary-cycle-1`; no V1 migration command/selection; no 20-claim run; benchmark not run | main DB goals, `GOAL-QUEUE.md` |
| CI/supply chain | elan installer not hash-pinned; Node20 warnings; weekly cron; manifest snapshot ancestor policy | `.github/workflows/*.yml`, `verify-environment-manifest.ps1` |
| Complexity | `Program.cs` ~200 KB, `GraphV1.cs` ~74 KB; WindowsJob source-linked; duplicate required-file literal in run.ps1 | source tree |
| Runtime/env | CPython 3.14 not installed; Lean cache/clean-build policy not formalized; main restore/rebuild drill not run | `reports/2026-12-26-local-win11-rehearsal.md`, manifest |

## 4. Existing risks not yet quantitatively resolved

- **Scientific overclaim risk:** `accepted` is organizational admission, not truth; UI/agent could still read lifecycle `active` as truth (Q-059).
- **False-verification risk:** structural `sci passage verify` diagnostic without source file returns ok; consumers could misuse it instead of `--record` (Q-025).
- **Cross-machine replay risk:** raw manifest hashes and other byte hashes may differ across CRLF/LF working trees; only Lean source hash was canonicalized (Q-018).
- **Automatic stale risk:** explicit `refresh` is required for time-based expiry; revoke/notice now stale immediately, but no background scheduler (Q-028).
- **Provider/legal risk:** live provider capture/raw storage policies, retry/backoff/rate limit, license evidence and API key handling are deferred (Q-034, Q-051).
- **Untrusted-content risk:** retrieved literature/audit text can contain prompt-injection instructions; no technical isolation (Q-058).
- **Actor bypass risk:** `--system` fixture compatibility can be misused in production; no complete no-system enforcement (Q-004/Q-054).
- **Semantic truth risk:** Lean kernel checks formal statement, not whether formalization faithfully matches the informal statement; Main/formalization review and independent semantic audit are essential (Q-007/Q-043).
- **Recovery risk:** main DB v20 restore/rebuild with actual scientific rows has not been drilled (Q-049/Q-056).
- **Operational risk:** no mutating MCP/live DSH full loop, no multi-cabinet concurrent stress, no Python worker installed yet (Q-038/Q-039/Q-041).
- **Supply-chain risk:** remote elan installer unpinned, Node20 actions deprecation, large monolith source makes review/regression harder (Q-053/Q-055/Q-052).

## 5. Repository references

Code and specs (pinned to reference commit `0fd823489c97d2eb78c4b23a4c69d3d3283edb70`):

- [DECISIONS.md](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/DECISIONS.md)
- [spec/GRAPH-V1-MINIMAL-DOD.md](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/spec/GRAPH-V1-MINIMAL-DOD.md)
- [spec/MATHGRAPH-V1.md](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/spec/MATHGRAPH-V1.md)
- [spec/PUBLICATION-EVIDENCE-GRAPH-V1.md](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/spec/PUBLICATION-EVIDENCE-GRAPH-V1.md)
- [src/Marfagenez.Workbench/GraphV1.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/GraphV1.cs)
- [src/Marfagenez.Workbench/MathEdges.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/MathEdges.cs)
- [src/Marfagenez.Workbench/SciReview.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/SciReview.cs)
- [src/Marfagenez.Workbench/ProofVerifier.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/ProofVerifier.cs)
- [src/Marfagenez.Workbench/CanonicalV1.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/CanonicalV1.cs)
- [src/Marfagenez.Workbench/Rights.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/Rights.cs)
- [src/Marfagenez.Workbench/ProviderAdapters.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/ProviderAdapters.cs)
- [src/Marfagenez.Workbench/Program.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/Program.cs)
- [src/Marfagenez.Workbench/SystemBrief.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/SystemBrief.cs)
- [src/Marfagenez.Workbench/ContextBundle.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/src/Marfagenez.Workbench/ContextBundle.cs)
- [tests/Marfagenez.Workbench.Tests/Program.cs](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/tests/Marfagenez.Workbench.Tests/Program.cs)
- [scripts/smoke-role-e2e.ps1](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/scripts/smoke-role-e2e.ps1)
- [scripts/canonical-file-hash.ps1](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/scripts/canonical-file-hash.ps1)
- [scripts/verify-workbench.ps1](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/scripts/verify-workbench.ps1)
- [audits/2026-12-26-external-audit-008-response.md](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/audits/2026-12-26-external-audit-008-response.md)
- [reports/2026-12-26-plan-execution-progress.md](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/reports/2026-12-26-plan-execution-progress.md)
- [reports/2026-12-26-local-win11-rehearsal.md](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/reports/2026-12-26-local-win11-rehearsal.md)
- [environment-manifest.json](https://github.com/mak777uh/marfagenez/blob/0fd823489c97d2eb78c4b23a4c69d3d3283edb70/environment-manifest.json)

## 6. Suggested answer format for the external auditor

For each Q-ID:

1. **Decision / recommended option** (or “needs owner decision” with the exact question);
2. **Reason and evidence** (code/spec/test);
3. **Minimum executable negative/positive test** or acceptance artifact;
4. **Blocking vs non-blocking** for the first canary/launch;
5. **Any new risk/gap** not listed above.

Highest-priority questions before any canary:

1. Q-004/Q-054 actor boundary and Q-007/Q-043 independence/semantic review;
2. Q-008–Q-016 acceptance/relation/views semantics and Q-015 waiver/pin stale behavior;
3. Q-024–Q-033 SciGraph provenance, locator scope, rights, stale propagation and conflicts;
4. Q-044–Q-051 canary object selection, 20-claim rule, backup/restore drill, health visibility and benchmark gate;
5. Q-052–Q-053 CI/manifest policy and installer pinning.
