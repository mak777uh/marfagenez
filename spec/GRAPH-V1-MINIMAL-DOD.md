# GRAPH-V1-MINIMAL-DOD — binding minimal scientific contract for Cycle 1

**Status:** binding minimal launch subset under [DEC-0023](../DECISIONS.md); schema **v20**.
**History:** the broader MATHGRAPH-V1 and PUBLICATION-EVIDENCE-GRAPH-V1 documents are **design baselines / freeze-candidates**, partially implemented. Where they mention additional relations/views/provider features not listed here, those are deferred until a concrete Cycle 1 object needs them. This document does not rewrite DEC-0020/0021/0022.

## 1. Scope frozen for Cycle 1

- MathGraph minimal: Concept, Assertion revisions, definitions linked to Concept, ProofRecord/verification artifacts, formalization review, acceptance/revocation, and minimal typed `math_edge_v1`.
- Publication/Evidence minimal: Work, WorkVersion, ProviderSnapshot, EvidencePassage, rights record, recorded locator verification, passage review, stance, retraction/update notice.
- All new V1 scientific writes must use V1 commands (`math concept|assertion|definition|proof|formalization|waiver|accept|edge|v1` and `sci ...`). Legacy V0 commands remain compatibility fixtures, not first-cycle runbook inputs.
- Live provider APIs, PDF/OCR/translation parsing, mutating MCP parity, CPython laboratory workers and exploratory relations remain deferred. Lab is not required for the formal/literature canary.

## 2. Schema v20

Migration `v19 → v20` adds/changes:

- `sci_evidence_passage_v1.created_by`;
- `sci_stance_edge_v1.created_by`, `target_revision_no`, `target_content_sha256`;
- `sci_rights_record_v1.revoked_at`, `revoke_rationale` (revocation no longer overwrites original expiry);
- `sci_work_update_v1` append-only notice table; kinds `retraction|erratum|correction|withdrawal`;
- `math_edge_v1` with relation allowlist `defines|depends_on|qualifies|refutes|contradicts`, candidate/accepted/rejected/superseded status;
- partial unique index: one active acceptance per `(object_kind, object_id)` where `revoked_at IS NULL`.

`event rebuild` and `graph digest` use the same V1 table list, including `sci_passage_verification_v1`, `math_edge_v1`, `sci_work_update_v1`.

## 3. Enforced status and proof rules

- `math proof add --status checked` is rejected; only `math proof verify` can set `checked` after pinned Lean build/axiom check/leanchecker replay and CAS artifact creation.
- Lean verification requires source path to match `--module`, declaration short name to occur in source, exact toolchain/manifest checks, multiline `#print axioms` parsing, zero-axiom success, and unknown-axiom coverage by a live approved, non-expired waiver. Acceptance also checks the live waiver, not only the proof row snapshot.
- Assertion acceptance matrix:
  - `definition`: typed context (`scope`), linked Concept in `math_definition_v1`, explicit Main cabinet + rationale;
  - `formula|theorem|lemma|proposition|corollary|bound`: strict checked proof + verification artifact + approved compatible formalization for current revision/hash; `mapping_kind` must match `proof_link` (`proves` or `proves_under_assumptions`). Native `formula` context additionally requires non-empty `formula_lean`; schema v21 rebuilds `math_assertion_v1` to allow kind `formula` and preserves existing rows/digest.
  - `counterexample`: same strict proof/formalization plus an accepted `math_edge_v1` `refutes` edge;
  - `axiom|assumption`: typed context requires `scope`, `justification`, non-empty `non_vacuity_witness`; admitted as assumption, never as Lean truth;
  - `conjecture|hypothesis|observation`: cannot be admitted as proved truth by `math accept`; remain candidate/open records.
- Duplicate active acceptance is rejected. Revision revokes active assertion and proof acceptances and marks dependent candidate/verified stances stale.
- Proof formalization review and SciGraph passage/stance semantic review require a reviewer different from stored creator.
- `sci passage verify` without `--source-file` is explicitly diagnostic/structural only; `--record` requires full_text/pdf rights bound to work version and exact document SHA, case-sensitive verbatim substring, normalized line/char locator semantics (line, line_start/line_end, char_start/char_end on LF text), rights current, and rejects translation quote kind for recorded semantic verification.
- `sci stance add` accepts only `target-kind=assertion` (no V0 `claim`/math target bypass), records target revision/content hash and creator, and requires strict `decision_delta` JSON: object with kind `assumption|prediction|counterexample|queue` (for supports/refutes; `none` forbidden) and non-empty explanation.
- `sci passage review` requires candidate/stale passage, matching successful verification, current rights, reviewer != creator. `sci stance review` requires candidate/stale, verified passage, matching current verification rights, current target revision/hash, reviewer != creator.
- `sci rights revoke` sets `revoked_at`, preserves original expiry, and atomically stales dependent verified passages/stances. `sci freshness refresh` handles expiry/time-based and multi-verification checks per stance's own verification rights; `sci work notice add` records retraction/correction/erratum and stales linked passages/stances.

## 4. Minimal relations frozen for Cycle 1

- `defines`: assertion(kind=definition) → concept (Concept link also persisted in `math_definition_v1`).
- `depends_on`: assertion → assertion; DAG; candidate and accepted cycles rejected.
- `qualifies`: assertion(kind=assumption|hypothesis) → assertion.
- `refutes`: assertion(kind=counterexample) → assertion.
- `contradicts`: assertion → assertion; conflicts retained, never auto-resolved.
- Edges start `candidate`; `math edge accept` requires Main cabinet, different creator, rationale. Other relations (`equivalent_to`, `supersedes`, `specializes`, `generalizes`, `implies`, exploratory tags) deferred.

## 5. Canonical hashing

- Assertion context must be a JSON object with `scope` and kind-specific required fields; context is canonicalized (NFC, LF, sorted object keys) and stored canonical.
- Semantic assertion hash covers `schema=math-assertion-v1`, kind, normalized statement, canonical context without `legacy_provenance`; IDs/timestamps/actors are excluded. Raw artifact/byte hashes remain separate from semantic hash.

## 6. Acceptance evidence required before closing the goal

- `DEC-0023`, this spec, schema v20 migration fixture and clean-DB replay/digest evidence;
- Workbench tests including negative tests for spoofed checked status, missing typed context, role/target spoof, self-review, cycle, strict decision_delta, rights revoke immediate stale, waiver live check;
- `run.ps1 verify` and `run.ps1 verify-full` exit 0 plus fresh green GitHub Actions on the hardening commit;
- real vertical canary(s) with backup → restore → event rebuild digest comparison and independent semantic audit before scaling to the 20-claim migration.

## 7. Known remaining implementation gaps before declaring the goal closed

- Global `--system` fixture actor is still permitted by shared helper for compatibility; production runbook requires explicit cabinets, and full no-system enforcement on every V1 mutation is not yet complete.
- Health/ContextBundle do not yet surface all V1 stale/contested counts (minimal CLI/refresh/show paths are implemented).
- Provider snapshot-to-WorkVersion typed binding and live provider policy remain deferred; first canary uses a rights-cleared local source.
- Cross-platform canonical source hashing and PDF/OCR locators remain deferred; Cycle 1 restricts verified locators to local text.
- Real canary (`g-sci-canary-cycle-1`) and independent external semantic audit have not yet been run.
