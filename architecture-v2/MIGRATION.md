# Architecture v2 — migration and build sequence

## Goal

Create a clean, agent-native research environment while retaining all useful v1 scientific material. Migration is additive and reversible until the new path has demonstrated that it can read, reproduce, and explain representative legacy records.

## Phase 0 — preserve the evidence

- Record the v1 master commit and a full repository tree manifest.
- Generate SHA-256 for every tracked file and every external/large artifact referenced by the repository.
- Preserve Git history and original paths.
- Inventory ignored, generated, local, and untracked research artifacts separately; never assume that "not tracked" means disposable.
- Export database schemas and records using read-only snapshots. Preserve empty marker files until all code references have been inspected.

**Exit condition:** an independently checkable archive manifest and a list of unresolved/missing artifacts.

## Phase 1 — build the v2 data foundation

Start with the canonical record types from README. Use stable IDs and content hashes.

Minimum requirements:
- append-only event history for record creation and state transitions;
- immutable blob store for source and run artifacts;
- typed relational/index layer for querying;
- explicit schema versions and migration adapters;
- source locators (DOI/PMID/arXiv/repository commit/file + page/line/table/figure);
- units and conditions attached to every quantitative observation;
- bidirectional links between claims and supporting/contradicting evidence;
- deterministic export/import.

Do not begin with a giant graph database migration. A relational core plus typed edge tables and immutable artifact storage is a viable first implementation; choose a graph engine only if measured query patterns justify it.

## Phase 2 — agent runtime

The runtime makes task state explicit:
- task ID, parent task, capability, objective, input snapshot, allowed tools;
- workspace and branch ownership;
- dependencies and blocking reason;
- output artifact IDs and hashes;
- execution log and cost/time budget;
- reviewer and acceptance status.

Workers operate in isolated workspaces. A shared mutable working tree is not the collaboration protocol. The orchestrator assigns independent work in parallel and merges artifacts through explicit conflict handling.

A task result is a structured object, not just a chat summary. It includes what changed, what did not change, checks performed, open risks, and exact artifact references.

## Phase 3 — one scientific vertical slice

Use a small, historically well-documented question. It must include:
1. source acquisition with exact locators;
2. evidence extraction with quote, number, unit, conditions, and extraction confidence;
3. a typed claim and at least one competing explanation;
4. a model with explicit assumptions and dimensional consistency;
5. a formalized invariant or theorem where formalization adds value;
6. an experiment design with estimand, controls, and discriminating predictions;
7. a run with immutable inputs, environment, seed, and artifacts;
8. analysis with uncertainty and sensitivity;
9. independent review;
10. a recorded claim-state decision.

Do not use the historical result as its own validation target without an independent reproduction path.

## Phase 4 — legacy import

Import v1 in layers: papers and source metadata; passages and extracted measurements; claims and claim-evidence links; equations and model assumptions; Lean files and theorem metadata; experiment definitions and raw results; traces, logs, and derived artifacts; historical decisions, audits, and failure records.

For each imported object, retain:
- original path and original identifier;
- original commit or source timestamp if available;
- content hash;
- parser/importer version;
- mapping confidence;
- unresolved fields and warnings.

Do not force ambiguous legacy data into a new type. Use a quarantined legacy-unclassified record with a reason and follow-up task.

## Phase 5 — coexistence and cutover

- Run the same small set of deterministic historical cases through v1 and v2 where semantics match.
- Explain every difference; do not silently accept numerical agreement as correctness.
- Keep old results read-only and available for comparison.
- Route all new research through v2 only after the vertical slice is independently reproducible.
- Retire v1 execution components one at a time; retain archival readers and source references.

## Component boundaries and proposed implementation order

1. Manifest/archive — smallest, safest foundation.
2. Typed evidence store — source, passage, observation, measurement.
3. Claim graph — typed relations, contradictions, support paths.
4. Model registry — equations, parameters, units, assumptions, code revision.
5. Task runtime — durable jobs, isolated workspaces, artifact exchange.
6. Experiment runtime — deterministic execution and immutable run records.
7. Analysis and adjudication — independent review and state transitions.
8. Legacy adapters — incremental import, not a one-shot conversion.

The ordering is deliberate: agents and experiments must not be built on mutable, provenance-free data.

## Acceptance criteria for the architecture itself

The new architecture is not ready merely because the code compiles. It must demonstrate:
- lossless preservation of a representative v1 source, run, and proof;
- exact provenance from a claim to original evidence;
- no silent unit or condition loss during import;
- reproducible execution from a stored run manifest;
- an independent reviewer can reconstruct why a claim has its current status;
- a worker cannot mutate artifacts outside its declared workspace and permissions;
- a failed/void/not-applicable outcome remains distinguishable after export/import;
- a schema migration preserves historical readability;
- a restart does not lose task/run state;
- a second agent can continue a task from structured artifacts without hidden chat context.
