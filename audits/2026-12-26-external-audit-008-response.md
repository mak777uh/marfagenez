# Response to External Audit 008 — Graph V1 minimal DoD hardening

**Audited commit:** `d1db83c7d9fa3acdc2e7cb3ed64ea2b9d564ca4e` (reference `b6c8c803f923a270f713323b20554a6db10c82a1`). **Implementation commit:** the hardening commit following this response; see session/push record.  
**Status:** substantial P0 hardening implemented and locally verified; `g-sci-graph-dod` is **not yet closed** pending live CI, real canary(s), and the explicitly listed remaining contract gaps.

## Implemented in this hardening pass

### Schema v20 migration

- `sci_evidence_passage_v1.created_by`, `sci_stance_edge_v1.created_by`;
- `sci_stance_edge_v1.target_revision_no`, `target_content_sha256`;
- `sci_rights_record_v1.revoked_at`, `revoke_rationale` (revoke no longer overwrites original `expires_at`);
- `sci_work_update_v1` append-only notice table (`retraction|erratum|correction|withdrawal`);
- `math_edge_v1` with `defines|depends_on|qualifies|refutes|contradicts`, candidate/accepted/rejected/superseded;
- partial unique index `idx_math_acceptance_active` for one active acceptance per object;
- `event rebuild` and `graph digest` now share the same V1 table list including `math_edge_v1`, `sci_passage_verification_v1`, `sci_work_update_v1`.

### MathGraph acceptance and proof integrity

- `math proof add --status checked` is rejected; only `math proof verify` may set `checked` after pinned Lean build/axioms/replay + CAS artifact.
- Proof verification now enforces `--source` matches `--module` file, declaration short name occurs in source, multi-line `#print axioms` parsing, zero-axiom constructive proofs, and fail-closed waiver expiry. Acceptance checks live `math_waiver_v1.status='approved'` and expiry.
- Assertion `context_json` is typed/canonicalized: required non-empty `scope`; axiom/assumption require `scope`, `justification`, non-empty `non_vacuity_witness`; optional `assumptions` must reference existing assertion IDs.
- Canonical semantic assertion hash (`AssertionSemanticHashV1`) normalizes NFC/LF, sorts JSON keys, excludes `legacy_provenance` and identity/timing fields; raw byte hashes remain separate for artifacts.
- Acceptance matrix enforced:
  - `definition`: typed context + linked Concept in `math_definition_v1` + Main rationale;
  - `theorem|lemma|proposition|corollary|bound`: strict checked Lean proof + verification artifact + approved formalization on exact current revision/hash, with compatible `mapping_kind` (`proves` or `proves_under_assumptions`);
  - `counterexample`: same + accepted `math_edge_v1(rel='refutes')` edge;
  - `axiom|assumption`: typed witness policy, admitted as assumption not Lean truth;
  - `conjecture|hypothesis|observation`: rejected by `math accept` (remain open candidates);
  - duplicate active acceptance rejected; revision revokes both assertion and proof acceptances and marks dependent stances stale.
- Minimal V1 edges implemented via `math edge add|accept|list` and `math_edge_v1`; `depends_on` cycle rejection (candidate/accepted), typed endpoint/kind checks, Main-only acceptance with creator != reviewer.
- `math import-kg --dry-run` boolean parsing uses explicit true/false helper.
- Lean source SHA-256 is now computed on canonical LF/NFC UTF-8 text in ProofVerifier and ArtifactReplay; pilot scripts use the shared `scripts/canonical-file-hash.ps1` helper and canonical hash constants. This was validated after CI exposed the CRLF-vs-LF mismatch (`BirthDeath.lean` canonical b47f0db3…).

### Publication–Evidence hardening

- `sci stance add` only allows `target-kind=assertion`; V0 `claim`, `math`/`math_assertion`, `question` targets rejected; target must be a scientific claim (not definition/axiom); stores `created_by`, target revision and content hash.
- `decision_delta` strict JSON object validation: `kind` in `assumption|prediction|counterexample|queue|none`; supports/refutes cannot use `none`; non-empty string `explanation`; optional `before_ref`/`after_ref` must be strings; stored canonicalized.
- `sci passage verify`: requires literature role actor; case-sensitive exact quote for `verbatim`; LF/NFC-normalized line, line_start/line_end, char_start/char_end semantic locators; rejects malformed/contradictory locators; `--record false` no longer triggers record; rejects translation quote kind for recorded semantic verification; diagnostic without source file explicitly labels `structural_check only`.
- `sci rights add` trims/rejects whitespace `--work-version` before lookup; `sci rights revoke` sets `revoked_at`/`revoke_rationale`, preserves original expiry, and atomically marks dependent verified passages/stances stale.
- `sci passage review` / `sci stance review`: reviewer != `created_by`; allowed statuses and stale re-review; exact verification/passage/version/rights/target revision checks; live rights check on stance's own verification.
- `sci freshness refresh` checks rights on each stance's own `passage_verification_id`, not any verification of the passage; stale propagation events logged.
- `sci work notice add <id> --work ... [--version] --kind retraction|erratum|correction|withdrawal --source-ref ... --rationale ...` records notice and marks linked passages/stances stale.
- Provider `--store-raw` now parses booleans explicitly, rejects revoked/malformed-expiry rights and disallowed content types for raw storage.
- `WorkResultRefs` supports `decision:`, `formalization:`, `stance:`, `edge:`; `verification:` validates CAS file existence and SHA-256 (as `artifact:` already does).

### CI manifest fix

- All GitHub Actions checkout steps now use `fetch-depth: 0` (shallow clone caused ancestry false negative); manifest gate fails with explicit message if repository is shallow. Local gate remains green for snapshot ancestor `efd108fa`.

### Docs/authority

- `DEC-0023` added; `spec/GRAPH-V1-MINIMAL-DOD.md` is the binding minimal launch subset.
- `MATHGRAPH-V1.md` / `PUBLICATION-EVIDENCE-GRAPH-V1.md` demoted to design baseline / freeze-candidate, partially implemented.

## Local verification after hardening

- Workbench tests: **289 PASS**; role scenarios 60 PASS; stress 85 PASS.
- Fast verify: exit 0 (289+60+85=**434 PASS**; broker/MCP/ACP unchanged).
- Role matrix 37 PASS; role E2E 68 PASS; continuity PASS.
- Main DB backed up raw before migration to `C:/MarfagenezData/backups/20261226-before-v20-raw`; migrated to schema v20; after-v20 Workbench backup `C:/MarfagenezData/backups/20261226-after-v20-hardening` (schema 20, 0 artifacts). Main goal queue remains open (4 goals); main DB V1 scientific tables still empty.

## Remaining audit gaps (not claimed closed)

1. Real Cycle 1 canary(ies) and independent semantic audit have not run; `g-sci-graph-dod` remains open.
2. Live CI for the hardening commit must be observed green; only old snapshot efd108fa is confirmed.
3. Full no-system actor ban is not enforced for all existing fixture/test call sites; explicit cabinets are used in runbooks/E2E but shared helper still allows `MZF_ACTOR=system` for legacy tests.
4. Full computed `math v1` views (`depends/impact/conflicts/gaps/validate`, active/revoked acceptance filtering) and cross-graph health/ContextBundle stale/conflict visibility are not yet implemented; current views remain partial.
5. Provider snapshot → WorkVersion typed binding, page/PDF/OCR parsing, full live provider policy, mutating MCP parity and Python lab worker are deferred. Canonical LF source hashing for Lean proofs is implemented locally but requires fresh CI to confirm.
6. `math_edge_v1` commands are tested for add/accept/cycle/wrong-kind; full view/command integration (impact/conflicts) and broad relation conformance remain to be completed.

The goal should **not** be marked closed solely on this response; next gate is fresh CI + a thin real canary and external semantic review.

## Final evidence after canonical LF hash fix (2026-12-26)

- GitHub Actions on 67b12e37a0912ee5c06b51f2118368c0ebb2afe1 and final code commit  fa3018e5b7f28901ca7518a041c62afffe9c014: **Windows native contract success** (run 51920809809 on 0fa; export and replay jobs success). Root cause of prior CI failures was shallow-checkout ancestry plus CRLF-vs-LF source hash mismatch; fixed by etch-depth: 0, shared canonical LF/NFC hash helper and canonical source hashing in ProofVerifier/ArtifactReplay.
- Local un.ps1 verify-full after these changes: **exit 0** — 289 Workbench +60 role +85 stress, external Lean replay, all seven Mathlib pilot targets PASS. Local fast verify after manifest docs update still required before final push.
- Main DB raw pre-v20 copy: C:/MarfagenezData/backups/20261226-before-v20-raw; migrated schema v20; post-v20 backup C:/MarfagenezData/backups/20261226-after-v20-hardening (schema 20, 0 artifacts).

