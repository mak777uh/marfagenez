# Baseline

Статус: не снят. Значения целевой Windows 11 машины нельзя считать измеренными по факту наличия этого файла.

P0 должен зафиксировать harness inventory: product/version/build, binary hash, adapter/transport version, profile/config/plugin/skill digests, session persistence/resume/cancel, event coverage, permission mode, sandbox tier, credential location (без значений секретов) and child-process behavior. Harness installation alone does not count as validation.

P0 должен зафиксировать: Windows edition/build, x64, PowerShell version, .NET SDK/runtime, CPython version, Lean/Mathlib toolchain, SQLite provider/version/compile options, NTFS volume identity/free space, locale, path-length settings, CPU/RAM/VRAM, idle and loaded process counts.

Отдельные workload: один task, 1 000 tasks, 10 workers, 100 000 audit events, repeated crash/restart, deterministic replay, local CAS write/read, backup/restore. Измерять wall-time, p50/p95, CPU, peak RAM/VRAM, disk growth и recovery time.

GPU baseline: модель устройства, версия NVIDIA driver, CUDA runtime, доступная VRAM, краткий smoke-test только для профиля, который реально нужен. Не делать CUDA/PyTorch обязательным условием запуска ядра; на RTX 3070 Laptop с 8 GB VRAM scheduler должен считать VRAM ограниченным общим ресурсом.

Пока нет результата с реальной Windows 11 машины и воспроизводимого GitHub Actions run, environment acceptance остаётся UNKNOWN.

## Code-intelligence baseline (not installed / not accepted)

Initial desk inventory is recorded in audits/2026-12-23-code-intelligence-provider-audit.md. Codebase Memory MCP v0.13.0 is the first Windows PoC candidate and its exact release/profile is pinned in providers/codebase-memory-mcp.v0.13.0.profile.json; Serena is an optional LSP companion. Target-host status remains UNKNOWN until a real Windows 11 x64 run. The profile explicitly denies list_projects because that upstream tool is not repository-scoped.

Before promotion, record: product/version/license, exact binary SHA-256 and locally verified signature/provenance, Defender result, source commit and dirty-tree manifest, index generation, language/parser/semantic coverage, excluded paths, provider egress, index-root location/size, refresh behavior, process cleanup, ACL and symlink tests. Keep upstream ZIP/bundle/checksum/SBOM digest metadata distinct from local cryptographic verification.

Frozen benchmark metrics: symbol/reference precision and recall; call/import accuracy; critical-impact recall and false negatives; trace/path accuracy; locator fidelity; index coverage/freshness; p50/p95 query and refresh latency; CPU/RAM/disk; tool calls/tokens/rework; unauthorized path/tool denials and unexpected egress. Compare against source search + exact reads, and Serena/native LSP where applicable.

No provider is required for startup, P0–P7, scientific work or Lean validation. Provider absent/stale means source-only fallback, not blocked progress.
