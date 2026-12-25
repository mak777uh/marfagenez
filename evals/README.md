# Evals

- `cold-start-recovery.ps1` — fresh-process / fresh-DB cold-start contract benchmark: seeds goal, owner cabinet, work and a submitted result; restarts the CLI with only the scoped `context-bundle` plus read-only queries; checks recovery of goal, event cursor, explicit truncation metadata and next-step state. Run with the built Workbench executable:

```powershell
./evals/cold-start-recovery.ps1
```
