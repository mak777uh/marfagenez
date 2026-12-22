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