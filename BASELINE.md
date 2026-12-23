# Baseline

Статус: не снят. Значения целевой Windows 11 машины нельзя считать измеренными по факту наличия этого файла.

P0 должен зафиксировать harness inventory: product/version/build, binary hash, adapter/transport version, profile/config/plugin/skill digests, session persistence/resume/cancel, event coverage, permission mode, sandbox tier, credential location (без значений секретов) and child-process behavior. Harness installation alone does not count as validation.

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

The first-party Windows snapshot inventory, transactional SQLite v3 generation store, and Roslyn 5.13.0 C# extraction of declarations, same-project calls and references are implemented. Operator/read-only CLI commands are code inventory/index/status/files/symbols/calls/references/coverage. A Windows hosted-runner run passed 75 assertions plus end-to-end CLI smoke tests for index/status/files/symbols/calls/coverage/unchanged. This is a Windows Server 2025 runner result, not a local Windows 11 acceptance test.

Tests include symlink/hard-link and path boundaries; workspace-bound snapshot identities; UTF-8 BOM byte offsets; C# project isolation without MSBuild evaluation; conservative treatment of cross-project calls as unresolved without an evaluated project reference; SQLite WAL/integrity and planted-trigger rollback; v2-to-v3 migration; bounded file/symbol/relation queries; and absolute-path non-disclosure.

Roslyn 5.13.0 is bound to the reviewed MIT package; project configuration, project references, NuGet assets, source generators, conditional compilation symbols and target frameworks are not evaluated. Query results expose PROJECT_CONFIGURATION_NOT_EVALUATED and NOT_RECHECKED; these are material epistemic limits, not decorative metadata. The latest CI after simplifying the SQLitePCLRaw package graph remains pending. Real Windows 11 x64 host acceptance remains UNKNOWN.

Not yet implemented: read-only MCP transport and harness connection, capability/ACL provisioning, stale-index recheck, trace/impact analysis, SCIP import, PowerShell/Python semantic adapters, Lean language navigation and graph-to-science provenance. The source index remains a rebuildable projection, not the scientific source of truth.

The fixed-workspace read-only MCP stdio server is implemented in source. It uses SQLite read-only/query-only mode, verifies workspace identity, requires an active generation and exposes six bounded read-only tools. A Windows process-level stdio smoke test is wired into the CI gate; its exact current result remains pending. No MCP profile is connected to the selected main harness, and no ACL/process identity isolation has been validated yet.
