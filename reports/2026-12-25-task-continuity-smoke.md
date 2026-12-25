# Task continuity — Workbench process-restart smoke (2026-12-25)

Optional script: `./scripts/smoke-task-continuity.ps1`

What it verifies, using a temporary DB and a separate CLI process for every step:

1. Main creates goal and work item; Math claims it with a 1-second lease and writes a checkpoint.
2. A fresh process reads ContextBundle and must see the checkpoint.
3. After lease expiry: stale detection, requeue-stale, second claim (`attempt_no: 2`), second checkpoint, submit (`done`), accept, and durable result reference.

Observed result on 2026-12-25: exit 0.

**Scope:** Workbench task state across process restarts. This is not an end-to-end native DeepSeek Harness/ACP PoC; broker authorization/journal and MCP gateway transport are verified separately by `verify-harness-broker.ps1` (238 assertions) and `verify-harness-mcp-gateway.ps1` (15 assertions), both in `run.ps1 verify`.
