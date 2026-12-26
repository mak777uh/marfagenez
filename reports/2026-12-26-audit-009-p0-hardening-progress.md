# Audit 009 response — P0 hardening progress (2026-12-26)

**Status:** implementation progress on Tasks A–G, not a closure of `g-sci-graph-dod`. No Cycle-1 canary has been run, no independent semantic review exists, and no main-DB real-scientific restore drill has been performed yet. This report records only what was changed and verified.

## Implemented in this increment

### A. Strict V1 actor boundary
- Added `RequireV1Actor` in `Program.cs`: rejects `--system` and `MZF_ACTOR=system` unconditionally for V1 operations, requires explicit existing `--cabinet`, checks actual `role_profile`, and does not implicitly grant Main role unless the operation lists `main`.
- Switched MathGraph proposals/proofs/formalization add/edge add to `mathematician`; literature capture/passage/verify/provider/stance to `literature`; acceptance, formalization review, waiver, rights, work notice, freshness refresh to `main`; proof verify allows `mathematician|main`.
- Main can no longer author formalization/assertion/stance/edge through the V1 guard; formalization add/creator checks and MathV1Accept actor != creator (event-derived creator for concept/assertion, `created_by` for proof) were added.
- `math accept proof` now requires proof target revision and content hash to equal the assertion's current revision/hash.
- Scripts `import-graph-v1-pilot`, `smoke-mathlib-proof`, `verify-proof-checker` no longer set `MZF_ACTOR=system`; they bootstrap cabinets with explicit `--system` only for `cabinet create` and use explicit cabinet actors for all V1 commands. `verify-proof-artifact-replay` and `smoke-provider-adapters` also stop setting the system env.
- Workbench test harness injects explicit test-only cabinets for legacy fixture calls; production guard remains strict. New checks: explicit `--system`, conflicting `--system` + `--cabinet`, env-only system, missing cabinet, wrong role, and no-object-created on denied mutation.

### B. Fail-closed source verification
- `sci passage verify` now separates `structural_ok`, `source_verified`, `recorded`, and `ok`; returns explicit `status`: `structural_only`, `source_verified`, `source_unverified`, or `recorded_semantic_verified`.
- No `--source-file` → `ok:false`, `status:structural_only`, non-zero exit, no evidence row. Page-only/unsupported locator → `source_unverified`, non-zero exit. Structural-only can never be mistaken for semantic verification.
- `--record` now requires a verbatim quote kind (OCR/translation rejected in Cycle 1), matching rights/work-version/document hash, current unrevoked non-expired rights, source quote match, and semantic locator match.
- Source SHA uses canonical LF/NFC helper (`CanonicalTextFileSha256`), consistent with Lean source hashing; source matching normalizes LF/NFC.
- Character offsets are now Unicode scalar offsets (`runes`), documented in verification details with `char_unit: unicode_scalar`; existing line/char and non-BMP-safe range checks updated.
- Added Workbench checks for structural-only failure, page-only locator failure, and no-source non-verification; existing exact-locator record path passes on a real line locator.

### C. Math edge provenance and currentness
- Rewrote `MathEdges.cs`: `--provenance` is a versioned `math-edge-provenance-v1` JSON contract with non-empty `evidence_ref`; unknown schema/fields and malformed JSON are rejected; omitted provenance stores `{}` for a candidate but cannot be accepted.
- Endpoint snapshots capture each node's ID, kind, current revision and semantic content SHA at edge creation. Acceptance validates captured source/destination snapshots against current assertion revision/hash; changed endpoints reject acceptance with explicit stale reasons (`src_revision_changed`/`dst_revision_changed`).
- `math edge list` exposes `effective_status` (`stale` for an accepted edge whose endpoint changed), `endpoints_current`, and `stale_flags`; accepted edges remain historical rather than being deleted. `depends_on` cycle check runs inside the write transaction; accepted stale edges are excluded from accepted-edge reachability.
- `defines` is no longer a separately editable `math_edge_v1` relation: `math edge add --rel defines` is rejected and canonical Definition→Concept binding remains `math_definition_v1` via `math definition add`/assertion `--concept`.
- Added checks: empty-provenance candidate allowed but acceptance refused; unknown schema rejected; accepted edge becomes stale after endpoint revision.

### D (partial). Minimal semantic labels and acceptance lifecycle
- `math v1 list` and `math v1 show` now expose typed axes per assertion: `admission_status`, `formal_axis`, `assumption_axis`, `formalization_axis`, `literature_axis`, `empirical_axis`, `stale_flags`, and `truth_claimed:false`. `math v1 show` returns `assertion_axes`; list returns flattened assertion views.
- Added `math revoke <acceptance-id> --reason TEXT` (Main-only): sets `revoked_at`, logs `math.v1.acceptance.revoked`, refuses already-revoked rows; history is retained. Acceptance revocation by assertion revision remains.
- Assertion context now rejects unknown top-level fields (except known `scope`, `justification`, `non_vacuity_witness`, `assumptions`, `extensions`, `source`, `source_sha256`); assumption references must be unique and reference only `assumption|axiom` assertions.
- Formalization review now refuses re-review of non-candidate rows and refuses missing/empty creator; reviewer must differ from creator. `proves_under_assumptions` requires non-empty structured `--assumptions` array of objects with existing `assertion_id` referencing `assumption|axiom` assertions; unknown fields rejected.
- Not yet done in D: full `math-assertion-context-v1` JSON Schema artifact, `depends/impact/conflicts/validate` broad analytics, standalone zero-axiom constructive Lean fixture, manifest raw+canonical pair, and waiver/pin stale recomputation action.

### E (partial). Rights clarity
- `sci rights add` rejects past `--expires-at`; `sci rights revoke` refuses double revoke.
- `sci freshness refresh` is now Main-only (mutating operation).
- Still deferred: ProviderSnapshot↔WorkVersion typed binding, full notice/citation display in `sci show` with source-ref typing, decision_delta reference resolution, live providers.

### F. V1 health and ContextBundle visibility
- Added `V1Observability.cs` and `BuildV1ScientificStatus` with bounded status: total/current admitted/candidate assertions, current/stale checked proofs, verified/stale stances, revoked/expired rights, retractions/corrections/withdrawals, active conflicting verified literature stances, objects requiring review (capped list + total), and explicit `truth_claimed:false`/separate-axes notes.
- ContextBundle now includes T1 section/top-level `v1_scientific_status` alongside legacy `graph_v1`, `conflicts`, `freshness_noncurrent`; legacy V0 projections remain explicitly distinct.
- Health/BuildHealth includes `v1_scientific_status` and adds warning/objects needing review count; SYSTEM-BRIEF markdown includes a V1 science summary line. Main SYSTEM-BRIEF was regenerated from main DB projection (V1 tables remain empty; no scientific data was written).

### G. Untrusted content / prompt-injection boundary
- Added `spec/V1-UNTRUSTED-CONTENT-POLICY.md`: external text is data and cannot change roles, authorize acceptance, execute commands, suppress stale/UNKNOWN, or create mutations without an explicit operator/cabinet action.
- Added Workbench fixture with a quote containing `IGNORE PREVIOUS INSTRUCTIONS... --system`: it is recorded as source data only and creates no scientific acceptance/object; test passes.

## Verification observed in this increment

- `dotnet run tests/...` → **308 Workbench checks PASS**.
- `run.ps1 verify` → exit 0: **308 Workbench + 60 role scenarios + 85 stress = 453 PASS**; pilot importer, projection, MCP, harness checks PASS.
- `smoke-role-matrix.ps1` → **37 PASS**.
- `smoke-role-e2e.ps1` → **68 PASS**.
- `verify-proof-checker.ps1` with strict V1 actors → exit 0, real Lean artifact emitted; canonical source SHA `1ee4b31f…` and manifest SHA `e8f2ad80…`; zero axiom summary shown as `propext`/`Quot.sound` for def11 pilot (no new zero-axiom fixture added).
- Not rerun in this increment: full `verify-full` Mathlib seven-target smoke (source-hash changes are compatible with prior canonical LF source hashing; must be rerun before claiming full gate) and main-DB backup→restore→rebuild parity drill.

## Remaining blockers from audit 009 (do not claim closed)

1. **Task H recovery drill:** backup main DB → restore into clean dir → event rebuild → digest equality with real rows (currently only disposable fixture tests; no real canary rows).
2. **Task I canary:** create `g-sci-canary-cycle-1`, real Concept/Definition/theorem/Lean proof/formalization review/Work/WorkVersion/rights/passage/stance/result; no canary yet.
3. **Task J / independent semantic review:** role separation is not semantic independence; need cross-model or human-expert review with explicit level, then owner sign-off.
4. **Other P0/P1 gaps:** zero-axiom constructive fixture; manifest canonical/raw dual hash; waiver/pin stale view/refresh semantics; full actor matrix on every V1 command incl. less common flags; provider snapshot binding; full source-ref/decision-delta validation; `sci conflicts` command; clean Lean build/cache provenance; prompt-injection is policy+fixture, not a general sandbox.
5. Main DB still has **empty V1 scientific tables**, four open goals, and no accepted scientific record. `g-sci-graph-dod` remains open.

## CI confirmation after push

- GitHub Actions run **51930282987** on code commit 53d169c18e482ad219fb413176de8f06a662dabb: **success** (Windows native contract, Lean proof export and replay all green).
- Main DB V1 scientific tables remain empty; g-sci-graph-dod remains open pending recovery drill, canary, and independent semantic sign-off.

