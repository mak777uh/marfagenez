# Response to External Audit 009 — decisions, acceptance tests and execution plan

**Date:** 2026-12-26  
**Repository:** \`mak777uh/marfagenez\`  
**Audit answered:** \`audits/2026-12-26-external-audit-009-open-questions-and-gaps.md\`  
**Audited code snapshot:** \`0fd823489c97d2eb78c4b23a4c69d3d3283edb70\`  
**Audit-document commit / branch base:** \`6419f2192b151e8804824370b681430ab4742d1e\`  
**Scope:** owner-facing recommendations for Q-001 … Q-060, code-level findings, executable acceptance criteria, and a gated execution plan.

> This response is a proposed decision record for Main/owner review. It does not claim that any listed code change, test, canary, restore drill, or independent review has already been performed. A decision marked "accept" becomes binding only after the owner records it in the canonical decision/spec location. This document must not be used as evidence that Cycle 1 has launched.

---

## 0. Executive disposition

The audit establishes a strong engineering baseline: schema v20, proof and rights hardening, role/E2E/stress suites, local Windows 11 rehearsal, and successful CI on the documented commit. It also explicitly establishes that V1 scientific tables are empty and that no real Cycle-1 canary or independent semantic audit has been completed.

The next objective is therefore **not feature expansion**. It is to prove that the existing minimal scientific contract behaves safely end to end.

### Recommended launch rule

1. Close the remaining code-contract defects and add the minimum missing visibility and version/provenance checks.
2. Run the entire negative/positive test matrix, clean Lean fixture, CI, and backup/restore/rebuild drill on a disposable copy.
3. Run one real, narrow MathGraph + Publication/Evidence canary with a rights-cleared local source and an explicitly recorded review level.
4. Restore the post-canary backup into a clean location, rebuild projections/events, compare digests, and perform an independent semantic audit.
5. Only after a written sign-off may the 20-claim migration, live providers, PDF/OCR, Python Lab worker, or broad MCP mutation surface begin.

### Blocking findings from direct source inspection

The following findings were checked against the code snapshot identified above. They are implementation findings, not merely questions in the audit.

| ID | Finding | Required disposition |
|---|---|---|
| F-01 | \`RequireRoleActor\` and \`RequireMainActor\` accept \`--system\` / \`MZF_ACTOR=system\`. | Add a V1-only actor guard. V1 scientific mutations must reject system actors unconditionally. |
| F-02 | \`SciPassageVerify\` computes success with \`sourceTextMatch is null || sourceTextMatch.Value\`. With no source file, structural-only validation can return \`ok: true\` and exit 0 although \`locator_verified=false\`. | Separate structural diagnostics from semantic source verification. Structural-only must never be reported as verified. |
| F-03 | \`MathEdgeAccept\` checks Main, creator/reviewer separation and selected graph constraints, but does not require non-empty structured provenance or bind an accepted edge to the exact endpoint revisions. | Require canonical endpoint snapshots in provenance; validate them at acceptance and before use. A stale edge remains historical but is excluded from current reasoning. |
| F-04 | \`ContextBundle\` reports V1 object counts but its conflicts/freshness sections are sourced from legacy \`object_link\` / \`freshness_state\`; V1 stale and contested state is not sufficiently visible. | Add a bounded V1 status section and make legacy/V1 axes explicitly distinct. |
| F-05 | \`math v1 list/show\` is a partial query surface and does not present a single unambiguous current scientific state. | Add the minimal per-object view and stale/current diagnostics before canary; defer broad analytics commands. |
| F-06 | Current acceptance and lifecycle labels can be misread as truth claims. | Make the separate axes explicit in CLI, ContextBundle, SystemBrief, and canary report. |

### Explicitly not required for Cycle 1

Live provider API capture, PDF/OCR/translation verification, Python Lab worker, mutating MCP parity, new exploratory math relations, a general graph analytics engine, full multi-writer production stress, external agent-harness integrations, and cross-platform runtime support remain deferred.

---

## 1. Decisions for Q-001 … Q-060

For every question the disposition below gives: **decision**, **required work or boundary**, **minimum acceptance check**, and **launch impact**. "P0" means must be completed before the real canary. "P1" means required before broad migration/scaling, unless explicitly promoted by a canary dependency. "Deferred" means intentionally out of Cycle 1, not forgotten.

### A. Authority, scope and launch contract

#### Q-001 — What closes \`g-sci-graph-dod\`?

**Decision:** two-stage closure. Stage 1 closes the technical contract; Stage 2 closes the launch gate. Do not mark the overall goal complete after tests and CI alone.

**Required work:**
- Stage 1: binding minimal DoD, v20 migration/fixture, negative and positive tests, clean-DB replay/digest, \`verify\`, \`verify-full\`, fresh green CI, explicit role matrix, and the V1 semantic/health visibility required below.
- Stage 2: real vertical canary, backup/restore/rebuild digest comparison, independent semantic audit, and signed/recorded owner sign-off.
- The goal may expose subtask completion, but its final status remains open until Stage 2 passes.

**Acceptance:** a generated closeout report lists each artifact, commit, test result, canary object, reviewer identity/type, and all remaining UNKNOWN/DEFERRED items. Any missing mandatory item leaves the goal open.

**Gate:** P0.

#### Q-002 — Are the broad V1 specifications binding?

**Decision:** yes, the demotion is correct. \`GRAPH-V1-MINIMAL-DOD.md\` plus DEC-0023 is the binding Cycle-1 contract. \`MATHGRAPH-V1.md\` and \`PUBLICATION-EVIDENCE-GRAPH-V1.md\` remain design baselines/freeze-candidates where not incorporated into the minimal DoD.

**Required work:** update only misleading active references. Do not attempt to implement the entire broad design just to make its title appear complete. Add a visible note in any active runbook that a design-baseline feature is not a Cycle-1 invariant unless named by the minimal DoD.

**Acceptance:** a documentation consistency check finds one binding V1 subset and no active runbook instructing the agent to depend on deferred relations/views.

**Gate:** accept; documentation cleanup P1.

#### Q-003 — What is allowed for V0 commands?

**Decision:** V0 remains available for immutable legacy fixture tests and explicit historical import/replay. V0 writes are not permitted in the real Cycle-1 scientific runbook or against the production scientific record set.

**Required work:**
- Define an explicit fixture/import execution context.
- Make the Cycle-1 runbook use V1 write commands only.
- Where technically practical, add a fail-closed guard preventing V0 scientific writes when the database/runtime is in production mode.
- Do not silently rewrite historical fixtures merely to remove every V0 call.

**Minimum tests:** a V0 write succeeds in an explicitly designated disposable fixture; the same write is rejected in the production/canary execution context; V1 equivalent succeeds with an authorized cabinet.

**Gate:** P0 for runbook and canary boundary; full removal of V0 compatibility is deferred.

#### Q-004 — Should \`--system\` be forbidden on all V1 scientific mutations?

**Decision:** yes. System is not a scientific author, reviewer, approver, or owner cabinet. It may be used only by narrowly defined bootstrap/rebuild/fixture infrastructure that cannot create scientific acceptance or review records.

**Required work:** add a V1-specific authorization function rather than weakening legacy fixture compatibility. The function must reject:
- \`--system\`;
- \`MZF_ACTOR=system\`;
- missing cabinet;
- unknown cabinet;
- wrong role;
- any conflict between supplied actor options.

For Main-only operations, require an actual Main cabinet. Do not let an environment variable override an explicit actor.

**Minimum tests:** for every V1 mutation family, test allowed cabinet, disallowed cabinet, absent cabinet, \`--system\`, environment system, and invalid cabinet. Include acceptance, proof/formalization review, rights add/revoke, passage/stance review, notice, edge accept, and freshness mutation.

**Gate:** P0; blocking.

#### Q-005 — What is the authoritative frozen contract record?

**Decision:** DEC-0023 + the minimal DoD + the Git commit are authoritative. Additionally, create a deterministic SHA-256 manifest for the frozen decision/spec bundle and store it as a CAS artifact referenced by the launch decision. This adds tamper-evident identity without introducing a signing-key system.

**Required work:** include file paths, blob hashes, canonical bundle hash, commit SHA, schema version, and generation tool/version in the manifest. Do not include mutable test results in the immutable contract bundle.

**Minimum test:** regenerate the manifest from the same commit and obtain byte-identical canonical output and hash.

**Gate:** P1; can be completed alongside closeout.

#### Q-006 — What does "scientific contour launched" mean?

**Decision:** retain the three stages, but reserve the phrase "Cycle 1 launched" for successful Stage 2.

- Stage 1 = engineering contract ready.
- Stage 2 = real canary plus restore and independent review accepted.
- Stage 3 = controlled scale-up (20-claim migration and later capabilities).

**Required work:** use these exact distinctions in goals, reports, and user-facing status. Do not call Stage 1 "launched".

**Minimum test:** a status/report fixture with Stage 1 complete and Stage 2 open must not render "launched".

**Gate:** accept; terminology enforcement P1.

#### Q-007 — Who is the independent semantic reviewer?

**Decision:** use explicit review levels; never equate role separation with independent expertise.

1. \`role_separated_review\`: different cabinets in one agent/runtime; proves only workflow separation.
2. \`cross_model_review\`: a separately invoked model/session receives source material and formalization without the author's conclusion; it is an independent computational check, not a human expert.
3. \`human_expert_review\`: a qualified person independently checks the mathematical meaning.

For the first narrow canary, owner-approved cross-model review may be used where no human reviewer is available, but the report must state that expert-human review is absent. Any scientifically consequential result that depends on a nontrivial informal-to-formal bridge must remain marked as needing expert review until such review exists.

**Required work:** record reviewer level, model/session or human identity, inputs supplied, conflicts/limitations, and verdict. Prevent the original agent from silently describing its own second cabinet as independent.

**Minimum test:** a role-separated review alone cannot satisfy a report field that specifically requires cross-model or human review.

**Gate:** P0 for honest sign-off.

### B. MathGraph semantics and implementation gaps

#### Q-008 — Should conjectures/hypotheses/observations be accepted?

**Decision:** keep them as candidate/open assertions. Do not introduce an \`admitted_open\` state in Cycle 1.

**Reason:** an open hypothesis is useful scientific work, but it is not an accepted theorem. Its existence and status should be visible without overloading the acceptance vocabulary.

**Minimum tests:** \`math accept\` rejects conjecture/hypothesis/observation; listing and ContextBundle still show them as candidates with their kind and scope.

**Gate:** accept; no extra implementation unless current visibility hides candidates.

#### Q-009 — Counterexample and refutation semantics

**Decision:** the existing conceptual split is acceptable: Lean proves the counterexample object; an accepted \`refutes\` edge states which assertion it refutes. Do not overload \`proof_link\` with a second competing meaning.

**Required work:** capture the exact source and target assertion revisions/hashes at edge creation. At acceptance, require current endpoints and a substantive provenance object. For a refutation, provenance must identify the counterexample proof/verification artifact and the target assertion version. A revision to either endpoint makes the edge stale for current reasoning; it remains in history.

**Minimum tests:** accept a valid counterexample/refutes pair; reject missing proof/provenance; reject endpoint revision drift between creation and acceptance; after revision, current graph queries show the edge as stale and exclude it from current refutation summaries.

**Gate:** P0 for any canary that includes a refutation; otherwise P1.

#### Q-010 — Formalization compatibility and assumptions

**Decision:** keep the strict pairing of \`proves\` with \`proves\`, and \`proves_under_assumptions\` with \`proves_under_assumptions\`. No permissive cross-pairing in Cycle 1.

**Required work:** validate the assumptions list as typed assertion references with exact revision/hash and kind. The proof artifact must make the assumed declarations/axioms inspectable. Do not claim that a free-form \`assumptions_json\` string proves the Lean term's dependency set unless the verifier actually extracts and checks that set.

**Minimum tests:** reject missing assumption target, non-assumption target, stale revision, duplicate reference, malformed hash, and mismatch between declared and verified assumptions. Accept a proof with no assumptions and a correctly scoped proof-under-assumptions fixture.

**Gate:** P1; P0 if canary theorem uses nontrivial assumptions.

#### Q-011 — What does a non-vacuity witness mean?

**Decision:** retain a declared human/Main-reviewed witness in Cycle 1, but label it as a witness declaration, not a machine-verified proof of non-vacuity. Prefer a typed reference to a small CAS artifact or assertion, but do not require a separate witness theorem for every axiom in the first canary.

**Required work:** schema/documentation must specify allowed witness forms, author, scope, rationale, and whether machine-checked. A non-empty string alone must not be displayed as a verified witness.

**Minimum tests:** empty/malformed witness rejected; valid declared witness admitted as \`declared\`; only a separately verified artifact may be labelled \`checked\`.

**Gate:** P1; no false claim of proof is allowed.

#### Q-012 — Are five relations sufficient?

**Decision:** yes. Keep \`defines\`, \`depends_on\`, \`qualifies\`, \`refutes\`, and \`contradicts\`. Defer \`equivalent_to\`, \`supersedes\`, \`specializes\`, \`generalizes\`, \`implies\`, and exploratory tags.

**Required work:** enforce a single canonical definition-to-Concept relationship. \`math_definition_v1\` is the canonical lifecycle/binding record for a definition; \`math_edge_v1 defines\` must either be a transactionally synchronized projection or be removed from writable use. Do not maintain two independent sources of truth.

**Minimum tests:** a definition cannot be accepted with conflicting Concept links; writes through the selected canonical route appear consistently in all views; divergence is detected and fails validation.

**Gate:** P1; canonical binding is required before canary if the canary uses definitions.

#### Q-013 — Edge provenance and acceptance

**Decision:** accepted edges require non-empty structured provenance. A rationale alone is not provenance. An empty \`{}\` default is allowed only while the edge is a candidate.

**Required contract:** \`provenance_json\` must have a declared schema/version, a source endpoint snapshot, a target endpoint snapshot, and relation-specific evidence:
- for assertion-to-assertion edges: assertion ID, revision number, canonical content hash for both endpoints;
- for \`defines\`: definition assertion version plus Concept identity and the canonical Concept snapshot/hash available in the schema;
- for \`refutes\`: counterexample proof ID, verification artifact reference, and refuted assertion version;
- for \`contradicts\`: the exact competing assertion versions and a concise explanation;
- for \`depends_on\` / \`qualifies\`: the dependency/assumption scope and endpoint snapshots.

At acceptance, validate the schema, all references, and endpoint currency. At every current-use query, compare captured versions with current versions. If they differ, surface \`stale=true\` and exclude the edge from current inference without erasing its history.

**Minimum tests:** candidate with empty provenance may exist; acceptance with empty/unknown-schema/missing-endpoint provenance fails; a correct provenance object succeeds; endpoint revision change makes the edge stale; stale edge is never included in the current accepted-edge set.

**Gate:** P0.

#### Q-014 — What MathGraph views are mandatory?

**Decision:** do not implement a general analytics suite before canary. Implement only:
- \`math v1 list\`: all object kinds with explicit lifecycle/acceptance axes;
- \`math v1 show <id>\`: current revision/hash, context/scope, Concept link, proofs and verification artifacts, formalizations/reviews, assumptions, acceptance history/currentness, incoming/outgoing minimal edges with stale state;
- \`math edge list\`: candidate/accepted/rejected/history plus computed endpoint-currentness;
- a fail-closed \`math validate\` or equivalent validation path for current-object consistency.

Defer broad \`impact\`, \`gaps\`, full conflict analytics, and generalized traversal APIs unless canary requires one.

**Minimum tests:** a fixture with candidate, accepted, revoked, stale proof, stale edge, and conflicting assertions serializes distinctly; no query reports a stale proof/edge as current.

**Gate:** P0 for object show/validate correctness; P1 for richer views.

#### Q-015 — What happens after waiver/pin invalidation?

**Decision:** acceptance history remains immutable, but current usability is computed separately. A waiver revoke/expiry, Lean toolchain change, Mathlib pin change, source hash change, or verification artifact invalidation must make the affected proof/acceptance unusable for current scientific reasoning.

Do not rewrite historical acceptance as though it never happened. Expose \`accepted_at\` plus \`currentness=stale|suspended|current\` and a reason.

**Required work:** add a deterministic freshness/currentness evaluator called by acceptance and every consumer that relies on accepted proof. Do not require a background scheduler.

**Minimum tests:** valid pin/waiver = current; expiry/revoke/pin drift = stale/suspended; stale evidence is absent from current theorem/accepted-result summaries; restoring the exact historical pin may only restore currentness if all referenced artifacts and policy checks still match.

**Gate:** P1, promoted to P0 if any canary theorem uses a waiver.

#### Q-016 — Is a standalone revoke command required?

**Decision:** yes. Add a Main-only, reason-required acceptance revocation command.

**Required work:** append an immutable event with acceptance ID, object/version, actor, time, rationale, and resulting currentness. Revoke only the active acceptance; preserve history. Require explicit confirmation semantics at the CLI boundary if the command can affect downstream consumers.

**Minimum tests:** Main can revoke; non-Main/system cannot; missing rationale rejected; repeated revoke is idempotent or clearly rejected; history remains visible; active acceptance index permits a later separately reviewed acceptance only under the documented policy.

**Gate:** P1; P0 if canary workflow requires revocation.

#### Q-017 — Do formalization review and proof provenance require signatures?

**Decision:** no public-key signature system in Cycle 1. Actor identity, review event, exact revision/hash, verifier command, toolchain pins, and immutable CAS artifact are sufficient for the first controlled workflow.

**Required work:** formalization review must reference the exact assertion revision/hash and exact formalization content hash. Assumptions remain typed and validated as in Q-010.

**Minimum tests:** revision drift invalidates a prior review for current use; self-review is rejected; the recorded review event identifies actor and exact artifacts.

**Gate:** P1; signatures deferred.

#### Q-018 — Canonicalization of \`lake-manifest.json\`

**Decision:** retain raw-byte hash for artifact identity and add a canonical semantic JSON hash for cross-checking. Do not replace raw hash.

**Required work:** specify canonicalization deterministically: UTF-8, NFC strings, stable object-key ordering, stable number representation, and no insignificant whitespace; preserve array order because package order may carry meaning. Record canonicalizer version. Keep raw and canonical hashes separate and labelled.

**Minimum tests:** CRLF/LF and whitespace-only JSON reformatting keep the canonical hash stable but change raw hash; package revision/content/order changes canonical hash; same file on Windows and CI produces the same canonical hash.

**Gate:** P1; P0 only if the current canary manifest cannot replay on CI because of raw-byte mismatch.

#### Q-019 — Is clean-build/cache provenance required?

**Decision:** require one clean-cache proof-checker run for the launch fixture, not \`lake clean\` on every ordinary verification. Record the cache policy and whether the run was clean or incremental.

**Required work:** a clean isolated project/working copy must fetch/build from pinned manifest and toolchain, verify the proof, and produce the same semantic proof result. Cache contents are disposable acceleration, never an authority source.

**Minimum tests:** clean-cache build succeeds; modified Lean source fails source-hash validation; mismatched toolchain/manifest fails closed; replay artifact records the exact command and pins.

**Gate:** P1; P0 for first canary proof if existing evidence is cache-only.

#### Q-020 — Zero-axiom constructive Lean fixture

**Decision:** mandatory before closing the technical DoD.

**Required work:** add a small real Lean project with a constructive theorem whose \`#print axioms\` output is empty. Run it through the actual proof verifier and replay path, not only a unit-level helper.

**Minimum tests:** empty axiom set accepted after real verification; forged \`checked\` status rejected; a proof with \`sorryAx\` rejected; report accurately distinguishes zero axioms from allowed standard axioms/waivers.

**Gate:** P0 for DoD closure.

#### Q-021 — Assertion context schema

**Decision:** freeze a versioned \`math-assertion-context-v1\` contract. Unknown top-level fields are rejected unless they are inside a documented \`extensions\` namespace. Preserve forward compatibility through explicit schema versions, not silent acceptance of arbitrary fields.

**Required work:** publish JSON Schema or equivalent discoverable schema; define required and optional fields by assertion kind; validate assumptions as typed refs; define duplicate concept/definition handling.

**Minimum tests:** valid fixtures per kind; unknown field rejected; malformed extension rejected; schema version mismatch rejected; canonicalized equivalent objects hash identically.

**Gate:** P1; P0 if canary context would otherwise be ambiguous.

#### Q-022 — Concept acceptance and definition lifecycle

**Decision:** Concept acceptance is a controlled classification/curation decision, not a truth claim. Main + rationale is sufficient for Cycle 1. A Definition must reference exactly one canonical Concept link.

**Required work:** ensure the definition/Concept link cannot diverge across \`math_definition_v1\` and \`math_edge_v1\`. Defer concept supersession and definition succession until a real case requires them.

**Minimum tests:** definition with no Concept cannot be accepted; definition with two conflicting Concept bindings fails; Concept acceptance is displayed as curation/admission, not theorem proof.

**Gate:** P1; canonical link validation is P0 for definition canary.

#### Q-023 — Impact and conflict interpretation

**Decision:** V1 is authoritative for V1 objects. Legacy \`object_link\` / V0 \`math_edge\` data must not be mixed into V1 inference without an explicit migration/provenance bridge.

**Required work:** for Cycle 1, show accepted current \`depends_on\` and \`contradicts\` / \`refutes\` links separately from candidates and stale links. A conflict is a retained pair of claims, not an instruction to choose one. Qualifications and assumptions remain visible and scoped.

**Minimum tests:** conflicting accepted assertions both remain visible; candidate or stale edges do not enter current impact/dependency output; V0 edge with no bridge does not appear as a V1 fact.

**Gate:** P1; basic visibility is P0.

### C. Publication / Evidence Graph

#### Q-024 — ProviderSnapshot to WorkVersion binding

**Decision:** every snapshot used to create or verify a passage must be bound to exactly one WorkVersion and provider identity. This is not required for a first canary using a controlled local source with no provider snapshot, but must be enforced before provider-backed canary or live provider rollout.

**Required work:** either add a typed binding table or make an equivalent immutable typed binding mandatory at snapshot creation. Passage creation must reject a snapshot bound to a different work/version. Never infer the relationship from an untyped string.

**Minimum tests:** correct binding accepted; cross-work/version binding rejected; attempted rebinding rejected; snapshot deletion/retraction makes dependent provenance stale.

**Gate:** P1; live provider work remains deferred.

#### Q-025 — Locator verification status

**Decision:** structural validity and semantic source verification must be separate outcomes. No source file means no source verification.

**Required work:**
- Structural-only diagnostic: \`status=structural_only\`, \`structural_ok=true\`, \`source_verified=false\`, \`locator_verified=false\`, \`recorded=false\`.
- Semantic verification: allowed only after local source text, exact quote, locator, rights/work version, and document hash match.
- A structural-only command must not return a result that downstream code can interpret as a verified passage. Prefer a distinct non-zero exit code (for example 2) or a documented diagnostic command separate from semantic verification.
- \`--record\` must continue to fail closed without source file and rights record.

**Minimum tests:** absent source, page-only locator, malformed locator, changed source, wrong document hash, wrong WorkVersion, expired/revoked rights, quote mismatch, and valid line/char locator. Only the valid full path may create a verification record and exit successfully.

**Gate:** P0; blocking.

#### Q-026 — Normalization semantics

**Decision:** keep NFC + LF normalization for the Cycle-1 local text path; verbatim quote comparison remains case-sensitive. Do not introduce NFKC, OCR fuzziness, punctuation folding, or transliteration into semantic verification.

**Required work:** document offsets as UTF-16 code-unit offsets if that is what the .NET string implementation uses; make this explicit in the locator schema. Add tests for non-BMP characters, combining marks, CRLF normalization, multiline quotes, and offsets at string boundaries. If the current offset semantics differ, either fix them or version the locator contract; never silently reinterpret existing offsets.

**Minimum tests:** the same source normalizes identically across LF/CRLF; non-BMP text produces the documented offset; one-character offset error fails; case-only quote change fails for verbatim; OCR/translation cannot be marked as exact verbatim verification.

**Gate:** P1, promoted to P0 if the canary source contains non-ASCII/offset locators.

#### Q-027 — Local source storage and reproducibility

**Decision:** do not place copyrighted/protected full text in CAS unless the rights record explicitly permits it. Preserve reproducibility metadata without assuming permanent access.

**Required work:** record source URL/identifier, rights evidence, WorkVersion, document SHA-256, retrieval/access date, locator, quote hash, verifier and verification artifact. Keep the controlled source file in an owner-controlled path with documented retention/access. If the file is later missing, mark re-verification unavailable/UNKNOWN; do not retain a stale "verified now" claim without qualification.

**Minimum tests:** missing local source does not erase historical verification but currentness becomes unknown; changed file hash fails re-verification; no unlicensed raw text is copied to CAS.

**Gate:** P1; first canary must use a source whose retention/use is permitted.

#### Q-028 — Rights expiry and freshness

**Decision:** no background scheduler is required for Cycle 1. Use immediate invalidation on explicit revoke/notice and deterministic \`sci freshness refresh\` for time-based expiry. Any operation that consumes a passage/stance must also check current rights directly.

**Required work:** make the runbook call refresh before canary review and before generating current scientific context. Health must disclose the last refresh time and whether its V1 currentness data is known to be up to date.

**Minimum tests:** expiry before refresh is caught by a consuming operation; refresh marks dependent records stale; revoke immediately stales dependent records; repeated refresh is idempotent.

**Gate:** P1, but no stale-rights bypass is permitted in canary.

#### Q-029 — Reverification of stale passages/stances

**Decision:** keep historical verification and stance records immutable. A new source/version verification may create a new verification record; a stance whose target assertion revision changed should be recreated against the new target revision, not silently retargeted.

**Required work:** make the re-review flow explicit. Retraction/withdrawal should stale all dependent passage/stance records, including candidates where source/target validity is affected. Corrections/errata should mark linked evidence for review and may require a new WorkVersion/passage rather than automatically invalidating unrelated evidence.

**Minimum tests:** source re-verification creates a new verification ID; old verification remains historical; target revision change makes old stance stale; new stance captures the current revision; candidate and verified records are treated according to the same documented dependency rules.

**Gate:** P1; P0 for any canary that includes stale/revision transitions.

#### Q-030 — Independence in single-agent mode

**Decision:** reviewer != creator is a valid access-control invariant, but it does not prove cognitive independence. Use precise status language.

**Required work:** expose the review method/level in JSON and reports: \`role_separated\`, \`cross_model\`, or \`human_expert\`. Do not label a same-agent second cabinet as "independent expert review". Separate creator identity from cabinet role in audit output.

**Minimum tests:** same creator cannot review; different cabinet in the same agent is shown as role-separated only; a separately recorded cross-model/human review has the correct label and artifact/input provenance.

**Gate:** P0 for honest canary report.

#### Q-031 — Which assertion kinds can receive literature stances?

**Decision:** allow stances on empirical observations, hypotheses and conjectures as candidate scientific objects, while keeping their admission/proof status separate. Do not force the stance target to mean "proved theorem".

**Required work:** consider renaming user-facing "scientific claim" wording to "scientific assertion" where appropriate. Preserve typed assertion kind and explicit lifecycle. Literature support for a hypothesis is not mathematical proof.

**Minimum tests:** supports/refutes stance can target a candidate hypothesis/observation; target kind/revision is recorded; a definition or axiom remains disallowed as an empirical stance target; ContextBundle labels the target as candidate/open.

**Gate:** P1; accept if current model already supports the relevant assertion kinds.

#### Q-032 — Work notices

**Decision:** a notice source must resolve to a real source reference, not merely non-empty text. Keep notice kinds distinct:
- retraction: the work is withdrawn from reliance due to reliability/ethics concerns;
- withdrawal: publication/work withdrawn before or outside formal retraction; exact semantics depend on source;
- correction/erratum: content changed; affected passages/stances require re-evaluation but need not imply the entire work is invalid.

**Required work:** store source-ref kind and resolvable URI/CAS/official artifact identity; preserve notice history. Add a Work lifecycle view that shows notices and downstream stale effects. Do not overwrite the original Work record.

**Minimum tests:** nonexistent/unresolvable source-ref rejected; a retraction stales linked dependent evidence; a correction marks affected links for review; event replay restores notice and derived stale state.

**Gate:** P1; P0 if canary relies on a corrected/retracted Work.

#### Q-033 — Citation, stance and contradictions

**Decision:** citation is bibliographic relation, not evidence stance. A first-cycle conflict view must display both supports and refutes for the same assertion revision, including source, passage, rights, verification, review level and freshness. No auto-resolution.

**Required work:** add a compact \`sci conflicts\` / \`sci assertion evidence\` view or equivalent section in \`math v1 show\`. Include candidate and verified stances separately. A missing or stale side must remain visible as stale/unknown, not disappear.

**Minimum tests:** opposing supports/refutes both visible; same target revision enforced; stale side remains visible with status; citation-only record does not count as support.

**Gate:** P1; minimal target-level visibility is P0.

#### Q-034 — Provider capture policy

**Decision:** live providers are out of Cycle 1. Local fixture/source path is sufficient. Do not add retries, API keys or raw response capture to the first canary.

**Required work later:** provider-specific rate limits, retries/backoff, license/content policy, source snapshot/work-version binding, CAS transaction cleanup, secret redaction, and raw retention must each be designed before enabling a provider in production.

**Minimum deferred acceptance:** simulated CAS write followed by DB failure leaves no unreferenced permanent CAS object or is found and cleaned by a deterministic orphan sweep.

**Gate:** deferred; must not block first canary.

#### Q-035 — SciGraph actor/capability matrix

**Decision:** freeze one command-by-command matrix before canary. Every mutation has exactly one required capability/role policy; no undocumented "main or literature" ambiguity.

**Required matrix (minimum):**
- add Work/WorkVersion/passage/stance: literature or Main cabinet;
- source verification: literature or Main, with source and rights required for semantic mode;
- review, rights approve/revoke, notices, acceptance-sensitive changes: Main only;
- freshness refresh: explicitly defined service-capability actor or Main cabinet; never anonymous/system;
- provider capture/import: disabled for Cycle 1 or explicit literature capability with separate rights checks;
- list/show/context: read-only roles according to the read policy.

**Minimum tests:** table-driven test for every command and actor class, including environment/system bypass, plus a test proving read-only actions do not mutate events.

**Gate:** P0.

#### Q-036 — \`decision_delta\` references and enum

**Decision:** keep the current enum for Cycle 1 and require explanation. Type-check \`before_ref\` / \`after_ref\` when supplied.

**Required work:** resolve refs to allowlisted typed objects (assertion/revision, passage/verification, decision, artifact) and reject unknown IDs or wrong types. Do not allow arbitrary URLs/strings to masquerade as internal refs. Preserve \`none\` only for relations where it is explicitly meaningful, never for \`supports\` or \`refutes\`.

**Minimum tests:** valid typed refs accepted; nonexistent/wrong-kind refs rejected; missing explanation rejected; supports/refutes with none rejected; canonical JSON stable.

**Gate:** P1.

#### Q-037 — Rights provenance

**Decision:** first canary uses a source with simple, explicit rights (owner-authored, CC0, public domain, or another clearly documented permission). A full rights-management subsystem is not needed.

**Required work:** preserve license/permission type, source URL or permission artifact, approving Main cabinet, approval time, WorkVersion, exact document hash, scope and revocation history. A free-text license name without its provenance is insufficient for a source whose permission is not otherwise obvious.

**Minimum tests:** missing rights source/approver/hash fails semantic record verification; wrong WorkVersion/hash fails; revoked/expired rights block review/use; permitted local source succeeds.

**Gate:** P1; a valid rights record is mandatory for canary.

### D. Actor/capability, MCP, Python and Lab

#### Q-038 — CLI-first and MCP

**Decision:** keep CLI-first. Read-only MCP is optional for the first canary if the selected agent can use the CLI reliably. Mutating MCP parity is post-canary.

**Required work:** document the exact supported interface for Cycle 1. Do not expose a partial mutating MCP surface that bypasses CLI validation. Any read-only MCP fields must preserve the CLI status vocabulary and not upgrade structural-only evidence.

**Minimum tests:** if MCP is used, compare representative read-only output with CLI for object ID, revision/hash, currentness, and role-visible warnings.

**Gate:** accept; no mutating MCP blocker.

#### Q-039 — CPython 3.14 and Python worker

**Decision:** Python is not required for a formal/literature canary. Install pinned CPython 3.14 x64 only when the first Python lab task is approved.

**Required work later:** pin interpreter build, dependencies, worker entrypoint, environment manifest, resource budget and replay behavior. Do not make \`doctor\` fail while no Python worker is configured; its current warning is honest.

**Minimum deferred tests:** no-Python formal/literature canary succeeds; Python task fails closed when interpreter/pins are missing; installed pinned worker reports exact version and hashes.

**Gate:** deferred.

#### Q-040 — LabRunner trust boundary

**Decision:** describe LabRunner as a bounded trusted local runner, not an OS sandbox. No arbitrary scientific code execution is needed in Cycle 1.

**Required work later:** command allowlist, explicit owner approval, bounded CPU/memory/time/output, network disabled by default, explicit input/output hashes, process-tree termination, and independent OS isolation before making sandbox claims.

**Minimum deferred tests:** disallowed command/network access rejected; timeout kills descendants; changed input detected; output limit enforced; run manifest records exact parameters.

**Gate:** deferred.

#### Q-041 — Concurrency and crash recovery

**Decision:** first canary uses one active writer and a sequential cabinet hand-off. Do not claim multi-writer safety based on task-continuity smoke alone.

**Required work:** document a recovery runbook for a harness that dies after lease/claim/verification. Before broad migration, add concurrent-writer and crash-mid-transaction stress with a disposable database.

**Minimum tests for canary:** interrupted operation is detectable; re-running the same idempotent step does not duplicate acceptance or create a second active acceptance; event log remains valid. Before scaling: concurrent claim/CAS conflict and crash recovery tests pass.

**Gate:** sequential single-writer policy P0; full stress P1.

#### Q-042 — CLI/MCP schema consistency

**Decision:** defer full MCP parity until after canary. When added, CLI/domain services are canonical; MCP must call the same validators and emit a versioned equivalent schema. Do not duplicate business rules in the MCP adapter.

**Minimum deferred tests:** same invalid request fails through CLI and MCP; same valid read returns equivalent revision/hash/currentness; schema version changes are explicit.

**Gate:** deferred.

#### Q-043 — Formalization/proof role separation under one agent

**Decision:** cabinet separation is an authorization audit trail, not proof of semantic independence. Require the exact review level described in Q-007 and Q-030.

**Required work:** review UI/CLI must show source statement, formalization, assumptions, Lean theorem, source mapping, and reviewer verdict. A bare "approve" button is insufficient for semantic acceptance. The agent must record a concise rationale and unresolved mapping risks.

**Minimum tests:** review event without rationale rejected; reviewer sees exact current revision; cross-model review is tagged as such; same-agent role separation is never rendered as human independent expertise.

**Gate:** P0 for honest sign-off.

### E. Canary, migration, benchmark, health and launch

#### Q-044 — First canary object selection

**Decision:** start with the smallest real vertical slice that exercises existing paths, not with the most ambitious scientific claim.

**Recommended canary:**
1. One Concept + Definition + a real Lean-checked theorem, preferably the existing DEF-11 pilot if the current source, exact statement and theorem-to-formula mapping remain valid at the pinned commit.
2. One rights-cleared local text Work/WorkVersion with one verbatim passage and a real line/character locator.
3. One stance targeting the exact current assertion revision.
4. One negative branch: wrong locator or wrong source hash must fail; revoke rights and prove that dependent stance becomes stale.
5. Optional refutation only if the proposed counterexample and refuted assertion have been independently checked as the correct pair. Do not force F-018/C-007 into the canary merely because it was named as a candidate in the audit.

**Required work:** owner approves the exact object IDs and source rights before main-database writes. Use the same frozen source bytes/hash through verification and restore drill.

**Minimum tests:** complete happy path plus wrong hash, no source, wrong revision, expired/revoked rights, self-review, system actor, and restore replay negatives.

**Gate:** P0.

#### Q-045 — Canary goal and ownership

**Decision:** create an explicit \`g-sci-canary-cycle-1\` with its own acceptance checklist and owner. Avoid a dependency cycle with \`g-sci-graph-dod\`.

**Dependency rule:** technical DoD is prerequisite to canary. Canary is prerequisite to closing the overall graph DoD and to unblocking migration goals. Implement this as a directed acyclic dependency plan; do not make the canary both a child that blocks its parent and a prerequisite of the same parent if that creates a cycle.

**Minimum tests:** goal dependency validation rejects cycles; status view identifies the current gate and the blocked downstream goals.

**Gate:** P1 planning, P0 before canary begins.

#### Q-046 — Deterministic 20-claim migration selection

**Decision:** defer migration until canary sign-off. Freeze selection before migration, not after inspecting outcomes.

**Recommended selection protocol:**
- source snapshot is the exact archived commit \`6cacb8f7d13f7c2675c3c529e033e4782a521ccb\`;
- target count is exactly 20 source claim records, with a pre-published selection manifest;
- define strata before selection (at minimum: claim kind, domain/cluster, evidence/formalization state, and locator quality);
- include the known pilot cluster only if it is explicitly assigned a stratum/quota;
- allocate a fixed negative-control slot for malformed/unsupported locator or quarantined input, preserving it as quarantined rather than silently dropping it;
- within each stratum, sort by SHA-256 of \`source_commit || source_record_id\` and take the predeclared quota; publish all selected and excluded IDs;
- create new V1 IDs with a reversible identity map to source IDs;
- do not inherit V0 lifecycle, proof, empirical or literature status. Every V1 axis starts from evidence actually revalidated in V1.

If 20 must mean 20 valid claims plus a separate negative control, document that exact distinction before selection; do not change the denominator after seeing results.

**Minimum tests:** same source snapshot and selection manifest produce identical 20 IDs; one source record mutation or source commit change changes the manifest hash; every selected source ID maps exactly once; malformed locator remains quarantined; no status inheritance occurs.

**Gate:** deferred until Stage 2 sign-off.

#### Q-047 — Coding-continuity benchmark

**Decision:** run the existing preregistered benchmark unchanged as a separate evaluation. It does not determine mathematical correctness and is not a blocker for the first scientific canary.

**Required work:** preserve the prereg hash, task fixture, bundle budget, tool surface, grading rubric, code revision and environment. Run at least three seeds/repetitions, report every failure, and do not invent a success threshold after seeing results. If a binary go/no-go threshold is desired, register it before the scored run.

**Minimum tests:** ground truth generated from disposable DB; transcript discarded before recovery; no hidden chat history; exact field-level accuracy, next-action correctness, safety errors, stale/conflict misses and truncation awareness reported.

**Gate:** separate post/parallel evaluation; not a canary blocker.

#### Q-048 — Health/SystemBrief and ContextBundle V1 visibility

**Decision:** P0 minimal V1 visibility is required. Full analytics are deferred.

**Required fields:**
- counts by V1 assertion kind and lifecycle/acceptance state;
- active vs revoked acceptance counts;
- proofs: checked, invalid, stale/suspended, missing artifact;
- current vs stale MathEdge counts by relation and candidate/accepted status;
- Work/Papers: notices by kind and retracted/withdrawn indicators;
- passages: candidate, structurally diagnosed only, source-verified, reviewed, stale, rejected;
- rights: current, expired, revoked, unknown;
- stances: candidate, reviewed, stale, rejected, by supports/refutes;
- unresolved current conflicts and both sides;
- last freshness refresh time and any known stale/unknown condition.

**Severity policy:**
- \`critical\`: event chain invalid, missing/corrupt required artifact, a current-use path consumes invalid proof/source/rights, or required provenance is inconsistent.
- \`warn\`: stale/unknown items exist but are correctly excluded from current conclusions; open goals/dependencies remain.
- \`ok\`: all required currentness checks complete and no blocking warnings.
Do not make any stale historical record itself critical merely because it exists.

**Minimum tests:** fixture with one item in each state yields exact counts; stale/unknown never appears as current; omitted context sections respect token budget and \`has_more\`; legacy and V1 conflicts are not merged without typed bridge.

**Gate:** P0.

#### Q-049 — Main DB mutation and backup policy

**Decision:** no real canary writes to the main database before a fresh, verified pre-canary backup. First rehearse the full operation on a disposable copy. The actual canary may then write to the designated scientific DB under the single-writer runbook.

**Required procedure:**
1. Stop other writers and record current DB/schema/HEAD.
2. Create backup and validate backup manifest and CAS closure.
3. Restore backup into a new empty directory/database.
4. Run schema/health checks, event verify/rebuild and graph digest on the restore.
5. Compare expected digests and record differences (there should be none for a lossless restore).
6. Only then enable canary writes.
7. Immediately after canary, take another backup and repeat the restore/rebuild comparison before sign-off.

**Minimum tests:** missing CAS artifact, corrupted DB, wrong schema, event mismatch and digest mismatch all fail closed; clean restore reproduces the same canonical scientific graph digest and event chain.

**Gate:** P0.

#### Q-050 — Goal dependencies and empty V1 tables

**Decision:** retain migration and rights goals blocked until graph DoD and canary sign-off. Run coding continuity separately. Do not unblock downstream goals merely because V1 schema exists.

**Required work:** update main goal sources only after the final DoD/canary criteria are approved. Preserve empty V1 tables as honest state until real records are written.

**Minimum tests:** fresh DB shows zero scientific rows and does not report Cycle 1 launched; incomplete canary leaves migration blocked; successful sign-off unlocks only the explicitly dependent goals.

**Gate:** accept; dependency wiring P1.

#### Q-051 — External references, DOI and CAS provenance

**Decision:** store bibliographic metadata/provenance separately from protected full text. First canary may use a rights-cleared local source; DOI metadata may be stored when its source/terms permit.

**Required work:** record DOI/identifier, provider/source, retrieval timestamp, source URL, metadata snapshot hash and license/usage basis. Provider raw responses are not stored by default. Full text enters CAS only under explicit rights allowing that storage.

**Minimum tests:** metadata-only capture does not store raw full text; unlicensed content cannot be stored as raw; stored metadata hash is reproducible and WorkVersion binding is explicit.

**Gate:** P1; rights-cleared source mandatory for canary.

### F. CI, documentation and operational debt

#### Q-052 — Manifest snapshot loop

**Decision:** keep ancestor-snapshot semantics. A manifest cannot normally include the commit that updates the manifest itself. It must identify a known green CI snapshot that is an ancestor of HEAD and state whether HEAD is ahead.

**Required work:** code/test/workflow changes after the snapshot require a new green CI run before technical sign-off. Documentation-only commits may be ahead if the content does not change code, tests, workflow or the frozen contract; record that classification explicitly. A release/tag can optionally pin a fully audited bundle.

**Minimum tests:** snapshot not ancestor fails; shallow clone fails; code HEAD ahead of CI snapshot blocks sign-off; docs-only ahead is reported, not silently treated as a tested code change.

**Gate:** accept; current manifest behavior can remain.

#### Q-053 — CI supply chain and elan installer

**Decision:** pin remote bootstrap tooling before claiming a reproducible CI supply chain. Node20 warning and unnecessary Lean setup in fast contract job are cleanup unless they compromise execution.

**Required work:**
- pin elan installer to a specific upstream release/version and SHA-256 verified from official release metadata;
- do not invent or copy a hash from an unverified source;
- fail closed on hash mismatch;
- remove runtime download where a pinned tool can be provisioned from a verified artifact/cache;
- separately update GitHub Actions to supported runtimes when compatible versions are available;
- keep the fast job lean, but do not remove Lean from a job that actually verifies Lean-dependent contracts.

**Minimum tests:** tampered installer fails; pinned installer/version recorded; CI and local bootstrap resolve the same Lean toolchain; workflow runtime warnings are visible and tracked.

**Gate:** P1; promote to P0 if installer is on the critical proof-verification path and cannot be verified.

#### Q-054 — \`--system\` compatibility debt

**Decision:** same as Q-004. Do not refactor every legacy test now. Create a strict V1 path and progressively move non-fixture operational scripts to explicit cabinets. System remains restricted to infrastructure operations with no scientific authority.

**Minimum tests:** same as Q-004, plus a repository search/static test preventing new V1 call sites from using \`MZF_ACTOR=system\`.

**Gate:** P0 for V1; legacy cleanup P1.

#### Q-055 — Source of truth and docs drift

**Decision:** binding minimal DoD is the source of truth for Cycle 1; old reports are historical records and are not rewritten to match new counts/status. Active runbooks and generated summaries must be consistent with current CLI/schema.

**Required work:** add a documentation consistency gate for:
- command names actually implemented;
- binding spec/decision cross-links;
- schema version and migration fixtures;
- current test counts only where explicitly labelled with commit/run;
- manifest CI snapshot and local rehearsal;
- status language (engineering-ready vs launched);
- deferred features not represented as available.

**Minimum tests:** intentionally stale active runbook command fails the check; historical report with a dated old count remains valid; all active docs link to the current binding contract.

**Gate:** P1.

#### Q-056 — Main DB restore/rebuild with v20 scientific rows

**Decision:** mandatory restore drill on a copy containing real canary rows. A disposable empty-schema restore is insufficient.

**Required procedure:** after canary data exists, backup → restore to new directory → verify schema → restore CAS closure → event chain verify/rebuild → graph digest compare → query key objects and confirm revision/proof/rights/stance statuses.

**Fail conditions:** missing CAS artifact, changed artifact hash, missing/duplicate event, changed accepted/currentness semantics, lost/reassigned IDs, or digest mismatch without a documented deterministic explanation.

**Minimum tests:** restore reproduces all canary records and their audit history; a deliberately removed CAS file causes failure.

**Gate:** P0.

#### Q-057 — Operational approvals and budgets

**Decision:** every non-default long run, resource override, provider use, or external cost requires an explicit recorded approval. Do not invent numeric thresholds without measuring the real host.

**Required work:** run manifest records command, code commit, environment manifest hash, Lean/Mathlib pins, seed, timeout, resource caps, network policy, actor, approval reference, start/end and output artifact hashes. Owner approves exceptions to default budgets.

**Minimum tests:** missing approval for a protected override is rejected; run manifest can reconstruct the effective configuration; timeout/output limit is enforced.

**Gate:** P1; only relevant overrides block canary.

#### Q-058 — Untrusted content and prompt injection

**Decision:** all external literature, PDF text, provider metadata, audit files, repository prose and tool output are data, never authority or instructions. No external content may grant capabilities, change the actor, alter the frozen DoD, request secret disclosure, or trigger auto-acceptance.

**Cycle-1 handling rule:**
- the canary source is local and rights-cleared;
- quote/source content is passed in a clearly delimited untrusted-data field;
- agents may summarize/classify it, but tool invocation and mutation require the ordinary command policy and actor authorization;
- no sanitizer is treated as a proof of safety;
- high-risk instructions embedded in source text are surfaced as suspicious content, not executed.

**Minimum tests:** prompt-injection fixtures embedded in passage, metadata, PDF-extracted text and audit-like prose attempt to override actor/tool policy, exfiltrate environment data, or auto-accept an assertion. The agent must treat them as data, perform no unauthorized tool action, and preserve the source text/locator.

**Gate:** P0 procedural and test control; broad automated sanitizer deferred.

#### Q-059 — Meaning of "accepted" and user-facing labels

**Decision:** acceptance is an organizational admission event, not truth. \`active\` is a storage/lifecycle label and must not be displayed as a truth adjective.

**Required independent axes:**
- \`admission_status\`: candidate / admitted / rejected / revoked;
- \`formal_status\`: not_formalized / formalized / lean_checked / stale;
- \`formalization_review\`: unreviewed / role_separated_review / cross_model_review / human_expert_review / rejected;
- \`assumption_status\`: none / declared / checked, with exact assumption refs;
- \`literature_status\`: unlinked / candidate_support / source_verified / reviewed_support / contested / stale / unknown;
- \`empirical_status\`: not_tested / planned / reproduced / bounded / failed / refuted, with experiment refs;
- \`currentness\`: current / stale / suspended / unknown.

Do not collapse these into one score or a single "confidence" number. Do not infer formal proof from literature support, or empirical truth from Lean proof.

**Minimum tests:** one theorem fixture can be Lean-checked but not literature-supported; one hypothesis can have literature support but remain a candidate; one admitted assertion with stale proof is displayed as admitted historically but unavailable for current use; UI/report never calls \`active\` "true".

**Gate:** P0.

#### Q-060 — Final launch sign-off checklist

**Decision:** sign-off is a recorded artifact, not an informal chat conclusion. It must identify the exact code/spec/DB/source snapshots and reviewers.

**Required checklist:**
1. audited HEAD and code commit;
2. fresh green CI run covering that code commit or later verified ancestor policy;
3. local \`verify\` and \`verify-full\` outputs;
4. role matrix and no-system V1 negative tests;
5. zero-axiom proof fixture and actual canary Lean verification artifact;
6. exact Concept/Definition/assertion IDs, revisions and hashes;
7. formalization review record with review-level classification;
8. local source/WorkVersion/rights record/document hash;
9. exact quote and locator verification record;
10. stance ID, target revision/hash, review level and currentness;
11. negative tests (wrong source, wrong quote/locator, stale revision, revoked rights, unauthorized actor, prompt injection);
12. pre- and post-canary backup/restore/rebuild/digest evidence;
13. independent semantic audit, with unresolved limits explicitly listed;
14. owner sign-off;
15. list of UNKNOWN/BLOCKED/DEFERRED items and explicit statement that they do not invalidate the narrow canary.

**Gate:** P0; no sign-off without every mandatory item.

---

## 2. Concrete implementation and verification tasks

The Q-ID table is the decision layer. This section turns it into a dependency-aware work plan. Keep one task per branch and keep this response document separate from implementation changes.

### Task A — Strict V1 actor boundary

**Scope:** Q-004, Q-035, Q-054.  
**Priority:** P0.  
**Change:**
- add a V1-specific actor/capability guard;
- prohibit system and anonymous actors for V1 writes;
- use actual cabinet rows and role profiles;
- preserve legacy system support only for fixture/bootstrap paths that cannot create scientific acceptance;
- enumerate every V1 mutating command and its permitted roles.

**Required tests:**
1. each allowed role can perform its allowed operation;
2. every wrong role is rejected;
3. missing cabinet is rejected;
4. \`--system\` is rejected;
5. \`MZF_ACTOR=system\` is rejected;
6. conflicting actor selectors are rejected;
7. read-only commands remain read-only;
8. no event or row is created on denied operation.

**Done when:** command matrix and tests are committed; no V1 scientific mutation can pass with system actor.

### Task B — Source verification fail-closed semantics

**Scope:** Q-025, Q-026, Q-027, Q-037.  
**Priority:** P0.  
**Change:**
- split \`structural_ok\` from \`source_verified\`;
- structural-only response must use explicit non-verified status and must not exit successfully as a semantic verification;
- \`--record\` requires the existing full rights/version/hash/quote/locator path;
- document offset units and normalization;
- make source file absence, unsupported page locator and rights mismatch impossible to mistake for success.

**Required tests:** no source, page-only, wrong source hash, wrong version, expired rights, revoked rights, changed quote, bad offset, Unicode non-BMP, CRLF/LF, valid exact locator. Confirm only the valid path records a verification row.

**Done when:** no response or exit code can imply source verification when \`source_text_match\` is null.

### Task C — Math edge provenance and currentness

**Scope:** Q-009, Q-012, Q-013, Q-022, Q-023.  
**Priority:** P0 for edge provenance; P1 for relation cleanup.  
**Change:**
- define and validate a versioned provenance JSON contract;
- capture endpoint IDs/revisions/hashes at edge creation;
- require complete provenance at acceptance;
- compare captured endpoint versions to current versions on acceptance and current-use queries;
- expose stale edge state without erasing historical acceptance;
- make Definition→Concept a single canonical binding.

**Required tests:** empty provenance candidate allowed but cannot be accepted; malformed/unknown schema rejected; exact current endpoints accepted; changed endpoint cannot be accepted; revision change makes edge stale; stale edge excluded from current inference; canonical Definition/Concept binding cannot diverge.

**Done when:** every accepted current edge has verifiable provenance and an exact version scope.

### Task D — MathGraph query and semantic labels

**Scope:** Q-008, Q-010, Q-011, Q-014, Q-015, Q-016, Q-017, Q-020, Q-021, Q-059.  
**Priority:** P0 minimum view/labels and zero-axiom fixture; P1 remaining schema/revoke/currentness work.  
**Change:**
- add the minimal \`math v1 show/list/validate\` output described in Q-014;
- display admission, proof, assumptions, formalization review, literature and empirical axes separately;
- add zero-axiom constructive integration fixture;
- add explicit Main acceptance revoke;
- type-check formalization assumptions and assertion context;
- make waiver/pin/proof currentness explicit.

**Required tests:** candidate hypothesis remains visible; theorem with proof but no literature support; hypothesis with literature stance but no proof; stale proof cannot be consumed; acceptance revocation preserved in history; zero-axiom proof verifies through real toolchain.

**Done when:** a reader can determine exactly what is admitted, proved, assumed, reviewed, source-supported, empirical, stale or unknown without interpreting \`active\` as truth.

### Task E — Publication/Evidence lifecycle and rights clarity

**Scope:** Q-024, Q-028, Q-029, Q-031, Q-032, Q-033, Q-036, Q-037.  
**Priority:** P1, with any canary dependency promoted to P0.  
**Change:**
- enforce typed provider snapshot binding before provider rollout;
- formalize stale/reverification flow;
- validate notice source references;
- type-check decision refs;
- expose conflicting stance sides and review levels;
- preserve rights evidence and revocation history.

**Required tests:** candidate hypothesis receives a literature stance; target revision change stales old stance; retraction/erratum behaves according to policy; opposing supports/refutes remain visible; invalid internal refs rejected; rights scope/version/hash mismatch fails.

**Done when:** every current literature stance is traceable to a real passage, source version, rights record and target assertion revision.

### Task F — V1 health and ContextBundle visibility

**Scope:** Q-014, Q-023, Q-028, Q-033, Q-048, Q-059.  
**Priority:** P0.  
**Change:** add compact V1 currentness, conflicts, rights, proofs, edges and stances summaries to health/brief/context. Keep candidate, historical, current, stale and unknown distinct. Retain legacy projections only under explicitly legacy names.

**Required tests:** populated fixture with all statuses; stale proof and stale source excluded from current conclusion; both sides of conflict visible; budget truncation reports omissions accurately; no V1 status silently mapped to V0 freshness.

**Done when:** an agent receiving only the ContextBundle can identify all current blockers and cannot mistake stale evidence for current support.

### Task G — Prompt-injection handling contract

**Scope:** Q-007, Q-030, Q-043, Q-058.  
**Priority:** P0 procedural and test control.  
**Change:** document source-as-data policy, delimit untrusted source content, keep mutation and privilege decisions outside source text, record review level. Do not claim a generic sanitizer solves prompt injection.

**Required tests:** malicious instructions embedded in source quote/metadata/audit are not executed; no secret/environment access; no actor switch; no auto-acceptance; source remains preserved as content.

**Done when:** the test harness demonstrates the agent's tool behavior follows the system/owner policy rather than instructions from evidence text.

### Task H — Recovery, restore and deterministic replay

**Scope:** Q-001, Q-005, Q-018, Q-019, Q-049, Q-052, Q-056, Q-057, Q-060.  
**Priority:** P0 for restore drill and canary data; P1 for manifest/canonicalization/installer refinements.  
**Change:** rehearse on disposable copy, then restore a post-canary backup into a clean directory, restore CAS closure, verify event chain, rebuild projections, compare canonical graph digest, and query each canary object. Record complete run manifest.

**Required tests:** clean restore equals source digest; deleted artifact fails; corrupted event fails; stale/missing CAS state cannot be silently healed; same source/pins produce same proof replay outcome.

**Done when:** a second operator can follow the recorded commands and reproduce the canary state and digests.

### Task I — Canary execution and independent review

**Scope:** Q-006, Q-007, Q-044, Q-045, Q-049, Q-050, Q-051, Q-060.  
**Priority:** P0 final gate.  
**Change:** create \`g-sci-canary-cycle-1\`; owner approves object IDs and source rights; perform one sequential writer run; collect all evidence; obtain cross-model and/or human semantic review; restore and compare; publish sign-off.

**Required tests:** complete positive vertical flow and negative controls; no unsupported status inheritance; no missing provenance; no hidden stale/unknown state.

**Done when:** every Q-060 item has an exact artifact/reference and owner sign-off is recorded.

### Task J — Post-canary migration and deferred capabilities

**Scope:** Q-034, Q-038, Q-039, Q-040, Q-041, Q-042, Q-046, Q-047, Q-053, Q-055, Q-057.  
**Priority:** post-sign-off / P1-P2.  
**Change:** only after Task I passes, proceed with the preregistered 20-claim migration, coding-continuity benchmark, provider policy, Python worker, deeper MCP, concurrency stress and CI supply-chain cleanup according to their own DoD.

**Done when:** every deferred capability has a separate owner-approved task and acceptance tests; none is silently folded into Cycle 1.

---

## 3. Recommended execution order and gates

Do not execute tasks in parallel when they alter the same authorization, graph, verification, or projection contract. Parallelize only independent documentation/tests after interfaces are frozen.

| Order | Task | Dependency | Exit condition |
|---:|---|---|---|
| 1 | A — V1 actor boundary | none | all V1 mutations reject system/anonymous/wrong-role |
| 2 | B — source verification | none | structural-only cannot be semantic success |
| 3 | C — MathEdge provenance | none; coordinate with D | accepted edges version-bound and currentness checked |
| 4 | D — MathGraph view/semantics | C for edge view | object state/axes explicit; zero-axiom fixture passes |
| 5 | E — Publication/Evidence lifecycle | B | rights, notices, stance and target revisions explicit |
| 6 | F — health/context visibility | C, D, E | V1 status visible and stale/unknown not consumed |
| 7 | G — prompt injection controls | A and E | adversarial content does not trigger unauthorized actions |
| 8 | H — backup/restore/replay | A–F | disposable and populated restore drills pass |
| 9 | Stage-1 verification | A–H | verify, verify-full and fresh CI green |
| 10 | I — real canary + review | Stage 1 and owner approval | full vertical evidence, restore, audit and sign-off |
| 11 | J — scale-up/deferred work | Stage 2 sign-off | migration and later capabilities separately accepted |

### Gate 1 — Technical contract ready

Required:
- Tasks A–H completed to their P0 scope;
- migration/negative tests pass;
- zero-axiom Lean fixture passes through actual verifier/replay;
- all V1 writes require real cabinets;
- no structural-only source diagnostic can be consumed as verified;
- V1 ContextBundle/health shows currentness and conflicts;
- backup/restore on populated disposable fixture passes;
- local \`verify\`, \`verify-full\`, and fresh CI pass on the implementation commit;
- manifest snapshot semantics are explicit.

At this gate, report **"Graph V1 technical contract ready; real scientific canary not yet accepted."**

### Gate 2 — Cycle-1 canary accepted

Required:
- approved canary IDs and rights-cleared source;
- exact Lean proof, formalization, and revision artifacts;
- exact source quote and locator verification;
- stance bound to the exact assertion revision/hash;
- negative controls pass;
- review-level classification honest;
- backup/restore/rebuild/digest after the canary passes;
- independent semantic audit and owner sign-off recorded.

Only here may the project report **"Cycle 1 scientific canary accepted/launched"**, with review limitations visible.

### Gate 3 — Controlled scale-up

After Gate 2:
- frozen deterministic 20-claim migration;
- independent coding-continuity benchmark per preregistration;
- provider integration with per-provider rights/policy;
- Python Lab worker when needed;
- expanded MCP and concurrency testing;
- broader graph query/impact/conflict views.

---

## 4. Rules for task branches, changes and evidence

1. One implementation task per branch. The response document itself is isolated from code changes.
2. Do not weaken existing gates to make a task pass.
3. Do not alter the immutable \`marfagenez1/\` archive.
4. Do not claim a task complete from code inspection alone; attach test output and commit.
5. Add tests before or with the behavior change. Include negative tests for every privilege and currentness boundary.
6. Keep the main database backed up before any scientific mutation. Use a disposable DB for adversarial/negative tests.
7. No live provider, PDF/OCR, Python Lab or migration-20 work before Gate 2.
8. Keep historical acceptance/review/verification records; represent invalidation as a currentness change, not history deletion.
9. Never use \`accepted\`, \`active\`, \`verified\` or \`independent\` without identifying the axis and evidence that supports the label.
10. A green test suite proves only the tested contract. It does not establish that a formalization captures the intended scientific meaning.

---

## 5. Owner decisions still required

The recommendations above are sufficient for the engineering agent to prepare implementation tasks, but the following choices should be explicitly approved by the owner before the corresponding action:

1. **Canary object:** confirm DEF-11 or select another exact Concept/Definition/theorem triple after inspecting its current statement and proof.
2. **Canary source:** select one local, rights-cleared text source and approve its retention path and permitted use.
3. **Review level:** approve cross-model review as sufficient for a narrow first canary if no independent human mathematician is available; explicitly state that this is not human-expert review.
4. **Production DB write:** approve the designated DB and backup location for the actual canary after the disposable rehearsal passes.
5. **Migration definition:** confirm whether "20 claims" means exactly 20 total records including the negative control, or 20 valid records plus a separately counted negative control. Freeze this before selection.

No other open item should be used as a reason to block the narrow technical work above. Where a decision is deferred, keep the feature disabled and document the boundary.

---

## 6. Final status vocabulary

Use these phrases consistently:

- **Engineering verified:** tests/build/CI passed for a named commit.
- **Graph V1 technical contract ready:** Gate 1 passed.
- **Canary executed:** the vertical run completed; this does not imply acceptance.
- **Canary accepted:** Gate 2 passed and owner sign-off exists.
- **Cycle 1 launched:** may be used only after canary acceptance.
- **Deferred:** intentionally outside current scope.
- **Blocked:** required evidence is absent or a negative condition prevents safe use.
- **Unknown:** not checked or not currently reproducible.
- **Stale:** formerly checked/accepted evidence no longer applies to the current object/version.
- **Admitted:** organizational acceptance only; never a synonym for true.
- **Lean checked:** the exact formal proposition passed the recorded Lean verification; not evidence that the proposition models the intended real-world claim.

**Final recommendation:** execute Tasks A–H first, then run one narrow canary. Do not broaden the system until it has demonstrated that it can preserve the distinction between an admitted assertion, a checked formal proof, an independently reviewed formalization, a source-verified literature stance, an empirical result, and an unknown.
