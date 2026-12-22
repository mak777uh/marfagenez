# Scientific Execution Plane: Target Architecture

**Status:** proposal for gradual adoption. `bash run.sh all` remains the canonical gate until shadow-equivalence criteria are met.

## Implemented foundation on the current branch

The first ActionSpec migration instrument is now part of the implementation branch:

- `verify action-audit` groups exact-argv call sites from `run.sh` into stable candidate IDs while preserving wrapper/function/section context and shell-control hints.
- Section context is attached only when a literal `section "…"` declaration is inside the same function. Helper functions without an explicit local section remain unresolved; dynamic section labels such as `section "$name"` are also not treated as literals. The audit does not infer runtime caller context from nearby source lines.
- The hosted live audit found 421 call sites and 418 exact-command candidates (3 repeated call sites); this is a candidate grouping count, not a count of semantically distinct executable actions.
- `verify actions` validates the reviewed contract registry at `lab/verification/actions.json`.
- The registry deliberately starts empty. The audit cannot promote candidates automatically because inputs, outputs, environment, toolchain, side effects, determinism, exit semantics and positive/negative fixtures still require review.
- The fast CI lane runs both the existing Verification Plane suite and the new ActionSpec/audit regression suite, then exercises both read-only commands.
- Plans now expose reasons for each selected/deferred check: directly impacted artifact, always-check obligation, or prerequisite relationship.
- The agent context compiler now emits a compact `verification_frontier` using the trusted current registry and the worker's immutable task-base worktree. Workers can plan but never execute; unavailable planning is `UNAVAILABLE`, not PASS.
- ActionSpec contracts include explicit prerequisite IDs plus exact-path producer/consumer dependencies. Duplicate output ownership, unknown prerequisites and cycles are rejected. Glob-based inference is deliberately not guessed.
- `verify actions --json` returns normalized full ActionSpecs with per-spec SHA-256, explicit and derived dependencies, and stable topological layers. The initial empty registry therefore reports an empty DAG rather than claiming execution readiness.

This is a real instrument and validation boundary, not a claim that the 421 legacy call sites have been migrated. Full-gate ownership remains unchanged.

## 1. Decision

Build a small repository-native execution and evidence plane around the existing Verification Plane. Do not replace this repository with Bazel, Pants, Dagster, Temporal, or another agent framework. Do not rewrite orchestration in Rust. Keep the existing Control Plane as the owner of tasks and leases; Python as the planner/orchestrator; Cargo as the Rust build/test engine; Lake as the Lean build engine; and existing scientific checkers as domain-specific executors.

The agent-facing lifecycle is:

`collect delta -> resolve artifacts -> derive obligations -> plan DAG -> execute -> attest -> review`

The system must answer four questions with machine-checkable evidence:

1. What changed, including exact versions of code, data, formula, claim, protocol, and configuration?
2. What may be affected, without confusing provenance with rebuild dependencies?
3. What must now be demonstrated, including prerequisites, risk class, and evidence strength?
4. What actually happened, including resolved inputs, toolchain, actions, outputs, and limitations?

## 2. What existing systems teach us

These systems provide design evidence, not a mandate to adopt their complete implementations.

### Build systems and incremental computation

- **Build Systems à la Carte** (Mokhov, Mitchell, Peyton Jones; ICFP 2018, expanded JFP 2020) separates build-system mechanisms so trade-offs can be reasoned about and recombined. Keep dependency analysis, scheduling, execution, and result reuse as separate policies. <https://doi.org/10.1145/3236774> · <https://doi.org/10.1017/S0956796820000088>
- **Bazel Skyframe** uses immutable values and keys, functions that request their dependencies, and a node graph. Changed inputs invalidate the reverse transitive closure. Its determinism and parallelism properties depend on functions obtaining inputs through declared dependencies. <https://bazel.build/reference/skyframe>
- **Pants** is a useful language-boundary example: a Rust engine with typed Python rules, designed so fine-grained invalidation, concurrency, hermeticity, and caching are handled by the engine while rules remain approachable. <https://www.pantsbuild.org/stable/docs/introduction/how-does-pants-work>
- **Buck2** uses a Rust core and deterministic Starlark extension layer; declared inputs, idempotency, and hermeticity are central to reliable execution. <https://github.com/facebook/buck2>
- **Adapton** adds a useful demand-driven perspective: recompute only values currently demanded by an observer. Apply this to agent context and diagnostics, but never to omit mandatory verification obligations. <https://matthewhammer.org/adapton/>

### Scientific workflows and provenance

- **Snakemake** and **Nextflow** connect commands, parameters, data, software environments, and execution across workstation/cluster/cloud scales. <https://github.com/snakemake/snakemake> · <https://www.nature.com/articles/nbt.3820>
- **DVC** versions code, parameters, data, and pipeline definitions while fitting into Git-based development. <https://dvc.org/doc/user-guide>
- **W3C PROV-DM** distinguishes entities, activities, agents, usage, generation, derivation, and attribution. This is the minimal vocabulary needed to say which run used which inputs and generated which outputs. <https://www.w3.org/TR/prov-dm/>
- **Workflow Run RO-Crate** packages workflow and run provenance, including input/output objects, code, and metadata; the 2024 paper describes implementation across multiple workflow systems. Adopt the portable evidence-bundle idea, not necessarily a full RDF stack. <https://doi.org/10.1093/gigascience/giae055> · <https://github.com/ResearchObject/ro-crate>

### Agent interfaces and reliable execution

- **SWE-agent** shows that the interface exposed to an agent affects repository work; useful elements include focused file views, search, syntax feedback, and explicit action observations. <https://arxiv.org/abs/2405.15793>
- **Aider's repository map** supplies a concise symbol-level view of files, key classes/functions, types, and signatures. This is better agent context than repeatedly pasting whole files. <https://aider.chat/docs/repomap.html>
- **mini-SWE-agent** is a counterweight to overengineering: independent subprocess actions and a linear trajectory can be easier to debug and isolate than a long-lived mutable shell session. <https://github.com/SWE-agent/mini-swe-agent>
- **OpenHands** demonstrates useful separation between agent, controller/state, event stream, and runtime. Keep execution replaceable and observations explicit. <https://github.com/All-Hands-AI/OpenHands>
- GitHub Actions distinguishes dependency/build caches from run artifacts and warns that restored caches must be treated as untrusted input. A cache is an optimization, never evidence that a check passed. <https://docs.github.com/en/actions/concepts/workflows-and-actions/dependency-caching>
- Temporal's event history, idempotency, and resumption principles are useful, but a local laboratory does not need a distributed workflow service as its first move. <https://docs.temporal.io/durable-execution>

## 3. Four graph projections, four different meanings

The graphs should share identifiers and be queryable together, but their edge semantics must never be collapsed.

### A. Production and provenance graph

Answers: **what exact process produced this artifact?**

Node types:
- `ArtifactVersion`: source tree/file, dataset, experiment output, formula declaration, proof build, report, or other immutable object.
- `Activity`: check, build, experiment, transformation, import/export, or review.
- `Agent`: main agent, worker role, human reviewer, or automated service.
- `Environment`: toolchain, OS/architecture, dependency lock state, and relevant environment.

Relations:
- `used(activity, artifact_version)`
- `generated(activity, artifact_version)`
- `derived_from(output_version, input_version)`
- `associated_with(activity, agent)`
- `executed_in(activity, environment)`

A path is a locator, not an identity. Identity requires at least an artifact key, content digest, and schema/version. A file named `results.csv` at two commits is two versions. Historical results remain immutable when the model changes.

### B. Impact and obligation graph

Answers: **what new work is required because something changed?**

Obligations include:
- static contract checks;
- focused unit/integration checks;
- native Cargo/Lake builds;
- reproduction runs;
- independent implementation/arithmetic checks;
- literature/source revalidation;
- human methodological/policy review;
- canonical full-gate escalation.

An impact edge is not a production edge. A changed simulator may trigger reproduction of results produced by an older simulator; it must not rewrite or erase those results.

Every selected check should state which changed object triggered it and why. Every deferred or missing obligation must be visible.

### C. Epistemic/scientific graph

This is the existing scientific graph's domain. It answers: **what does evidence mean for a claim?**

Relations include `supports`, `contradicts`, `qualifies`, `replicates`, `formalizes`, and `derived_under_conditions`. They preserve source, conditions, system/population, measurement, units, uncertainty, and epistemic status.

A successful validator may establish that a citation locator is valid; it does not establish that the source supports the claim. A Lean theorem may prove a statement under formal assumptions; it does not establish that those assumptions describe the empirical system.

### D. Task/delegation graph

The existing Control Plane already owns tasks, leases, dependencies, versions, and submission lifecycle. Keep it as the source of truth. The Verification Plane may expose obligations to tasks but must not create a second queue, task database, lease system, or mutable project board.

**Unifying principle:** shared identity vocabulary, separate typed graph projections. A generic `depends_on` edge hides whether a relation means rebuild, recheck, reproduce, review, or scientific support.

## 4. The unit of execution: a declared action contract

Checks, builds, experiments, and evidence-extraction jobs should eventually be represented as versioned `ActionSpec` declarations and executed by one orchestration plane.

Every action contract should declare:

| Field | Meaning |
|---|---|
| `id`, `version`, `kind` | Stable identity and semantic category |
| `executor` | Trusted adapter: Python script/module, Bash compatibility adapter, Cargo target, Lake target, experiment runner |
| `argv`, `cwd` | Structured invocation; never a constructed shell command string |
| `inputs` | Explicit file/artifact selectors and whether content or metadata is consumed |
| `outputs` | Declared artifacts/files created or updated |
| `toolchain` | Lockfiles, compiler/tool versions, build profile, platform constraints |
| `environment` | Allowlisted environment variables and declared external resources |
| `resources` | CPU/memory, exclusive resource group, parallel-safety class |
| `timeout`, `retry` | Bounded execution and explicit retry semantics |
| `effect_class` | Read-only, writes-declared-outputs, mutates-local-state, or external-side-effect |
| `determinism` | Deterministic, seeded-stochastic, environment-bound, or nondeterministic |
| `obligations` | What changes trigger it; mandatory, diagnostic, or manual |
| `result_semantics` | Mapping of exit codes/structured output to PASS, FAIL, INCONCLUSIVE, NOT_APPLICABLE, or a research outcome |
| `cache_policy` | Non-cacheable by default; eligibility only after contract validation |

Dependencies should be derived from declared producer/consumer artifacts where practical. Explicit prerequisites remain available when ordering is semantic rather than file-derived. Reject cycles, undeclared producers, missing inputs, duplicate output ownership, and ambiguous dynamic paths.

Illustrative contract (schema sketch only, not a ready-to-run declaration):

```yaml
id: lean.changed-modules
version: 1
kind: formal_check
executor: lake_impact_adapter
inputs:
  - selector: laws/**/*.lean
    mode: content
  - path: laws/lean-toolchain
    mode: content
  - path: laws/lake-manifest.json
    mode: content
outputs:
  - type: lean_build_attestation
resources:
  group: lean-build
  parallel: false
effect_class: read_only
determinism: environment_bound
cache_policy: disabled
result_semantics:
  rc_0: PASS
  timeout: INCONCLUSIVE
```

## 5. Execution record and scientific attestation

Every action execution should create an immutable machine-readable record containing:

- execution ID, action-spec hash, plan hash, repository commit/tree and working-tree digest;
- resolved input artifact identities and content hashes;
- exact argv, working directory, allowlisted environment, toolchain and platform fingerprint;
- start/end time and duration; resource usage when available;
- return code, structured result, stdout/stderr artifact references and hashes;
- generated output artifact identities/hashes;
- retry/parent-execution links and external-resource declarations;
- actor/role, trust class, limitations and outstanding human review.

This is a deliberately small local application of PROV/RO-Crate concepts. It should be JSON-serializable and packable beside experiment results. No always-running service or graph database is required initially.

Keep four verdicts separate:

1. **Execution verdict:** did the declared procedure complete and satisfy its mechanical contract?
2. **Evidence verdict:** is the source/result independently valid, correctly located, and consistent with stated conditions?
3. **Scientific decision:** does the evidence support, contradict, or leave the hypothesis unresolved?
4. **Integration decision:** has a trusted reviewer accepted the artifact into canonical project state?

A timeout is not a scientific refutation. A failed experiment can be a successful execution. Exit code zero is not proof of scientific support.

## 6. Planning and scheduling

The planner should resolve an affected closure, not rely on one global tier.

1. Collect committed, staged, unstaged, untracked, deleted, and renamed paths.
2. Resolve paths to typed artifact facets and content identities. Multi-facet paths are allowed only when declared.
3. Resolve production lineage and mark stale derived artifacts without mutating them.
4. Derive obligations from changed artifact classes, action contracts, and policy rules.
5. Add action prerequisites and native tool dependencies (Cargo, Lake, Verus, etc.).
6. Refuse selective PASS if changed paths, effective inputs, toolchains, or side effects are unresolved.
7. Schedule by dependency order, critical-path cost, resource groups, and expected failure-detection value.
8. Emit a reasoned plan before execution: triggers, selected/deferred obligations, review requirements, and escalation reasons.

Use measured durations from the existing performance ledger. Prioritize cheap/high-value failures early, but never omit a mandatory check because it is slow. Only explicitly read-only and resource-compatible actions run concurrently. Stateful checks and experiments default to serial execution unless isolation is proven.

Keep smoke/targeted/integration as convenient presets over obligation levels, not as the primary semantics.

## 7. Cache policy: last, not first

For deterministic actions, a cache key should include:

`H(action_spec, resolved_input_hashes, prerequisite_output_hashes, argv, toolchain, platform, allowlisted_environment)`

A cache hit is valid only if every effective input is declared and hashed; the action is deterministic under the declared environment; toolchain/platform match; prerequisites resolve to identical outputs; restored outputs are hash-verified; no undeclared side effects exist; and the cache namespace is trusted.

Any uncertainty is a cache miss. Never cache human decisions, literature interpretations, non-repeatable experiment conclusions, or a bare PASS detached from its inputs. A repeated experiment with the same seed is a new execution with its own provenance, not a silent substitute for an earlier run.

Keep three stores separate:

1. **Dependency cache:** downloaded packages and compiler dependencies (Cargo, Mathlib/Lake); disposable and re-fetchable.
2. **Build/check cache:** deterministic outputs of trusted declared actions, keyed by exact inputs.
3. **Scientific artifact store:** immutable raw data, outputs, analysis, and run passports; versioned and reviewable, not a disposable cache.

GitHub Actions caches must not become the scientific evidence store. Untrusted branch runs must not poison caches later consumed by trusted validation.

## 8. Agent-facing interface

The agent should reason about domain objects, not parse workflow YAML or hundreds of lines of terminal output.

Keep the current CLI foundation:

- `verify plan`: changed objects, triggered obligations, missing contracts, deferred work, and reasons for escalation.
- `verify explain --path <path>`: why a file triggers particular checks.
- `verify run`: execute an eligible trusted plan and create a receipt.
- `verify inventory`: legacy migration backlog and unresolved semantics.
- `verify receipts`: execution evidence.

Next useful additions: `verify inspect --receipt <id>` and a compact machine-readable verification capsule for `agent_enter`. The capsule should include only task scope, changed artifacts, relevant dependency neighborhood, obligations due, latest matching receipts, stale/missing evidence, and next allowed operation. Full files/logs remain on demand.

Every explanation answers: why selected, why not selected, what was not checked, and what this result does not establish. No output must never be interpreted as green.

Do not create another agent runtime. Keep the Control Plane and current worktree/lease model.

## 9. Current-state audit and safe migration

The current Verification Plane is a conservative v0.1 routing/execution shell, not yet the final action graph.

Observed state on branch `ext/VERIFY-001`:

- `run.sh all` documents 13 top-level sections.
- The read-only parser reports 421 invocation records: 302 `preflight_check`, 53 `run_timed`, and 66 direct command call sites across 52 named sections.
- These are **call-site records, not 421 unique semantic checks**. The inventory does not reconstruct complete shell control flow, inherited environment, pipelines, here-documents, continuations, output files, or every caller's exit-code interpretation.
- The registry currently maps broad artifact families and a smaller set of Python/Rust/Lean checks. The schema supports check prerequisites, but the key missing work is complete action contracts and reviewed mapping for legacy calls.
- The runner inherits the process environment and is explicitly not an OS sandbox. Cross-run result caching is disabled, correctly.
- Cargo and Lake already own specialized native dependency/build graphs. The outer planner should orchestrate them, not reproduce them.

### Migration phases

**Phase 0 — preserve the baseline.** Keep `run.sh all` mandatory. Preserve exit semantics and the performance ledger. The fast workflow remains an early regression signal only.

**Phase 1 — build a semantic inventory.** For every call site classify: unique action or repeated invocation; blocking invariant, informational research result, or diagnostic; self-test, live check, or data-producing experiment; unconditional or conditional; read-only, declared write, mutative, or external; exact input/output candidates; environment/toolchain; exit-code meaning; retry/cache safety; review requirement. Inspect both checker and caller. Do not infer semantics from names. Ambiguous shell commands remain full-gate-owned until wrapped by reviewed adapters.

**Phase 2 — migrate safe checks first.** Start with deterministic, read-only, fast checks with explicit file inputs and no hidden state. Add positive and negative mutation tests for every action contract. Then migrate pure repository data contracts and graph consistency checks.

**Phase 3 — delegate native builds.** Use Cargo's dependency graph for Rust and Lake's module/build graph for Lean. Preserve reverse-import analysis. The outer plane selects native targets and records toolchain/input fingerprints; it does not reimplement compiler dependency logic.

**Phase 4 — migrate scientific actions.** Only after parameters, seeds, raw inputs, binary hashes, outputs, and interpretation rules are explicit. Keep invariant failures separate from research outcomes. An inconclusive result can still be a correctly executed experiment.

**Phase 5 — shadow equivalence.** Run selective planning beside the unchanged full gate for representative Rust, Lean, KG, literature, formula-link, experiment-design, result, and protocol changes. Compare obligation coverage, exit semantics, output hashes, and false omissions—not only failures. For every migrated action, plant a defect and prove that the expected obligation turns red. For every path pattern, test matches and near-misses. Any unexplained mismatch blocks cutover.

**Phase 6 — gradual selective gating.** Permit selective PASS only for classes with complete contracts, tested routing, stable shadow equivalence, and a safe execution boundary. Keep periodic full-gate audits and mandatory escalation for verifier/gate/toolchain/workflow/schema changes and unmapped paths.

**Phase 7 — enable caching.** Measure hit rates and wrong-hit tests. A false hit is worse than a miss. Keep caching disabled for any action with undeclared inputs or outputs.

## 10. Acceptance criteria

- Every executable or scientific-data path changed by a task is routed or explicitly blocked.
- Every selective PASS has a complete versioned action contract and exact execution receipt.
- Every selected obligation has an explainable trigger; every required but deferred obligation makes the result PARTIAL, never PASS.
- Every migrated action has positive and negative tests, including exit-code semantics.
- Historical scientific artifacts retain the exact model, parameters, data, and environment that produced them.
- Unknown inputs, missing toolchains, undeclared side effects, and ambiguous shell behavior fail closed.
- Parallel execution produces the same verdict and outputs as serial execution for actions declared parallel-safe.
- The shadow corpus contains no missed mandatory obligations; full-gate escalation remains available.
- Cache reuse never substitutes for provenance, scientific review, or trusted validation.
- The system remains operable through the current CLI without a new daemon, database, build language, or agent framework.

Measure time-to-first-useful-failure, critical-path duration, CPU utilization, repeat-work avoided, and full-gate cost—not only total wall-clock time.

## 11. Explicit non-goals

- No replacement for `lab/state/control.db` or task/lease state.
- No second scientific knowledge graph.
- No new long-lived workflow server as a prerequisite.
- No blanket Rust rewrite before profiling.
- No automatic cache for undeclared or stochastic work.
- No path-name-only claim that a result is current.
- No automatic promotion of successful tests or citation locators to scientific acceptance.
- No selective PASS for an unknown or partially observed dependency closure.

## 12. Recommended next implementation slice

Do **not** translate all 421 call sites at once. Add a legacy action-contract format and audit tool that groups call sites by underlying executable/arguments while preserving each caller context. For each candidate action, report:

1. all invocation locations and sections;
2. argument and exit-handling differences;
3. likely input/output candidates for human review;
4. duplicate/self-test relationships;
5. shell constructs/environment assumptions blocking safe extraction;
6. a proposed contract with unknown fields explicitly unresolved.

Then manually approve a small cohort of safe checks, add positive/negative fixtures, and compare new execution with the legacy gate. Only then should declared outputs drive downstream invalidation and caching.

This is the shortest path to speed without sacrificing scientific integrity.
