# Architecture v2 — decision ledger

This ledger converts the technical audit into explicit architectural decisions. "Accept" means accept the problem or design direction, not blindly implement the audit's proposed patch.

| Audit item | Decision | V2 treatment | Reason / constraint |
|---|---|---|---|
| F-01 duplicated Lean build | Defer old-path optimization; redesign | Formal jobs become dependency-aware, cached, and scoped by changed proof graph | The current second build also supports axiom checking; removing it without equivalent dependency closure is unsafe. |
| F-02 broad CI cancellation | Accept concern | Separate ephemeral validation from durable research runs; only superseded checks may cancel | Never cancel a unique experiment or artifact-producing run because a newer commit arrived. |
| F-03 role-card / instruction lint | Redesign | Task contracts are generated from capabilities and schema, not manually synchronized role cards | Preserve useful lint as a consistency check, not as the source of truth. |
| F-04/F-05 large artifacts and scratch data | Accept; migrate carefully | Content-addressed archive + manifest + retention classes; temporary workspace is separate | No deletion or mass move before reference scan, hash manifest, and restore test. |
| F-06 script proliferation | Accept root cause | Every executable has an owner, input/output contract, lifecycle, and caller; research tools remain discoverable | "Not in the main runner" does not mean dead. |
| F-07 stale README counts | Fixed in v1 | Generated counts derive from a single inventory in v2 | Avoid hand-maintained numeric summaries. |
| F-08 dependency drift | Accept | One declared environment per executable component, lockfiles, reproducible build metadata | CI-only implicit dependencies are forbidden in v2. |
| F-09 cache-cleaner/worktree race | Accept | Cache entries use leases/locks, atomic publication, and ownership metadata | Cleanup may only remove expired, unleased entries. |
| F-10 mutating pre-commit hook | Stale finding | No action on current hook based on the audit snapshot | Re-check the live implementation before proposing a change. |
| F-11 apply_patch rejects Unicode | Accept; fix in v1 | UTF-8 is valid source text; reject invalid encoding, NUL, and CR where policy requires, not all non-ASCII | Russian and scientific text must be editable through the normal mutation path. |
| F-12 Lean FFI initialization | Accept risk; defer redesign | Isolate FFI lifecycle behind a narrow adapter and document thread/initialization contract | Do not replace initialization without proving lifecycle equivalence. |
| F-13 separate verification stacks | Accept distinction | Use named validation profiles with explicit scope and evidence | Fast checks and full reproducibility checks answer different questions. |
| F-14 hard-coded machine paths | Accept | Runtime paths are configuration/discovery results; canon refs are explicit policy values | Machine-local paths must not be mixed with repository identity or canonical branch policy. |
| F-15 licensing interaction | Defer | Keep licensing as a separate legal workstream with provenance of third-party material | Do not make a license change from a technical audit alone. |
| F-16 duplicate protocol heading | Stale finding | No action; current source no longer has the described defect | Audit snapshots age; verify against current tree. |
| F-17 cache TTL | Partially accept | Cache freshness is per data class and consumer; "live" vs "cached" must be visible | A cache is not automatically a false-green if the consumer explicitly asks for cached reproducibility. |
| F-18 many binaries in one Rust crate | Accept | Split by domain and stable API boundaries after mapping shared types and build costs | Do not split mechanically or create a distributed monolith. |
| F-19 schema compatibility | Accept | Versioned schemas + explicit migration adapters + historical readers | Old run records must remain readable after schema evolution. |
| F-20 empty root control.db | Defer / preserve | Do not delete until all readers, writers, and bootstrap assumptions are traced | An empty tracked file may still be a protocol anchor. |
| F-21 hand-coded theorem counts | Accept | Derive counts from parsed project metadata and report scope | Distinguish declarations, theorems, lemmas, imported declarations, and excluded legacy material. |
| F-22 fixed judging list | Accept | Review rules are data-driven and versioned, with explicit applicability | A fixed list hides new claim/evidence types and creates silent omissions. |
| F-23 inaccurate Lean command docs | Fixed in v1 | Agent command docs should be generated or checked against executable command contracts | Documentation drift should be caught locally without a full science run. |
| F-24 personal filenames in .gitignore | Accept low priority | Move personal/local ignores to global or machine-local excludes when safe | Never remove ignore patterns until the working-tree inventory proves no local files would be exposed. |

## Additional decisions from the scientific objective

### D-01 — Evidence is immutable, interpretations are versioned
Original source bytes and run outputs are immutable. Extraction, normalization, model interpretation, and claim synthesis are new records with their own versions and links.

### D-02 — Claims are not nodes with a confidence score alone
A claim encodes subject, predicate, scope, conditions, quantifiers, units, and falsifier/defeater conditions. Confidence without a support graph is not enough.

### D-03 — Literature and experiments share a claim vocabulary, not a trust level
A paper's statement, an extracted result, a simulation, a formal theorem, and a replicated observation are distinct evidence kinds. They can support the same claim only through explicit mapping.

### D-04 — Formal proof scope is typed
A Lean theorem proves a statement under its formal definitions and assumptions. It does not by itself prove that the formal model describes biology. Model-to-world links are separate empirical claims.

### D-05 — Experiments are designed around estimands and discriminating predictions
Before execution, record the target quantity, comparison, expected effect, uncertainty, controls, parameter domain, stopping rule, and what result would change the conclusion. Avoid experiments that only reproduce a trend already guaranteed by construction.

### D-06 — Null results and failures are first-class
A failed control is a failed measurement system, not a negative scientific result. A negative scientific result is not a broken experiment. Preserve both.

### D-07 — Agents cannot self-certify high-impact claims
The authoring worker may propose; an independent reviewer checks provenance, alternative explanations, and whether the result discriminates among hypotheses. Final state transitions are recorded, not silently inferred.

### D-08 — One source of truth per fact
Do not copy the same mutable fact into README, board, JSON, and task cards. Store it once and render views. Human narrative is allowed, but computed facts are generated.

### D-09 — Research runs are durable jobs
A research run has its own identity and lifecycle independent of branch CI. It survives branch changes, agent restarts, and UI disconnects.

### D-10 — Rebuild from the smallest complete vertical slice
Do not start by porting every v1 subsystem. Build one end-to-end path: source → evidence → claim → model → preregistered experiment → run → analysis → independent review → claim decision. Expand only after this path works.
