# GOAL-QUEUE — предлагаемая очередь главного агента

**Статус:** черновик предложения от 2026-12-24. Не канон; не реализовано как ПО.
**Источник:** синтез вводных владельца, анализов `audits/2026-12-24-agent-first-marfagenez-environment-audit.md` и `audits/2026-12-24-agent-first-operating-environment-audit.md`, полного разбора `audits/2026-12-24-audit-disposition-and-next-plan.md`.

Очередь одна: научные, инфраструктурные, аудиторские и исправляющие цели вместе. Главный агент имеет право добавлять, дробить, объединять, переставлять и откладывать пункты без согласования с владельцем. Работники видят только назначенные/доступные им пункты и минимальный контекст. Статус меняется только через журнал/команды Workbench (будущий `mzf`), а не редактированием этого файла вручную.

## Решения владельца после вопросов 2026-12-24 (имеют приоритет над старыми пунктами)

- **Первый math-пилот изменён.** Владелец выбрал не EXP-003/EXP-004 как первый объект, а **перенос математического графа из `marfagenez1` (архив) и создание нового математического графа с нуля**. Задача следующего аудита — как оптимально выстроить научный граф и граф публикаций. EXP-003/EXP-004 могут остаться тестовыми фикстурами, но не главной целью.
- **Никакого обязательного внутреннего reviewer для Main.** Владелец: Main делает всё сам; владелец периодически проводит полный внешний аудит всего контура (код, решения, инструкции, научные результаты) и присылает; Main разбирает и устраняет. Это заменяет наш ранее предложенный reviewer≠author gate.
- **Хранилище:** `%USERPROFILE%\\.marfagenez` вне Git. Подтверждено.
- **Security:** решение делегировано Main. Решение Main: заморозить #125/#120 и H4 как optional hardened; не удалить код; сохранить полезные integrity-паттерны, но не развивать security в научном контуре. Goose-probe не требуется (Goose отсутствует, DEC-0009).
- **Реализация:** пока не начинать. Сначала — последний внешний аудит по новому брифу; после него переходим к P0.
- **Подключение harnesses универсальное (DEC-0010).** Не фиксируем конкретное имя и не пишем код под отдельный harness. Ядро работает через общий адаптерный контракт (MCP/CLI/ACP/API + harness profile). Текущие установленные harnesses — только примеры для проверки; любой другой harness должен подключаться через тот же контракт.
- **Политика аудитов (DEC-0011):** см. [AUDIT-POLICY.md](AUDIT-POLICY.md). Любой аудит — полный независимый обзор плана/кода/результатов/инструкций, а не только ответы на узкие вопросы; Main готовит пул вопросов после анализа всего контура.
- **Универсальное подключение (DEC-0015):** архитектурная цель — любой harness/агент подключается и работает; конкретное имя не зашито. DSH — первый реальный reference-исполнитель; никакая дополнительная provider-аутентификация Kilo/OpenCode/Devin для проверки контура не требуется. Универсальный adapter-слой (CLI/MCP/ACP/API + profile) обязателен; другие harnesses — опциональные будущие кандидаты.
- **Single-agent фаза (DEC-0016):** сначала доделать контур; затем Main один работает в DSH как математик/литературный агент/лаборатория через кабинеты, ловит проблемы и оптимизирует архитектуру. Внешние harnesses/субагенты — после этой фазы. Реальный conformance Kilo/OpenCode/Devin не блокирует Gate.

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
- [ ] **G1.6 — Two harnesses connected via universal adapter.** Два реальных доступных harnesses (Main + worker) подключаются через общий адаптерный контракт; имена не зашиты в ядро. `mzf`/MCP: bootstrap → задача → сообщение/handoff → артефакт. ACP в v0 не обязателен. Замена harness не требует изменения ядра.

**Gate P1:** новый пустой агент за одно bootstrap получает состояние, выполняет назначенную задачу, отправляет результат/сообщение другому harness, а после рестарта продолжает без истории чата.

## P1-parallel — первый математический пилот

- [ ] **G2.1 — MathObject v0 + Lean-пилот.** ~~Выбрать объект (кандидат `CycleRecoveryBound`/EXP-003)~~ **SUPERSEDED by DEC-0007 / G2.0:** первый пилот — перенос старого математического графа; EXP-003/EXP-004 остаются историческими моделями/фикстурами, не первым объектом.
- [ ] **G2.2 — Минимальная научная карта.** Source/Evidence/Claim/Run/Review + связи с MathObject. Не строить большой knowledge graph заранее.
- [ ] **G2.3 — Раздельные карты.** Code / scientific evidence / math — отдельные области, только typed references. Не один общий граф.

**Gate P1-math:** один MathObject проходит путь assumptions → Lean/verify → независимый review → immutable artifact; любой агент может восстановить его состояние из Workbench.

## P1-parallel — новый MathGraph из архива (DEC-0007; приоритет владельца)

- [ ] **G2.0a — Инвентаризация архива.** Зафиксировать commit/tree, SHA-256 первичных файлов, counts и локаторы; сверить `kg/INDEX.md`/`meta.json` с фактическими данными. Учесть 1644 узла: math-core ~322 (36 formula, 11 definition, 270 claim, 3 gap, 2 correspondence), experiment/evidence ~1317, 136 L-записей. `kg/lines.json` (не `.jsonl`), `meta.json`, `literature-schema.json`, `lean-formula-links.json` — в инвентарь.
- [ ] **G2.0b — Канонические источники.** Приоритет: `claims.jsonl` + `definitions.jsonl`; `docs/FORMULA-*`; `ELEPHANT-LITERATURE` + `literature-schema.json`; run manifests/evidence; Lean-файлы и `lab/lean-formula-links.json` (указатели, не истина); `nodes.jsonl`/`graph.json`/`INDEX.md` — только cross-check. `migrate.py` не запускать и не считать истиной.
- [ ] **G2.0c — Import pipeline.** snapshot → extract → normalize → dedup/conflict → provenance (legacy_id, batch, commit, locator, sha256, parser_version) → candidate DB (`imported_unverified`) → review → publish. Каждый из 1644 исходных узлов ∈ {imported, merged_into, quarantined, orphan, superseded} с причиной; 0 эскалаций статусов; replay-детерминизм.
- [ ] **G2.0d — Запрет наследования authority.** `migrate.py` formula `established` при любом check и experiment `established` при `passed` не наследуются. `human_confirmed: []` — все старые статусы машинные. `lean-formula-links` relation `adjacent_model`/`weaker_case` ≠ формализация; `lean_checked` только после re-verify (`#print axioms`, non-vacuity). Отрицательные CORR-01/02 сохранять.
- [ ] **G2.0e — Схема MathGraph v0.** 7 типов узлов (definition, formula, claim, assumption, counterexample, proof, question) + 8 типов рёбер (uses, depends_on, qualifies, supports, refutes, equivalent_to, supersedes, measured_by); Symbol/Unit/Model/Applicability — атрибуты/рёбра; отдельные оси formal/computational/empirical/literature/lifecycle; каждое ребро имеет статус candidate/accepted/rejected/superseded и provenance.
- [ ] **G2.0f — Первый DoD.** accounting 100% + 0 эскалаций + replay; 3 канонических MathObject (1 definition + 1 formula + 1 claim); ≥1 `lean_checked` (mathlib pinned; timeboxed cache spike); frontier-delta ≥1. 25 формул frontier без свидетельств — первые кандидаты; цель ≤3 агент-дня, не гарантия.
- [ ] **G2.0g — Publication/Evidence Graph.** Одна SQLite, typed schemas math_/ev_/lit_/code_ + xref. Переиспользовать `literature-schema.json` v1; Work + stance_edge (quote/locator/hash/decision_delta); OpenAlex первым, Crossref/arXiv/DataCite; Europe PMC отложить; provider adapter с budget/backoff/snapshot. Цитата ≠ support; DOI/arXiv merge — отдельное решение.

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

---

## Дополнения после `EXT-AUDIT-AGENT-WORKBENCH-002` (2026-12-24)

Принято по [разбору второго раунда](audits/2026-12-24-audit-round-2-disposition.md). Первый присланный «аудит» относился к чужому репозиторию `MindOfqc/agent-workbench` и отклонён целиком как `out_of_scope`.

### P0 — добавить до реализации Workbench

- [ ] **G0.4 — Trusted identity/journal contract.** При заморозке security явно определить `agent_id`/`cabinet_id`: invite-файл в workspace + env `MZF_CABINET`/`MZF_HOME`, identity — данные журнала, не auth. Ревизовать journal-контракт, который сейчас выводит actor из authenticated ACP binding.
- [ ] **G0.5 — Нормализовать Audit Ledger.** Замкнутый enum (`accept|modify|reject|defer|verify|not_applicable`) + rationale; блоки markdown-AST + sha256; покрытие — set difference кодом; мигрировать 131 строку первого разбора и новые разборы. Закрыть этот аудит через ledger со 100% покрытием как dogfooding.
- [ ] **G0.6 — Host manifest.** Записать локальные .NET 10.0.405, Python 3.14.11, Lean 4.33.1, PowerShell 7.7.1, ОС/архитектуру; исправить `environment-manifest.json` (статус `declared_not_yet_observed_on_user_machine`). Не путать с CI-пинами.
- [ ] **G0.7 — ADR заморозки.** #125/#120 заморозить; security-код — optional hardened профиль, не удалять. Goose-probe **не обязателен**: Goose отсутствует (DEC-0009); оставить только как исторический optional тест, если появится.
- [ ] **G0.8 — Исправить карту/факты.** Добавить `recovered-historical-intake/2026-12-24/` и `providers/`; зафиксировать: в `science/results/` только EXP-001 baseline, EXP-002 без JSON-протокола; EXP-003/004 — протоколы/конфиги. Принятые исправления внести в следующий бриф/план.

### P1 — уточнения Workbench v0

- [ ] **G1.1a** Один C#-проект `Marfagenez.Workbench`, один exe `mzf` (CLI/MCP stdio); official MCP C# SDK pinned; net10.
- [ ] **G1.1b** Приглашение: invite-файл в workspace (`cabinet_id`, `role`, db path) + env; Main создаёт `cabinet.create`; identity — claimed запись журнала, не security.
- [ ] **G1.1c** Данные вне Git: `%MARFAGENEZ_HOME%/{workbench.db, cas/, workspaces/, invites/}`; SQLite WAL, single-writer, `BEGIN IMMEDIATE`, `busy_timeout`; append-only hash-chain events + проекции; backup/restore drill; внешний якорь head-хэша (Git-тег) — проверить необходимость в P1.
- [ ] **G1.2a** Goals — плоская таблица + deps-рёбра + cycle-check; WorkItems ссылкой на goal; `next` = ready ∧ deps done → (priority, aging, created_at); aging против starvation; reorder = priority + decision record. Не DAG-фреймворк.
- [ ] **G1.2b** FSM ≤7 состояний: proposed→ready→claimed→in_progress→review→accepted/rejected/cancelled; `stale` — флаг, не состояние; claim CAS через `UPDATE ... WHERE revision=?`; reviewer≠author; worktree на claim; file-claims advisory + UNIQUE.
- [ ] **G1.3** Durable mailbox/сообщения: типы, offline, ack, dedup UNIQUE(id); heartbeat = timestamp checkpoint; timeout → `stale` (не `dead`); эскалация reminder→reassign→Main. Handoff атомарен.
- [ ] **G1.4** Write-once CAS artifacts; artifact publication staging→fsync→rename→DB commit; overwrite/hash mismatch → FAIL; evidence с locator.
- [ ] **G1.5** Checkpoint/bundle v0: role, mission, WorkItem (acceptance/deps/status), next step, unread inbox, 5–10 refs, cursor, constraints; ≤~1500 токенов; bootstrap byte-replay 10/10; cold-start с frozen-вопросами.
- [ ] **G1.6** Один стабильный system prefix, роль — tool-ответом (`role.assume`); тот же процесс Main может встать в роль; отдельная сессия — только другой harness/модель. Подключить два доступных harnesses через универсальный адаптер (DEC-0010); конкретные имена — конфигурация, не код ядра.
- [ ] **G1.7** 7 базовых тестов до реальных harnesses: bootstrap replay; CAS race ровно один winner; mailbox dedup+offline; artifact immutability; cold-start replay; audit coverage gate; recovery failpoints staging→rename→commit.

### P1-parallel — math pilot

- [ ] **G2.1a** ~~Первый пилот: EXP-003 `CycleRecoveryBound` + контроль EXP-004; Core Lean+Batteries без mathlib.~~ **SUPERSEDED by DEC-0007 / G2.0.** Для нового MathGraph: mathlib pinned (аудит B); Windows cache — timeboxed spike; ≤2 леммы в первом срезе.
- [ ] **G2.1b** MathObject v0: canonical_form, symbols/types/units, assumptions, lean_ref (file+decl+toolchain hash), axiom audit, non-vacuity witness; maturity/review/applicability — метаданные; formal/computed/empirical/conjecture/counterexample не смешивать.

### P2 — lab, literature, admin rails

- [ ] **G3.4a** Лаборатория v0 = детерминированный runner (protocol JSON → worker → manifest → CAS); LLM только опциональная diagnosis/report, не исполнитель. Дизайн — Main/математик.
- [ ] **G3.4b** Mini/big — две lanes одного runner с priority class и budget cap; после big лаборатория берёт mini первыми; big не прерывать (кроме checkpointable пауз на границе батча); aging + дневной cap mini; fair-share между математиками; protocol_version + env manifest; старые runs — pinned env, несовместимость → UNKNOWN/VOID.
- [ ] **G3.4c** Литературный граф: критерий полезности = decision-delta; orphan → карантин; math-impacting рёбра ревьюит математик, queue-impacting — Main; библиография — прямая запись с выборочным ревью; pull `workspace.delta(cursor)`; первый шаг — ревью `recovered-historical-intake/2026-12-24/` и старого `kg/claims.jsonl`.
- [ ] **G3.4d** Литература/эксперимент привязаны к MathObject/claim; чужие источники через OpenAlex/Crossref со snapshot в CAS; бюджет-aware; лимиты перепроверить.
- [ ] **G3.3a** Реестр ролей сразу как данные (main/math/lab/literature/reviewer); новые роли — записью; один кабинет на агента с переключаемым role-profile.
- [ ] **G3.6 — Main autonomy rails.** Изменения контура = WorkItem + acceptance-тесты + CI + decision record + revert. **Обязательного внутреннего reviewer нет (DEC-0008);** внешний контроль — периодические аудиты владельца. Вместо reviewer: `gate_changed` событие в owner digest, planted-defect suite при изменении гейтов, decision log, обратимые изменения.
- [ ] **G3.7 — Integrity.** Write-once CAS, run manifest, append-only + hash-chain, frozen protocol hashes, single-writer, backup/restore drill, внешний якорь head-хэша (Git-тег); tamper-evident, не tamper-proof. Не называть это security-гейтом.
- [ ] **G3.8 — First work-benchmark.** Coding-agent continuity **не предрегистрирован** (`science/README.md`: intended/not implemented; файла нет). Сначала создать prereg в `evals/`, затем запускать; парно с science micro-benchmark (T1/T2); anti-Goodhart: sealed holdout, planted defects, внешний owner-аудит; метрика U — эвристика, не доказательство.
- [ ] **G3.9 — Метрики v0:** cold-start 10/10; lost/duplicate messages 0/0; tokens to first useful action (где есть usage, иначе tool-calls proxy); math provenance 100% accepted; coordination overhead vs single-agent baseline.

---

## Дополнения после внешнего поиска `Agent Workbench` (2026-12-24)

Принято по [разбору поиска](audits/2026-12-24-external-search-003-disposition.md). Исходный текст: [external-search-agent-workbench-003](audits/2026-12-24-external-search-agent-workbench-003.md).

### P1 — модель и транспорт Workbench

- [ ] **G1.1d — Разделить идентификаторы:** `CabinetId`, `HarnessInstanceId`, `SessionId`, `RoleProfileId`, `WorkItemId`, `AttemptId`. Кабинет и история задач переживают перезапуск harness/сессии; личность Main не меняется при `role.assume(profile)`.
- [ ] **G1.1e — Транспорт:** v0 = CLI + MCP stdio + общие SQLite WAL/CAS; core не зависит от MCP-соединения. Несколько stdio-процессов `mzf mcp` могут читать/писать одну базу. Локальный Streamable HTTP daemon — позже при измеренной потребности (push, много клиентов); HTTP только localhost + Origin check, без тяжёлой security.
- [ ] **G1.6a — ACP-адаптеры (опционально):** ACP — один из транспортов универсального адаптера (наряду с MCP/CLI/API). Проверять возможность и лимиты конкретного harness через profile/capabilities, а не через код под имя. ACP — для запуска/возобновления/отмены сессий; MCP/CLI остаётся основным доступом к Workbench. Не считать ACP полным доступом к внутреннему состоянию harness.
- [ ] **G1.6b — Меж-harness acceptance:** Main назначает задачу второму реальному harness через общий адаптер; bootstrap → задача/роль/контекст → сообщение Main → артефакт → принятие → перезапуск Workbench → оба кабинета/история восстановлены; повторная доставка/устаревшие попытки не создают дубликатов.

### P2/P3 — карта кода, научные источники, MathObject

- [ ] **G3.2a — Многоуровневая карта кода:** manifest файлов/модулей → symbols/deps → semantic links (Roslyn/LSP) → task-specific compact map. Использовать идеи Aider Repository Map (graph ranking в token budget), SCIP (interchange для C#/Rust/Python/TS/Java), Tree-sitter (инкрементальный fallback). Roslyn не переписывать; C#/PowerShell/Python/Lean первыми по реальному коду; Rust/TS позже.
- [ ] **G3.4e — Evidence-источники/стандарты:** OpenAlex (works/citations), Europe PMC (bio lit/full text/links), RO-Crate 1.3 (упаковка research objects), W3C PROV-O (provenance). Использовать как источники/формат экспорта; проверить лимиты/лицензии; не тащить RDF runtime. Три логических графа Code/Evidence/Math в одной БД с typed refs; link candidate только с объяснением decision-delta.
- [ ] **G2.1c — MathObject/оси:** отдельно formal correctness, computational check, empirical support, literature support, hypothesis/counterexample; не единый рейтинг. REANA — ориентир воспроизводимого исполнения, не установка. Первый сквозной научный цикл: `MathObject → Lean proof → ExperimentSpec → Run → Evidence → Updated MathObject`.
- [ ] **G3.4b (доп.)** mini-lane: ограничивать длительность приоритетной серии; fair round-robin/aging между математиками; big не голодает. LLM-экспериментатор — только диагностика/объяснение нестандартных ошибок; исполнение — детерминированный runner.

---

## Gate P1-science — научный контур с рабочими местами закрыт до математики (DEC-0009)

**Правило:** G2.0 (MathGraph migration/наполнение) и любая математическая работа начинаются только после выполнения этого gate. Схемы MathGraph и Literature/Publication Graph — часть контура, а не математическая работа. Подключение harnesses — универсальное (DEC-0010).

- [ ] **S1 — Workbench core.** `mzf` CLI + MCP stdio; SQLite WAL/CAS; кабинеты, роли, identity (invite/env), bootstrap/delta; Goals + WorkItems + Attempts; mailbox/ack/handoff; artifacts/evidence; checkpoints/events; Audit Ledger; Decision Log; recovery/backup; 7+ базовых тестов.
- [ ] **S2 — Рабочие места/роли.** Main, математик, литературный агент/научный граф, лаборатория/экспериментатор. Для каждого: role profile, доступные команды/views, права чтения/записи, inbox/outbox, что можно менять самому, что только предлагать. `role.assume(profile)` для Main; отдельные worker-сессии — по мере необходимости.
- [ ] **S3 — Универсальный адаптер harnesses (DEC-0015/0016).** Общий контракт (harness profile: transports MCP/CLI/ACP/API, model, workspace, event mapping, capabilities, version) + минимальный adapter. Реально DSH вызывает `mzf`; универсальный слой/профили для будущих harnesses сохранены. Внешний conformance Kilo/OpenCode/Devin не блокирует Gate; их подключение — опционально позже.
- [ ] **S4 — Audit/Decision/Goal loop.** Audit Ledger ingest → extraction → coverage set-diff → enum → goals/changes; Decision Log; owner-audit cadence; dogfood на последнем разборе; 100% coverage.
- [ ] **S5 — MathGraph v0 schema frozen.** 7 node types (definition, formula, claim, assumption, counterexample, proof, question) + 8 edges; separate status axes (formal/computational/empirical/literature/lifecycle); per-edge provenance/status; invariants; import rule «never raise status»; legacy_id/batch/commit/locator/hash/parser_version. Views/commands `mzf math list|show|depends|impact|evidence|gaps|delta`. Документ-схема + JSON schema/DDL.
- [ ] **S6 — Literature/Publication/Evidence graph v0 schema frozen.** Work, WorkVersion, Author, Venue, Citation, Dataset/Software, ProviderSnapshot, EvidencePassage, stance_edge (supports/refutes/uses/defines/mentions + quote/locator/hash/decision_delta); reuse `literature-schema.json` v1; typed xrefs to MathObject/claim; citation ≠ support; provider adapters later (OpenAlex/Crossref/DataCite/arXiv; Europe PMC deferred). Views/commands `mzf lit ...`; no graph GUI.
- [ ] **S7 — Graph boundaries/permissions.** CodeGraph (Roslyn), EvidenceGraph, MathGraph, Publication/LitGraph; одна SQLite с typed tables/xrefs; who can write/read each table; Main/math/lit/lab rights; candidate→verified transitions; orphan/quarantine; no dangling xrefs.
- [ ] **S8 — Graph validation/tests.** schema validation; no dangling refs; deterministic import; accounting/coverage; import never raises status; duplicate/merge requires explicit decision; planted false-PASS caught; candidate edges cannot become accepted without review.
- [ ] **S9 — Laboratory workspace contract.** ExperimentSpec → Runner → RunManifest → Artifacts → Result; protocol_version/env manifest; mini/big lanes; immutable results; LLM only diagnosis; deterministic runner interface (actual experiments after math).
- [ ] **S10 — Cold-start/restart/role acceptance (single-agent phase).** DSH + кабинеты/role-profile: bootstrap→task→message→artifact→accept→restart→recover; no duplicates; все workspace/роли восстанавливаются без истории чата. Внешний harness — после DEC-0016 фазы.

**Gate P1-science:** все S1–S10 закрыты; схемы MathGraph/Publication/Evidence v0 зафиксированы и проверены; после этого — G2.0 (миграция/наполнение MathGraph) и математическая работа.

---

## Требования владельца 2026-12-24 (goal round): цель, ресурсы, impact, роли

- [ ] **G5.1 — Общая цель и очередь как контекст всех ролей.** В `bootstrap` каждой роли — `project_goal` (L1–L4 + практическая полезность) и открытая очередь Main. Роли видят, но не редактируют; предложения — через сообщение/proposal. Реализовано в v0: `mzf bootstrap`; развить: inbox/предложения, версия/снимок очереди.
- [ ] **G5.2 — Практический контур.** В главной цели явно связать эволюцию с практическими задачами (архивация информации и др.) и измерять, насколько задача со временем выполняется лучше. В `project_goal` — поле/уровни + практическая ось.
- [ ] **G5.3 — Ресурсный выбор эксперимента.** Перед большим/малым экспериментом лаборатория выбирает CPU/GPU/движок/бюджет по данным: протокол, ожидаемая длительность, доступность, ограничения. Выбор + обоснование — в `ExperimentPlan`/`RunManifest`.
- [ ] **G5.4 — История оптимизаций.** Перед длительным большим экспериментом — попытка сократить длительность/стоимость; записывать варианты оптимизации, ожидаемый/фактический эффект, результат. Будущие аудиты и метрики должны видеть эту историю.
- [ ] **G5.5 — Impact-контур ролей.** Сценарии impact: математик → лаборатория/научный граф; научный/литературный граф → математика/лаборатория/Main; лаборатория → математика/научный граф; Main → очередь/решения. Записывать impact как evidence/artifact с ссылками и измерением относительно цели.
- [ ] **G5.6 — Ролевые тесты Main.** По очереди встать в Main/математика/литературного агента/экспериментатора, пройти сценарии сообщений, handoff, goal visibility, impact, конфликтов, потерь, дублей, перезапуска, отсутствия ресурса, неясного протокола. Проверить все доступные harnesses через универсальный адаптер.
- [ ] **G5.7 — Лабораторные проблемы.** Спроектировать и протестировать варианты: GPU недоступен, GPU занят, долгий big-run, таймаут, нехватка памяти, несовместимый протокол, прерванный run, дубликат результата, неверный ресурс. Записать решения/UNKNOWN.
- [ ] **G5.8 — Метрики оптимизации и практической пользы.** В аудитах/отчётах измерять: сокращение длительности/стоимости, долю успешных воспроизводимых прогонов, impact-связи, adoption, полезную работу со временем. Не смешивать с формальной истинностью.

---

## Прогресс реализации — 2026-12-24

- [x] **P0-Workbench v0 skeleton:** `src/Marfagenez.Workbench` + `mzf` CLI; SQLite WAL schema; 22 теста (`scripts/verify-workbench.ps1`).
- [x] **Audit Ledger v0:** ingest raw SHA-256, блоки, enum `accept|modify|reject|defer|verify|not_applicable`, coverage set-difference, close только при 100%.
- [x] **Goal Queue v0:** Goal с deps/priority/status; `next` с учётом зависимостей; `reorder`; `done`.
- [x] **Decision Log v0** и **Project Goal v0** (L1–L4 + практическая ось).
- [x] **Goal visibility:** `bootstrap` показывает project goal и открытую очередь всем ролям; `can_edit_goals` только у Main; роли могут предлагать.
- [x] **Схемы-черновики:** [MATHGRAPH-V0.md](spec/MATHGRAPH-V0.md), [PUBLICATION-EVIDENCE-GRAPH-V0.md](spec/PUBLICATION-EVIDENCE-GRAPH-V0.md), [EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md](spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md). Они ещё не проверены реализацией/ревью; это часть Gate P1-science.
- [x] **Второй срез Workbench:** `cabinet create/list` + invite/workspace, `work add/list/next/claim/heartbeat/done/fail/cancel` + Attempt, `msg send/inbox/ack` с idempotency, `artifact put/get/list` CAS, `checkpoint add/list`, `event list` hash-chain. `bootstrap --cabinet` показывает цель, очередь, work items и inbox. 41 тест проходит.
- [x] **Третий срез Workbench:** `harness_profile` + `adapter add/list/show`; таблицы/команды MathGraph (7 типов узлов, 8 рёбер, candidate links) и Publication/Evidence (work/version/evidence passage/stance edge). 53 теста проходят.
- [x] **Четвёртый срез Workbench:** `resource add/list`, `experiment add/list/show/plan/optimize/start/finish/plans/runs`, RunManifest; big-run не стартует без recorded optimization attempt. 63 теста проходят.
- [x] **Пятый срез:** `impact add/list`; сквозной ролевой сценарий `tests/Marfagenez.RoleScenarios` — 51 проверка: Main → математик → литература → лаборатория → impact/сообщения → Main; отказ GPU unavailable, отказ big-run без оптимизации, повторный claim, состояние после reopen.
- [x] **Audit Ledger dogfood:** реальный off-target аудит 151 блок → 151 `not_applicable` с обоснованием → coverage 151/151 → close; скрипт `scripts/dogfood-audit-ledger.ps1`.
- [x] **Права ролей:** goal/project-goal/work add при `--cabinet` требуют main; worker получает отказ; claim проверяет роль кабинета. Role scenario — 53 проверки.
- [x] **Импорт старого kg + валидация:** `math import-kg` читает definitions/claims, создаёт `imported_unverified` узлы с legacy data/provenance и candidate-рёбра; `math validate` проверяет dangling/formal-status. Временная БД: 153 узла/88 рёбер, 0 dangling; тесты 66+53.
- [x] **run.ps1 integration:** Workbench и role scenario проверки включены в `run.ps1 verify`; секция Workbench проходит. Полный `verify` пока останавливается позже на существующем ACP-тесте (`ObjectDisposedException` в BrokerBackedHarnessGroup), не на Workbench.
- [x] **Gate P1-science status:** [GATE-P1-SCIENCE-STATUS.md](spec/GATE-P1-SCIENCE-STATUS.md) — S1/S2/S5/S6/S9 в основном готовы; S3/S4/S7/S8/S10 частично; Gate не закрыт.
- [x] **Universal adapter profiles:** [UNIVERSAL-HARNESS-ADAPTER.md](spec/UNIVERSAL-HARNESS-ADAPTER.md) + `scripts/register-local-adapters.ps1`; зарегистрированы DSH 44.11.5 (installed_unverified), Kilo CLI 7.8.40 (installed_provider_blocked — provider 403), Devin (installed_unverified), OpenCode (candidate_unverified — CLI не найден). Реальный conformance не подтверждён.
- [x] **Восьмой срез + валидация:** lease/stale/requeue/release/handoff, event/artifact verify, graph role ACL, math/lit/experiment validate, stress suite 60 проверок; 82 Workbench + 57 role + 60 stress = 199 PASS; `run.ps1 verify` exit 0 (hardened optional вынесен); Gate P1-science закрыт для single-agent фазы.
- [x] **Отчёт:** [scientific-contour-validation-report.md](audits/2026-12-24-scientific-contour-validation-report.md), метрики — [stress-metrics.json](reports/2026-12-24-workbench-stress-metrics.json).
- [ ] **Пауза перед математикой:** production-импорт MathGraph/математическая работа не начаты; ждём решения владельца после отчёта.
