# Knowledge loop: formulas → notes → literature/lab → back to math

**Authority:** owner direction 2026-12-26 (DEC-0025). A formula is not the end of a scientific cycle; it must enter the textual knowledge base and trigger literature/laboratory feedback.

## Objects (schema v22)

- `knowledge_note_v1` — Zettelkasten-style note; kind `finding|question|hypothesis|interpretation|summary|method|plan|observation`, scope, lifecycle, goal level, transparent significance score. Not a truth claim; admission in math remains separate.
- `knowledge_note_revision_v1` — immutable text revisions with content SHA-256.
- `knowledge_link_v1` — typed links between notes and math/sci/experiment/run objects. Directions/relations include `derived_from`, `explains`, `raises_question`, `supports`, `refutes`, `qualifies`, `contradicts`, `uses`, `defines`, `tests`, `tested_by`, `reports`, `feeds_back`, `related_to`, `refined_by`, `supersedes`.
- `knowledge_task_v1` — durable action queue (`literature_search`, `math_feedback`, `lab_decision`, `note_followup`) with status, priority, rationale and result ref.

All four tables are event-sourced (`graph.v1.row`), included in `graph digest`, `event replay --check` and `event rebuild`.

## Automatic triggers

- Accepting a `formula` assertion automatically creates `note-auto-<assertion>` (linked `derived_from`) and enqueues `literature_search` + `lab_decision` tasks.
- Adding a note manually with `--formula` does the same; without formula it still enqueues the two default tasks.
- Adding a note revision enqueues `note_followup`.
- Linking a note to a literature/experiment/run object with evidence-relevant relation automatically enqueues `math_feedback` (return path to math).
- Historical notes/formulas already accepted before v22 are backfilled by creating a note with `--formula`; health reports `formulas_without_knowledge_note`.

## Significance heuristic (transparent, not a truth score)

`knowledge note add` records goal level, novelty, testability, cost and existing links; score in `[0,100]`:

- goal level: L1=25, L2=18, L3=12, L4=10, unclassified=5;
- novelty: high=25, medium=15, low=5;
- testability: high=20, medium=10, low=3;
- leverage: min(20, links×5);
- cost penalty: low=0, medium=5, high=10.

Policy string and component breakdown are stored in `significance_json`. Periodic audits may revise weights; the score prioritizes attention, never truth or acceptance.

## CLI

- `mzf knowledge note add <id> --title TEXT --body TEXT [--kind K] [--scope TEXT] [--goal-level L1..L4] [--novelty low|medium|high] [--testability low|medium|high] [--cost low|medium|high] [--formula ASSERTION] --cabinet CAB`
- `mzf knowledge note revise <id> [--title TEXT] [--body TEXT] --rationale TEXT --cabinet CAB`
- `mzf knowledge note show|list ...`, `mzf knowledge search TEXT`
- `mzf knowledge link add <id> --src-kind K --src-id ID --rel REL --dst-kind K --dst-id ID --rationale TEXT --cabinet CAB`
- `mzf knowledge link list`
- `mzf knowledge task list|add|update ... --cabinet CAB`

## Expected loop

`formula → note → literature_search/lab_decision tasks → Work/Version/Passage/Stance or Experiment/Run links → math_feedback/note_followup → revised/new formula or refined note`.

Progress is counted by closed connected loops, not number of formulas/notes.
