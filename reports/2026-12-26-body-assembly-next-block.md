# Body assembly next block — 2026-12-26

**Result:** mapped next candidate body blocks from old archive science graph/experiments into the new knowledge loop, without promoting unverified formulas. Main now has 11 knowledge notes, 15 typed links, 25 knowledge tasks; `formulas_without_knowledge_note=0`.

## Archive candidates inspected

- `DEF-11` — COT Organization = Closed ∧ SelfMaintaining.
- `L-042` — COT organization source; `L-050` — COT + flows as LP/FBA with dual price; `L-013` — maintenance energy/Pirt maintenance coefficient.
- `C-052`/`C-053` — archived L1 dynamic closure/mass conservation experiments.
- `C-057` — inherited description lineage: L=46 symbols (6*n_procs+2*n_edges), parent/offspring construction costs, repair-needed lineage survival, sham/no-cost controls.
- `C-007` — refuted count law; `F-018`/`F-013` — already imported formula anchors.
- Archive `WHY-WE-ARE` / `MODEL-CEILINGS` candidate empirical laws: maintenance inequality `income - maintenance >= dr*rc`, full boundary `max(s/dr, min(K*s, capacity+s))`, realized surplus `s = regrow*available - maintenance`, recovery time `T = epsilon*a/b`, plus negative L3 results (`C-061..C-068`).

## Added notes (in main DB)

| Note | Score | Level | Purpose |
|---|---:|---|---|
| `note-l1-open-system-balance` | 70 | L1 | open-system balance, mass-maintaining flux feasibility `v>=0, Mv>=0`, COT Definition 6 / FBA route, archive C-052/C-053 anchors |
| `note-l1-maintenance-inequality` | 65 | L1 | candidate maintenance inequality, full boundary, realized surplus and recovery law as scoped empirical/model hypotheses |
| `note-l2-heredity-repair-lineage` | 48 | L2 | inherited description, reproduction cost, repair/damage, lineage survival threshold, F-013 anchor |
| `note-l3-selection-failure-map` | 27 | L3 | negative archive results map; no L3 formula before L2 inheritance/reproduction is real |

Links added: open-system note `uses` DEF-11 theorem; maintenance note `related_to` open-system note; L2 note `uses` F-013 median formula; L3 note `related_to` L2 note. Each note automatically enqueued `literature_search` + `lab_decision`; task queue is now 25 total (pending/in_progress count 24 before this note? see health after final).

## Order of work (priority queue)

1. `note-def11-nonmonotone` (75) + `note-l1-open-system-balance` (70): derive/test mass-maintaining flux and leak/closure boundary; literature search COT Definition 6/FBA; short lab check on minimal reaction network.
2. `note-f018-linear-channels` (68) and `note-l1-maintenance-inequality` (65): math feedback from F-018 lab run; derive maintenance/boundary laws from balance and compare archive values.
3. `note-def11-organization` (65) / `note-def11-closed-*` (55) / `note-f013-*` (53): close support notes and literature links, do not add formulas yet.
4. L2 note (48) after A/B: reproduction cost + repair/damage lineage condition; then revisit L3 failure map (27) only with real inherited variation.

## Honest limits

These are candidate notes and tasks, not accepted formulas. Archive empirical laws are scoped to their old models and must be re-derived/rechecked before acceptance. Literature tasks are pending until open/source-verified works are registered; private local full texts may be read but public graph stores only permitted metadata/quotes. No “quantity for quantity”: only formulas that close a path from L1/L2 goal to note/source/experiment will enter the math graph.

## State

- Main health `status=ok`, schema v22, event chain valid, formulas_without_note=0.
- Durable backup: `C:\MarfagenezData\backups\20261226-post-body-block-notes`; DB SHA-256 `8fa1b4c108640650732475173e7d4cec4925199e4a30ba97bc60589ba81bccff`; manifest copied to `reports/evidence/post-body-block-notes-backup-20261226/`.
- Graph digest: `d0b13da6d5366265b7f08102462d71c73b9c866f91b165069089b6f19f07de46`.
- Workbench 324 checks PASS; `run.ps1 verify` exit 0 after projections; changes committed/pushed.
