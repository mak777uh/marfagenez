# Baseline

Статус: не снят. Значения целевой Windows 11 машины нельзя считать измеренными по факту наличия этого файла.

P0 должен зафиксировать harness inventory: product/version/build, binary hash, adapter/transport version, profile/config/plugin/skill digests, session persistence/resume/cancel, event coverage, permission mode, sandbox tier, credential location (без значений секретов) and child-process behavior. Harness installation alone does not count as validation.

P0 должен зафиксировать: Windows edition/build, x64, PowerShell version, .NET SDK/runtime, CPython version, Lean/Mathlib toolchain, SQLite provider/version/compile options, NTFS volume identity/free space, locale, path-length settings, CPU/RAM/VRAM, idle and loaded process counts.

Отдельные workload: один task, 1 000 tasks, 10 workers, 100 000 audit events, repeated crash/restart, deterministic replay, local CAS write/read, backup/restore. Измерять wall-time, p50/p95, CPU, peak RAM/VRAM, disk growth и recovery time.

GPU baseline: модель устройства, версия NVIDIA driver, CUDA runtime, доступная VRAM, краткий smoke-test только для профиля, который реально нужен. Не делать CUDA/PyTorch обязательным условием запуска ядра; на RTX 3070 Laptop с 8 GB VRAM scheduler должен считать VRAM ограниченным общим ресурсом.

Пока нет результата с реальной Windows 11 машины и воспроизводимого GitHub Actions run, environment acceptance остаётся UNKNOWN.

## Owned code-intelligence baseline (not implemented / no donor source imported)

OWN-0 desk inventory is recorded in `audits/2026-12-23-code-intelligence-donor-audit.md`; exact repository commits and top-level license evidence are in `third_party/COMPONENT-LEDGER.json`. CodeGraph-Rust is the first engine donor candidate for a same-task benchmark, Codebase Memory MCP is the independent pipeline/coverage/doc-link donor, Tree-sitter is the generic parser candidate, and SCIP is the optional compiler-index interchange format. SpannerCG and Colby CodeGraph are one lineage, not independent graph engines. The donor ledger currently has zero imports.

Before any source intake, record per-file SPDX/copyright, generated grammar provenance, exact source SHA-256, transitive build/runtime licenses, notices, modifications, and the fixture that justifies the component. Before engine promotion, measure Windows 11 behavior, workspace/reparse-point containment, ACL, process cleanup, crash/rebuild, parser coverage, incremental freshness and disk/RAM/CPU. Do not copy whole apps, installers, MCP servers, vector model downloaders or updater code.

Frozen benchmark metrics: symbol/reference precision and recall; call/import accuracy; critical-impact recall and false negatives; trace/path accuracy; locator fidelity; coverage/freshness; p50/p95 query and refresh latency; CPU/RAM/disk; token/tool-call cost; task rework and end-to-end correctness; unauthorized path/tool denials and unexpected egress. Compare against source search + exact reads and donor comparators only in disposable workspaces.

The owned engine is not required for startup, scientific work or Lean validation. Missing/stale graph means source-only fallback; Lean proof validity remains a pinned compiler replay.


### OWN-1a snapshot inventory baseline

The first-party Windows snapshot inventory, transactional SQLite generation store and operator CLI (`code inventory/index/status/files`) and bounded read-only path/language search are implemented in source. The Windows native contract CI invokes the self-contained .NET 10 test executable, snapshot inventory and CLI index/status smoke tests; the exact current run is pending. Tests include symlink/hard-link path boundaries, workspace-bound snapshots, WAL, rollback after a planted SQLite trigger and index-root separation. Hosted-runner success will still not establish actual Windows 11 host acceptance. Parser graph, semantic resolver, MCP broker and main-harness integration remain unimplemented.
