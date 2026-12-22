# Architecture v2 — validation profiles

## Why there is no single global gate

A single repository-wide gate mixes unrelated questions: code syntax, schema validity, formal proof checking, experiment reproducibility, and scientific interpretation. It is expensive, slow, and often gives agents little information about the actual risk of a change.

V2 uses validation profiles selected by the artifact and change type. This is not a reduction in scientific standards. It makes each standard explicit and prevents an irrelevant check from blocking unrelated architecture work.

## Validation record

Every task result records a list of checks. Each check has:
- check ID and profile version;
- exact command or procedure;
- input snapshot and environment digest;
- start/end time;
- outcome: pass, fail, inconclusive, skipped, not_applicable;
- output artifact hash;
- explanation for skipped/not-applicable.

No check result is inherited from another branch or from an earlier artifact revision.

## Profiles

| Profile | Applies to | Required evidence |
|---|---|---|
| docs | prose, diagrams, decisions | link/path checks, terminology and consistency review |
| schema | JSON/SQL contracts | parse, positive fixtures, negative fixtures, migration compatibility |
| library | deterministic code | unit tests, type/static checks, declared dependencies |
| integration | cross-component changes | focused integration tests and failure-path tests |
| formal | Lean or other proof artifacts | pinned toolchain build, theorem/axiom scope, dependency graph |
| model | executable scientific model | dimensional checks, deterministic fixtures, numerical diagnostics |
| experiment | scientific run | preregistration, controls, environment/input hashes, raw outputs |
| evidence | literature/data extraction | exact source locators, quote/value/unit/conditions, extraction audit |
| claim-review | scientific conclusion | support/contradiction graph, alternative explanations, independent reviewer |

A task can require multiple profiles. The profile selection is stored in the task contract and cannot be silently reduced by the worker.

## Status semantics

- **pass** — the named procedure ran and its acceptance criteria were met.
- **fail** — the procedure ran and a specified criterion was not met.
- **inconclusive** — the procedure ran but could not decide.
- **skipped** — deliberately not run; a reason is required.
- **not_applicable** — the check does not apply to this artifact; a reason is required.

A merge is a repository integration event, not a validation outcome. A green schema check is not a scientific result. A formal proof is not evidence that the formalized model matches nature.

## Architecture transition policy

During the v2 build-out, changes may be integrated without waiting for the old monolithic v1 gate, as explicitly requested by the project owner. Every such integration must say which checks were and were not performed. No scientific claim may be marked supported merely because architecture code was merged.

The old gate remains untouched as a historical v1 procedure until v2 has an independently reviewed replacement. It is neither the arbiter of architecture progress nor a source of scientific truth.
