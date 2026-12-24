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

## DEC-0006 — Trusted local track; H4/AppContainer is optional, not a gate
- **Статус:** принято владельцем 2026-12-24; записано Main 2026-12-24.
- **Решение:** научный контур строится для локальных доверенных harnesses. H4/AppContainer/Job/security leases не являются обязательным Infrastructure DoD и не блокируют P0/P1. PR #125/#120 и security-ветка заморожены; код не удаляется и может быть включён как отдельный optional hardened profile.
- **Граница:** trusted local harness ≠ безопасное исполнение произвольного недоверенного кода. Если появится недоверенный harness/код, нужен отдельный профиль с соответствующей изоляцией; это не текущий приоритет.
- **Что сохраняется:** integrity-меры (write-once CAS, hashes, run manifests, append-only events, backup/restore, trusted Goose probe) остаются частью научного контура.
- **Приоритет над:** `ARCHITECTURE-PLAN.md` §0.3 Infrastructure First/H4 gate и старыми `GOAL-QUEUE` пунктами про обязательный reviewer/security. Документы должны трактоваться с этой поправкой; история сохранена.

## DEC-0007 — First mathematical work is the new MathGraph migration
- **Статус:** принято владельцем 2026-12-24.
- **Решение:** первый математический пилот — перенести математический граф из read-only `marfagenez1/` и создать новый математический граф с нуля. EXP-003/EXP-004 (`CycleRecoveryBound`/conservation) не являются первым пилотом и остаются историческими моделями/возможными тестовыми фикстурами.
- **Следствие:** очередь G2.1a/G2.1b о EXP-003/EXP-004 помечается superseded; новый G2.0 — инвентаризация, схема, import pipeline, provenance, первый канонический MathObject/Lean. Старые статусы не наследуются; `migrate.py` не запускать как источник истины.
- **Порядок (DEC-0009):** математическая работа/наполнение начинается только после Gate P1-science — полного научного контура с рабочими местами и зафиксированных схем MathGraph + Literature/Publication Graph.
- **Открыто:** точная схема MathGraph, формат Publication/Evidence Graph, первый DoD — см. `audits/2026-12-24-audit-round-4-disposition.md`.

## DEC-0008 — Main autonomy and external owner audits
- **Статус:** принято владельцем 2026-12-24.
- **Решение:** Main самостоятельно ведёт научную работу, очередь, приоритеты и изменения контура. Обязательного внутреннего reviewer для Main нет. Владелец периодически проводит полный внешний аудит (код, решения, инструкции, научные результаты), присылает Main; Main разбирает и устраняет.
- **Вместо внутреннего reviewer:** decision log, `gate_changed` события в owner digest, planted-defect suite при изменении гейтов, обратимые изменения, периодический внешний аудит. Это прозрачность/tamper-evidence, не security-театр.

## DEC-0009 — Available harnesses and scientific-contour-first order
- **Статус:** уточнение владельца 2026-12-24.
- **Доступные harnesses:** DSH (Main), OpenCode, Kilo Code, Devin. **Goose и Codex у владельца отсутствуют** и не являются зависимостями/обязательными кандидатами; записи в `harness/registry.json` — исторический/документационный реестр, а не установка. Не требовать Goose-probe, Codex App Server или их следов в активном контуре.
- **Порядок:** сначала полностью закрыть научный контур с рабочими местами: Workbench core, кабинеты/роли/bootstrap, WorkItems/очередь, mailbox, CAS/артефакты/события, Audit Ledger/Decision Log, реальное подключение доступных harnesses и **зафиксированные схемы MathGraph и Literature/Publication Graph** (типы, связи, статусы, provenance, права/API). Только после этого — математическая работа/миграция старого графа.
- **Схемы графов — часть контура, а не математическая работа.** До старта математики должны быть определены и проверены: MathGraph v0, Publication/Literature Graph v0, Evidence Graph refs, Code Graph refs, команды/views, правила записи и инварианты. Наполнение MathGraph и публикационная работа начинаются после Gate P1-science.

## DEC-0010 — Universal harness connection, no hardcoded harness names
- **Статус:** принято владельцем 2026-12-24.
- **Решение:** Marfagenez разрабатывает **универсальный адаптерный слой** для любого harness. Названия DSH/OpenCode/Kilo/Devin — только текущие примеры окружения, не архитектурные зависимости. В ядре нет кода «под Goose», «под Codex» или «под конкретный harness».
- **Контракт:** harness profile/descriptor (какие транспорты доступны: MCP/CLI/ACP/API, model, workspace, event mapping, capability flags, version) + общий внешний контракт Workbench. Adapter — конфигурация/плагин, а не отдельная архитектура.
- **Следствие:** очередь и схемы не должны требовать конкретное имя harness. Достаточно: «как минимум два доступных harnesses проходят conformance через общий контракт». Текущие установленные примеры можно использовать для проверки, но заменить их другим harness должно быть возможно без изменения ядра.

## DEC-0011 — Audit policy: full independent review and question pool
- **Статус:** принято владельцем 2026-12-24; см. `AUDIT-POLICY.md`.
- **Решение:** каждый аудит по умолчанию включает полный независимый обзор всего плана, кода, инструкций, решений и научных результатов, а не только ответы на узкие вопросы. Аудитор обязан давать собственные замечания и предложения.
- **Подготовка:** Main перед любым аудитом анализирует весь свой план/код/результаты/роли и формирует пул вопросов — узких и широких, с вариантами и рекомендациями; файл вопросов/бриф лежит в `audits/` и доступен по GitHub.
- **Запрещено:** сводить аудит к списку мелких багов или задавать только узкие вопросы, упуская взгляд сверху.

## DEC-0012 — Every role sees the project goal and Main's goal queue read-only
- **Статус:** требование владельца 2026-12-24.
- **Решение:** главная цель проекта и открытая очередь целей Main доступны всем ролям как контекст. Роли не могут редактировать очередь; они могут предлагать изменения/новые цели сообщением или proposal. Только Main меняет очередь и приоритеты.
- **Реализация v0:** `mzf bootstrap --role ...` возвращает `project_goal` и `goals`, `can_read_goals=true`, `can_edit_goals` только для `main`, `can_propose_goals=true`.

## DEC-0013 — Experiment resource choice and optimization history
- **Статус:** требование владельца 2026-12-24.
- **Решение:** перед экспериментом (большим и малым) экспериментатор/лаборатория выбирает носитель и способ выполнения на основании доступных данных: CPU/GPU, модель/движок, бюджет, ожидаемая длительность, доступность, протокол. Выбор и обоснование фиксируются в плане/манифесте.
- **Обязательная оптимизация:** перед длительным большим экспериментом нужно попытаться сократить ожидаемую длительность/стоимость (алгоритм, параметры, батчи, параллелизм, выбор ресурса, кэш/повтор). Записывается история попыток оптимизации и измеренный эффект. Это вход для будущих аудитов и метрик.
- **Run manifest:** ресурс (CPU/GPU/модель), оценка длительности/стоимости, оптимизации и их эффект, фактические время/ресурсы, версия протокола/окружения, seeds, входы/выходы, provenance.
- **Граница:** сам выбор ресурса и оптимизация не являются разрешением на новые биологические эксперименты до Gate P1-science.

## DEC-0014 — Role impact tests
- **Статус:** требование владельца 2026-12-24.
- **Решение:** после готовности контура Main должен по очереди вставать в роли Main, математика, литературного/научного графа и экспериментатора и проводить сценарные тесты: сообщения, handoff, goal visibility, impact.
- **Impact:** для каждой роли проверять, что она может дать: математик — в лабораторию и научный граф; научный/литературный граф — математику, лаборатории, Main; лаборатория — математике и научному графу; Main — приоритеты и решения. Результаты фиксируются как evidence/artifacts и оцениваются относительно главной цели и практической полезности.
- **Проблемы:** тестировать сбои/события — потеря сообщения, дубль, stale lease, перезапуск, отсутствие ресурса, непонятный протокол, конфликт целей, неверный impact.

## DEC-0015 — DSH-first conformance; no extra provider auth chase
- **Статус:** уточнение владельца 2026-12-24.
- **Решение:** **архитектурная цель — любой harness/агент без проблем подключается и работает; привязки к конкретному имени нет.** DeepSeek Harness (DSH) — только первый реальный reference-исполнитель, в котором уже работает Main. Дополнительная аутентификация Kilo/OpenCode/Devin у их провайдеров **не требуется** для проверки контура и ролей. Универсальный adapter-слой, CLI/MCP/ACP-контракт и профили остаются для будущих harnesses и не блокируют Gate.
- **Практика:** Main вызывает `mzf` из DSH; роли проверяются через кабинеты/role-profile и сообщения. Kilo/OpenCode/Devin — опциональные будущие кандидаты; их provider auth не исследовать и не тратить на это время.

## DEC-0016 — Single-agent scientific phase before multi-harness parallelism
- **Статус:** уточнение владельца 2026-12-24.
- **Решение:** сейчас не подключать параллельную работу в нескольких harnesses. Сначала доделать научный контур; затем Main один (в DSH) какое-то время работает как математик, литературный/научный агент и экспериментатор через кабинеты/role-profile, вылавливает проблемы, делает архитектуру оптимальной. Только после этого — возможно, внешние агенты или постоянные субагенты.
- **Следствие:** реальный внешний harness conformance (Kilo/OpenCode/Devin) не блокирует Gate P1-science и не тратит время. Универсальный adapter-контракт остаётся в проекте; его проверка на других harnesses — позже. Для текущей фазы достаточно DSH + кабинеты + role scenario.

## DEC-0017 — Лицензия MITNC-1.0 и ограничение доступа для Marfagenez
- **Статус:** указание владельца 2026-12-25.
- **Решение:** применить к коду, контуру и научным результатам Marfagenez ту же модель, что в `mak777uh/herness`: **MIT + NO CLAUDE License (MITNC-1.0)** + дополнительное ограничение доступа (`NOTICE-ACCESS-RESTRICTIONS.md`), с flow-down на копии и производные материалы. Исходные copyright-уведомления herness сохранены; заголовок и notice адаптированы для Marfagenez.
- **Границы:** ограничение покрывает код, контур, научные результаты, эксперименты, измерения, отчёты, датасеты, веса, промпты и конфигурации. Это не юридическая консультация; действует до официальной отмены/уточнения владельцем.

## DEC-0018 — Стандартная форма вопросов владельцу
- **Статус:** указание владельца 2026-12-25.
- **Форма:** все вопросы, где нужно решение владельца, задавать через `ask_user_question` здесь, в Харнесе: конкретный вопрос, **варианты ответа**, рекомендуемый вариант **первым с пометкой `(Recommended)`**, и возможность написать свой ответ в поле. Если вопросов несколько — собирать их в одну форму; не задавать вопросы простым текстом без вариантов.
- **Запись:** ответы владельца фиксировать в DECISIONS/очереди; при противоречии с прежним планом явно указывать `supersedes`.

## DEC-0019 — Ответы владельца после аудита EXT-AUDIT-NORMAL-CONTOUR-006 (2026-12-25)
- **Практическая ось:** первый work-benchmark — **coding-agent continuity / recovery** (сохранение задачи и инвариантов при сбое/сбросе контекста).
- **Графы с нуля:** математический и научный графы (Publication/Evidence) **не переносим в старом формате и не привязываемся к старым графам**. Сначала проектируем оптимальный формат с первых принципов, затем заполняем. `marfagenez1` и `recovered-historical-intake` — справочный материал/источник данных для будущего переноса, а не канонический формат.
- **Порядок научной работы:** после Wave 0/проектирования формата — агент-математик переносит математику из старого архива в новый MathGraph; затем просматривает старые эксперименты и ищет дополнительную математику; затем научный граф; Main анализирует результаты старой лаборатории и новую работу. Научный граф тоже создаётся с нуля. Старые данные сейчас не трогаем; позже возможен отдельный агент/модель для переноса интересного из старых материалов.
- **Lean:** ставить/использовать стабильную Lean 4 + mathlib; текущая установка — Lean **4.33.1**, elan 4.5.0, Lake 5.0.0; версию зафиксировать после проверки mathlib-совместимости.
- **Данные:** `MARFAGENEZ_HOME` по умолчанию — `C:\MarfagenezData`.
- **PR/архив:** PR #125/#120 заморозить/закрыть как архив; старые аудиты 001–003 и off-target — архив; активный контур не зависит от них.
- **Роли:** одна DSH-сессия Main; роли через кабинеты и `mzf` CLI/MCP; внешние процессы/субагенты — позже.
- **Что отменяется:** прежние пункты C6/C7 о полном переносе legacy-графа/100% accounting старого kg как условии Gate и старте с `recovered-historical-intake` — **superseded**. Accounting нужен для источников, реально перенесённых в новый граф, а не для всего старого дерева.
