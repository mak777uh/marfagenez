# Unified Verification Plane

## Architecture direction

The target architecture and migration sequence are documented in [VERIFICATION-ARCHITECTURE.md](VERIFICATION-ARCHITECTURE.md). This file describes the first implementation layer; the architecture document defines the longer-term separation of provenance, verification obligations and scientific evidence.

## Purpose

One interface connects agent workspaces to the scientific integrity system. It must answer:

1. Which code, data, formula, claim, literature record or protocol changed?
2. Which downstream artifacts depend on that change?
3. Which exact checks are sufficient for the affected dependency closure?
4. Which checks were deferred, which results are inconclusive, and what still requires full gate or human review?

The Verification Plane is the interface and planner, not a new scientific source of truth. Git contains scientific artifacts; the existing Control Plane owns tasks and leases; existing Python, Rust and Lean checkers remain the executors.

## Two related graphs

- **Artifact dependency graph:** typed artifacts with explicit `depends_on` edges. A changed upstream artifact activates its downstream closure.
- **Verification graph:** checks watch artifacts and may require other checks. The scheduler respects check dependencies and exclusive resource groups.

The first implementation uses a conservative, versioned JSON registry in `lab/verification/registry.json`. It does not attempt to infer scientific equivalence from names or embeddings.

## Change routing

Git changes include committed differences from the selected merge-base, staged/unstaged tracked modifications, deletions and untracked non-ignored files. Every executable or scientific-data path must map to a registered artifact.

- Unknown executable/data path → `BLOCKED`.
- Changes to `run.sh`, `checks/`, GitHub workflow or build/toolchain contract → full-gate escalation.
- Changes to preregistration, scientific protocol or role/policy contracts → human review where declared.
- Documentation outside a registered scientific/policy path is reported as informational.

Routing coverage is not test coverage. It measures only whether changed executable/data paths have a route.

## Check tiers

- `smoke`: registry and planner regression tests.
- `targeted`: checks directly relevant to the impacted artifact closure.
- `integration`: adds native Rust tests and reverse-transitive Lean type-checking.

The selective runner accepts `READY`, `NO_CHANGES`, and human-review `ESCALATE` plans. For a human-review plan it may run the registered mechanical checks, but the receipt remains `ESCALATED` and cannot be interpreted as scientific acceptance. A plan with `full_gate_required_paths` is refused by the selective runner and must use the canonical full gate. `BLOCKED` plans cannot be run. The canonical full repository gate remains authoritative.

## Fast feedback

A lightweight GitHub Actions workflow runs the synthetic Verification Plane regression tests before the slower Rust/Lean/Verus/full-repository gate. It is an early failure signal, not a replacement for the canonical gate. The full gate continues to run all existing checks.

## CLI and tool selftest

`python3 lab/cli/main.py verify selftest --json` and the equivalent `verify --selftest` form validate the real registry, reject a planted invalid dependency, and prove that the execution adapter distinguishes a clean command, a planted failure and an inconclusive rc=2 contract. The selftest is Git-independent and writes only to a temporary directory. It does not issue a scientific verdict or replace `bash run.sh all`.

The canonical `run.sh do_lab` section executes this selftest before unittest discovery, so both `quick` and `all` enforce it. The lightweight `verify-fast.yml` workflow executes the same command as an early signal.

The research-cycle source and its test file have an explicit `research_cycle` artifact route. Their targeted check is `research-cycle-unit`, which runs `python3 -m unittest -q lab.tests.test_research_cycle`; an unmapped path still blocks a selective PASS.


## Language boundaries

- Python manages registry validation, Git diff collection, dependency planning, scheduling, receipts and CLI.
- Rust continues to own simulator and native model tests.
- Lean continues to own formal proof/type-checking.
- Existing scientific checkers are invoked as registered commands; they are not rewritten in this phase.

No shell command strings are accepted. Commands are argv arrays with an executable allowlist. This is command-surface hardening, not an OS sandbox.

## Performance and cache policy

The first version uses changed-file routing and bounded parallel execution for explicitly read-only checks. Checks sharing a resource group serialize. There is no cross-run result cache yet.

A cache entry is safe only when the check declares and fingerprints all effective inputs, command, checker version, toolchain, environment-sensitive parameters and outputs. The existing `tools/run_cache.py` remains the reference implementation for conservative content-addressed experiment caching; it is not bypassed or generalized without further audit. Cache misses are safe; false hits are not.

## Receipts

Every executed selective plan can produce a local immutable JSON receipt keyed by the plan SHA-256. It records the exact head, registry hash, commands, durations, statuses and limitations. Receipts are operational evidence, not scientific decisions.

## Rollout

1. Run in shadow mode beside the canonical gate.
2. Compare planner routes and selective results with full-gate results across representative code, KG, literature, results, Lean and Rust changes.
3. Add mutation/negative fixtures for every registry route.
4. Only after measured zero missed relevant checks may a change class be considered for selective CI gating.
5. Keep a periodic full-gate audit and retain explicit escalation paths.

Never infer scientific refutation from a technical timeout, missing toolchain, malformed artifact or unavailable source.


## Legacy ActionSpec migration

The read-only `verify action-audit` command groups exact command candidates while retaining each call site's wrapper, function, named section, selftest marker and shell-control hints. Shell expansions, control operators, pipelines, redirects and continuations remain opaque. The report is an inventory and review queue, not proof that two call sites are semantically equivalent.

The reviewed action registry is `lab/verification/actions.json`. It intentionally contains zero declarations until every effective input/output, toolchain/environment, side effect, determinism, resource constraint, exit-code meaning and positive/negative fixture have been reviewed. `verify actions` validates those contracts. A valid empty registry is reported as `VALID_EMPTY`, not as a completed migration. Caching is not activated.


## Agent verification frontier

The current `agent_enter` context includes a compact `verification_frontier` built from the trusted current registry and the task's immutable-base workspace. It reports changed paths, impacted artifacts, selected/deferred checks, why each check was selected, human-review requirements and blockers. This is a planning snapshot, not a capability grant. Worker execution is always false; a missing or invalid plan is reported as `UNAVAILABLE`, never as PASS.
