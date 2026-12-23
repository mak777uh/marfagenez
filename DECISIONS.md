# Реестр решений

## DEC-0001 — Windows 11 x64 only
- Статус: принято владельцем 2026-12-23.
- Решение: новая система строится и проверяется только на Windows 11 x64; WSL и второй OS target исключены.
- Стек: PowerShell 7, C#/.NET 10 LTS, CPython 3.14, Lean 4 + mathlib, SQLite + CAS на локальном NTFS.
- Основание и тестируемые последствия: `ADR/0001-platform.md`.

## DEC-0002 — неизменяемый архив
- Статус: принято владельцем ранее, реализуется этим базовым commit.
- Точный snapshot прежнего root tree размещён как `marfagenez1/` без модификации tree.
- Его SHA проверяется каждый раз в `run.ps1 verify`; старые workflow и runtime не активны в новом корне.

## DEC-0003 — Native harnesses as agent runtimes
- **Decision:** agents execute inside their own native harnesses; Marfagenez does not build a universal inner agent loop.
- **Owner control plane:** task lifecycle, permissions, budgets, workspace, artifacts, provenance and evaluation remain in Marfagenez.
- **Adapters:** ACP v1 where supported; otherwise vendor-native SDK/app-server/API/CLI.
- **Status:** accepted 2026-12-23. H0 local-only installation-discovery utility is implemented and CI-tested; the documentation-backed candidate registry/schema and fail-closed validation are implemented. Actual inventory on the target Windows 11 host and version/protocol/capability conformance remain pending. A mock-tested ACP v1 process transport and a Windows Job Object lifecycle prototype exist (bidirectional messages, fail-closed permissions, cancellation, bounded requests and descendant cleanup), but no installed harness is connected. The Job Object is assigned post-start and is not an H4 isolation boundary; creation-time assignment and independent Windows OS isolation remain pending. No adapter/profile is approved; H1 bake-off and H2–H6 implementation/conformance remain pending. See ADR/0002-native-agent-harnesses.md and spec/HARNESS-CONTRACT.md.


## DEC-0004 — Optional external code-intelligence providers (superseded)
- **Status:** superseded by DEC-0005 / ADR-0004 as the target architecture. Retained as an audit of disposable external-provider behavior and MCP tool restrictions.
- Codebase Memory MCP v0.13.0 and Serena remain external comparators only; neither is a required runtime dependency. The old v0.13.0 broker allowlist remains useful only for an isolated benchmark.

## DEC-0005 — First-party Code Intelligence Engine
- **Статус:** принято владельцем 2026-12-23; OWN-0 donor audit, OWN-1a snapshot inventory, OWN-1b transactional SQLite v3 store, OWN-1c Roslyn C# declarations/calls/references and read-only CLI (`inventory/index/status/files/symbols/calls/references/coverage`), plus the fixed-workspace read-only MCP stdio server with workspace-bound SQLite query-only access, are implemented. Windows Server 2025 GitHub Actions run #246 passed 98 C# assertions, end-to-end CLI smoke and read-only MCP process smoke; archive-boundary and read-only status checks also pass. H0 local-only installation-discovery utility is implemented and CI-tested, including no-overwrite and UNC path denials. Actual Windows 11 x64 host validation, main-harness MCP registration, Windows ACL/worker-identity isolation, and the remaining parser/trace/impact features remain pending.
- **Решение:** Marfagenez owns the code-intelligence engine, normalized graph/index schema, source snapshot binding, provenance, CLI and brokered MCP interface. External repositories are component donors and disposable comparators only; no external provider is a required runtime dependency.
- **Implementation:** C#/.NET 10 owns the control plane, CLI/MCP broker and provenance; SQLite code index on local NTFS. Select C# vs a vendored Rust extraction/graph worker only after the CodeGraph-Rust-vs-C# same-task benchmark. Keep the Marfagenez-facing schema and lifecycle authoritative.
- **Reuse policy:** copy only pinned, license-compatible components after per-file license and notice review; retain attribution and modification records. No GPL/AGPL/PolyForm Noncommercial/unknown-license code in the default core. Prefer clean-room reimplementation for small ideas. Do not copy entire apps or inherit their runtimes/installers.
- **Agent access:** main native harness receives stable read-only CLI/MCP tools through the Marfagenez broker. Index build/rebuild and admin remain kernel-authorized.
- **Evidence boundary:** graph outputs are derived hints bound to source snapshot, engine build, parser coverage and index generation; missing/ambiguous edges are UNKNOWN; exact source/compiler/Lean validation remains authoritative.
- **See:** `spec/OWNED-CODE-INTELLIGENCE.md`, `ADR/0004-owned-code-intelligence.md`.
