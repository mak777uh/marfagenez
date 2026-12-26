# Marfagenez — Windows-native research system

**Marfagenez** — внешний research control plane для долгой научной и инженерной работы агентов. Он не заменяет harness, внутри которого работает агент, и не пытается переписать его внутренний цикл. Он хранит и связывает то, что не должно зависеть от памяти модели: цель, роли и задачи, код-карту, контекст, артефакты, происхождение экспериментов, аудит и графы знаний.

Активная система находится в корне репозитория (`src/`, `spec/`, `scripts/`, `run.ps1`). Весь прежний tracked tree сохранён без переписывания в [`marfagenez1/`](marfagenez1/) как исторический snapshot. [`recovered-historical-intake/`](recovered-historical-intake/) — preservation quarantine, а не активный execution root.

## Как устроен контур

- **Платформа:** только Windows 11 x64 + PowerShell 7. WSL2, Linux VM и Docker Desktop с Linux-контейнерами не входят в контур. Единственный управляющий entrypoint — `pwsh ./run.ps1`.
- **Ядро:** C#/.NET 10 LTS, SQLite и CAS на локальном NTFS. Ядро — внешний research control plane, а не agent runtime.
- **Агенты:** выполняются в собственных native harnesses; Marfagenez использует тонкие adapters, task-scoped capabilities и независимую проверку. Сейчас active phase — одна DSH-сессия Main; роли предоставляются кабинетами и `mzf` CLI/MCP. Внешние harnesses и субагенты подключаются позже.
- **Наука:** научные workers — CPython 3.14; формальный слой — Lean 4 + mathlib; GPU-библиотеки — только необязательный профиль под конкретную задачу.
- **Графы:** MathGraph и Scientific/Publication–Evidence Graph проектируются с первых принципов. `spec/MATHGRAPH-V0.md` и `spec/PUBLICATION-EVIDENCE-GRAPH-V0.md` — ранние проекты, не замороженный канон; старые графы не переносятся как есть ([DEC-0019](DECISIONS.md), [DEC-0020](DECISIONS.md)).
- **Научная цель L1–L4 не меняется.** Практическая полезность, математическая корректность и эмпирическое подтверждение остаются разными классами утверждений.

## Быстрый старт

```powershell
pwsh ./run.ps1 verify
pwsh ./run.ps1 doctor
pwsh ./run.ps1 mzf status
```

Начните с [AGENTS.md](AGENTS.md), [KERNEL.md](KERNEL.md), [DECISIONS.md](DECISIONS.md) и [GOAL-QUEUE.md](GOAL-QUEUE.md). [ARCHITECTURE-PLAN.md](ARCHITECTURE-PLAN.md) оставлен как исторический план; текущая очередь и решения — в `GOAL-QUEUE.md` и `DECISIONS.md`.

## Основные команды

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

Мутации требуют явного actor: `--cabinet CABINET` (роль кабинета) либо `--system` / `MZF_ACTOR=system` для bootstrap/операторских вызовов. `mzf mcp` предоставляет read-only tools (capabilities, bootstrap, context-bundle, goal list, work list, msg inbox, artifact list, event verify) и mutating tools для bound-cabinet (work claim/heartbeat/finish, msg send/ack, artifact put, checkpoint add).

## Что уже работает

- Workbench: goals, decisions, project goal, кабинеты/роли, WorkItems и attempts, mailbox, checkpoints, events с hash-chain; SQLite + CAS; backup/restore и artifact audit.
- Context: `mzf context-bundle` и `mzf map-digest` с code-map digest и freshness-эвристикой; явный cursor событий.
- Code Intelligence: собственный C#/.NET 10 + SQLite индекс и CLI/MCP (см. ниже).
- Аудит: Audit Ledger с markdown-блоками, disposition history и покрытием.
- Лаборатория: `mzf experiment run` v0 — реальный процесс, timeout, stdout/stderr в CAS и `run_manifest`.
- Графы: схема и CLI-заготовки для math/literature; наполнения пока нет — сначала дизайн V1.

Актуальная проверка на 2026-12-25: **393 PASS** (289 Workbench + 60 role + 85 stress) плюс 238 broker assertions, 15 MCP gateway assertions и 111 ACP transport assertions — всё входит в `run.ps1 verify` → exit 0; G1-MVP проверен на реальном Lean 4.35.0 (`scripts/verify-proof-checker.ps1`), включая artifact-bound acceptance, approved FormalizationRecord и waiver authority с revoke; **все 7 declarations из Mathlib pilot `CheckAxioms.lean` — PASS** (2 modules `ChannelExponents` и `BirthDeath`, real build + #print axioms + leanchecker, optional smoke [отчёт](reports/2026-12-25-mathlib-proof-smoke.md)); default checker timeout 600s; `math proof replay-artifact` перезагружает CAS artifact и заново прогоняет Lean/leanchecker (negative cases: missing artifact/wrong project rejected); CI job'ы `lean-proof-export` → artifact upload → `lean-proof-replay` на свежем runner **прошли live в GitHub Actions** (run 51774320659 и 51780450475 на текущем HEAD, все три job'а success); `event rebuild --to` восстанавливает Graph V1 таблицы из row-events **и object_link-строки для V1 endpoints (с пересозданием их object_registry)**, сверяет их digest и fail-closed отклоняет non-empty target/битый source chain до создания target; `event validate` проверяет envelopes graph.v1.row/object.link.added; schema v8/v10/v13/v16→v18 migration fixtures проверяются в Workbench tests; ContextBundle включает decisions, submitted work, accepted results, catch-up `events_since` и запрос отдельной секции `--section`; offline fixtures есть для всех четырёх провайдеров; `--store-raw` требует зарегистрированный `sci_rights_record_v1` (`sci rights add/show/list`); `sci passage verify --source-file --rights-record` проверяет локальное совпадение цитаты с источником; live-smoke всех четырёх адаптеров — PASS ([отчёт](reports/2026-12-25-provider-live-smoke.md)); Workbench task-continuity process-restart smoke — PASS ([отчёт](reports/2026-12-25-task-continuity-smoke.md)). Подробности — в [reports/2026-12-25-wave0-validation.md](reports/2026-12-25-wave0-validation.md), аудит-статус — в [audits/2026-12-25-normal-contour-audit-response.md](audits/2026-12-25-normal-contour-audit-response.md), план развития — в [spec/AGENT-FIRST-CONTINUITY-RELIABILITY-PLAN.md](spec/AGENT-FIRST-CONTINUITY-RELIABILITY-PLAN.md).

## Документы и карта решений

| Тема | Документы |
|---|---|
| Старт и правила | [AGENTS.md](AGENTS.md), [KERNEL.md](KERNEL.md), [DECISIONS.md](DECISIONS.md), [GOAL-QUEUE.md](GOAL-QUEUE.md) (генерируемая очередь), [NORMAL-CONTOUR-PLAN.md](spec/NORMAL-CONTOUR-PLAN.md) (нарративный план) |
| Workbench и контракты | [spec/WORKBENCH-V0-CONTRACT.md](spec/WORKBENCH-V0-CONTRACT.md), [EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md](spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md), [TASK-CONTRACT.md](spec/TASK-CONTRACT.md), [TASK-JOURNAL-CONTRACT.md](spec/TASK-JOURNAL-CONTRACT.md) |
| Code Intelligence | [spec/CODE-INTELLIGENCE-CONTRACT.md](spec/CODE-INTELLIGENCE-CONTRACT.md), [spec/OWNED-CODE-INTELLIGENCE.md](spec/OWNED-CODE-INTELLIGENCE.md), [ADR/0004-owned-code-intelligence.md](ADR/0004-owned-code-intelligence.md) |
| Дизайн графов | [GRAPH-DESIGN-OPEN-QUESTIONS.md](spec/GRAPH-DESIGN-OPEN-QUESTIONS.md), [GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md](spec/GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md), [MATHGRAPH-V0.md](spec/MATHGRAPH-V0.md), [PUBLICATION-EVIDENCE-GRAPH-V0.md](spec/PUBLICATION-EVIDENCE-GRAPH-V0.md) |
| Внешний аудит Graph V1 + coherence | [audits/2026-12-25-graph-v1-coherence-audit-brief.md](audits/2026-12-25-graph-v1-coherence-audit-brief.md) |
| Проверка и отчёты | [reports/2026-12-25-wave0-validation.md](reports/2026-12-25-wave0-validation.md), [MAVI Round 041 diagnostic](reports/2026-12-26-mavi-round-041-strict-two-view-agreement-gate.md), [audits/2026-12-25-external-audit-normal-contour-006-intake.md](audits/2026-12-25-external-audit-normal-contour-006-intake.md), [AUDIT-POLICY.md](AUDIT-POLICY.md) |

## Code Intelligence

Marfagenez строит собственный Code Intelligence Engine на C#/.NET 10 + SQLite: граф, индекс, provenance, CLI и MCP-интерфейс. Codebase Memory MCP, SpannerCG, CodeGraph, Tree-sitter, SCIP и LSP-проекты рассматриваются как возможные доноры отдельных компонентов/форматов, а не обязательные runtime-зависимости; каждый заимствованный компонент проходит pinned-source, per-file license, attribution и Windows/accuracy/security gates.

CLI-команды `inventory`, `status`, `files`, `symbols`, `calls`, `references`, `coverage` — read-only. `index` — operator/kernel-only и пишет отдельный SQLite index. Например:

```powershell
pwsh ./run.ps1 code symbols --workspace <path> --contains CSharpIndexer --kind NamedType
pwsh ./run.ps1 code calls --workspace <path> --symbol Scan
pwsh ./run.ps1 code coverage --workspace <path>
```

`mzf code ...` — alias к тому же Code Intelligence. Read-only stdio MCP:

```powershell
pwsh ./run.ps1 code mcp --workspace <absolute-local-path>
```

Для `code mcp` нужен существующий индекс; отдельного index/rebuild MCP-tool нет. См. [spec/CODE-INTELLIGENCE-CONTRACT.md](spec/CODE-INTELLIGENCE-CONTRACT.md).

## Harness discovery (H0)

Первичная локальная инвентаризация установленных native harnesses — только чтение:

```powershell
pwsh -NoLogo -NoProfile -File ./scripts/inventory-native-harnesses.ps1
```

Команда проверяет известные алиасы в локальных фиксированных каталогах PATH и стандартные uninstall-записи HKLM/HKCU; записывает локальные пути, SHA-256 и доступные version metadata. Она не запускает harnesses, не вызывает `--version`, не читает их конфиги, credentials, сессии, plugins или skills, не выполняет Authenticode trust/revocation evaluation и не делает сетевых запросов. Имена и uninstall-записи — эвристика: `NOT_FOUND_BY_THIS_DISCOVERY` не доказывает отсутствие продукта. Отчёт может содержать локальные пути; не коммить его. Это только установка/discovery часть H0, не одобрение harness для автономной работы. Список кандидатов и статусы проверки — в [harness/registry.json](harness/registry.json); реестр проверяется `run.ps1 verify` и не допускает unattended approval до H0–H4.

## Legacy archive

[`marfagenez1/`](marfagenez1/) — read-only архив: не запускайте оттуда runtime, скрипты или workflow. Старые графы и статусы не являются каноном (DEC-0019); новые case cards и импорты должны ссылаться на архивные данные через SHA/provenance. [`recovered-historical-intake/`](recovered-historical-intake/) — preservation quarantine, не активный execution root.

## Локальные данные

Рабочая БД и CAS по умолчанию: `C:\MarfagenezData\workbench.db` и `C:\MarfagenezData\cas\` (DEC-0019). Старый каталог `%USERPROFILE%\.marfagenez` оставлен как исторический; его БД скопирована в новый путь. Переопределение: `MARFAGENEZ_HOME`, `MZF_HOME` или `--db`.

## Лицензия и ограничения использования

Код, контур и научные результаты Marfagenez распространяются на условиях **MIT + NO CLAUDE License (MITNC-1.0)** и дополнительного ограничения доступа из [NOTICE-ACCESS-RESTRICTIONS.md](NOTICE-ACCESS-RESTRICTIONS.md) — той же модели, что используется в проекте `mak777uh/herness`.

- [LICENSE](LICENSE) — текст MITNC-1.0 с сохранёнными copyright-уведомлениями и Section 2 / NO CLAUDE EXCLUSION;
- [NOTICE-ACCESS-RESTRICTIONS.md](NOTICE-ACCESS-RESTRICTIONS.md) — дополнительное ограничение, применяемое к коду, контуру, научным результатам, экспериментам, измерениям, отчётам, датасетам, весам, промптам и конфигурациям; оно не ослабляет MITNC-1.0 и следует за копиями/производными материалами (flow-down).

**Пояснение к разделу:** это краткое описание для людей, а не юридическая консультация. Юридически обязательные условия задаются файлами [`LICENSE`](LICENSE) и [`NOTICE-ACCESS-RESTRICTIONS.md`](NOTICE-ACCESS-RESTRICTIONS.md); применимое законодательство сохраняет силу. Ограничение действует, пока владелец явно не отменит или не уточнит его.












