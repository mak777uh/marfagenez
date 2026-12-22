# Task Contract v0

Required fields:
- `task_id`, `task_kind`, `created_at`, `owner`;
- objective, scope, non-goals and expected understanding delta;
- track: science, math, practice_harness, practice_world, evolution, infrastructure;
- inputs with trust labels and immutable artifact locators;
- assumptions, competing hypotheses, predictions and falsifiers where scientific;
- capabilities, resource/time budgets and risk class;
- protocol/environment/code/config hashes;
- acceptance criteria and independent verification route;
- expected outcome taxonomy and rollback/stop conditions.

Task IDs and artifact IDs are immutable. Changes create a new version, not silent mutation. Missing required evidence yields UNKNOWN or BLOCKED, never PASS.

## Harness requirements (v1 extension)
- `harness_requirements`: required capabilities, transport/session lifecycle, observability floor and minimum OS-isolation tier.
- `harness_profile_id` and `harness_profile_digest` are fixed at assignment, not hardwired into the scientific objective.
- `workspace_policy`, `native_session_policy` (fresh by default; resume only within the same declared task lineage) and `event_retention_policy`.
- `independence_requirements` for evaluator/reviewer tasks; a native subagent sharing context is not automatically independent.
- `run_id`, `attempt`, native session reference, adapter/profile digests and observability completeness are required in each result envelope.
- Harness execution does not authorize direct writes to the authoritative database, CAS root, archive, Git credentials or sealed holdout.
