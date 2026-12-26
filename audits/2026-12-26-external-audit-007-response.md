# Response to independent audit 007 — 2026-12-26

Reference point: `master` commit `efd108fa1a8845a6a485e9d3e277946737cbe094`, CI run `51908413213`. This response records only work performed and observed in this session; later commits require a fresh CI run.

## P0 findings

### P0-1 — live `run.ps1 code mcp` buffering — FIXED

`run.ps1 code` no longer calls `dotnet run` and buffers its output. It builds once (build output captured and surfaced only on failure) and invokes the built `Marfagenez.CodeIntelligence.exe` directly so stdin/stdout JSON-RPC are unbuffered.

`scripts/verify-code-intelligence-engine.ps1` was strengthened: it sends `initialize`, waits up to 15 seconds for the first JSON-RPC response **while stdin remains open**, and only then sends the remaining requests and closes stdin. The smoke passes in local fast verify.

### P0-2 — manifest gate accepted literal wording instead of semantics — FIXED

`environment-manifest.json` now records the confirmed CI snapshot `efd108fa...` / run `51908413213` (verified 2026-12-26) and local Windows 11 rehearsal status. `scripts/verify-environment-manifest.ps1` now checks:

- success conclusion, positive run id, 40-hex snapshot commit, verified date;
- snapshot commit is an ancestor of `HEAD` (`git merge-base --is-ancestor`);
- local rehearsal is not pending (unless an explicit diagnostic switch is used);
- emits an honest PASS saying either the snapshot matches HEAD, or HEAD is ahead and requires fresh CI/local verification.

It no longer tests the note for the literal word `later`.

### P0-3 — empty goal queue — FIXED in main DB

Before mutation, main DB was backed up to `C:/MarfagenezData/backups/20261226-before-science-goals` (schema 19, 0 artifacts). Four open goals with DoD, acceptance and result-ref policy were added in `source`:

1. `g-sci-graph-dod` — freeze minimal Graph V1 scientific DoD (priority 10, first `goal next`);
2. `g-sci-mathgraph-migrate` — MathGraph V1 migration pilot, 20 archived claims with provenance and malformed-locator UNKNOWN negative control (depends on 1);
3. `g-sci-stance-rights` — rights-bound passage/stance pilot with fresh-review and stale-propagation negative requirements (depends on 1);
4. `g-eval-coding-continuity` — scored coding-continuity benchmark per unchanged preregistration.

`GOAL-QUEUE.md` and `SYSTEM-BRIEF.md` regenerated. Health is `warn` by design because goals 2 and 3 honestly report unmet dependency on goal 1; no artifacts or CAS entries were lost.

### P0-4 — local Windows 11 rehearsal — DONE

Report: `reports/2026-12-26-local-win11-rehearsal.md`.

Observed locally: `doctor` (exit 0; Windows 11 x64, .NET 10, NTFS data root writable, 20.07 GiB free, pinned Lean 4.35.0 installed; CPython 3.14 is a WARN because no Python worker exists yet), `verify` exit 0 (275+60+85=420 PASS; 238 broker + 15 MCP + 111 ACP), `verify-full` exit 0 with real Lean export/replay and all 7 Mathlib pilot targets, role-matrix 37 PASS, role-E2E 68 PASS, task-continuity PASS, cold-start-recovery 6/6 PASS.

### P0-5 — EOL/binary drift of active data — FIXED

Probe showed active `/science/**`, `/pilots/**`, and general `/evals/**` files were un-attributed and checked out CRLF under Windows `autocrlf`. `.gitattributes` now pins `/evals/**`, `/pilots/**`, `/science/**` to `text eol=lf`; the historical archive path is not included. The active fixture tree remains unchanged byte-wise in the index.

## P1/P2 disposition

- CI projection check: added disposable fixture-DB GOAL-QUEUE/SYSTEM-BRIEF export + drift checks to `verify-workbench.ps1`, so CI exercises projection semantics even without `C:\MarfagenezData`. Owner DB checks remain local and passed.
- `$LASTEXITCODE` handling: `verify-full` now checks `$?` immediately after each child script; proof/replay/mathlib scripts end with explicit `exit 0` on success.
- Workflow naming: `windows-full-verify.yml` renamed to manual/weekly (cron is weekly, not nightly). Remote elan installer is still fetched at job runtime; hash-pinning the installer itself remains open.
- Doctor: added data-root existence, NTFS, write-probe, free-space checks and elan toolchain presence; CPython 3.14 absence is now an explicit WARN until a Python worker exists; `doctor` ends with explicit exit 0.
- `WindowsJob.cs` source-link into Workbench and large monolith source files remain deferred design debt, not blockers.
- Duplicate required-file literal in `run.ps1` remains a low-priority cleanup.
- `environment-manifest.json` older auxiliary fields (`target_machine_inventory`, harness registry) are not rewritten by this response; the authoritative CI/local validation fields are updated.

## Not claimed as completed

- Graph V1 minimal DoD, 20-claim migration, rights-verified stance pilot and coding benchmark are queued, not executed.
- Automatic proof/provider freshness invalidation beyond explicit `sci freshness refresh` remains deferred.
- Mutating MCP full claim/heartbeat/finish + restart under live DSH is not newly demonstrated by this session.
- CPython 3.14 is not installed/active on this host; the doctor reports a warning.
- Live GitHub Actions for the commit containing this response has not been observed at write time.

## Final local evidence after all audit-fix edits

- un.ps1 doctor exit 0 (CPython 3.14 explicit WARN).
- un.ps1 verify exit 0: 275 Workbench + 60 role + 85 stress = 420 PASS; 238 broker + 15 MCP + 111 ACP assertions PASS; disposable fixture-DB GOAL-QUEUE/SYSTEM-BRIEF projection checks PASS; live interactive MCP initialize-before-stdin-close PASS; GOAL-QUEUE/SYSTEM-BRIEF owner drift PASS.
- un.ps1 verify-full exit 0: fast verify + real Lean artifact replay + Mathlib F-018/F-013/BirthDeath/refutes/median/p-star PASS.

