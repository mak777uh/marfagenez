# Marfagenez — Windows-native research system

Активная система начинается в корне этого репозитория. Весь прежний tracked tree сохранён без переписывания в `marfagenez1/` как исторический snapshot.

Новая система проектируется и исполняется только на Windows 11 x64. WSL2, Linux VM и Docker Desktop с Linux-контейнерами не входят в этот контур. Единственный управляющий entrypoint — `pwsh ./run.ps1`. Управляющее ядро — C#/.NET 10 LTS и является внешним research control plane, а не agent runtime. Агенты выполняются внутри собственных native harnesses (начальные кандидаты: Codex, DeepSeek Harness, Antigravity CLI, Goose); Marfagenez использует тонкие adapters, task-scoped capabilities и независимую проверку. Научные workers — CPython 3.14; формальный слой — Lean 4 + mathlib; durable state — SQLite + CAS на локальном NTFS. GPU-библиотеки (PyTorch/CUDA/CuPy) — только необязательный профиль под конкретную задачу.

Начните с `AGENTS.md`, `KERNEL.md`, `ADR/0001-platform.md` и `ARCHITECTURE-PLAN.md`. Проверка репозитория: `pwsh ./run.ps1 verify`. Проверка готовности локальной среды: `pwsh ./run.ps1 doctor`. Code Intelligence CLI: `code inventory`, `code status`, `code files`, `code symbols`, `code calls`, `code references` and `code coverage` are read-only; `code index` is operator/kernel-only and writes the separate SQLite index. Examples: `pwsh ./run.ps1 code symbols --workspace <path> --contains CSharpIndexer --kind NamedType`, `pwsh ./run.ps1 code calls --workspace <path> --symbol Scan`, `pwsh ./run.ps1 code references --workspace <path> --symbol CSharpIndexer`, `pwsh ./run.ps1 code coverage --workspace <path>`. Read-only stdio MCP for native harnesses: `pwsh ./run.ps1 code mcp --workspace <absolute-local-path>` (requires an existing index; no index/rebuild tool is exposed).

Открытые вопросы по проектированию MathGraph и Scientific/Publication–Evidence Graph (все неясности, ссылки на контур и legacy-графы): [spec/GRAPH-DESIGN-OPEN-QUESTIONS.md](spec/GRAPH-DESIGN-OPEN-QUESTIONS.md).

`marfagenez1/` — read-only archive: не запускайте оттуда runtime, скрипты или workflow. Новые case cards и импорты должны ссылаться на архивные данные через SHA/provenance.

Первичная локальная инвентаризация установленных native harnesses (H0 discovery, только чтение):

```powershell
pwsh -NoLogo -NoProfile -File ./scripts/inventory-native-harnesses.ps1
```

Команда проверяет только известные алиасы в локальных фиксированных каталогах PATH и стандартные uninstall-записи HKLM/HKCU; записывает локальные пути, SHA-256 и доступные version metadata. Она не запускает harnesses, не вызывает `--version`, не читает их конфиги, credentials, сессии, plugins или skills, не выполняет Authenticode trust/revocation evaluation и не делает сетевых запросов. Имена и uninstall-записи — эвристика: `NOT_FOUND_BY_THIS_DISCOVERY` не доказывает отсутствие продукта. Отчёт может содержать локальные пути; не коммить его в репозиторий. Это только установка/discovery часть H0, не одобрение harness для автономной работы. Документированный список кандидатов и статусы проверки находятся в `harness/registry.json`; он намеренно не содержит установленных версий, локальных путей, профилей или секретов. Реестр проверяется `pwsh ./run.ps1 verify` и не допускает unattended approval до H0–H4.

Научная цель L1–L4 не меняется. Практическая полезность системы, математическая корректность и эмпирическое подтверждение остаются разными классами утверждений.

Marfagenez строит собственный Code Intelligence Engine на C#/.NET 10 + SQLite: собственные граф, индекс, provenance, CLI и brokered MCP-интерфейс для native harnesses. Codebase Memory MCP, SpannerCG, CodeGraph, Tree-sitter, SCIP и LSP-проекты — возможные доноры отдельных компонентов/форматов, а не обязательные runtime-зависимости. Каждый заимствованный компонент проходит pinned-source, per-file license, attribution и Windows/accuracy/security gates. См. spec/OWNED-CODE-INTELLIGENCE.md и ADR/0004-owned-code-intelligence.md.

## Лицензия и ограничения использования

Код, контур и научные результаты Marfagenez распространяются на условиях **MIT + NO CLAUDE License (MITNC-1.0)** и дополнительного ограничения доступа из [NOTICE-ACCESS-RESTRICTIONS.md](NOTICE-ACCESS-RESTRICTIONS.md) — той же модели, что используется в проекте `mak777uh/herness`.

- [LICENSE](LICENSE) — текст MITNC-1.0 с сохранёнными copyright-уведомлениями и Section 2 / NO CLAUDE EXCLUSION;
- [NOTICE-ACCESS-RESTRICTIONS.md](NOTICE-ACCESS-RESTRICTIONS.md) — дополнительное ограничение, применяемое к коду, контуру, научным результатам, экспериментам, измерениям, отчётам, датасетам, весам, промптам и конфигурациям; оно не ослабляет MITNC-1.0 и следует за копиями/производными материалами (flow-down).

Ограничение действует до официальной отмены или уточнения владельцем проекта. Это не юридическая консультация; применяются также нормы применимого права.

## Локальные данные

Рабочая БД и CAS по умолчанию: `C:\MarfagenezData\workbench.db` и `C:\MarfagenezData\cas\` (решение владельца 2026-12-25, DEC-0019). Старый каталог `%USERPROFILE%\.marfagenez` оставлен как исторический; его БД скопирована в новый путь. Переопределение: `MARFAGENEZ_HOME`, `MZF_HOME` или `--db`.

## Основные команды контура

```powershell
pwsh ./run.ps1 verify
pwsh ./run.ps1 mzf status
pwsh ./run.ps1 mzf context-bundle --cabinet CABINET
pwsh ./run.ps1 mzf backup <out-dir>
pwsh ./run.ps1 mzf restore <backup-dir> --to <target-dir>
pwsh ./run.ps1 mzf artifact audit
pwsh ./run.ps1 mzf code inventory --workspace <absolute-local-path>
pwsh ./run.ps1 mzf map-digest --workspace <absolute-local-path>
pwsh ./run.ps1 mzf experiment run <plan-id> --command <executable> --args-json '["--flag","value"]'
pwsh ./run.ps1 mzf mcp --cabinet CABINET
```

Мутации требуют явного actor: `--cabinet CABINET` (роль кабинета) либо `--system` / `MZF_ACTOR=system` для bootstrap/операторских вызовов. `mzf mcp` покрывает read-only tools (capabilities/bootstrap/context-bundle/goal list/work list/msg inbox/artifact list/event verify) и mutating tools для bound-cabinet (work claim/heartbeat/finish, msg send/ack, artifact put, checkpoint add).
