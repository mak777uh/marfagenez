# GOAL-QUEUE — предлагаемая очередь главного агента

**Статус:** черновик предложения от 2026-12-24. Не канон; не реализовано как ПО.
**Источник:** синтез вводных владельца, анализов `audits/2026-12-24-agent-first-marfagenez-environment-audit.md` и `audits/2026-12-24-agent-first-operating-environment-audit.md`, полного разбора `audits/2026-12-24-audit-disposition-and-next-plan.md`.

Очередь одна: научные, инфраструктурные, аудиторские и исправляющие цели вместе. Главный агент имеет право добавлять, дробить, объединять, переставлять и откладывать пункты без согласования с владельцем. Работники видят только назначенные/доступные им пункты и минимальный контекст. Статус меняется только через журнал/команды Workbench (будущий `mzf`), а не редактированием этого файла вручную.

## P0 — разбор аудитов и очередь целей (сделать первым)

- [ ] **G0.1 — Audit ledger.** Схема и команды: дословный raw-аудит, блоки/пункты исходника, `disposition` по каждому (accept/modify/reject/defer/verify) с обоснованием и ссылкой на цель; запрет закрытия аудита при непокрытых блоках; отчёт покрытия. (Пока нет; текущий разбор — ручной Markdown.)
- [ ] **G0.2 — Goal queue.** Одна SQLite-очередь: id, тип (science/infra/audit/math/experiment/bug), приоритет, status, dependencies, owner/assignee, source (audit id/owner message), rationale, заметки main. Команды list/add/reorder/merge/split/assign; детерминированный выбор следующего доступного действия `next`; history/audit. (Пока нет.)
- [ ] **G0.3 — Decision & owner-instruction log.** Решения main, сообщения/указания владельца, причины приоритетов — durable typed records; не пересказ чата. Связь с целями/аудитами. После сжатия контекста main восстанавливает курс по журналу. (Пока нет.)

**Gate P0:** внешний аудит из веб-чата можно сохранить, полностью разобрать по блокам, получить решения по всем пунктам, превратить их в цели/изменения и увидеть актуальную очередь без ручного текстового файла.

## P1 — минимальный Agent Workbench (научный контур, доверенные harnesses)

- [ ] **G1.1 — Cabinet + `mzf` CLI/MCP + SQLite.** Один локальный сервис/библиотека: кабинеты, роли-профили, workspace, cursor, MCP stdio, CLI. `mzf` печатает актуальный brief; `workspace.bootstrap` — то же в структуре. Без AppContainer/Job/security leases.
- [ ] **G1.2 — WorkItems и ownership.** WorkItem с mission/scope/acceptance/deps/status; простая FSM; claim/release/handoff через compare-and-set в SQLite; отдельный worktree/каталог на claim; Reviewer не автор проверяемого артефакта.
- [ ] **G1.3 — Durable mailbox.** Сообщения с типами (question, review_request, handoff, blocked, decision_proposal и т.д.), id, thread/correlation, intended recipient, ack/delivery; offline recipient; дедупликация; handoff атомарно меняет ownership и создаёт сообщение. Сообщение ссылается на артефакт, а не заменяет его.
- [ ] **G1.4 — Write-once artifacts + evidence.** CAS по SHA-256, `artifact.put/get`, `evidence.add/read` с source locator/цитатой/хэшем; публикация не перезаписывается; исправление — новая версия со ссылкой.
- [ ] **G1.5 — Checkpoints, events, cursor, cold-start.** Append-only события; structural checkpoint (этап, сделано/осталось, следующий шаг, вопросы, решения, refs, tests, cost, cursor); `workspace.delta`; smoke: убить/подменить harness-сессию — новый агент в том же кабинете продолжает по brief/DB.
- [ ] **G1.6 — Two harnesses connected.** DSH (Main) + один реальный второй harness (Devin/Goose/Codex — выбрать доступный локально) работают через `mzf`/MCP: bootstrap → задача → сообщение/handoff → артефакт.

**Gate P1:** новый пустой агент за одно bootstrap получает состояние, выполняет назначенную задачу, отправляет результат/сообщение другому harness, а после рестарта продолжает без истории чата.

## P1-parallel — первый математический пилот

- [ ] **G2.1 — MathObject v0 + Lean-пилот.** Выбрать с владельцем объект (кандидат — `CycleRecoveryBound`/EXP-003, но не автоматически): assumptions/domain/units, Lean theorem или контрпример, non-vacuity, `#print axioms`, запрет `sorry`/небезопасного `native_decide` в критичном, фиксированный toolchain/replay, отчёт/артефакт в CAS.
- [ ] **G2.2 — Минимальная научная карта.** Source/Evidence/Claim/Run/Review + связи с MathObject. Не строить большой knowledge graph заранее.
- [ ] **G2.3 — Раздельные карты.** Code / scientific evidence / math — отдельные области, только typed references. Не один общий граф.

**Gate P1-math:** один MathObject проходит путь assumptions → Lean/verify → независимый review → immutable artifact; любой агент может восстановить его состояние из Workbench.

## P2 — после MVP

- [ ] **G3.1 — ContextBundle v1 / cache-friendly context.** Детерминированный сбор brief по task/role/deps/claims, manifest+digest, 10× replay, stale cursor; стабильный системный префикс, схемы tools не меняются от задачи; замер реальных cached tokens/cost, где harness отдаёт; не хранить знания в кэше.
- [ ] **G3.2 — Code map.** Подключить Roslyn Code Intelligence к `mzf code`; freshness/dirty-tree digest; map-digest в brief; позже CPython AST, PowerShell AST, Lean/LSP, SCIP/Tree-sitter по необходимости; impact/trace не сейчас.
- [ ] **G3.3 — Роли/масштаб.** Реестр role profiles; произвольное число работников в пределах бюджета; измерить coordination overhead vs single-agent.
- [ ] **G3.4 — Literature & experiment workers.** Литература привязана к MathObject/claim через source locator; эксперимент — к протоколу/run manifest/артефактам; Python 3.14/uv workers, seeds/tool versions/raw outputs.
- [ ] **G3.5 — Развить audit-систему.** Авто-покрытие блоков, audit reports, связи disposition→goal→change→review, регрессионные проверки, что ни один пункт не потерян.

## P3 — отложено / антискоуп научного контура

- H4/AppContainer/Job/ACL/WFP, per-agent named-pipe MCP gateway, security leases/fencing/revocation/quota, outbox exactly-once — **не гейт и не активная работа**; сохранить как optional hardened-архив.
- MAF/Temporal/LangGraph/Restate/Elastic/Orleans runtime, vector DB, собственный GUI/веб-панель — не сейчас.
- Self-improvement DGM/OpenEvolve, proof-carrying self-modification, формальная верификация ядра Quint/Dafny — после первого работающего научного цикла.
- Полный call graph/impact/trace, мутационное тестирование всего, все eval-фреймворки — позже по измеренной нужде.

## Принципы, по которым работает очередь

1. **Один boss, одна очередь:** пользователь → Main; Main управляет всей очередью и приоритетами.
2. **Пункт = структура, не строка в Markdown:** source, priority, deps, owner, acceptance, status, история.
3. **Audit → dispositions → goals/change plan.** После каждого аудита Main создаёт/меняет цели и обычно ставит исправления выше.
4. **Нет неявной памяти:** решения и причины остаются в БД; контекст восстанавливается из состояния.
5. **Правила в коде/схемах, состояние в БД, артефакты в CAS.** Документы — производные представления.
6. **Параллелизм оправдывается измерением**, а не числом агентов.
7. **Пока нет ПО очереди и аудита** — этот файл только предложение; первый шаг P0 — сделать их структурой, а не ещё одним статическим списком.

## Что нужно от следующих аудиторов

- Спроектировать/подвергнуть критике **Audit ledger + Goal queue** как подсистему Workbench: модель данных, команды, гейты полноты, связь с решениями и WorkItems.
- Проверить, не переусложнены ли предложенные P0/P1; что можно свести к одному механизму (например, goals = work items с типами?) без потери управляемости.
- Предложить, как Main восстанавливает приоритеты и решения после сжатия собственного контекста и как измерять, что очередь не теряет пункты.
- Оценить первый Lean/MathObject-пилот и границу между Workbench-инфраструктурой и математикой.
