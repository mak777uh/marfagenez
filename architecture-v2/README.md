# Marfagenez Architecture v2

**Status:** architecture baseline / draft; not an implementation claim  
**Started:** 2026-12-22

## 1. Decision

The current repository is not an architecture to preserve at all costs. It is the historical research corpus and first implementation from which v2 must learn.

V2 is a clean architecture, not a destructive rewrite of history:
- old code, experiments, results, papers, claims, proofs, and failures remain addressable;
- historical records are never silently rewritten to fit new schemas;
- new work uses new contracts and new storage paths;
- imported legacy material carries its original identity, source location, hash, and migration status;
- scientific claims do not become stronger merely because they were migrated.

The old system may continue to run for forensic comparison, but it is not the template for new work.

## 2. Non-negotiable scientific invariants

1. **Observation is not interpretation.** Raw observations, extracted measurements, model outputs, statistical conclusions, and scientific claims are different record types.
2. **Every claim has a provenance path.** A claim points to evidence; evidence points to immutable source/run artifacts and exact locations within them.
3. **Conditions travel with numbers.** Units, denominator, population, parameter regime, protocol, time window, and measurement method are first-class fields.
4. **Negative and null results are data.** Failed, void, insensitive-by-design, not-applicable, and untested are distinct states.
5. **No silent promotion.** A model fit, theorem, simulation, or literature citation cannot independently promote an empirical claim beyond what it supports.
6. **Reproducibility belongs to a run record.** Code revision, model revision, environment, parameters, random seeds, input hashes, command, and outputs are captured together.
7. **Independent checks are genuinely independent.** The authoring agent cannot be the sole adjudicator of its own scientific result.
8. **Uncertainty is explicit.** Conflicting evidence and alternative explanations remain visible; disagreement is not collapsed into one convenient value.
9. **Historical data are immutable.** Corrections are new records with explicit supersession links, never in-place edits to original evidence.
10. **The architecture must not encode a desired scientific answer.** It encodes epistemic rules and experimental mechanics, not preferred biological outcomes.

## 3. System boundaries

| System | Owns | Must not own |
|---|---|---|
| Archive | immutable original files, snapshots, hashes | scientific interpretation |
| Evidence registry | source passages, observations, measurements, provenance | model truth |
| Knowledge graph | typed claims, relations, contradictions, confidence/status | raw-file mutation |
| Model registry | equations, assumptions, units, parameter domains, versions | experimental conclusions |
| Formal layer | machine-checkable definitions, invariants, theorem dependencies | empirical validation |
| Experiment planner | question, estimand, design, controls, preregistration | observed results |
| Execution runtime | deterministic run orchestration and artifact capture | claim promotion |
| Analysis | estimators, uncertainty, diagnostics, sensitivity, replication | rewriting raw data |
| Adjudication | evidence synthesis and claim-state transitions | editing source evidence |
| Agent runtime | task contracts, isolated workspaces, delegation, provenance | hidden shared mutable state |

A component may initially run in one process. These are logical contracts first and deployment boundaries later.

## 4. Canonical research object model

Minimum canonical objects:
- **Source** — paper, dataset, repository snapshot, instrument record, or other origin.
- **Passage** — exact source locator and verbatim extract, with retrieval metadata.
- **Observation** — directly recorded event or value, including units and conditions.
- **Measurement** — observation plus a defined measurement procedure and uncertainty.
- **Claim** — falsifiable statement with scope, quantifiers, conditions, and status.
- **Model** — executable or formal representation with assumptions and domain.
- **Derivation** — traceable transformation from inputs to outputs.
- **ExperimentDesign** — question, estimand, hypotheses, controls, sampling plan, stopping rules.
- **Run** — one execution of a design against a versioned model/environment.
- **Artifact** — immutable output, log, trace, plot, or dataset, addressed by content hash.
- **Analysis** — statistical procedure and result, with code and inputs.
- **Review** — independent assessment and objections.
- **Decision** — explicit state transition with rationale and supporting references.

Do not use one generic "insight" object to represent all of these.

## 5. Evidence and claim states

Evidence status and claim status are separate axes.

Suggested evidence states: raw, extracted, verified, disputed, retracted, superseded.

Suggested claim states: proposed, supported, provisionally_supported, contested, refuted, out_of_scope, retired.

Run outcomes remain distinct: passed, failed, void, insensitive_by_design, not_applicable, not_run.

A run outcome is not automatically a claim state. A failed replication can contest a claim without refuting it if the replication is underpowered or not equivalent.

## 6. Agent-native operating model

Agents receive bounded tasks, not broad implicit authority.

Every task has:
- objective and explicit question;
- allowed inputs and source snapshot;
- expected artifact types and paths;
- constraints and forbidden mutations;
- definition of done;
- known uncertainty and dependencies;
- reviewer/adjudicator distinct from author where the task affects a scientific claim.

The orchestrator owns scheduling and dependency resolution. Workers own isolated workspaces. Shared state is append-only or updated through explicit transactions. Agents communicate through versioned artifacts and structured task results, not undocumented chat assumptions.

Initial roles are capabilities, not permanent personas: literature/evidence extraction; model and dimensional analysis; formalization; experiment design; execution; statistical analysis; independent audit/adjudication; infrastructure/runtime.

A task can combine capabilities, but authorship and review remain identifiable.

## 7. Validation without a monolithic gate

During architecture reconstruction, a global gate is not the unit of progress. Each change records the validation actually performed:
- not_run: no check performed;
- static_review: inspected, not executed;
- unit_checked: narrow local check;
- integration_checked: relevant components exercised together;
- reproduced: independently repeated from recorded inputs;
- scientifically_reviewed: evidence and inference reviewed.

No status may be inferred from another. "Merged" does not mean "scientifically validated".

Later, validation profiles are selected by change type. Documentation/schema changes do not need the same workflow as scientific model changes; a change to the experiment runtime requires stronger execution and reproducibility checks. The old all-in-one gate must not dictate the new architecture.

## 8. Migration strategy

1. Freeze a dated v1 snapshot and generate a complete content-hash manifest.
2. Inventory data and classify it as source, evidence, claim, model, proof, experiment, run, artifact, tooling, or historical decision.
3. Import records losslessly into a v2 compatibility layer; preserve original IDs and paths.
4. Add normalized v2 records with explicit provenance and migration confidence.
5. Keep unresolved and contradictory records unresolved.
6. Build a minimal v2 model/experiment path on a small, well-understood historical case.
7. Compare v2 outputs with v1 only where semantics genuinely match.
8. Move new research to v2 after the path is reproducible; leave v1 available as a read-only reference.

No bulk deletion, renaming, or relocation of large artifacts until every reference is inventoried and a reversible migration is demonstrated.

## 9. What this document does not claim

This is a target architecture, not proof that the design is optimal. It does not claim that current scientific hypotheses are correct, that all legacy data are valid, or that a new runtime has already been implemented.


## 10. Implementation contracts

- [Storage and consistency](STORAGE.md) — SQLite + immutable content-addressed artifacts.
- [Agent runtime](AGENT-RUNTIME.md) — task lifecycle, isolated workspaces, leases, permissions, and structured handoff.
- [Validation profiles](VALIDATION-PROFILES.md) — validation evidence selected by change type, not one monolithic gate.
- [Decision ledger](DECISIONS.md) — audit findings and accepted/rejected design directions.
- [Migration sequence](MIGRATION.md) — reversible v1 preservation and v2 cutover.
- [SQLite schema draft](storage/schema-v1.sql) and [schema selftest](storage/selftest.py).
- [Canonical object envelope](schemas/object-envelope.schema.json), [task contract](schemas/task-contract.schema.json), and [run manifest](schemas/run-manifest.schema.json).

The SQL selftest uses only the Python standard library. The schema is a draft and is not yet wired into the old laboratory runtime.


## 11. Current implementation direction (2026-12-22)

The initial clean-architecture wording above is superseded where it implies a separate runtime. The live repository audit shows that lab/ already contains the operational Control Plane, Context Builder, Verification Plane, CAS/artifact handling, migration tooling, and experiment passport. Therefore:

- lab/ is the only runtime implementation target;
- architecture-v2/ contains contracts, schemas, decisions, and migration specifications only;
- existing lab implementations are audited and extended before any replacement is proposed;
- the V3 transition is gap-closing and parity-driven, not a greenfield rebuild;
- scientific outcomes and technical execution statuses are separate;
- all legacy scientific data remain preserved until lossless migration and rollback are demonstrated.

See [V3 implementation roadmap](V3-TRANSITION-PLAN.md) and [decision ledger](DECISIONS.md). The roadmap's phase exit conditions are the acceptance criteria for implementation work.
