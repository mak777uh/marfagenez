# Local Windows 11 rehearsal — 2026-12-26

Host: Windows 11 x64 (`C:\Users\Admin\source\repos\marfagenez`). This is the local target-machine rehearsal required by the independent audit, separate from GitHub Windows Server 2025 CI.

## Environment preflight

`pwsh ./run.ps1 doctor` — **exit 0**:

- Windows 11 x64 PASS;
- .NET 10 SDK PASS;
- local data root `C:\MarfagenezData` exists, NTFS, writable, 20.07 GiB free PASS;
- pinned Lean `4.35.0` toolchain present in elan PASS;
- CPython 3.14 warning: the `python` command on this host is the Windows Store stub and does not report Python 3.14. No active Python worker requires it yet; install CPython 3.14 x64 before the first Python-worker task (audit Q3).

## Local verification runs

| Check | Result | Evidence |
|---|---|---|
| `pwsh ./run.ps1 doctor` | PASS (exit 0) | environment preflight above |
| `pwsh ./run.ps1 verify` | PASS (exit 0) | 289 Workbench + 60 role + 85 stress = 434 PASS; 238 broker + 15 MCP + 111 ACP assertions PASS; graph pilot/import/replay; manifest gate; drift checks |
| `pwsh ./run.ps1 verify-full` | PASS (exit 0) | fast verify + real Lean def11 export/replay + Mathlib pilot smoke (F-018, F-013, BirthDeath, F-018-refute, F-013-refute, BirthDeath-median, BirthDeath-pstar) |
| `scripts/smoke-role-matrix.ps1` | PASS | 37 role-matrix checks |
| `scripts/smoke-role-e2e.ps1` | PASS | 68 all-role end-to-end checks |
| `scripts/smoke-task-continuity.ps1` | PASS | restart-visible state; lease expiry → stale → requeue → second attempt → submitted/accepted typed artifact |
| `evals/cold-start-recovery.ps1` | PASS | 6/6 checks; fresh temp DB + fresh CLI process; code_map_digest explicitly omitted |

## Audit fixes validated locally

- `run.ps1 code mcp` now builds once, then invokes the built executable directly without capturing stdout/stderr. The updated code-intelligence engine smoke sends `initialize` while stdin remains open, receives the first JSON-RPC line before closing stdin, then checks the full read-only protocol. PASS.
- `verify-environment-manifest.ps1` no longer accepts the literal word `later`: it validates the confirmed CI run fields, requires the snapshot commit to be an ancestor of HEAD, requires local rehearsal to be non-pending, and reports explicitly when HEAD is ahead of the confirmed CI snapshot.
- Manifest CI snapshot is `efd108fa1a8845a6a485e9d3e277946737cbe094` / run `51908413213` (confirmed by the audit's GitHub evidence). Commits after that snapshot are locally verified and require a fresh CI run after push.
- `.gitattributes` now pins LF line endings for active `/evals/**`, `/pilots/**`, and `/science/**` bytes, in addition to the existing `/evals/code-intelligence/**` rule. Archive `marfagenez1/` is untouched.
- `verify-full` parents check `$?` immediately after child script invocation instead of a possibly stale `$LASTEXITCODE`; child proof/replay/mathlib scripts have explicit `exit 0` on success.
- `windows-full-verify.yml` is honestly named manual/weekly (weekly cron), not nightly.
- `doctor` now checks local NTFS data-root existence/writability/free space and installed pinned Lean toolchain; CPython 3.14 absence is a WARN until a Python worker exists.

## Known scope boundaries after this rehearsal

- Live GitHub Actions for the final audit-fix commit has not been observed at the time of this local run; the confirmed CI snapshot is `efd108fa`/run `51908413213`.
- CPython 3.14 is not active on this host; no active Python worker exists yet.
- Graph V1 minimal DoD and first scientific goals are now queued in the main DB (`g-sci-graph-dod` first); no scientific claim was accepted in this rehearsal.

Final re-run after all audit-fix edits: pwsh ./run.ps1 verify-full exited **0** (fast verify + real Lean export/replay + all seven Mathlib pilot targets). Disposable fixture-DB projection checks passed inside fast verify.


