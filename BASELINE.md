# Baseline

> **Обновление 2026-12-25.** Активный `mzf`-контур проверен: 86 Workbench + 57 role + 61 stress = 204 PASS, `run.ps1 verify` exit 0; данные — `C:\MarfagenezData`; Lean 4.33.1/elan 4.5.0/Lake 5.0.0 установлены. Это baseline активного контура, а не полный замер Windows 11 target-host; Wave 0 и kill/restore/real runner ещё не закрыты.

Статус: не снят. Значения целевой Windows 11 машины нельзя считать измеренными по факту наличия этого файла.

P0 должен зафиксировать harness inventory: product/version/build, binary hash, adapter/transport version, profile/config/plugin/skill digests, session persistence/resume/cancel, event coverage, permission mode, sandbox tier, credential location (без значений секретов) and child-process behavior. Harness installation alone does not count as validation.

**H0 discovery utility:** `scripts/inventory-native-harnesses.ps1` provides read-only, local-only installation discovery for candidate native harnesses. The final current version at `b3bf370f89537c0e441b8c468885e1e66e4cebb8` passed Windows Server 2025 run [#255](https://github.com/mak777uh/marfagenez/actions/runs/51217843403) on the then-current master; the earlier code-bearing implementation run [#246](https://github.com/mak777uh/marfagenez/actions/runs/51217079551): the CI checked seven candidate IDs, uniqueness, no harness launch/config/credential/session/network/state changes, no credential-value fields, stdout+new-file report output, no-overwrite integrity and UNC rejection. The same run passed 98 C# code-intelligence assertions, CLI smoke and read-only MCP process smoke. This validates the discovery script and CI contract, not the software inventory of the target Windows 11 host. Actual local H0 discovery remains UNKNOWN until run on that host; the tool intentionally does not query product versions via `--version`, credentials, profiles, native session storage, transport or lifecycle.

P0 должен зафиксировать: Windows edition/build, x64, PowerShell version, .NET SDK/runtime, CPython version, Lean/Mathlib toolchain, SQLite provider/version/compile options, NTFS volume identity/free space, locale, path-length settings, CPU/RAM/VRAM, idle and loaded process counts.

Отдельные workload: один task, 1 000 tasks, 10 workers, 100 000 audit events, repeated crash/restart, deterministic replay, local CAS write/read, backup/restore. Измерять wall-time, p50/p95, CPU, peak RAM/VRAM, disk growth и recovery time.

GPU baseline: модель устройства, версия NVIDIA driver, CUDA runtime, доступная VRAM, краткий smoke-test только для профиля, который реально нужен. Не делать CUDA/PyTorch обязательным условием запуска ядра; на RTX 3070 Laptop с 8 GB VRAM scheduler должен считать VRAM ограниченным общим ресурсом.

Пока нет результата с реальной Windows 11 машины и воспроизводимого GitHub Actions run, environment acceptance остаётся UNKNOWN.

## Owned code-intelligence baseline (OWN-0/OWN-1; no donor source imported)

OWN-0 desk inventory is recorded in `audits/2026-12-23-code-intelligence-donor-audit.md`; exact repository commits and top-level license evidence are in `third_party/COMPONENT-LEDGER.json`. CodeGraph-Rust is the first engine donor candidate for a same-task benchmark, Codebase Memory MCP is the independent pipeline/coverage/doc-link donor, Tree-sitter is the generic parser candidate, and SCIP is the optional compiler-index interchange format. SpannerCG and Colby CodeGraph are one lineage, not independent graph engines. The donor ledger currently has zero imports.

Before any source intake, record per-file SPDX/copyright, generated grammar provenance, exact source SHA-256, transitive build/runtime licenses, notices, modifications, and the fixture that justifies the component. Before engine promotion, measure Windows 11 behavior, workspace/reparse-point containment, ACL, process cleanup, crash/rebuild, parser coverage, incremental freshness and disk/RAM/CPU. Do not copy whole apps, installers, MCP servers, vector model downloaders or updater code.

Frozen benchmark metrics: symbol/reference precision and recall; call/import accuracy; critical-impact recall and false negatives; trace/path accuracy; locator fidelity; coverage/freshness; p50/p95 query and refresh latency; CPU/RAM/disk; token/tool-call cost; task rework and end-to-end correctness; unauthorized path/tool denials and unexpected egress. Compare against source search + exact reads and donor comparators only in disposable workspaces.

The owned engine is not required for startup, scientific work or Lean validation. Missing/stale graph means source-only fallback; Lean proof validity remains a pinned compiler replay.


### OWN-1a/1b/1c code engine baseline

The first-party Windows snapshot inventory, transactional SQLite v3 generation store, and Roslyn 5.13.0 C# extraction of declarations, same-project calls and references are implemented. Operator/read-only CLI commands are code inventory/index/status/files/symbols/calls/references/coverage. The current owned engine passed 98 C# assertions plus end-to-end CLI smoke tests for inventory/index/status/files/symbols/calls/coverage/unchanged and the process-level read-only MCP stdio test on Windows Server 2025. The code-bearing engine verification is [Windows native contract #246](https://github.com/mak777uh/marfagenez/actions/runs/51217079551), commit `b3bf370f89537c0e441b8c468885e1e66e4cebb8`; the latest whole-repository verification is [run #255](https://github.com/mak777uh/marfagenez/actions/runs/51217843403), commit `1b008d96f1482101b40fa38fedaeb0b5682b3fce`; it additionally exercises the H0 inventory utility, local-file output, no-overwrite integrity and UNC rejection. The engine regressions verify that an index cannot be created inside the immutable archive and that `code status` does not change the SQLite main-file SHA-256. This is a Windows Server 2025 runner result, not a local Windows 11 acceptance test.

Tests include symlink/hard-link and path boundaries; workspace-bound snapshot identities; UTF-8 BOM byte offsets; C# project isolation without MSBuild evaluation; conservative treatment of cross-project calls as unresolved without an evaluated project reference; SQLite WAL/integrity and planted-trigger rollback; v2-to-v3 migration; bounded file/symbol/relation queries; and absolute-path non-disclosure.

Roslyn 5.13.0 is bound to the reviewed MIT package; project configuration, project references, NuGet assets, source generators, conditional compilation symbols and target frameworks are not evaluated. Query results expose PROJECT_CONFIGURATION_NOT_EVALUATED and NOT_RECHECKED; these are material epistemic limits, not decorative metadata. The latest exact CI after SQLitePCLRaw package alignment and read-only MCP process integration passed. Real Windows 11 x64 host acceptance remains UNKNOWN.

Implemented: read-only MCP stdio transport, fixed-workspace binding, process-level smoke test and bounded read-only tools. Still pending: main-harness profile/connection, capability and Windows ACL/worker-identity provisioning, stale-index recheck, trace/impact analysis, SCIP import, PowerShell/Python semantic adapters, Lean language navigation and graph-to-science provenance. The source index remains a rebuildable projection, not the scientific source of truth.

The fixed-workspace read-only MCP stdio server uses SQLite read-only/query-only mode, verifies workspace identity, requires an active generation and exposes six bounded read-only tools. The Windows process-level stdio smoke test passed in run #246 and was rerun by whole-repository verification #255, including rejection of the forbidden `code.index` tool and an unchanged SQLite main-file SHA-256. Archive index-root denial and read-only CLI `code status` are also covered. No MCP profile is connected to a selected main harness, and no ACL/process-identity isolation has been validated yet.


## Native harness registry baseline (H0 preparation)

`harness/registry.json` and its JSON Schema record the seven candidates from the dated harness ecosystem audit. The registry distinguishes documentation review from target-host verification, lifecycle conformance and isolation. Its verifier cross-checks the candidate set against the read-only H0 discovery contract and rejects any candidate marked installed, host-verified, isolated or approved. This is a candidate/evidence ledger, not a runtime profile registry; no adapter or harness profile is connected. Windows 11 local inventory and H1 remain pending.


## Native harness ACP v1 transport prototype

A first-party Windows-only ACP v1 stdio process transport now exists in \`src/Marfagenez.Harness.Acp/\`. Its child-process mock tests cover initialize/version negotiation (including unsupported major-version rejection), session creation, permission rejection, unsupported filesystem methods, event forwarding, thought-chunk redaction, cancellation with a pending permission request, request and permission-policy deadlines, capability-gated session load and process shutdown. The complete transport test is part of `pwsh ./run.ps1 verify`; the exact Windows Actions run for the commit is the evidence record. This is transport-level evidence only. No installed harness has been connected or tested; H0 target-host inventory, H1 bake-off, H2 broker, H3 full recovery and H4 Windows OS isolation remain UNKNOWN/PENDING. ACP does not sandbox agents, and the prototype must not be treated as an unattended execution boundary.


## Windows Job Object lifecycle prototype

The ACP process session now owns a dedicated unnamed Windows Job Object configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`. It is assigned immediately after process start; descendants created after assignment through the normal Windows process-creation path inherit job membership unless an outer job policy or alternate process-creation mechanism changes that behavior. A mock subprocess test spawns a child and verifies that closing the ACP session terminates it. This improves H3 lifecycle cleanup only: it does not constrain file/network/credential access and does not remove the pre-assignment launch window. Creation-time job-list assignment and H4 OS isolation remain pending. The exact Windows Actions run for this commit is the evidence record; Windows 11 host verification is still pending.
