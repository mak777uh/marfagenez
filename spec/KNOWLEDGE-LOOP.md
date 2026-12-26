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
- `mzf knowledge note classify <id> [--goal-level ...] [--novelty ...] [--testability ...] [--cost ...] --cabinet CAB`
- `mzf knowledge board [--role main|mathematics|literature|lab] [--limit N]` — compact role queues, WIP, blockers and external lab handoffs
- `mzf knowledge note show|list ...`, `mzf knowledge search TEXT`
- `mzf knowledge link add <id> --src-kind K --src-id ID --rel REL --dst-kind K --dst-id ID --rationale TEXT --cabinet CAB`
- `mzf knowledge link list`
- `mzf knowledge task list|add|update ... --cabinet CAB`

## Expected loop

`formula → note → literature_search/lab_decision tasks → Work/Version/Passage/Stance or Experiment/Run links → math_feedback/note_followup → revised/new formula or refined note`.

Progress is counted by closed connected loops, not number of formulas/notes.

## Compact role discipline (post-60-cycle tuning)

- **WIP cap:** no more than three active science tasks (`pending`/`in_progress`, excluding external lab handoffs). A new note must carry a new testable claim, proof obligation or documented blocker; do not create search-log or bookkeeping notes just to record activity.
- **Automatic coalescing:** task triggers and `knowledge task add` coalesce an already active `(note_id, task_kind)` pair instead of creating a duplicate; repeated note revisions update one active `note_followup` (task id suffix reflects the latest requested revision in the ledger/event, active work remains one).
- **Main:** one block objective at a time; choose the bottleneck, not the largest sum of scores. Do not open new lab requests while existing handoffs are unanswered. A cycle's outcome must be one of: verified source/Stance, proved/refuted Lean obligation, closed task with concrete result, or fixed system defect with a test.
- **Mathematician:** one open proof obligation at a time. Attempt the Lean proof or counterexample first; only then update the note. Never present an already existing declaration as a new result. Output: checked Lean theorem, explicit counterexample, or precise missing assumption.
- **Literature:** one source at a time through `candidate → license/rights check (OpenAlex/Unpaywall/PMC/PLOS/Crossref) → allowed text → passage with locator/hash → Work/Version/Passage/Stance`. If rights/locator cannot be verified, record a concrete blocker with owner/condition; do not fabricate a Work/Stance and do not write a new search-log note for every attempt.
- **External lab boundary:** `lab_decision` tasks with `in_progress` and a `handoff:msg:` result ref are external handoffs, not work for Main/Math/Literature. They appear separately in `knowledge board` and health `external_handoff_messages`; never simulate their results or mark them done without real evidence.
- **Bookkeeping limit:** at most two consecutive cycles may be status/hygiene-only; all other cycles must advance one of the role outputs above.

## Goal-gate and evidence hygiene (post-90-cycle tuning)

- **Main goal gate:** each block names one L-ladder outcome (formal lemma/counterexample, verified L-level source/passage/stance, or explicit blocked condition) and closes stale blocked tasks first using `knowledge board` (`stale_blocked`, `blocked_tasks`, `evidence`). Old blocked tasks whose note already has a verified passage or an accepted formula link must be closed/reclassified, not carried as false debt. No new lab requests while external handoffs remain; WIP cap 3.
- **Mathematics reproducibility:** every accepted Lean theorem must be in a library built by `lake build` (both `Organization` and `MassMaintaining` are default targets) and checked by `scripts/verify-lean-knowledge.ps1` inside `run.ps1 verify`: theorem exists and depends only on `{propext, Classical.choice, Quot.sound}`. No `sorryAx`.
- **Literature coverage:** after L2 sources, prioritize the missing L-level evidence; `knowledge board` reports evidence works/verified passages/verified stances and stale blockers. One source at a time through rights→canonical text→semantic locator→verified passage→verified stance; no search-log notes and no unverified sources.
- **Feedback closure:** `math_feedback`/`note_followup` tasks created by evidence links must be closed with the actual revised note or new theorem/proof reference; do not accumulate pending followups.
- **Literature transfer protocol (post-120 tuning):** after rights/passage verification, Literature must attempt a transfer note: (1) what formal structure the source defines (operator, fixed point, recursion, inequality, phase transition, correspondence); (2) where it maps to our L1–L4 graph; (3) explicit disanalogy/scope limits; (4) one candidate hypothesis/formula or explicit “no transfer”. Prefer cross-domain open full texts (RAF/autocatalytic sets, queueing/Lindley processes, stochastic birth-death, error correction, reliability/repair, evolutionary dynamics). PMC metadata-only records without an open full-text body do not count as verified sources; do not create search-log notes or extra lab requests. New hypotheses are appended to notes and linked to passages; never presented as LEAN-proved or empirical without separate proof/run.
- **Fixed-point direction check:** for closure/RAF/fixed-point sources, record whether the result is least, greatest, maximal, or a unique maximum; RAF's maxRAF is the union of all RAF subsets (not a least nonempty RAF), and subRAFs can exist. Do not transfer a theorem across opposite order directions without a proof; write the correction in the note.
- **Diminishing-returns gate (post-150 tuning):** do not keep accepting arithmetic corollaries of existing definitions solely to increase theorem count. A new accepted lemma/theorem must either (a) introduce/formalize a new mathematical object or dynamics (e.g., reflected Lindley process, closure operator, stochastic transition kernel), (b) close a named proof obligation/counterexample, or (c) connect a verified source to a testable/gated model claim. Stop a block once only cosmetic corollaries remain; move to modeling/literature/owner gate instead.
- **Frozen branches:** real-valued LP/COT Theorem 1 is frozen by Main decision until a concrete trigger: existing integer/rational models cannot express the needed continuous flux or a verified experiment/model demands real-valued feasibility. Before unfreezing, choose Mathlib vs rational-approximation scope explicitly; do not accumulate partial Int substitutes. Stochastic lineage work is bounded to explicit toy finite-state/rational models until a probability/Markov theorem is proved; toy survival does not prove F-013 or population extinction.
- **Finite-state/buffer scope gate:** every rational Markov/toy model must state finite state space, transition probabilities, reflection/buffer/absorption rules, initial state, and whether the claim is exact finite-horizon path probability or long-run recurrence. Finite-buffer overflow probability (e.g. p^3 from zero) is not evidence of positive recurrence or of population extinction; negative mean drift does not preclude finite-horizon overflow. Consult `reports/2026-12-27-old-experiments-reconciliation.md` and old research records before proposing a rerun; do not repeat refuted C-007/F-018 or claim F-013 derivation from a toy model.
- **Projection and full-verify gate (audit fix):** after any graph/proof/note update, refresh `GOAL-QUEUE.md` via `goal export-md` and `SYSTEM-BRIEF.md` via `system brief` before running verification; fast `run.ps1 verify` alone is not the audit standard. Periodic/full audits must run `run.ps1 verify-full` (fast verify + real Lean proof export/replay + Mathlib pilot smoke), check `health` stale proofs=0, check graph/board WIP/stale counts, grep current tracked tree for foreign research files, and distinguish conditional lemmas (e.g. MaxRAF uniqueness if exists, finite-horizon buffer p^L) from unconditional/empirical claims. Add audit findings to the report and fix small hygiene defects in new files rather than editing accepted source files (would change source SHA and stale their proofs).
- **Periodic Main audit gate:** every 30 new cycle journals and on the 12-hour wall-clock cadence, Main must pause new cycles, run `scripts/main-periodic-audit.ps1` (`after-cycle` produces a packet when due; scheduled tasks at 09:00/21:00 Europe/Moscow), review the whole project/roles/history, apply concrete queue/instructions/code/spec improvements, write a report under `reports/audits/`, run verification/backup, and call `-Mode complete`. Contract: `spec/MAIN-PERIODIC-AUDIT.md`. Call `-Mode after-cycle` after writing each cycle journal.
