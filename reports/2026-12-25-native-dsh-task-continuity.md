# Native DeepSeek Harness task-continuity synthetic run (2026-12-25)

The native harness is the **current DeepSeek Harness session**, not a separately spawned `dsh headless` process. A disposable Workbench DB was used; the main DB and all V1 scientific tables were untouched.

DB: `C:\MarfagenezData\native-dsh-poc-20261225\workbench.db`

## Synthetic task flow

1. `init`; cabinets `cab-main` (main) and `cab-math` (mathematician); goal `g-native-poc`; work item `w-native-poc`.
2. Worker (current DSH session via `mzf work claim`) claimed `w-native-poc`, attempt 1, lease 1 second; checkpoint `chk-da4ce0f5` recorded: "DSH native worker: attempt 1 claimed, preparing artifact".
3. Lease expired; `work stale` listed `w-native-poc`; `work requeue-stale` requeued it.
4. Worker reclaimed it as attempt 2, then used `context-bundle` in a fresh subprocess; the recovery path confirmed the old checkpoint was visible (`DSH native worker: attempt 1 claimed`).
5. Worker created a 37-byte synthetic artifact, stored it in CAS via `artifact put`:
   SHA-256 `296fd4684d078829fa6f58334a9cc0def3a543339f44e377ac6a8c98b7a4c1a9`.
6. Second checkpoint `chk-cf055756`: "DSH native worker: recovered from ContextBundle, artifact prepared".
7. `work done --result-ref <sha>` → submitted; `work accept` → accepted/done; `work show` confirms `attempt_no: 2`, `result_ref`, `accepted_at`.

## Boundary

This proves the native DSH session can act as the task worker through the Workbench role/lease/checkpoint/artifact/accept path and recover its position from `context-bundle` after a lease-loss/requeue transition. It does **not** yet route the worker task through the in-memory Broker gateway (`task.describe` / `task.checkpoint.append` / per-agent pipe authorization); that Broker-mediated native harness step remains open in `g-task-continuity`.
