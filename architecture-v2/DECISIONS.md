# Architecture v2 — decision ledger

This ledger records accepted problems and architectural decisions. An accepted finding is not automatically an instruction to implement the auditor's proposed patch.

| Audit item | Decision | Treatment | Reason / constraint |
|---|---|---|---|
| F-01 duplicated Lean build | Defer old-path optimization; redesign | Formal jobs become dependency-aware and scoped by changed proof graph | The second build also supports axiom checking; removing it without equivalent dependency closure is unsafe. |
| F-02 broad CI cancellation | Accept concern | Separate ephemeral validation from durable research runs | Never cancel a unique experiment or artifact-producing run because a newer commit arrived. |
| F-03 role-card / instruction lint | Redesign | Generate task contracts from capabilities and schema | Preserve useful lint as consistency check, not source of truth. |
| F-04/F-05 large artifacts and scratch data | Accept; migrate carefully | CAS archive + manifest + retention classes | No deletion or mass move before reference scan, hash manifest, and restore test. |
| F-06 script proliferation | Accept root cause | Every executable has owner, input/output contract, lifecycle, caller | "Not in the main runner" does not mean dead. |
| F-07 stale README counts | Fixed in v1 | Generated counts derive from one inventory | Avoid hand-maintained numeric summaries. |
| F-08 dependency drift | Accept | Declared environment per executable component, lockfiles, reproducible metadata | CI-only implicit dependencies are forbidden. |
| F-09 cache-cleaner/worktree race | Accept | Cache entries use leases/locks, atomic publication, ownership metadata | Cleanup may only remove expired, unleased entries. |
| F-10 mutating pre-commit hook | **CONFIRMED on current master** | Keep the current behavior explicit in policy; do not describe the hook as pure | Live .githooks/pre-commit invokes live_numbers.py --write, doc_numbers.py --write, and fix_prose_numbers.py --write, then selectively restages. This is intentional mutation, not a stale finding. Any future removal requires an equivalent non-mutating check and a separate migration. |
| F-11 apply_patch rejects Unicode | Accept; fixed in v1 | UTF-8 is valid; reject invalid encoding/NUL and policy-forbidden controls, not non-ASCII | Russian and scientific text must be editable normally. |
| F-12 Lean FFI initialization | Accept risk; defer redesign | Isolate FFI lifecycle behind a narrow adapter | Prove lifecycle equivalence before replacement. |
| F-13 separate verification stacks | Accept distinction | Named validation profiles with explicit scope and evidence | Fast checks and full reproducibility checks answer different questions. |
| F-14 hard-coded machine paths | Accept | Runtime paths are configuration/discovery results | Machine-local paths must not be mixed with repository identity/canon policy. |
| F-15 licensing interaction | Defer | Separate legal workstream with provenance of third-party material | Do not make license changes from a technical audit alone. |
| F-16 duplicate protocol heading | Stale finding | No action unless reproduced on current HEAD | Audit snapshots age. |
| F-17 cache TTL | Partially accept | Freshness is per data class and consumer; live vs cached visible | Cache is not false-green if consumer explicitly requests cached reproducibility. |
| F-18 many binaries in one Rust crate | Accept | Split by domain after mapping shared types and build costs | Do not split mechanically or create a distributed monolith. |
| F-19 schema compatibility | Accept | Versioned schemas + explicit adapters + historical readers | Old run records remain readable. |
| F-20 empty root control.db | Defer / preserve | Trace readers, writers, and bootstrap assumptions before deletion | Empty marker may be a protocol anchor. |
| F-21 hand-coded theorem counts | Accept | Derive counts from parsed project metadata and report scope | Distinguish declarations, theorems, lemmas, imports, and exclusions. |
| F-22 fixed judging list | Accept | Review rules are data-driven and versioned | Fixed lists hide new claim/evidence types. |
| F-23 inaccurate Lean command docs | Fixed in v1 | Check docs against executable command contracts | Catch drift locally. |
| F-24 personal filenames in .gitignore | Accept low priority | Move local ignores only after working-tree inventory | Never expose local files by removing ignore patterns. |

## Scientific and system decisions

### D-01 — Evidence is immutable, interpretations are versioned
Original source bytes and run outputs are immutable. Extraction, normalization, model interpretation, and claim synthesis are new records with their own versions and links.

### D-02 — Claims need a support graph
A claim encodes subject, predicate, scope, conditions, quantifiers, units, and falsifier/defeater conditions. Confidence without provenance is insufficient.

### D-03 — Literature and experiments share a claim vocabulary, not a trust level
A paper assertion, extracted result, simulation, formal theorem, and replicated observation are distinct evidence kinds.

### D-04 — Formal proof scope is typed
A Lean theorem proves a statement under formal definitions and assumptions. It does not prove that the formal model describes biology.

### D-05 — Experiments are designed around estimands and discriminating predictions
Record target quantity, comparison, expected effect, uncertainty, controls, parameter domain, stopping rule, and what result would change the conclusion before execution.

### D-06 — Null results and failures are first-class
A failed control is a failed measurement system, not a negative scientific result. A negative scientific result is not a broken experiment.

### D-07 — Agents cannot self-certify high-impact claims
The authoring worker may propose; an independent reviewer checks provenance, alternatives, and discrimination. State transitions are explicit events.

### D-08 — One source of truth per fact
Do not copy the same mutable fact into README, board, JSON, and task cards. Store once and render views.

### D-09 — Research runs are durable jobs
A research run has identity and lifecycle independent of branch CI and survives agent restarts.

### D-10 — Rebuild from the smallest complete vertical slice
Build source → evidence → claim → model → preregistered experiment → run → analysis → independent review → claim decision before broad migration.

### D-11 — lab/ is the only operational runtime
The current lab/ Control Plane, Context Builder, Verification Plane, and artifact services are the implementation base. architecture-v2/ is contracts and migration documentation, not a parallel runtime. Any proposal to add a second runtime must first demonstrate a concrete unmet requirement and an approved cutover plan.

### D-12 — Technical run state and scientific outcome are orthogonal
Execution status (completed/failed/cancelled/timed_out/crashed) cannot encode the scientific result. Scientific outcomes remain passed/failed/void/insensitive_by_construction/not_applicable, plus unknown before adjudication. This prevents a crash from being interpreted as a negative scientific result and prevents successful process exit from becoming scientific pass.

### D-13 — Existing scientific controls are inherited, not simplified
The four controls fires/silent/specific/sham, preregistration/MDE, dynamic arm hashes, limitations, and independent review remain required scientific invariants. A new schema must not narrow the existing passport semantics.

### D-14 — Cutover is gated by parity and rollback
Legacy writers are disabled one at a time only after representative shadow comparison, lossless ID mapping, complete artifact disposition, restore test, and rollback rehearsal. No bulk deletion or rewrite is part of early architecture work.
