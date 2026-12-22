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
- **Status:** accepted 2026-12-23; implementation pending H0–H6. See ADR/0002-native-agent-harnesses.md and spec/HARNESS-CONTRACT.md.


## DEC-0004 — Optional external code-intelligence providers
- **Decision:** introduce a provider-neutral, optional CodeIntelligenceProvider boundary. Codebase Memory MCP is the first isolated Windows PoC candidate; Serena is an optional read-only LSP companion (especially Lean 4 / PowerShell).
- **Not adopted yet:** neither provider is a required runtime dependency; no provider index is scientific or transactional source of truth.
- **Controls:** separate rebuildable index root on local NTFS; exact source/index provenance; read-only task-scoped broker; v0.13.0 exact tool allowlist pinned in providers/codebase-memory-mcp.v0.13.0.profile.json; list_projects denied because it has no project filter; provider admin/mutation tools blocked; no direct access to authoritative SQLite/CAS, marfagenez1/, credentials or holdout.
- **Promotion:** only after CI1 Windows host/security tests and CI2 same-task accuracy/cost benchmark; then CI3 optional default-off integration. Defender is never disabled or broadly excluded.
- **Status:** accepted evaluation policy 2026-12-23; implementation/adoption pending. See ADR-0003 and spec/CODE-INTELLIGENCE-CONTRACT.md.
