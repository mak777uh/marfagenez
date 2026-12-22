# Phase 0 — read-only baseline inventory

**Snapshot ref:** `master`  
**Snapshot commit:** `38825ef6915f9401bf89669400286d918ea0413c`  
**Observed:** 2026-12-22  
**Method:** GitHub Git Trees API, recursive tree; source files read from the exact snapshot. No repository files, database, working tree, or local runtime state were modified.

## 1. Snapshot facts

- Recursive Git tree: **8,226 entries**, not truncated.
- Tracked `.jsonl` files: **841**.
- Tracked `lab/` entries: **500**.
- Tracked `.coord/` entries: **1,788**.
- Tracked `literature/` entries: **1,342**.
- Tracked `kg/` entries: **41**.
- Tracked `laws/` entries: **188**.
- Tracked `results/` entries: **1,108**.
- The tree includes 187 Lean files, 277 Rust files, 991 Python files and 841 JSONL files (extension counts include all directories).

These are Git-tree counts, not counts of live database rows, unique scientific claims, or current working-tree files.

### Database caution

The snapshot contains two paths named like SQLite databases:
- `control.db`
- `lab/lab.db`

Both are **zero-byte Git blobs** in this commit. They are placeholders, not evidence of a usable canonical database. The operational context compiler declares `lab/state/control.db` as its default database path, but that path is not present in the tracked tree. Its live runtime existence, schema version, row counts, WAL state, and backup health therefore remain **unverified**. Do not initialize, overwrite, migrate, or infer state from the two empty tracked placeholders.

## 2. Existing operational components — confirmed from source

### Control Plane

- `lab/service/control.py` is a substantial SQLite service implementation (1,928 lines at the snapshot).
- It defines task/version/dependency/lease/attempt/artifact/upload/submission/message/idempotency/audit tables.
- Lease model includes task-scoped monotonic `lease_epoch`, boot identity, wall and monotonic timestamps, and a partial unique index allowing one active lease per task.
- Claim runs under `BEGIN IMMEDIATE`, checks idempotency under the same write lock, expires old leases, and fences stale epochs.
- Audit events carry previous/current hashes; the module documents append-only hash-chain behavior.
- Submission rows have a `scientific_outcome` field distinct from submission `status`.

### Additional operations and artifact handling

- `lab/service/v2_ops.py` extends the existing service and contains schema migrations, proposal/review lifecycle, cancellation, event cursors, projections, and blob GC.
- Review artifacts store author/reviewer identities and the reviewed bundle digest.
- The code describes projection rebuild and mark-and-sweep GC. Their production safety still requires fault injection and restore drills; source inspection alone is not proof.

### Context Builder

- `lab/agent_environment.py` is explicitly read-only and version-pinned.
- It uses the existing Control Plane, rights registry, role cards, and KG; it states that it does not create another queue, graph, policy store, or task state.
- It verifies claimed task/lease identity, fencing epoch, boot identity and monotonic expiry before context construction.
- It resolves scientific references, tracks dirty workspaces and checks write-scope boundaries.
- The current role mapping includes coordinator, coder, experiments, formulas, knowledge and a graph-specialist profile.

### Verification Plane

- `lab/verification/registry.json` contains artifact dependencies and named checks, including science-specific checks.
- The registry declares an always-run verification-plane selftest and manual review for scientific data/design/crosswalk classes.
- `lab/verification/README.md` explicitly says the plane is shadow-mode beside `bash run.sh all`; it does not replace the authoritative gate.
- `lab/verification/actions.json` has an empty `actions` list by design. Its description says no legacy call site has been promoted to a reviewed executable ActionSpec. This is not a broken registry and must not be “filled” with guessed commands.
- The correct next step is candidate inventory + reviewed cohort promotion, not pretending the empty list is executable coverage.

### Migration

- `lab/migration/coord_migrate.py` is a read-only dry-run exporter; there is no import/write option in this phase.
- `lab/migration/shadow_compare.py` is read-only and compares deterministic export, raw hashes, counts and before/after tree fingerprints.
- `lab/tests/test_migration_tools.py` tests synthetic import semantics and idempotence; comparison against a real snapshot is skipped unless `COORD_TEST_SNAPSHOT` is supplied.
- This means the repo has migration building blocks, but the live .coord snapshot has not been demonstrated as imported or parity-verified by this inventory.

## 3. Scientific data and provenance

- `kg/claims.jsonl` is explicitly listed by the Context Builder as canonical claim records.
- `kg/nodes.jsonl` is explicitly described there as a generated node index, not the source of truth.
- `kg/meta.json` carries KG snapshot/freshness metadata.
- Literature records, source artifacts, map cells and edges are registered in the Verification Plane under `literature_map`.
- Experiment outputs, analysis artifacts, passports and findings are registered under `experiment_results`.
- Experiment passports live under `lab/state/experiment-passports/` in the tracked tree.
- The current passport schema `lab/schemas/v2/experiment-passport.schema.json` already contains the six scientific states `passed`, `failed`, `void`, `not_applicable`, `insensitive_by_construction`, `unknown`; it also defines control-result states `pass`, `fail`, `not_run`, `not_applicable`, `unknown`.
- The passport's control field structure and complete required-field contract must be reconciled directly before any new run schema is adopted. This inventory does not assume that every passport field is populated in every historical record.

**Preservation rule:** do not rewrite or relocate `kg/`, `literature/`, `laws/`, `results/`, passport history, `.coord/`, or experiment artifacts as part of Phase 0. No data migration has been run.

## 4. Architecture-v2 draft boundary

- `architecture-v2/storage/schema-v1.sql` explicitly says it is a schema draft and is not wired into the production runtime.
- The new `architecture-v2/schemas/run-manifest.schema.json` is also a proposed contract, not the live passport schema or a production database migration.
- It now distinguishes `execution_status` (`completed`, `process_error`, `cancelled`, `timed_out`, `crashed`) from `scientific_outcome`. The two enum sets are disjoint.
- This proposed manifest must be adapted to the existing passport and submission records with explicit versioned mapping; it must not replace or narrow them directly.

## 5. Source-of-truth map — provisional

| Fact | Current candidate owner | Derived/compatibility views | Evidence and unresolved question |
|---|---|---|---|
| Task lifecycle, lease and attempt | Control Plane SQLite at configured runtime DB | CLI responses, task files/projections | Runtime path in Context Builder is `lab/state/control.db`; actual live DB not available in Git snapshot. |
| Task contract/version | `lab/schemas/v1/task.schema.json` + immutable task_versions | Context and CLI payloads | Verify exact DB schema version and all writers. |
| Agent rights | `lab/policy/rights.json` + service enforcement | Role cards/context | Audit whether every tool path is mediated by the service. |
| Scientific claims | `kg/claims.jsonl` | `kg/nodes.jsonl`, graph exports and indexes | Claim JSONL is named canonical by context; check other claim stores and append/update policy. |
| Literature evidence | Literature records/source artifacts under `literature/`, with KG links | Literature map/index/cache | Distinguish primary source bytes, extracted quotes, normalized records and caches. |
| Experiment results | Immutable result files + passports and artifact hashes | Findings, summary JSON, dashboards | Map every result writer and verify digest coverage. |
| Formal claims | Lean source at pinned commit + toolchain | Parsed theorem indexes and KG links | Formal proof scope is not empirical validation. |
| Verification policy | `lab/verification/registry.json` and trusted adapters | Impact plans and receipts | Shadow-mode status; ActionSpec registry currently intentionally empty. |
| Historical coordination | `.coord/` legacy records | coord-export/v1 and migration projections | Real snapshot parity has not been verified here. |
| Architecture contract | `architecture-v2/` docs/schemas | Implementation and generated views | Contract files are not runtime authority until explicitly adopted. |

This is a provisional map. A row is not promoted to confirmed canonical ownership until all writers/readers, runtime paths, and recovery procedures have been traced.

## 6. Findings classification

| Finding | Classification | Evidence | Consequence |
|---|---|---|---|
| lab/ already implements a substantial Control Plane | CONFIRMED | control.py and v2_ops.py source | Extend and test it; do not create a second runtime. |
| Context Builder is read-only and integrated with current service | CONFIRMED | agent_environment.py | Improve observability/replay rather than replace it. |
| Verification Plane is shadow-mode | CONFIRMED | verification README | Keep canonical full gate authoritative until parity is proven. |
| ActionSpec registry is empty intentionally | CONFIRMED | actions.json + README | Do not claim promoted action coverage; inventory candidates. |
| .coord migration is read-only at inventory stage | CONFIRMED | coord_migrate.py | Run real snapshot export and shadow compare before import/cutover. |
| Passport already models scientific outcome and controls | CONFIRMED | passport schema | New manifest must map to existing semantics, not redefine them. |
| Live Control Plane DB path is healthy and current | NOT VERIFIED | configured path absent from tracked tree | Need read-only runtime DB diagnostics on actual host. |
| Every scientific artifact has complete provenance | NOT VERIFIED | registry and schemas only | Run data-level integrity audit and sample independent reproduction. |
| GC cannot delete reachable artifacts under concurrency | NOT VERIFIED | implementation source only | Fault-injection and concurrency test required. |
| All role workflows work end-to-end | NOT VERIFIED | role files and unit tests exist | Build role-based scenario harness and run it. |

## 7. Phase 0 exit status

**Partial inventory complete; Phase 0 is not yet closed.**

Completed:
- exact Git snapshot and tree counts recorded;
- major runtime and science paths identified;
- canonical-vs-derived distinction for KG claims/nodes recorded;
- draft-vs-production boundary clarified;
- existing migration and verification maturity classified;
- high-risk database uncertainty surfaced.

Still required before any data migration or runtime cutover:
1. Read-only inspection of the live configured Control Plane DB: path, SQLite integrity_check, user_version, table counts, WAL/SHM state, backup metadata; never dump sensitive message bodies or credentials.
2. Run `coord_migrate.py` in dry-run against the actual .coord tree and preserve its export/report plus hashes.
3. Run `shadow_compare.py` against that same snapshot; record skip reasons and unresolved items.
4. Trace all readers/writers of `lab/state/control.db`, `.coord/`, `kg/claims.jsonl`, result/passport files and artifact blobs.
5. Produce a complete path-level SHA-256 manifest from an actual clean checkout/runtime workspace (Git blob SHA is not a substitute for file-content SHA-256).
6. Reconcile all fields between passport schema, submission DB, result contracts and the proposed manifest, with historical fixtures.

**No write migration, database initialization, artifact GC, or legacy writer shutdown is authorized by this phase.**
