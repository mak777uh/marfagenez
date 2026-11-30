# Continuous Formalization P3–P6: operational guide

**Status:** P3–P6 tooling is implemented as one-shot, review-gated prototypes on `work/continuous-formalization-p3-p6-2026-11-30`. It does not register validator profiles, publish tasks, write canonical KG, alter `laws/`, or start background services.

## P3 — pinned Lean/formula index

Generate from an exact commit (default is local `HEAD`):

```bash
python3 lab/lean_formula_index.py --commit "$(git rev-parse HEAD)" --dry-run
python3 lab/lean_formula_index.py --commit "$(git rev-parse HEAD)"
```

The immutable artifact is written to ignored runtime state under `lab/state/lean-index/`. It inventories Lean source declarations from `laws/Medium/` and `laws/Legacy/`, records Git blob hashes/imports and reads formula/claim/gap nodes from the same pinned `kg/nodes.jsonl` commit. It does not call Lean and does not infer theorem equivalence.

`lab/lean-formula-links.json` is intentionally empty until a steward reviews an exact relation. Allowed link types:

- `formalizes` — the declaration formalizes the graph formula's statement;
- `proves_under_assumptions` — the declaration proves a conditional consequence under the listed assumptions;
- `implements` — the declaration is a computational implementation relation, not proof of the graph claim.

Never use `same_as`. A link is only available to P4 when `review_status` is `steward_reviewed` or `main_accepted`. Private source declarations have synthetic inventory IDs and cannot be linked.

### Optional Lean metadata export — local and untrusted

```bash
python3 lab/lean_index_export.py --index lab/state/lean-index/index-<commit>.json --run --build
```

This explicitly executes ordinary local `lake build Medium Legacy` and `lake env lean`, then captures `#check` and `#print axioms`. Review the source and run only in an environment without secrets. A pretty-printed `#check` report hash is **not** a canonical kernel expression hash. An unparsed axiom report remains `null`, not an empty list. The export is not the P2 sandbox, not a registered validator, and not `validation/v1`.

## P4 — immutable formula-aware experiment context

Author a `formula-context-input/v1` document using `lab/schemas/v1/formula-context-input.schema.json`. It must pin the same `base_commit` as the P3 index and include:

- selection `used`, `considered_but_excluded`, or `none_applicable` with a rationale;
- experimental arms and all three controls (`fires`, `silent`, `specific`);
- formula statuses on independent knowledge/formal/empirical axes;
- typed variables and units, parameter ranges, preconditions, and predictions for every arm;
- a pre-registered falsifier and sensitivity analysis for used formulas;
- a distinguishability rule when multiple formulas are compared. At least one arm must separate each competing pair beyond the declared minimum difference plus both uncertainties.

Create an immutable context artifact:

```bash
python3 lab/formula_context_builder.py design-input.json --index lab/state/lean-index/index-<commit>.json --dry-run
python3 lab/formula_context_builder.py design-input.json --index lab/state/lean-index/index-<commit>.json
```

A listed Lean declaration must be an explicit steward-reviewed P3 link. The builder does not publish an `EXP-*` task. Main must attach the resulting `formula-context/v1` artifact path and `snapshot_sha256` to the ordinary task and make the normal Control Plane decision. Existing `task/v1` remains compatible with legacy records; automatic publisher enforcement/cutover is not implemented by this phase.

## P5 — formula-guided literature query plan

```bash
python3 lab/formula_literature_queries.py lab/state/formula-context/<design>.json --dry-run
python3 lab/formula_literature_queries.py lab/state/formula-context/<design>.json
```

The immutable `formula-literature-query-plan/v1` groups searches by mechanism, variable definitions/ranges, predicted boundaries/counterexamples, assumptions, competing predictions, contradictions and gaps. Search terms come only from the pinned context; no DOI, paper, quotation or locator is invented. This step does not perform network searches, add literature-map cells, or set evidence status. Returned papers must pass the existing primary-source verification and literature intake process. A review can help find primary studies but cannot itself establish support.

## P6 — main-owned idle-time mathematical backlog

```bash
python3 lab/math_backlog.py --index lab/state/lean-index/index-<commit>.json --dry-run
python3 lab/cli/main.py refinement-idle
python3 lab/math_backlog.py --index lab/state/lean-index/index-<commit>.json --require-idle
```

The tool ranks only explicit, pinned inputs: ready/data-pending P1 opportunities, missing explicit Lean links, formula dependency counts, open/unknown-status gaps, explicit contradictions and candidate bridge reviews from shared symbol IDs. A bridge is a review suggestion, not an implication. Static-only P3 indexes cannot generate axiom/build audit conclusions.

The P6 CLI queries a new read-only method on the existing Control Plane. It fails closed unless the DB schema is at least v7, the audit chain verifies, and counts are zero for messages addressed to main/all, tasks waiting on main/review/integration, pending submissions, proposals with status `submitted` awaiting main review, started integrations and active main/main-exec leases. Ready tasks and validly owned claims from other agents are reported as non-blocking; a claimed task with no owner is a blocker, so independent main refinement need not wait for unrelated execution. The snapshot is point-in-time, not a lock: main must recheck before beginning actual work. No task is created, claimed, assigned or published. Main publishes an ordinary `MATH-*` task through the existing Control Plane only after review.

## Current limitations and cutover gates

- P3 source scanning is a best-effort inventory parser, not Lean's elaborated environment; syntax/macros can be missed or represented imperfectly.
- P3 index currently starts with an empty explicit link manifest. Do not fill it by name similarity; steward-review each relation.
- P2 trusted runner remains unregistered and blocked by external sandbox/toolchain/.olean trust roots, disk quota, authenticated service and independent red-team gaps. P3 local export does not close any of those gates.
- P4 generator validates its own immutable context but does not yet enforce `formula_context` at task publication. New experiment tasks should attach it operationally; a later main-controlled cutover must add publisher enforcement without breaking legacy task history.
- P5 creates query plans only. Retrieval and evidence verification remain in the existing literature workflow.
- P6 is a one-shot triage artifact; the idle gate is a read-only snapshot, not a lock. No daemon or automatic scheduler is installed.
- `laws/`, `kg/`, `literature/` and canonical results are not written by these tools.


## Review-fix hardening on the audit branch

- P6 treats only `steward_reviewed` and `main_accepted` links as accepted formula-to-Lean relations. Any explicit but unreviewed relation creates a `pending_lean_link_review` candidate and is still unavailable to P4.
- P6 validates the opportunity status enum and does not requeue `formalized` or `closed` opportunities.
- P4 requires at least one explicit `parameter_ranges` entry for every listed formula. When a numeric/range statement does not apply, record a concrete `not applicable: ...` explanation rather than leaving the field empty.
- P5 now emits queries from the formula-level `parameter_ranges` entries that P4 actually writes. It also continues to use any optional variable-specific range.
- P6's default backlog filename includes both the pinned graph commit and the exact `backlog_sha256`. Identical snapshots replay to the same path; changed idle snapshots create distinct immutable artifacts.


## Tests

```bash
python3 -m unittest lab.tests.test_continuous_formalization_p3_p6 -v
python3 -m unittest lab.tests.test_main_idle_snapshot -v
python3 -m unittest discover -s lab/tests -t .
```

The new P3–P6 tests use synthetic Git repositories and deterministic fixtures. They do not substitute for repository-wide `bash run.sh all`, P0–P2 regression, an actual Lean build, local untrusted Lean export, or trusted P2 end-to-end/security acceptance.
