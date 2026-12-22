# Marfagenez — Windows-native research system

Активная система начинается в корне этого репозитория. Весь прежний tracked tree сохранён без переписывания в `marfagenez1/` как исторический snapshot.

Новая система проектируется и исполняется только на Windows 11 x64. WSL2, Linux VM и Docker Desktop с Linux-контейнерами не входят в этот контур. Единственный управляющий entrypoint — `pwsh ./run.ps1`. Управляющее ядро — C#/.NET 10 LTS и является внешним research control plane, а не agent runtime. Агенты выполняются внутри собственных native harnesses (начальные кандидаты: Codex, DeepSeek Harness, Antigravity CLI, Goose); Marfagenez использует тонкие adapters, task-scoped capabilities и независимую проверку. Научные workers — CPython 3.14; формальный слой — Lean 4 + mathlib; durable state — SQLite + CAS на локальном NTFS. GPU-библиотеки (PyTorch/CUDA/CuPy) — только необязательный профиль под конкретную задачу.

Начните с `AGENTS.md`, `KERNEL.md`, `ADR/0001-platform.md` и `ARCHITECTURE-PLAN.md`. Проверка репозитория: `pwsh ./run.ps1 verify`. Проверка готовности локальной среды: `pwsh ./run.ps1 doctor`.

`marfagenez1/` — read-only archive: не запускайте оттуда runtime, скрипты или workflow. Новые case cards и импорты должны ссылаться на архивные данные через SHA/provenance.

Научная цель L1–L4 не меняется. Практическая полезность системы, математическая корректность и эмпирическое подтверждение остаются разными классами утверждений.

Для навигации по будущему codebase рассматривается отдельный опциональный слой: Codebase Memory MCP как первый локальный code-graph PoC и Serena как LSP-компаньон для Lean/PowerShell. Ни один из них не является обязательной runtime-зависимостью или научным source of truth; принятие возможно только после Windows 11, security и same-task accuracy gates. См. spec/CODE-INTELLIGENCE-CONTRACT.md и ADR/0003-code-intelligence-providers.md.