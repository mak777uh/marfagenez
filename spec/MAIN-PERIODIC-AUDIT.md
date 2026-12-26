# Main periodic audit contract

Main must not only execute role cycles: every **30 new cycle journals** (cycle-block audit) and on the **12-hour wall-clock cadence** (scheduled daily 09:00 and 21:00 Europe/Moscow), Main pauses new cycles, reviews the whole project, and changes the next block to maximize movement toward the L1–L4 goals.

## State and tooling

- Script: `scripts/main-periodic-audit.ps1`.
- Persistent state: `reports/audits/state.json` (cycle baseline, last time audit, audit count).
- Append-only ledger: `reports/audits/audit-ledger.jsonl` (one JSON record per completed audit).
- Packet directory: `reports/audits/` (`YYYY-MM-DD-HHmmss-main-audit-packet.md`).
- Completed report: `reports/audits/YYYY-MM-DD-HHmm-main-audit.md` (template: `reports/audits/TEMPLATE-main-audit.md`).

## Triggers

1. **Cycle trigger:** cycle count is derived automatically from `reports/role-cycles/*/cycle-*.md`. After each cycle journal is written, Main calls:
   `pwsh -NoLogo -NoProfile -File scripts/main-periodic-audit.ps1 -Mode after-cycle`
   The script does not count bookkeeping manually. If new journals since the last audit ≥ 30, it returns `audit_due=true`, `action_required="pause new cycles..."`, and writes the packet.
2. **Time trigger:** `elapsed_since_time_audit_hours >= audit_interval_hours` (default 12). The scheduled tasks call Main twice daily (09:00 and 21:00 Europe/Moscow); if the script reports a due reason, Main performs the audit. Even if not due, scheduled prompts may perform a scheduled audit; completion records and resets both baselines.
3. **Manual trigger:** `-Mode prepare -Trigger manual` for an unscheduled review.

## Gate protocol (Main)

1. Run `-Mode status` or `-Mode after-cycle`; if `audit_due=false`, continue normal cycles.
2. If due, run `-Mode prepare` (or use packet already created by `after-cycle`) and read the **whole packet**. Also open any older cycle journals/reports/code/diffs referenced by it as needed; the packet includes health, knowledge board, coverage by L1–L4, tasks/blockers, goals, recent 60 cycle journals, report inventory, summaries, git status/log/stat.
3. Perform a real audit with the three self-operated roles (Main, Mathematician, Literature; lab/experimenter remains external):
   - compare metrics with the previous audit/block;
   - identify the highest-impact bottleneck/risk;
   - make concrete changes where justified: role instructions via `mzf msg`, task/queue changes via `mzf knowledge`, spec/code changes with tests, next-block goal gate;
   - never fabricate sources, lab results, or proofs; preserve explicit blockers.
4. Write the audit report from the template to `reports/audits/...-main-audit.md`.
5. Run relevant verification (at minimum `run.ps1 verify` after code/spec/DB changes; `health`, backup, projections as needed).
6. Commit/push if files/DB/evidence changed (follow repository branch pattern).
7. Finalize:
   `pwsh -NoLogo -NoProfile -File scripts/main-periodic-audit.ps1 -Mode complete -ReportPath reports/audits/<report>.md -Summary "<one-line outcome>" -Trigger <cycle|time|cycle+time|manual>`
   This appends the ledger entry, resets the cycle baseline and last timestamps.

## Packet contents

`-Mode prepare` / `after-cycle` generate a Markdown packet containing: gate status JSON, Main mandate, git status/branch/log/diff-stat, main `health` JSON, `knowledge board` JSON (tasks, evidence, coverage_by_level, blocked, external handoffs), GOAL-QUEUE/SYSTEM-BRIEF, all cycle groups and latest 60 cycle journals full text, root reports inventory and latest summary contents, audit ledger, required report structure.

## Non-goals / boundaries

- The script does not itself call an LLM and does not auto-edit code or DB; it creates the audit gate/packet and records completion. Main remains the agent making review/edits/decisions.
- Lab/experimenter tasks stay external; Main must not mark them done without real evidence.
- Scheduled prompts are self-contained and point to this contract; scheduled tasks live in the harness scheduler (09:00 and 21:00 Europe/Moscow).
- **Schema freeze policy (audit 010, S7/F-09):** keep schema v22 across the audit window (~100 cycles/one week) unless a concrete blocked gap requires a migration; prepare schema changes as a separate migration-window batch, not ad hoc per cycle.
- **Impact ledger:** every periodic audit/compact-summary includes cycles, Δaccepted, Δproofs, Δverified sources/passages/stances, Δblocked closed, events, schema changes, time/token estimate where available, and closed evidence-loops per 30 cycles. If two consecutive blocks drop in closed loops/30, trigger a lane review (not a gate).
- **Materiality filter:** triage external audits in one time-boxed batch; act now on findings that change accepted claims, gates, evidence closure or safety; defer cosmetic/backlog items with an owner/decision.
