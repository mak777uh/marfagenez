# Main periodic audits

This directory is the durable home of Main's periodic whole-project reviews.

- `state.json` — cycle baseline, time baseline, audit count, last report/summary. Cycle count is derived from `reports/role-cycles/*/cycle-*.md`; no manual counter.
- `audit-ledger.jsonl` — append-only records written by `scripts/main-periodic-audit.ps1 -Mode complete`.
- `*-main-audit-packet.md` — generated evidence packs (health, board, coverage_by_level, goals, git history, recent 60 cycle journals, summaries, ledger).
- `*-main-audit.md` — completed Main reports (use `TEMPLATE-main-audit.md`).

Commands (from repo root):

```powershell
pwsh -NoLogo -NoProfile -File scripts/main-periodic-audit.ps1 -Mode status
pwsh -NoLogo -NoProfile -File scripts/main-periodic-audit.ps1 -Mode after-cycle
pwsh -NoLogo -NoProfile -File scripts/main-periodic-audit.ps1 -Mode prepare -Trigger manual
pwsh -NoLogo -NoProfile -File scripts/main-periodic-audit.ps1 -Mode complete -ReportPath reports/audits/<report>.md -Summary "<outcome>" -Trigger <cycle|time|cycle+time|manual>
```

Contract: `spec/MAIN-PERIODIC-AUDIT.md`. Cadence: every 30 new cycle journals and scheduled twice daily at 09:00 / 21:00 Europe/Moscow (12h interval).
