# Evals

- `cold-start-recovery.ps1` — fresh-process / fresh-DB cold-start contract benchmark: seeds goal, owner cabinet, work and a submitted result; restarts the CLI with only the scoped `context-bundle` plus read-only queries; checks recovery of goal, event cursor, explicit truncation metadata and next-step state. Run with the built Workbench executable:

```powershell
./evals/cold-start-recovery.ps1
```

- [coding-agent-continuity-prereg.md](coding-agent-continuity-prereg.md) — preregistered design for the next coding-agent continuation/recovery benchmark; practical continuity only, with anti-Goodhart controls and DB-derived ground truth.
