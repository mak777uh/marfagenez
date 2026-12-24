# Финальный предреализационный бриф для внешнего аудита

**ID:** EXT-AUDIT-BRIEF-AGENT-WORKBENCH-004
**Дата:** 2026-12-24
**Автор:** главный агент (DSH) по вводным владельца и результатам предыдущих раундов.
**Статус:** входной документ для последнего внешнего аудита перед реализацией. Не канонический план.
**Код-снимок:** `master` [`5d8b306e`](https://github.com/mak777uh/marfagenez/commit/5d8b306e4a270069129009051b80b32e2fd48327). Документы разбора и очереди — ветка [`plan/agent-first-20261224`](https://github.com/mak777uh/marfagenez/tree/plan/agent-first-20261224) (последний известный коммит до этого брифа — [`4225a937a`](https://github.com/mak777uh/marfagenez/commit/4225a937a8ca3231d32b05795eaec86a329561f5)).
**Репозиторий:** <https://github.com/mak777uh/marfagenez>

> Это последний аудит перед реализацией. Владелец сказал: сначала этот аудит, затем начинаем P0. Нужно проверить архитектуру, план и особенно два новых вопроса: как переносить старый математический граф в новый и как оптимально строить научный граф и граф публикаций; а также как выбрать harness/модели для ролей.

---

## 0. Как читать и что от вас нужно

1. Прочитать этот файл целиком.
2. Открыть ссылки на репозиторий (§4). Проверять факты, а не верить брифу.
3. Сопоставить: что хочет владелец (§1–2), что уже есть (§3–4), что предлагает Main (§5–6).
4. Ответить на вопросы §7 (и при необходимости сослаться на старые вопросы/разборы).
5. Предложить, что изменить в архитектуре/очереди до старта реализации.

Владелец общается только с Main. Остальные harnesses — самостоятельные native-агенты (DSH, Kilo Code, Devin, Codex, Goose, OpenCode-модели и др.), которые подключаются к общей среде. Main работает в DSH.

---

## 1. Решения владельца, принятые после предыдущего раунда вопросов

1. **Первый математический пилот изменён.** Владелец: берём математический граф из `marfagenez1` (архив) и переносим к нам, создаём **абсолютно новый математический граф**. Это не EXP-003/EXP-004 как первый объект; старые модели остаются материалом/фикстурами. Отдельная задача для этого аудита — как оптимально выстроить **научный граф** и **граф публикаций**.
2. **Main полностью автономен.** Никакого обязательного внутреннего reviewer для изменений Main. Владелец периодически сам делает полный внешний аудит всего контура (код, решения, инструкции, научные результаты), присылает Main, а Main разбирает и устраняет. Это внешний контроль владельца, а не постоянный внутренний gate.
3. **Хранилище состояния:** `%USERPROFILE%\.marfagenez`, вне Git. В Git — код, политика, схемы, аудиты, протоколы, публичные артефакты; состояние/задачи/сообщения/решения — в БД/CAS.
4. **Security-контур:** решение делегировано Main. Main решил: **заморозить** #125/#120 и H4/AppContainer как optional hardened; не удалять код; сохранить полезное (trusted Goose-probe, integrity-паттерны), но не развивать security в научном контуре.
5. **Реализация пока не начата.** Сначала этот последний аудит; после него — P0.
6. **Второй harness не зафиксирован.** Кандидаты: DSH (Main), Kilo Code, Devin, бесплатные модели OpenCode. Нужно сравнить их по бенчмаркам/ролям (математик, научный бенчмарк, экспериментатор, литература) и выбрать оптимально. Возможно, для разных ролей оптимальны разные harness/модели.

---

## 2. Видение системы (актуальное)

### 2.1. Что строим

Marfagenez — не ещё один агент с собственным циклом рассуждений, а **рабочая среда и долговременная память научного процесса**:

- Main (DSH) ведёт общую очередь целей и распределяет работу; может встать на любую роль; администратор контура (может менять код).
- Native harnesses остаются собой: модель, инструменты, контекст, плагины, субагенты — их. Внешний слой даёт им общее состояние, задачи, роли, сообщения, артефакты, доказательства, восстановление после потери контекста.
- Математика — центр. Литература и эксперименты обслуживают математический контур. Математический граф — переносимый «слон», который мы строим по частям.
- Роли: **Main**, **математик**, **литературный агент / научный граф**, **лаборатория/экспериментатор**, при необходимости reviewer/другие. Роль — профиль и область видимости, не security authority. Main может взять любую роль; при наличии ресурсов может назначать много работников.
- Очередь целей одна (научные, инфраструктурные, аудит, исправления, эксперименты). Main имеет право добавлять, дробить, объединять, переставлять без согласования с владельцем; работники видят назначенное.
- Координация — кодом/схемами/состоянием, не длинными Markdown-инструкциями. Политика — в коде/тестах, состояние — в БД, артефакты — в CAS, документы — проекции.
- Внешние аудиты — постоянный процесс владельца. Нужна подсистема Audit Ledger: исходный текст, блоки/утверждения, решение Main с обоснованием, связь с целями/изменениями, программная проверка полного покрытия.
- Экономия контекста: стабильный системный префикс, переменная часть через tools/bootstrap; память системы — БД/CAS, не prompt cache.

### 2.2. Роли и взаимодействие (реконструкция)

**Main**
- Работает в DSH; через Workbench видит состояние, очередь, роли, сообщения, математику, эксперименты, код.
- Ведёт всю очередь и приоритеты; может встать в любую роль; администрирует код/политику. Внешний контроль — периодические аудиты владельца.
- Должен видеть/понимать код контура; карта кода — first-class инструмент, но производная, не истина.

**Математик**
- Работает с MathObject/математическим графом: определения, формулы, единицы/домены, предположения, теоремы/доказательства, контрпримеры, применимость, связи.
- Может ставить быстрые мини-эксперименты; если использует основную лабораторию, они должны иметь приоритет после текущего большого эксперимента; если лаборатория свободна, может сам выполнять свои мини-эксперименты. Нужно ограничить приоритетную серию, чтобы big не голодал; несколько математиков — fair round-robin/aging.
- Первый math-приоритет: перенести/перестроить старый математический граф из `marfagenez1` в новый MathGraph.

**Литературный агент / научный граф**
- Развивает граф публикаций/источников и научный граф знаний (Zettelkasten/citation/Luhmann-style — конкретный стандарт открыт).
- Должен видеть математический граф, очередь/работу лаборатории; получать изменения (pull delta/polling, возможно push позже).
- Ищет в сети/старом графе публикации, датасеты, чужие результаты; добавляет только полезное (decision-delta: меняет ли предпосылку/предсказание/контрпример/очередь). Orphan → карантин; связи-кандидаты до проверки.
- Если влияет на математику — сообщает математику; если на очередь/лабораторию — Main. Ревью/права по типу записи.

**Лаборатория / экспериментатор**
- Исполняет эксперименты; дизайн больших — Main (после изучения матграфа/научного графа/прошлых результатов); малые — математик.
- По умолчанию детерминированный runner: `ExperimentSpec → Runner → RunManifest → Artifacts → Result`; LLM только для нестандартных ошибок/диагностики/объяснений.
- После результата определяет impact: что передать математике (со ссылками) и что — литературному графу/Main.
- Эволюция лаборатории (протоколы, GPU/CPU, движки) сохраняет воспроизводимость: protocol_version/env manifest; старые runs pinned; несовместимость → UNKNOWN/VOID, не тихий пересчёт.

### 2.3. Что уже сделано / где лежит

- **master `5d8b306e`**: Windows 11 x64, .NET 10, PowerShell 7, CPython 3.14, Lean/mathlib, SQLite/CAS. Native harness principle (ADR-0002), ACP-адаптер/супервизор, Broker/task journal/evidence/artifact quarantine, MCP gateway (per-agent, security-heavy), Code Intelligence на Roslyn, Science.Core с EXP-001…004 (протоколы/конфиги; в results только EXP-001 baseline). Это фундамент/прототипы, не готовая среда.
- **`marfagenez1/`** — read-only архив. В нём старый научный/математический граф: [`kg/INDEX.md`](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/kg/INDEX.md) сообщает 1644 узла/1624 ребра: formula 36, definition 11, claim 270, evidence 714, experiment 603, archived_run 5, gap 3 и др. Есть `kg/graph.json`, `claims.jsonl`, `definitions.jsonl`, `nodes.jsonl`, `lines.json` (не `.jsonl`), `bridges.jsonl`, `candidates.jsonl`, `contradictions.graph.json`, `kg/kg.py`, `kg/migrate.py`, а также `meta.json`, `literature-schema.json`, `lab/lean-formula-links.json`; математические доки: [MATH-CONTOUR-001.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-001.md), [MATH-CONTOUR-ROLE-001.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-ROLE-001.md), [FORMULA-CLOSURE-GRAPH.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/FORMULA-CLOSURE-GRAPH.md), много `docs/FORMULA-*`, `docs/FINDING-*`, [ATLAS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/ATLAS.md), [architecture-v2](https://github.com/mak777uh/marfagenez/tree/5d8b306e/marfagenez1/architecture-v2), [V3-TRANSITION-PLAN.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/architecture-v2/V3-TRANSITION-PLAN.md), [.coord/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/.coord/README.md). Это источник для нового графа, но статусы/ошибки не наследуются автоматически.
- **`recovered-historical-intake/2026-12-24/`** — уже в master: карантинный intake литературы/результатов, `LAWS-FROM-LITERATURE.md`, JSON, `bundle_integrity_v2.py`, ACCEPTANCE. Первый кандидат для литературного агента/проверки целостности.
- **`providers/codebase-memory-mcp.v0.13.0.profile.json`** — профиль возможного comparator для code map.
- **Наши документы разбора (ветка `plan/agent-first-20261224`, коммит `4225a937a`)**:
  - [разбор первого раунда (Audit A/B)](https://github.com/mak777uh/marfagenez/blob/4225a937a/audits/2026-12-24-audit-disposition-and-next-plan.md)
  - [разбор второго раунда (off-target + EXT-AUDIT-AGENT-WORKBENCH-002)](https://github.com/mak777uh/marfagenez/blob/4225a937a/audits/2026-12-24-audit-round-2-disposition.md)
  - [разбор внешнего поиска (ACP/MCP/SCIP/OpenAlex/etc.)](https://github.com/mak777uh/marfagenez/blob/4225a937a/audits/2026-12-24-external-search-003-disposition.md)
  - [черновик очереди целей](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/GOAL-QUEUE.md)
  - [первый бриф 002](https://github.com/mak777uh/marfagenez/blob/71d0200f51eebfdb5ca501f39877c633add6e89b/audits/2026-12-24-agent-workbench-next-audit-brief.md)
- **Что уже принято/отклонено**: подробности в разборах. Кратко: native harnesses, trust local/no H4-gate; ACP optional lifecycle; MCP/CLI primary; IDs CabinetId/HarnessInstanceId/SessionId/RoleProfileId/WorkItemId/AttemptId; SQLite WAL single-writer + CAS + append-only events (not full ES); flat goals + deps; FSM ≤7; durable mailbox/ack; Audit Ledger with enum + programmatic coverage; MathObject with separate statuses; mini/big lab lanes; lit graph decision-delta; OpenAlex/Europe PMC/RO-Crate/PROV-O as sources; code map multi-level (Roslyn + Aider map ranking/SCIP/Tree-sitter later); Main autonomy with owner external audits; no mandatory internal reviewer; storage `%USERPROFILE%\.marfagenez`; wait for this audit before implementation.

---

## 3. Что именно сейчас открыто/не построено

- **Нет `mzf`/Workbench**: нет кабинетов, bootstrap, единого API задач/сообщений/артефактов/checkpoint, общей очереди, Audit Ledger как ПО. `GOAL-QUEUE.md` — только черновик.
- **Нет нового математического графа** и миграции `marfagenez1` → MathGraph; нет Lean-проекта в активном корне; старые EXP-001…004 — исторические модели/протоколы.
- **Нет выбранного второго harness/ролевого распределения моделей.** DSH/Kilo Code/Devin/OpenCode free — кандидаты; бенчмарк не проведён.
- **Нет production MCP-фасада** для Workbench; старый per-agent MCP gateway не production-wired и заморожен.
- **Нет надёжной системы аудитов/целей** как ПО (мы ведём её вручную в документах).
- **Нет ContextBundle/cache-метрик, code-map digest, backup/restore drill.**
- **Нет ответа на вопрос, как оптимально строить научный граф и граф публикаций** — это главный новый вопрос этого аудита.

---

## 4. Карта репозитория (ключевые ссылки)

- Корень: <https://github.com/mak777uh/marfagenez/tree/5d8b306e>
- Документы: [README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/README.md), [AGENTS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/AGENTS.md), [KERNEL.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/KERNEL.md), [DECISIONS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/DECISIONS.md), [ARCHITECTURE-PLAN.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ARCHITECTURE-PLAN.md), [BASELINE.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/BASELINE.md), [RISK-REGISTER.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/RISK-REGISTER.md)
- ADR: [0001](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0001-platform.md), [0002](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0002-native-agent-harnesses.md), [0003](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0003-code-intelligence-providers.md), [0004](https://github.com/mak777uh/marfagenez/blob/5d8b306e/ADR/0004-owned-code-intelligence.md)
- Контракты: [spec/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/spec), ключевые [HARNESS-CONTRACT](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/HARNESS-CONTRACT.md), [TASK-CONTRACT](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-CONTRACT.md), [TASK-SCOPED-HARNESS-BROKER](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-SCOPED-HARNESS-BROKER.md), [TASK-JOURNAL-CONTRACT](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-JOURNAL-CONTRACT.md), [TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md), [BROKER-MCP-GATEWAY-CONTRACT](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/BROKER-MCP-GATEWAY-CONTRACT.md), [CODE-INTELLIGENCE-CONTRACT](https://github.com/mak777uh/marfagenez/blob/5d8b306e/spec/CODE-INTELLIGENCE-CONTRACT.md)
- Исходники: [src/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src), в т.ч. [Harness.Broker](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Broker), [Harness.Acp](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Acp), [Harness.Host](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.Host), [Harness.McpGateway](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Harness.McpGateway), [CodeIntelligence](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.CodeIntelligence), [Science.Core](https://github.com/mak777uh/marfagenez/tree/5d8b306e/src/Marfagenez.Science.Core)
- Ключевой код: [BrokerBackedHarnessGroup.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerBackedHarnessGroup.cs), [HarnessGroupSupervisor.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/HarnessGroupSupervisor.cs), [BrokerMcpJsonRpcServer.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.Harness.Host/BrokerMcpJsonRpcServer.cs), [CodeIndexMcpServer.cs](https://github.com/mak777uh/marfagenez/blob/5d8b306e/src/Marfagenez.CodeIntelligence/CodeIndexMcpServer.cs)
- Тесты/проверки: [tests/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/tests), [run.ps1](https://github.com/mak777uh/marfagenez/blob/5d8b306e/run.ps1), [scripts/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/scripts), [windows-ci.yml](https://github.com/mak777uh/marfagenez/blob/5d8b306e/.github/workflows/windows-ci.yml)
- Science: [science/README.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/science/README.md), [experiments](https://github.com/mak777uh/marfagenez/tree/5d8b306e/science/experiments), [results](https://github.com/mak777uh/marfagenez/tree/5d8b306e/science/results)
- Старый граф/архив: [marfagenez1/kg/INDEX.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/kg/INDEX.md), [kg/graph.json](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/kg/graph.json), [kg/claims.jsonl](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/kg/claims.jsonl), [kg/definitions.jsonl](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/kg/definitions.jsonl), [kg/nodes.jsonl](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/kg/nodes.jsonl), [kg/](https://github.com/mak777uh/marfagenez/tree/5d8b306e/marfagenez1/kg), [MATH-CONTOUR-001](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-001.md), [MATH-CONTOUR-ROLE-001](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/MATH-CONTOUR-ROLE-001.md), [FORMULA-CLOSURE-GRAPH](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/FORMULA-CLOSURE-GRAPH.md), [docs/ATLAS.md](https://github.com/mak777uh/marfagenez/blob/5d8b306e/marfagenez1/docs/ATLAS.md), [recovered-historical-intake](https://github.com/mak777uh/marfagenez/tree/5d8b306e/recovered-historical-intake)
- PR/CI: [PR #125](https://github.com/mak777uh/marfagenez/pull/125) (`windows-contract` FAILURE, замораживаем), [PR #126](https://github.com/mak777uh/marfagenez/pull/126) (`windows-contract` SUCCESS, но `mergeStateStatus` BLOCKED — не считать merge-ready), [PR #120](https://github.com/mak777uh/marfagenez/pull/120) (старый, конфликт)

---

## 5. Предлагаемое направление (кратко)

1. **Trusted local Workbench, без собственного agent loop.** Main в DSH; другие harnesses — через MCP/CLI/ACP-адаптеры. ACP — только optional lifecycle-адаптер; MCP/CLI — основной доступ к среде. A2A — позже.
2. **Один C#-проект `Marfagenez.Workbench` + один exe `mzf` (CLI/MCP stdio).** Core хранит состояние в SQLite WAL/CAS и не зависит от MCP-соединения. Несколько stdio-процессов над одной БД допустимы; Streamable HTTP daemon — позже при реальной нужде. Данные вне Git: `%USERPROFILE%\.marfagenez`.
3. **Идентификаторы:** `CabinetId`, `HarnessInstanceId`, `SessionId`, `RoleProfileId`, `WorkItemId`, `AttemptId`; Main — та же личность при смене роли (`role.assume`).
4. **P0 — Audit Ledger + Goal Queue + Decision Log + trusted identity.** До Workbench. Audit: raw hash, markdown-AST блоки, самостоятельные утверждения, closed enum вердиктов, обоснование, цель/изменение; coverage set-difference; миграция старых разборов. Goal queue: одна, flat + deps, priority/aging, Main reorders, workers see assigned; decisions/owner instructions durable. Identity: invite-файл+env, identity — данные журнала, не security. Host manifest фиксирует локальные версии.
5. **P1 — Workbench v0:** `workspace.bootstrap`, `delta`, WorkItems, claims, mailbox/ack, artifacts CAS, evidence, checkpoint, events; write-once CAS; backup/restore; hash-chain event log; tests (bootstrap replay 10/10, CAS race, mailbox dedup, immutability, cold-start, audit coverage, recovery failpoints). Позже — ContextBundle, code map, multi-harness acceptance.
6. **P1 parallel — математика:** перенос старого математического графа из `marfagenez1` в новый MathGraph; MathObject v0 с раздельными осями (formal/computational/empirical/literature/hypothesis-counterexample); Lean 4/mathlib или core+Batteries — решить по задаче; `#print axioms`, non-vacuity, replay; не повышать статусы импортом.
7. **Лаборатория:** детерминированный runner; mini/big lanes; mini приоритетны после big; ограничение серии, aging/fair-share; protocol_version+env manifest; LLM только диагностика/объяснение.
8. **Литературный граф:** граф публикаций/источников и научный граф; decision-delta; orphan → карантин; OpenAlex/Europe PMC/RO-Crate/PROV-O как источники/стандарты; typed refs между Code/Evidence/Math; литературный агент видит math graph/queue и сообщает математику/Main.
9. **Security:** заморожено, optional hardened; не развивать; сохранить trusted Goose-probe и integrity-паттерны.
10. **Внешние аудиты:** владелец периодически делает полный аудит; Main разбирает и устраняет; внутренний reviewer не обязателен.

---

## 6. Что мы уже считаем уверенным, а что — варианты/сомнения

### 6.1. Уверены (по консенсусу владельца и трёх раундов аудитов)

- native harnesses, не свой agent loop;
- внешний слой = долговременное состояние, не чат и не память модели;
- Windows-native .NET 10/C# для control plane; Python для научных workers; Lean для формальной математики;
- SQLite + CAS + append-only events/checkpoints; single-writer; no full event sourcing; no Temporal;
- отдельные Code/Evidence/Math graphs с typed refs;
- MathObject с раздельными статусами, не единым рейтингом;
- Audit Ledger с программной проверкой покрытия;
- trustworthy identity — данные, не security; security-контур заморожен;
- math first; experiments serve math; literature serves math;
- owner audits are external control; Main autonomous internally.

### 6.2. Варианты, которые ещё обсуждаем

- ACP-адаптеры vs чистый MCP/CLI; какие harnesses реально подключать (DSH, Kilo Code, Devin, OpenCode free, Goose, Codex);
- stdio v0 vs localhost Streamable HTTP daemon (наша позиция: stdio v0, HTTP позже);
- flat goals+deps vs DAG framework (мы: flat+deps, no framework);
- один C# Workbench vs несколько проектов (мы: один проект/exe, reuse libraries);
- MathObject: mathlib vs Core+Batteries first; масштаб первого Lean-пилота;
- схема графа: один SQLite с таблицами/typed refs vs отдельные логические/физические хранилища; JSONL export/RO-Crate;
- сколько и какие поля публикационного графа; как связывать внешние публикации/датасеты;
- набор ролей и как оценивать harness/модели;
- механика mini-lane (доля/aging/квоты);
- объём текущего кода, который переиспользуем (broker/journal vs новый thin слой).

### 6.3. Сомнения и вопросы, которые ещё плохо понимаем

- **Главный новый вопрос:** как оптимально выстроить новый математический граф и граф публикаций? Что считать узлами/рёбрами, где границы между MathGraph, EvidenceGraph, publication/citation graph? Как переносить старый `kg` без наследования ошибок/мусора? Что делать с `FORMULA-*` документами, Lean-декларациями, `kg/formula`, `claim`, `experiment`, `evidence`? Какой минимальный формат нужен агенту, чтобы видеть «слона» и работать?
- Какой первый практический результат миграции графа? Полная инвентаризация? Схема + несколько канонических MathObject? Новый Lean-проект? Как измерить успех?
- Как выбирать harness/модель под роль: бенчмарк качества математики, литературы, экспериментов, tool use, context retention, cache/cost; как не перепутать качество модели с удобством harness? Какие задачи для сравнения?
- Как Main без обязательного внутреннего reviewer гарантирует, что не ослабит собственные проверки? Достаточно ли owner-аудитов, decision log, тестов, обратимых изменений? Что ещё?
- Какова реальная нагрузка/задержки SQLite при нескольких harness? Когда нужен HTTP daemon?
- Как лучше организовать очереди mini/big и справедливость между математиками?
- Что считать полезной работой/целью «эволюции цифровых живых существ» операционально?

---

## 7. Вопросы к следующему аудиту

### A. Математический граф и граф публикаций (главные)

1. Каким должен быть новый **MathGraph**: какие типы узлов (definition, formula, theorem, lemma, model, assumption, unit, counterexample, proof, mapping, applicability, claim…) и рёбра (depends_on, equivalent_to, implies, contradicts, instantiated_by, measured_by…)? Какая минимальная версия достаточна для первого рабочего цикла?
2. Как **перенести старый математический граф из `marfagenez1/kg`**: какие 36 formula, 11 definition, 270 claim, 603 experiment, 714 evidence и др. брать? Что считать каноническим источником — `kg`, `docs/FORMULA-*`, `MATH-CONTOUR-*`, Lean-файлы, `lab/lean-formula-links.json`? Как разрешать дубли/противоречия/устаревшие статусы?
3. Каков правильный pipeline миграции: snapshot→parse→normalize→provenance→candidate→review→publish? Как сохранить исходный commit/locator/hash и не повышать статусы? Нужны ли `imported_unverified`, `superseded`, `orphan`, `quarantined`?
4. Как разделить **MathGraph / EvidenceGraph / publication-citation graph**? Одна БД с typed refs или разные физические хранилища? Какие сущности/связи и какие обязательные идентификаторы? Как избежать «мусорных» связей?
5. Как устроить **граф публикаций**: publications, authors, venues, datasets, citations/references, claims-to-source, experiments-to-source? Какие источники первыми (OpenAlex/Europe PMC/Crossref/arXiv), как хранить snapshot/лицензии/дедупликацию/retry/бюджет?
6. Как литературный агент видит math graph и очередь, какие изменения может делать сам, что только предлагает, кто решает? Какие метрики полезности (decision-delta, adoption, review precision)?
7. Какие минимальные запросы/views нужны агенту: «покажи все формулы и связи», «что зависит от X», «что подтверждает/опровергает Y», «какие пробелы/контрпримеры», «что изменилось с cursor»? Нужен ли отдельный graph UI/CLI/MCP?
8. Что считать первым результатом миграции: инвентаризация, канонический JSON/SQLite, первый MathObject с Lean, или карта связей? Как измерить полноту/качество миграции?
9. Как использовать RO-Crate 1.3/PROV-O/SCIP? Какой формат экспорта нужен, чтобы граф был переносим и проверяем внешними инструментами?

### B. Роли, harnesses, модели

10. Какой набор harnesses/моделей проверить первым для ролей математика, литературного агента, лаборатории, Main? Как организовать сравнение (одинаковые задачи, метрики, стоимость, cache, надёжность, tool use, контекст)? 
11. Как разделить оценку **модели** и **harness**? Какие задачи дать (Lean proof, math definition normalization, literature search, data extraction, experiment running, recovery after context loss)?
12. Как подключать DSH, Kilo Code, Devin, OpenCode free models, Goose, Codex? Какие из них поддерживают MCP/CLI/ACP; где нужны адаптеры? 
13. Должен ли Main работать в одной сессии и менять роли (`role.assume`), или для некоторых ролей лучше отдельная сессия/модель? Как сохранять стабильный cache prefix и не терять контекст?
14. Нужен ли ACP-адаптер в первой версии, или MCP/CLI достаточно? Какие риски у ACP v1/v2 и DSH ACP (session/load, fork, MCP attach, working dirs)?
15. Какая минимальная схема ролей/прав/области видимости? Как назначать worker-сессии и отслеживать несколько математиков/лабораторий?

### C. Workbench и процесс

16. Утверждаете ли вы архитектуру **одного C#-проекта `Marfagenez.Workbench` + `mzf` CLI/MCP stdio + SQLite/CAS + опциональный Streamable HTTP позже**? Где она недостаточна?
17. Достаточно ли для v0 `invite.json + env MZF_CABINET/MZF_HOME` как identity? Какие поля обязательны; как не путать HarnessInstanceId/SessionId/CabinetId?
18. Как лучше реализовать **Audit Ledger**: блоки/самостоятельные утверждения, закрытый enum, source spans/hash, coverage set difference, связь с целями/изменениями, миграция прошлых разборов? Что считать «существенным» пунктом?
19. Как лучше реализовать **единую очередь целей + WorkItems**: плоские goals+deps vs DAG, поля, приоритет/aging, кто может менять, как выдавать worker, как связывать с аудитами/решениями? Нужны ли отдельные Goal и WorkItem или одна сущность?
20. Как реализовать **durable mailbox/ownership** без security: типы сообщений, idempotency, ack, offline, handoff, stale/heartbeat, review? Какие минимальные состояния WorkItem?
21. Какие **7 базовых тестов** и какой первый вертикальный срез до реальных harnesses? Достаточно ли bootstrap replay, CAS race, mailbox dedup, artifact immutability, cold-start, audit coverage, recovery failpoints?
22. Как лучше хранить **write-once CAS + events + backup/restore + hash-chain + внешний якорь**? Что нужно для tamper-evident, но не security-театра?
23. Как организовать **ContextBundle v0** и cache-friendly prefix: что в bootstrap, что в tool-ответах, как измерять cold-start и cache-hit без собственного proxy?
24. Какие 5 метрик первой волны и какие пороги реалистичны? Как избежать Goodhart?
25. Как лучше спланировать mini/big lab lanes, ограничение приоритетной серии, fair-share между математиками, воспроизводимость при эволюции протоколов/железа?
26. Какова минимальная роль литературного агента в первой версии: что он читает, что пишет, как предлагает, как его предложения попадают к математику/Main? Как начать с `recovered-historical-intake` и старого `kg`?
27. Как быть с **Main без внутреннего reviewer**? Достаточно ли owner-аудитов + decision log + тестов + revert? Какие self-checks обязательны, чтобы Main не мог незаметно ослабить gates?
28. Какую часть текущего `Marfagenez.Harness.Broker`/journal/evidence/code-intelligence переиспользовать в новом thin Workbench, а какую оставить/переписать? Что из старого `security` забрать (trusted Goose probe, integrity patterns), что не брать?
29. Какие **варианты архитектуры** вы бы сравнили (A/B/C) для Workbench, graph storage, ACP/MCP, harness selection? Что бы выбрали и почему?
30. Что должно быть сделано **сразу после этого аудита** (P0/P1), чтобы не увязнуть в планировании? Дайте минимальный DoD первой итерации.

### D. Общие/стратегические

31. Как операционализировать цель «эволюция цифровых живых существ и полезная работа»? Какие первые измеримые показатели? Как не подменить науку инфраструктурой?
32. Как выбрать первый **work-benchmark** и как связать его с математическим графом? coding-agent continuity **не предрегистрирован** (`science/README.md`: intended/not implemented; файла нет) — сначала создать prereg, потом запускать?
33. Как сохранить переносимость математического «тела слона» (MathGraph/Lean) независимо от Workbench/Windows?
34. Что делать с `marfagenez1` помимо чтения: какие данные/доки/графы переносить, какие оставить только как архив? Как не унаследовать старые ошибки/статусы?
35. Какие риски вы видите в нашей текущей картине, которые мы не назвали?

---

## 8. Ограничения для аудиторов

- Read-only; не менять код/документы, не исполнять `marfagenez1`.
- Проверять факты по репозиторию; не считать этот бриф или прошлые аудиты истиной.
- Не требовать H4/AppContainer/security как гейта научного контура: владелец снял; если видите научный риск (подмена результатов, потеря воспроизводимости), предложите минимальные integrity-меры, не изоляцию.
- Не путать prompt cache с памятью; не предлагать свой agent loop/GUI/векторную БД/тяжёлый workflow-движок без необходимости.
- Отделять проверенные факты, предположения, рекомендации и открытые вопросы.
- Помнить, что после этого аудита мы начинаем реализацию: нужны конкретные, исполнимые рекомендации, а не только общие направления.

---

**Связанные материалы (ветка `plan/agent-first-20261224`):** [GOAL-QUEUE](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/GOAL-QUEUE.md) · [разбор второго раунда](https://github.com/mak777uh/marfagenez/blob/4225a937a/audits/2026-12-24-audit-round-2-disposition.md) · [разбор внешнего поиска](https://github.com/mak777uh/marfagenez/blob/4225a937a/audits/2026-12-24-external-search-003-disposition.md) · [первый бриф](https://github.com/mak777uh/marfagenez/blob/71d0200f51eebfdb5ca501f39877c633add6e89b/audits/2026-12-24-agent-workbench-next-audit-brief.md)
