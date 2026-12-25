# Бриф для внешнего аудита: Graph V1 + целостность системы

**ID:** `EXT-AUDIT-BRIEF-GRAPH-V1-COHERENCE-001`
**Дата:** 2026-12-25
**Статус:** вход для внешнего аудита; не аудит, не канонический план и не решение.
**Репозиторий:** <https://github.com/mak777uh/marfagenez>
**Ветка:** `plan/agent-first-20261224`
**Снимок кода:** [`86b0e9bf076ac229ec7c51bc686aa9127a3b4ced`](https://github.com/mak777uh/marfagenez/commit/86b0e9bf076ac229ec7c51bc686aa9127a3b4ced)
**Текущий HEAD:** `86b0e9bf0` (этот бриф — только документ; код на снимке выше).
**Проверки на снимке:** **98 Workbench + 57 role + 79 stress = 234 PASS**; `run.ps1 verify` exit 0.
**Локальные данные:** `C:\MarfagenezData\workbench.db` и `C:\MarfagenezData\cas`; на снимке — 11 goals, 5 кабинетов, 1 legacy audit (151 blocks).

---

## 1. Задача этого аудита

Нужен независимый аудит двух связанных вещей:

1. **Graph V1 design** — проверить основу для `MATHGRAPH-V1.md` и `PUBLICATION-EVIDENCE-GRAPH-V1.md`, внешние факты/стандарты и пилот, не переоткрывая уже принятые решения без конкретного дефекта.
2. **System coherence / continuity** — ответить на вопрос владельца: как связать роли/кабинеты, code map, Workbench, очереди, audit, experiments, MathGraph, Scientific Graph и контекст агентов в **одну систему, которая не забывает части и улучшается по ходу работы**.

Аудитор должен принести:

- проверяемые факты с источниками/датами, а не пересказ памяти модели;
- конкретные замечания `[must-fix]`, `[should-change]`, `[question]`, `[note]`;
- минимальные рекомендации, совместимые с Windows 11, C#/.NET 10, SQLite + CAS, без тяжёлых платформ;
- отдельно — **карту связности** и список мест, где система вероятнее всего развалится на независимые подсистемы.

---

## 2. Что уже принято владельцем

### 2.1. Границы и решения

- [DEC-0019](../DECISIONS.md) — графы проектируются с первых принципов; старый формат и 100% старого KG не канон. `marfagenez1/` — read-only архив, `recovered-historical-intake/` — preservation quarantine. Математика идёт первой; внешние harnesses позже.
- [DEC-0020](../DECISIONS.md) — владелец принял **D1–D8 как basis** для V1:
  - **D1-C:** `Concept`, `Assertion(kind)`, `ProofRecord`, `EvidenceRef`; `question/gap` → WorkItem; определения связываются с Concept через `defines`.
  - **D2-C:** раздельные словари: математические логические рёбра; proof-link enum (`formalizes`, `proves_under_assumptions`, `weaker_case`, `adjacent_model`); stance-рёбра SciGraph; citation — отдельно. Legacy edge types — только mapping/hints.
  - **D3-C:** `accepted` — событие/запись решения, не глобальная истина; formal/computational/empirical/literature — вычисляемые views; Main может принимать при машинно-проверяемом основании; владелец может отозвать и делает spot-audit. `truth`-оси нет.
  - **D4-C:** нулевое наследование legacy-статусов; только текст + provenance + aliases; routing manifest с bucket `deferred`; `legacy_payload` не про мир.
  - **D5-C:** минимальный Scientific Graph: `Work`, `WorkVersion`, `ProviderSnapshot`, `EvidencePassage`, `StanceEdge`, `Citation`; Author/Venue/Dataset/Software пока JSON-атрибуты; одна БД; общая таблица Assertion с `domain=math|empirical` только с жёсткими domain-инвариантами.
  - **D6-C:** `locator_verified` (машинно: точная цитата/селекторы/hash) + `stance_verified` (семантически: reviewer ≠ proposer, Main в другом кабинете, spot-audit владельца); `decision_delta` обязателен для supports/refutes; citation ≠ support; противоречия сохраняются обеими сторонами.
  - **D7-C:** SQLite + CAS; append-only events + immutable revisions; graph tables — projections; текущие v0 `math_*`/`publication_*` — заменяемый скелет после CAS-снапшота; graph DB/RDF/vector DB — не сейчас.
  - **D8-C:** пилот — `DEF-11`, `F-013`, `C-007`, `F-018`, `L-042`; цель — проверить `defines`, `lean_checked`, `refutes`, `supersedes`, assumptions, locator/stance.
- [DEC-0021](../DECISIONS.md) — Q9: в CAS постоянно хранить собственные/явно разрешённые материалы; для остальных — metadata, ссылка/ID, короткие цитаты с locator/hash; полные тексты без разрешения не сохранять; ключи/секреты вне графа.
- [DEC-0008](../DECISIONS.md) — Main автономен; внешние аудиты владельца; spot-audit/отзыв владельца.
- [DEC-0012](../DECISIONS.md) — каждая роль видит project goal и очередь Main’а read-only.

### 2.2. Присланный аудит-рекомендация

[spec/GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md](../spec/GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md) — 999 строк детальных рекомендаций и вопросов владельцу. Это **рекомендация**, не решение; решения — только в DECISIONS.

### 2.3. Вопросник

[spec/GRAPH-DESIGN-OPEN-QUESTIONS.md](../spec/GRAPH-DESIGN-OPEN-QUESTIONS.md) — 163 вопроса (`M-01…M-78`, `S-01…S-43`, `X-01…X-22`, `L-01…L-20`) со ссылками на контур, старые графы и текущий код. После DEC-0020/0021 часть закрыта, но вопросы всё ещё полезны как карта неясностей; не считать их все открытыми.

---

## 3. Контекст контура (для аудитора)

### 3.1. Документы верхнего уровня

- [README.md](../README.md) — платформа, entrypoint, команды.
- [KERNEL.md](../KERNEL.md) — неизменяемые правила и научные статусы.
- [GOAL-QUEUE.md](../GOAL-QUEUE.md) — активные C1–C10 и Gate.
- [DECISIONS.md](../DECISIONS.md) — решения владельца (DEC-0001…0021).
- [AUDIT-POLICY.md](../AUDIT-POLICY.md) — как проводятся внешние аудиты.
- [BOUNDARIES.md](../spec/BOUNDARIES.md) — immutable archive, active write scope, runtime data.
- [RISK-REGISTER.md](../RISK-REGISTER.md), [BASELINE.md](../BASELINE.md), [environment-manifest.json](../environment-manifest.json).
- [reports/2026-12-25-wave0-validation.md](../reports/2026-12-25-wave0-validation.md) — текущая проверка Wave 0/контура.
- [audits/2026-12-25-external-audit-normal-contour-006-intake.md](2026-12-25-external-audit-normal-contour-006-intake.md) — последний внешний аудит и его intake.

### 3.2. Контракты и текущий код

- [spec/WORKBENCH-V0-CONTRACT.md](../spec/WORKBENCH-V0-CONTRACT.md) — SQLite/CAS, кабинеты, work items, mailbox, events, math/lit tables, MCP/CLI.
- [spec/CODE-INTELLIGENCE-CONTRACT.md](../spec/CODE-INTELLIGENCE-CONTRACT.md), [OWNED-CODE-INTELLIGENCE.md](../spec/OWNED-CODE-INTELLIGENCE.md) — CodeGraph отдельно от MathGraph.
- [spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md](../spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md), [OUTCOME-TAXONOMY.md](../spec/OUTCOME-TAXONOMY.md) — ExperimentSpec/Plan/Optimization/RunManifest/статусы результатов.
- [spec/TASK-CONTRACT.md](../spec/TASK-CONTRACT.md), [TASK-JOURNAL-CONTRACT.md](../spec/TASK-JOURNAL-CONTRACT.md), [TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md](../spec/TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md) — задачи/журнал/восстановление.
- [spec/HARNESS-CONTRACT.md](../spec/HARNESS-CONTRACT.md), [UNIVERSAL-HARNESS-ADAPTER.md](../spec/UNIVERSAL-HARNESS-ADAPTER.md), [ACP-ADAPTER-CONTRACT.md](../spec/ACP-ADAPTER-CONTRACT.md) — роли/harness/MCP.
- Исходники: [src/Marfagenez.Workbench/Program.cs](../src/Marfagenez.Workbench/Program.cs) (таблицы, команды), [ContextBundle.cs](../src/Marfagenez.Workbench/ContextBundle.cs), [MapDigest.cs](../src/Marfagenez.Workbench/MapDigest.cs), [McpServer.cs](../src/Marfagenez.Workbench/McpServer.cs), [LabRunner.cs](../src/Marfagenez.Workbench/LabRunner.cs), [BackupRestore.cs](../src/Marfagenez.Workbench/BackupRestore.cs), [GoalExport.cs](../src/Marfagenez.Workbench/GoalExport.cs), [AuditParser.cs](../src/Marfagenez.Workbench/AuditParser.cs).
- [run.ps1](../run.ps1) — `verify`, `doctor`, `code`, `mzf`; [scripts/](../scripts).

### 3.3. Legacy archive (read-only)

- [marfagenez1/kg/INDEX.md](../marfagenez1/kg/INDEX.md) — 1644 nodes / 1624 edges.
- [marfagenez1/kg/meta.json](../marfagenez1/kg/meta.json) — `human_confirmed: []`, `verified_agent: 1508`, counts by epistemic/provenance, 18 edge types.
- [claims.jsonl](../marfagenez1/kg/claims.jsonl), [definitions.jsonl](../marfagenez1/kg/definitions.jsonl), [nodes.jsonl](../marfagenez1/kg/nodes.jsonl), [graph.json](../marfagenez1/kg/graph.json).
- [literature-schema.json](../marfagenez1/kg/literature-schema.json), [bridges.jsonl](../marfagenez1/kg/bridges.jsonl), [candidates.jsonl](../marfagenez1/kg/candidates.jsonl), [evidence_paths.json](../marfagenez1/kg/evidence_paths.json), [contradictions.graph.json](../marfagenez1/kg/contradictions.graph.json), [reachability-report.json](../marfagenez1/kg/reachability-report.json).
- [lab/lean-formula-links.json](../marfagenez1/lab/lean-formula-links.json) — **не** запускать/менять архив; только читать.
- [recovered-historical-intake/2026-12-24/README.md](../recovered-historical-intake/2026-12-24/README.md), [LAWS-FROM-LITERATURE.md](../recovered-historical-intake/2026-12-24/literature/LAWS-FROM-LITERATURE.md), [ACCEPTANCE-v0.1.md](../recovered-historical-intake/2026-12-24/checks/ACCEPTANCE-v0.1.md).
- **Provenance:** `5d8b306e…` отсутствует в локальной истории; default `MathImportKg` исправлен на `6cacb8f7d13f7c2675c3c529e033e4782a521ccb`; blob `kg/claims.jsonl` совпадает с архивом. `recovered` README также указывает tree `9b873e3ba446b1f8f33e2a19b80f55d4795318fc`.

### 3.4. Уже существующие попытки связать систему

Работает/есть:

- **Event log + hash chain + backup/restore** (`event`, `BackupRestore.cs`) — техническая целостность;
- **Goal queue в БД + `goal export-md`** — но `GOAL-QUEUE.md` всё ещё ручной документ; синхронизация не автоматизирована;
- **Кабинеты/роли, WorkItems, mailbox, checkpoints** — но привязка WorkItem к code/math/evidence/run не формализована;
- **ContextBundle** — собирает role, goal, work, inbox, checkpoints, optional code map digest; `cursor` = event seq; token budget/length policy не заморожены;
- **MapDigest** — inventory + git freshness heuristic; code map пока не связан с MathGraph/WorkItem;
- **MCP stdio** — read + bound-cabinet mutating tools для части Workbench;
- **LabRunner v0** — реальный процесс → stdout/stderr в CAS → run manifest; нет engine-specific pinning/protocols;
- **Audit Ledger** — markdown blocks + disposition history; не все audit→goal/work/decision связи формализованы;
- **MathGraph/Publication Graph** — v0-таблицы и CLI есть, но наполнения нет; DEC-0020 только задаёт основу.

---

## 4. Audit track A — Graph V1 facts, standards, and critique

Нужно **проверить внешние факты и предложения из рекомендации**, а не принять их на веру. Для каждого факта указать URL, дату проверки и уверенность.

### A1. Provider / graph facts

- **OpenAlex:** актуальные способы доступа (API key/лимиты/платный/бесплатный pool), лицензия данных, типы связей (citation/formalization/retraction/withdrawal/version/etc.), разница между concepts/topics; подтвердить/опровергнуть утверждения из рекомендации.
- **Crossref:** metadata, retraction/correction/update relations, Retraction Watch integration, ограничения и условия.
- **DataCite / arXiv:** версии/relations (IsVersionOf и т.п.), идентификаторы, лимиты/условия.
- **Kùzu и graph DB:** статус проекта, альтернативы, нужна ли вообще graph DB при оценке масштаба; аргументы за SQLite recursive CTE/FTS5.
- **Провайдеры первого этапа:** OpenAlex → Crossref → arXiv → DataCite; Europe PMC/OpenCitations — позже? Достаточно ли для v1?

### A2. Standards — что брать, что нет

Проверить применимость и минимальный набор понятий из:

- PROV-O (Entity/Activity/Agent; provenance);
- Nanopublications / trusty URIs / content-hash identity;
- CiTO (citation intent) vs stance-рёбра EvidencePassage→Assertion (citation ≠ support);
- SEPIO / evidence ontology — полезно ли, не тяжело ли;
- W3C Web Annotation (TextQuoteSelector/TextPositionSelector) — для locator;
- RO-Crate — только экспорт-пакет или внутренняя модель?;
- OpenMath / MathML / OMDoc — что реально нужно для представления формул; не делать LaTeX каноном без альтернативы;
- SKG-IF / JSON-LD — нужен ли внешний интерфейс сейчас.

**Требование:** не тащить RDF-стек/OTool/новые платформы; максимум — заимствовать минимальные поля/идеи.

### A3. Lean proof provenance

- Точный минимальный набор полей `ProofRecord` для pinned replay: Lean toolchain, mathlib rev, lake manifest hash, source file/declaration/hash, axioms, non-vacuity, executor/time/result.
- Команды/инструменты: `#print axioms`, `lean4checker`/`lean4lean`, проверка `sorry`/`native_decide`, проверка non-vacuity; что доступно на Windows; mathlib cache ограничения.
- Какие аксиомы допустимы по умолчанию; когда нужен waiver; как показывать `checked_extra_axioms`.
- `DEF-11` (core Lean без mathlib) как первый пилот — подтвердить, что это разумный де-риск; `F-013`/`F-018` как следующий шаг с mathlib.

### A4. Adversarial critique D1–D8 and pilot

- Найти противоречия/пропуски в D1–D8; пометить `[must-fix]`, `[should-change]`, `[question]`, `[note]`.
- Проверить, не ломает ли D5-C (`Assertion domain=math|empirical`) разделение графов; если ломает — предложить минимальную защиту (отдельные views/таблицы/инварианты).
- Проверить статусы, provenance, IDs, `supersedes`, `equivalent_to`, `depends_on` cycles, `decision_delta`, `stale`/impact, contradiction handling.
- Проверить пилотные объекты `DEF-11`, `F-013`, `C-007`, `F-018`, `L-042` на представительность и наличие необходимых полей/связей.
- Проверить legacy mapping: 18 старых edge types, `verified_agent`, `epistemic`, `evidence.strength`, `literature-schema`, `candidates/bridges` — что реально переносить, что оставить `deferred`.

---

## 5. Audit track B — System coherence / continuity (главный новый вопрос)

**Вопрос владельца:** «Мы создаём довольно сложную систему с большим количеством сущностей, но у нас есть терминалы ролей, карта кода и все остальные части. Можем ли мы связать всё это в единую систему, которая не будет забываться и разваливаться, и будет улучшаться по ходу нашей деятельности? Мы уже это делаем или нет?»

Нужно ответить не лозунгом, а архитектурой и проверками:

- что уже даёт связность;
- где сейчас разрывы;
- какой минимальный «позвоночник» (spine) связать всё без новой платформы;
- какие механизмы заставят систему замечать stale/забытое и учиться на своей работе.

### 5.1. Что уже есть

См. §3.4 и [WORKBENCH-V0-CONTRACT.md](../spec/WORKBENCH-V0-CONTRACT.md), [GOAL-QUEUE.md](../GOAL-QUEUE.md), [DECISIONS.md](../DECISIONS.md), [reports/2026-12-25-wave0-validation.md](../reports/2026-12-25-wave0-validation.md).

Коротко: event log и backup/restore; goals в SQLite; кабинеты/роли/WorkItems/messages/checkpoints; ContextBundle; MapDigest; MCP; LabRunner; Audit Ledger; v0 graph tables. Но это пока **набор механизмов**, а не доказанная единая модель связности.

### 5.2. Вопросы COH-01…COH-21

- **COH-01. Система записи.** Что является каноническим источником истины для каждой области: Workbench events/DB, CAS, git/Markdown, CodeIntelligence index, MathGraph/SciGraph, Audit Ledger, RunManifest? Где допустимы производные проекции и как это обозначить, чтобы не было двух правд?
- **COH-02. Позвоночник связей.** Какие общие сущности/ссылки нужны всем подсистемам (entity registry, typed refs, provenance, actor/cabinet, goal/work/run/evidence/assertion/artifact)? Что должно быть общим, а что — domain-specific?
- **COH-03. Роли → работа → результат.** Как кабинет/роль получает задачу, как WorkItem ссылается на code/math/evidence/run/audit, как закрытие задачи требует acceptance/evidence, и как это видно в одном запросе?
- **COH-04. Изменения и сигналы.** Как подсистемы узнают об изменениях друг друга (event cursor, projections, WorkItems, notifications, periodic check) — без event bus/новой платформы? Что происходит, когда MathGraph-assertion меняет статус или CodeMap становится stale?
- **COH-05. ContextBundle как память.** Достаточно ли ContextBundle для восстановления после сброса контекста/новой сессии? Что в него входит обязательно (роль, goal, running work, unread inbox, checkpoints, graph neighborhood, freshness, unresolved conflicts, audit dispositions)? Что можно догрузить? Как избежать перегрузки и silent truncation?
- **COH-06. Cold-start / continuity.** Как измерить, что новая сессия восстанавливает ту же картину: acceptance-инварианты, cursor, unresolved conflicts, ownership, next action? Что должно быть durable после завершения сессии?
- **COH-07. Кто и что пишет.** Какие права у Main/математика/литературы/lab/worker/system на WorkItems, graph nodes/edges, evidence, queue? Как proposals отличаются от accepted? Как предотвращать «каждый пишет в свою базу и теряет чужое»?
- **COH-08. Глобальная карта.** Как построить актуальную карту всей системы (не только code map) из БД/графов: где цели, роли, active work, незакрытые аудиты, pending dispositions, stale, blocked? `mzf status` / отдельный `system brief`?
- **COH-09. Observability.** Какие глобальные health-метрики нужны: event lag, backup age, stale work, unacked messages, unresolved conflicts, orphan artifacts, code freshness, pending audit blocks, aging goals, failed runs? Кто и когда их видит?
- **COH-10. Staleness / decay.** Как система замечает, что code map устарел, graph-view stale, Lean proof больше не replay-ится после смены toolchain, evidence отозвано, provider snapshot устарел? Кто запускает revalidation и что показывается как UNKNOWN/STALE?
- **COH-11. Audit → improvement loop.** Как audit finding → disposition → goal/work item → decision → change → test → report → updated docs? Где гарантия, что finding не потерян? Как измерять adoption/closed-loop, а не только количество отчётов?
- **COH-12. Self-improvement.** Какие механизмы обратной связи допустимы (retrospective events, lesson/checkpoint, updated heuristics, new tests), а какие — нет (автономное изменение правил/архива без DEC, self-referential unbounded autonomy)?
- **COH-13. Документы vs БД.** `GOAL-QUEUE.md`/`DECISIONS.md`/README и DB сейчас могут расходиться. Что канон: DB → generated Markdown или git → import? Как избежать дрейфа и устаревших дублей? Нужен ли `verify` на sync?
- **COH-14. Git ↔ runtime.** Как связывать код-коммиты, WorkItem, artifact CAS, run manifest, code-map snapshot, graph revision? Нужна ли таблица commit/ref и как обновлять freshness?
- **COH-15. Cross-domain lineage.** Можно ли пройти путь: owner goal → role task → code change/Lean proof → math assertion → evidence/publication/run → decision/outcome → updated queue? В обе стороны? Где хранить промежуточные xrefs?
- **COH-16. Contradictions/conflicts.** Как глобально видеть противоречия между math assertions, evidence, run results, old audit? Кто назначает resolution; как не потерять обе стороны? Как conflict view попадает в ContextBundle?
- **COH-17. Freshness/verify gates.** Какие проверки времени/свежести входят в `run.ps1 verify`, какие — отдельный periodic/health check? Что делать, если graph/code/evidence stale, но тест проходит?
- **COH-18. Owner visibility.** Что владелец должен видеть одним взглядом (система записи, active goals, риски, stale, unresolved, открытые вопросы, review backlog)? Как не утонуть в 163 вопросах/длинных документах?
- **COH-19. Onboarding/start-here.** Как новый агент/роль/люди находят актуальный контекст: какие generated-документы/виды, что читать первым, что устарело? Нужен ли «system brief» от БД?
- **COH-20. Scale & navigation.** Когда сущностей станет много, как искать и не терять связи (FTS, typed xref, tags/topics, graph neighborhood, cursor/delta)? Без graph DB/нового UI — что минимально нужно?
- **COH-21. Enforcement.** Что делать структурно (FK, event transactions, contract tests, generated projections, `verify`), а что — дисциплиной? Какие 3–5 проверок дадут максимум против разваливания? Что не автоматизировать, чтобы не построить хрупкий комбайн?

### 5.3. Что должен вернуть аудитор по coherence

1. **Текущая карта связности** (текст/диаграмма): узлы, потоки, какие связи реальны, какие декларируются, но не проверяются.
2. **Топ-5–10 мест фрагментации** с конкретными сценариями «часть забыта / знания расходятся / роль не видит / stale не замечается».
3. **Минимальный позвоночник (spine):** какие 5–8 общих сущностей/полей/событий/views нужны, без введения новых платформ; как они ложатся на текущий SQLite/CAS/Workbench.
4. **3–5 низкозатратных механизмов принуждения** (contract tests, generated docs, health command, stale flags, event projections) и где их добавить в текущий `run.ps1 verify`/Workbench.
5. **Порядок внедрения на 30 дней** с ожидаемыми метриками: что улучшается, как измерить.
6. Явно: что из этого уже есть, что частично, что отсутствует. Не переписывать D1–D8 без `[must-fix]` и доказательства противоречия.

---

## 6. Audit track C — legacy and pilot checks

- Проверить, что `5d8b306e…` отсутствует, `6cacb8f7…` — корректный commit для `marfagenez1/kg/*`; tree/recovered привязки не смешивать.
- Проверить provenance полей DEF-11/F-013/F-018/C-007/L-042 и их пригодность для пилота; `L-042` — реальный `L-…` claim/литературный record, не `Work`; как это ложится на D5/C.
- `DEF-11` core Lean без mathlib: проверить, что он действительно даёт lean_checked non-vacuous proof и negative controls без mathlib; не запускать архив, только читать/перепроверять в отдельном pinned-проекте.
- `lean-formula-links.json` в `marfagenez1/lab/` (не в `kg/`): enum formalizes/proves_under_assumptions/weaker_case/adjacent_model; проверить, что это хороший источник для ProofRecord-link, но статусы не наследуются.
- Проверить, что старые `epistemic/provenance/strength` не всплывают как новая истина; `legacy_payload` и `deferred` реально представлены.
- Проверить, что `candidates/bridges/evidence_paths/contradictions/reachability` не импортируются как истина; только `derived_hint`/candidate.

---

## 7. Формат ответа аудитора

Пожалуйста, оформить результат отдельным документом (Main сохранит его в `audits/`) в таком виде:

1. **Краткий вердикт:** что можно freeze после устранения замечаний; что блокирует; какие вопросы остались владельцу.
2. **Проверенные факты:** таблица `claim | status (confirmed/refuted/unclear) | source+date | confidence`. Без URL/даты — `opinion`, не факт.
3. **Замечания по D1–D8 и V1:** ID, severity (`must-fix/should-change/question/note`), evidence, предлагаемое минимальное изменение.
4. **Coherence-аудит:** карта, риски фрагментации, позвоночник, механизмы, метрики, 30-дневный порядок.
5. **Legacy/pilot:** что переносить/отложить/карантин, проверка commit/tree/pilot.
6. **Вопросы владельцу** (если остаются) — минимальный список с вариантами; не 163 пункта.
7. **Что не делать:** избегать RDF/graph DB/новых платформ/автоматического proof search/полной миграции 1644 узлов без отдельного решения.

**Ограничения:** не исполнять `marfagenez1/` и recovered-скрипты; не менять архив; не принимать рекомендации как решения владельца; не переоткрывать DEC-0020/0021 без конкретного противоречия; не считать отсутствие проверки доказательством корректности. Все внешние утверждения — с URL и датой проверки.

---

## 8. Воспроизведение

```powershell
pwsh ./run.ps1 verify
pwsh ./run.ps1 mzf status
pwsh ./run.ps1 mzf context-bundle --cabinet cab-main --db C:\MarfagenezData\workbench.db
pwsh ./run.ps1 mzf map-digest --workspace C:\Users\Admin\source\repos\marfagenez
```

Для этого брифа достаточно чтения репозитория, запуска `verify`/`status` и независимых проверок; архив не исполнять. `workbench.db` на машине владельца может отличаться от снимка — если факт зависит от неё, указать это отдельно.

*Бриф — живой; после ответа аудитора Main превращает выводы в DECISIONS/V1/план и обновляет ссылки.*
