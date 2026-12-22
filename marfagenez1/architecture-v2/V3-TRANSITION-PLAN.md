# Переход к Marfagenez v3: Agent-Native Scientific Environment

**Статус:** проект перехода / RFC для независимого аудита  
**Версия документа:** 0.1  
**Дата:** 2026-12-22  
**Целевая ветка:** `master`  
**Назначение:** единый технический план перехода от текущего смешанного v1/v2 контура к одной целевой агент-нативной научной среде. Это не заявление о реализованной архитектуре: решения ниже — проект, подлежащий проверке и уточнению.

---

## 0. Краткое решение

Мы не строим «ещё один слой» рядом с существующими системами. Цель — постепенно заменить операционный контур одной архитектурой **Marfagenez v3**, сохранив научные данные, доказательства, результаты экспериментов, формальные утверждения, историю происхождения и возможность воспроизведения.

Целевая система — единое локальное ядро с чёткими внутренними модулями:

1. **Agent Runtime** — задачи, агенты, leases, orchestration, сообщения и управление инструментами.
2. **Research Core** — долговременные объекты исследования, SQLite metadata/event log, content-addressed artifacts, связи графа.
3. **Scientific Runtime** — литература, evidence, claims, модели, формализация, preregistration, эксперименты и анализ.
4. **Verification & Evolution** — проверки, независимая рецензия, evals, измерение качества среды и контролируемое улучшение.

На старте это модули одного приложения/процесса и одной базы, а не микросервисы. Границы должны позволять позднее выделить процессы, если появятся доказанные причины: конкурирующая нагрузка, отказоустойчивость, безопасность или независимые toolchain.

**Главный принцип:** агент не является источником истины. Источником истины являются версионируемые объекты, события, артефакты, происхождение данных, проверки и независимые воспроизводимые процедуры.

Документ объединяет выводы двух аудитов Agent-Native Blueprint и V3 Audit, текущие контракты `architecture-v2/` и последующую архитектурную оценку. Он специально различает подтверждённые наблюдения, гипотезы аудита и решения, которые ещё требуют эксперимента.

## 1. Цели и критерии успеха

### 1.1 Цели

- Один основной агент и несколько долгоживущих специализированных исполнителей могут работать над общим исследовательским состоянием без потери контекста и конфликтов.
- Агент получает минимально достаточный контекст для конкретной задачи, а не весь репозиторий и все документы.
- Любое значимое действие имеет структурированную спецификацию, входы, права, бюджет, результат и receipt.
- Состояние задач, попыток, артефактов и исследований восстанавливается после остановки процесса или машины.
- Литературные источники, цитаты, измерения, claims, модели, theorem links и experiment runs связаны происхождением, но не смешиваются в один «факт».
- Проверки выбираются по зависимостям изменённых объектов; дорогие проверки запускаются адресно, а научные длительные эксперименты не отменяются случайным push.
- Самоулучшение среды допускается только через измеряемые предложения, независимые evals, версии и откат.
- Существующие научные результаты и сырые данные сохраняются и могут быть связаны с новыми объектами.

### 1.2 Измеримые критерии приёмки

До оптимизации фиксируем baseline, затем сравниваем:

| Область | Метрика | Критерий перехода |
|---|---|---|
| Надёжность задач | потерянные/дублированные завершения | 0 в fault-injection тестах |
| Восстановление | незавершённые задачи после рестарта | восстановимы с явным состоянием попытки |
| Provenance | артефакты без входов/версии инструмента | 0 для новых production runs |
| Научная честность | неизвестные/непроверенные статусы превращены в pass | 0 |
| Проверки | missed required checks на frozen suite | 0 на release profile |
| CI | отменённые независимые научные runs | 0 по политике |
| Контекст | токены/байты фактического prompt payload | измеряются по задаче и версии builder |
| Производительность | p50/p95 времени task dispatch, context build, verification | baseline и budget устанавливаются измерением |
| Данные | checksum mismatch при миграции | 0 |
| Эволюция | регрессия frozen evals после изменения среды | изменение не принимается |

Численные бюджеты времени и ресурсов не задаём произвольно. Сначала измеряем на целевой машине и CI, затем устанавливаем предупреждения, после калибровки — пороги.

### 1.3 Не-цели

- Не переписывать сразу весь научный код и все эксперименты.
- Не превращать каждый модуль в отдельный сервис.
- Не заменять научную верификацию LLM-судьёй.
- Не считать количество выполненных действий метрикой научного прогресса.
- Не переносить все старые Markdown-файлы в новую БД без классификации.
- Не удалять старые данные, логи, ветки или результаты ради «чистоты».
- Не делать автоматическое принятие новых законов или изменение критериев доказательства.
- Не объявлять v3 готовой после появления схемы БД или зелёного unit test.

## 2. Что показали аудиты и как трактуем доказательства

Аудиты описывают проблемы в следующих группах:

### 2.1 Контекст и память

- Большой корпус инструкций и документации может создавать избыточный prompt.
- Роли и правила распределены по множеству файлов; handoff-документы могут устаревать.
- Важные процедурные знания хранятся в прозе, а не в исполняемых контрактах.
- Не хватает измерения фактического контекста, который реально попадает агенту.

**Решение:** progressive disclosure, Context Builder, четыре слоя памяти, короткий bootstrap, машинная карта репозитория и eval качества контекста. Не удалять документы до доказательства, что их содержание перенесено или не нужно.

### 2.2 Проверки и CI

- Аудиты указывают на большое число preflight/check вызовов, повторные дорогие проверки, последовательное выполнение и неочевидные бюджеты.
- Указан риск отмены длительных workflow через `cancel-in-progress`.
- Диагностика по grep логов ненадёжна; результаты проверок могут не иметь постоянного структурированного receipt.
- Не все checks имеют машинные ActionSpec/owner/input contracts.
- Есть риски flaky checks, неполной отчётности bypass и ложных ошибок в чистых worktree.

**Решение:** Verification Engine на графе зависимостей, структурированные receipts, профили fast/standard/full, сохранение логов, классификация N/A и явный учёт bypass. ML может ранжировать порядок, но не может самостоятельно пропускать обязательные проверки.

### 2.3 Runtime и координация агентов

- Нужны durable task state, attempt history, leases, heartbeat, fencing tokens, idempotency и восстановление после падения.
- Push/notification канал к агенту не должен зависеть от конкретной оболочки терминала.
- Нужны owner inbox, явные вопросы и истечение TTL без неявного «считаем ответом».
- Примеры кода из аудита для terminal bus нельзя переносить буквально: отмечены риски раннего ack, неатомарных select/update, изменения состояния в обход event log и отсутствия fencing.

**Решение:** единый Task Runtime и event-driven delivery с at-least-once + идемпотентной обработкой, атомарными переходами, fencing и аудитом.

### 2.4 Хранилище и данные

- Состояние, очереди, политика и история смешаны в Markdown/JSON/SQLite/Git.
- Есть риск дублирования схем и дрейфа между seed DB и runtime DB.
- Репозиторий содержит большие данные/логи/временные артефакты, которые нельзя механически удалить.
- Нужны immutable artifacts, content addressing, provenance и manifest миграции.

**Решение:** SQLite для транзакционного metadata/event log; CAS для больших бинарных/текстовых артефактов; Git для кода, схем, решений и малых reviewable текстовых объектов. Единая миграция и checksum manifest.

### 2.5 Архитектурная карта и инструменты

- Текущие карты могут быть hardcoded/stale и пропускать динамические инструменты.
- Пустой registry действий и неполное покрытие инструментов делают невозможным надёжный выбор проверок.
- Regex-проверки prose подвержены Goodhart's law.
- Нужен typed dependency graph, а не один список файлов.

**Решение:** декларативные ActionSpec и multi-graph карты с источниками, confidence, parser version и hash cache. Regex оставить только для простых локальных lint условий, не как доказательство корректности архитектуры.

### 2.6 Научная модель

Научные сущности нельзя смешивать: публикация ≠ evidence ≠ claim ≠ модель ≠ измерение ≠ результат эксперимента ≠ theorem. Связи должны сохранять контекст, единицы, условия, метод, происхождение и статус.

**Решение:** отдельная научная онтология и provenance graph; отрицательные результаты, null, N/A, противоречия и неопределённость — полноценные состояния.

### 2.7 Важная оговорка о статусе находок

Часть аудиторских пунктов подтверждалась чтением текущих файлов (например, hardcoded пути в repo map, пустой actions registry, cancel-in-progress в workflow, write-команды в pre-commit). Часть цифр различалась между аудитами/снимками: например, число preflight вызовов было 302 в одном описании и 303 при пересчёте; количество функций также расходилось. Некоторые заявленные runtime bugs не были воспроизведены и не должны считаться установленными фактами.

До реализации каждый пункт получает статус:
- `CONFIRMED` — воспроизведён или прямо подтверждён текущим кодом;
- `PLAUSIBLE` — правдоподобен, но нужен reproduction;
- `STALE` — относился к предыдущему снимку;
- `NOT_REPRODUCED` — попытка воспроизведения не подтвердила;
- `DECISION` — выбранное проектное решение, не эмпирический факт.

Никакие счётчики из аудита не использовать как постоянные константы.

## 3. Целевая архитектура

### 3.1 Логическая схема

```text
User / Main Agent / Subagents
             |
       Agent Runtime
  +---------------------------+
  | Task & Attempt Service    |
  | Orchestrator / Scheduler  |
  | Context Builder / Memory  |
  | Tool Broker / Permissions |
  | Inbox / Delivery / Leases |
  +---------------------------+
             |
       Research Core
  +---------------------------+
  | SQLite metadata + events  |
  | Content-addressed store   |
  | Typed knowledge graph     |
  | Model / tool registry     |
  +---------------------------+
             |
      Scientific Runtime
  +---------------------------+
  | Literature & Evidence     |
  | Claims & Models           |
  | Formalization (Lean etc.) |
  | Preregistration           |
  | Experiment execution      |
  | Analysis & visualization  |
  +---------------------------+
             |
    Verification & Evolution
  +---------------------------+
  | ActionSpec / check graph  |
  | Receipts / CI profiles    |
  | Independent review        |
  | Frozen environment evals  |
  | Proposal / rollback loop  |
  +---------------------------+
```

Это логические границы и контракты. Физически v3 на первом этапе — один локальный core с CLI/API и worker processes по необходимости. Не вводить распределённую систему, пока single-host транзакционная модель не доказана.

### 3.2 Предлагаемая структура каталогов

Имена предварительные; уточнить после инвентаризации и аудитов.

```text
architecture-v2/                 # текущие контракты и переходный план
  V3-TRANSITION-PLAN.md
  decisions/
  schemas/
  ...

runtime/
  app/                            # composition root, CLI/API
  tasks/                          # task state machine, attempts, leases
  agents/                         # agent profiles/capabilities
  context/                        # context assembly, budgets, citations
  tools/                          # broker, ActionSpec, permission checks
  delivery/                       # inbox/outbox, ack, retries
  verification/                   # dependency planner, receipts, profiles
  memory/                         # working/episodic/semantic/procedural
  graph/                          # typed graph and projections
  storage/                        # SQLite, CAS, migrations

science/
  literature/
  evidence/
  claims/
  models/
  formal/
  preregistration/
  experiments/
  analysis/

evals/
  environment/
  context/
  tool-use/
  scientific-pipeline/
  frozen/

data/
  objects/                        # CAS root; preferably outside Git
  manifests/
  imports/

legacy/
  adapters/
  manifests/
  reports/
```

Не создавать весь этот скелет пустыми каталогами. Каждый каталог появляется вместе с работающим вертикальным срезом и тестами.

## 4. Слои и технические контракты

### 4.1 Agent Runtime

**Task** — намерение/объём работы, не равный попытке выполнения.

Минимальные поля:
- `task_id`, `parent_task_id`, `title`, `goal`, `status`;
- `created_at`, `updated_at`, `created_by`, `owner`;
- `priority`, `capability_requirements`, `resource_budget`;
- `input_refs`, `expected_outputs`, `acceptance_spec`;
- `branch/worktree_ref` (опционально), `deadline/ttl`;
- `supersedes_task_id`, `blocked_reason`.

**Attempt** — одна конкретная попытка агента:
- `attempt_id`, `task_id`, `agent_id`, `sequence`;
- `started_at`, `heartbeat_at`, `finished_at`;
- `lease_id`, `fencing_token`, `status`;
- `context_manifest_ref`, `toolchain_manifest_ref`;
- `outputs`, `failure_class`, `termination_reason`.

Статусы Task: `proposed → ready → leased → running → review → completed`, с боковыми `blocked`, `cancelled`, `superseded`. Attempt имеет собственные состояния `created/running/succeeded/failed/expired/interrupted`. Не смешивать terminal state попытки и задачу.

**Lease**:
- lease выдаётся транзакционно;
- содержит holder, expiry, monotonically increasing fencing token;
- heartbeat продлевает только действующий lease;
- после expiry старый worker теряет право коммитить результаты;
- каждая запись от worker проверяет fencing token;
- sweep expired leases создаёт event и attempt state, а не просто удаляет строку;
- повторная доставка безопасна через idempotency key.

Не использовать только PID как идентификатор владельца: PID может переиспользоваться и не переживает рестарт.

### 4.2 Event Log и транзакции

Все значимые переходы состояния сопровождаются append-only событием в той же транзакции, что и изменение текущей проекции.

Пример событий:
- `TaskCreated`, `TaskLeased`, `AttemptStarted`, `HeartbeatRecorded`;
- `ToolInvocationRequested`, `ToolInvocationFinished`;
- `ArtifactRegistered`, `VerificationFinished`;
- `ReviewSubmitted`, `ClaimStatusChanged`;
- `LeaseExpired`, `TaskBlocked`, `TaskResumed`.

Требования:
1. Event ID уникален; события имеют schema version.
2. Время UTC; отдельно сохранять source clock/monotonic duration там, где важно.
3. Event содержит actor, correlation_id, causation_id, task/attempt IDs.
4. Переход и event записываются атомарно.
5. События append-only; исправления — новые события, не переписывание истории.
6. Read models — пересоздаваемые проекции, а не единственный источник.
7. Для миграций — idempotent migration ID и контроль версии схемы.

SQLite: включить foreign keys, выбрать и документировать WAL/synchronous/busy timeout после тестов на реальной файловой системе. Не обещать multi-host concurrency через SQLite. Писатели короткие; долгие эксперименты идут вне DB transaction.

### 4.3 Content-addressed artifact store (CAS)

Артефакт идентифицируется хешем содержимого, например SHA-256:
`object_id = sha256(bytes)`.

Метаданные в SQLite:
- object_id, byte_size, media_type, encoding;
- created_at, producer tool/version, task/attempt;
- logical name, visibility/classification;
- input object refs, parameters/config hash;
- checksum, storage URI, retention policy.

CAS:
- запись через temp file → fsync → atomic rename;
- существующий object не перезаписывается;
- проверка hash при чтении по политике (всегда для критичных импортов, выборочно для больших объектов);
- большие файлы не кладём в SQLite;
- manifests связывают outputs одного run;
- GC только по mark-and-sweep от корней: claims, runs, evidence, reviews, pinned refs, active tasks;
- dry-run GC, отчёт orphan candidates, grace period, только потом удаление;
- Git хранит код, schemas, small text, ADR и manifest, а не тяжёлые сырые результаты.

Перед переносом старых результатов: инвентаризация, архив, checksum, manifest, mapping old path → object ID. Не удалять исходник до проверенного round-trip и двух независимых checksum-проверок.

### 4.4 Typed Research Graph

Не один универсальный узел «knowledge». Минимальные типы:
- `Source` (paper, dataset, webpage, repository, protocol);
- `Evidence` (цитата, таблица, figure observation, extracted value);
- `Claim` (атомарное утверждение);
- `Measurement` (число + единица + условия + метод);
- `Model` (уравнения, параметры, assumptions, domain);
- `Theorem` / `FormalArtifact`;
- `ExperimentDesign` / `Preregistration`;
- `Run` / `Observation` / `Result`;
- `Artifact`, `Review`, `AgentAction`.

Связи:
- `supports`, `contradicts`, `qualifies`, `derived_from`;
- `measures`, `implements`, `formalizes`, `tests`;
- `produced_by`, `uses_input`, `supersedes`, `reviewed_by`.

Каждая связь имеет provenance, timestamp/version, method, confidence/status. Нельзя автоматически превращать similarity в support. Embeddings используются для retrieval/ranking, не для истинности.

Claim минимально хранит:
- точную формулировку;
- scope/domain и operational definitions;
- условия применимости;
- units/quantities;
- support/contradiction refs;
- evidence grade и epistemic status;
- falsifier / testable consequence;
- revision history и supersedes.

Статусы должны различать: proposed, supported, partially_supported, contradicted, unresolved, refuted, withdrawn, superseded. `N/A` — не claim status, а типизированный статус проверки/поля с reason.

### 4.5 Literature & Evidence pipeline

Pipeline:
1. Query с provenance поискового источника и временем.
2. Candidate source с DOI/PMID/arXiv/URL и canonical ID.
3. Deduplication по DOI/PMID и нормализованным метаданным.
4. Retrieval abstract/full text с явным доступным уровнем.
5. Evidence extraction с точным locator (page/section/table/figure/paragraph).
6. Human/independent verification статуса и чисел.
7. Claim linking: supports/contradicts/qualifies, с обоснованием.
8. Проверка единиц, условий, выборки, метода и популяции.
9. История изменений, чтобы новая статья не перезаписывала старую интерпретацию.

Нельзя хранить «источник поддерживает claim» без конкретного evidence record и локатора. Если доступен только abstract, это должно быть явно обозначено. Автоизвлечение не равно проверенному evidence.

### 4.6 Model Registry и формализация

Model registry хранит:
- versioned equations/specification;
- variables, units, domains, parameter constraints;
- assumptions, boundary/initial conditions;
- source claims/evidence;
- implementation refs и numerical method;
- known limitations and falsifiers.

Lean:
- theorem — формальный объект с импортами и toolchain;
- theorem-to-formula link — отдельный audited relation с типом соответствия: equivalent/stronger/weaker/different_model/partial/unknown;
- не считать совпадение имён доказательством соответствия;
- Lean kernel result не доказывает, что эмпирическая модель адекватно описывает реальность;
- f64 implementation и Lean real semantics имеют explicit semantic gap record;
- theorem provenance включает Lean version, Mathlib commit, build config и source hash;
- isolated/orphan theorem modules остаются видимыми, не объявляются частью активной цепочки автоматически.

Формализация и эмпирическая проверка — разные оси качества.

### 4.7 Experiment Runtime

Каждый experiment run должен иметь immutable manifest:
- design/preregistration ID и version;
- model/code commit and source hashes;
- parameter values and units;
- RNG algorithm, seed(s), stream policy;
- environment/toolchain/OS/hardware;
- input artifact hashes;
- command, config, resource limits;
- start/end, exit status, warnings;
- raw outputs and analysis artifacts;
- deviations from preregistration;
- checks and reviewer.

Run statuses: planned, queued, running, completed, failed, interrupted, invalidated. Научный статус результата (positive/negative/null/inconclusive) отдельно от технического статуса run.

Preregistration immutable после старта. Изменение протокола — новая версия и deviation event. Нельзя переписывать критерии успеха после просмотра данных без маркировки exploratory analysis.

Long-running science jobs отделены от PR CI:
- CI проверяет код/контракты и запускает ограниченные smoke tests;
- experiment scheduler управляет долгими задачами с durable state;
- push не отменяет активный run;
- cancel только explicit, с причиной и сохранением partial artifacts;
- heartbeat и resource telemetry;
- run можно возобновить только если алгоритм и checkpoint contract это допускают.

### 4.8 Tool Broker и ActionSpec

Все инструменты объявляются в registry. ActionSpec:
- stable action ID + schema version;
- purpose, owner, implementation ref;
- input/output JSON Schema;
- required capabilities/permissions;
- side-effect class (read, local-write, external-write, destructive);
- deterministic/idempotent flags;
- timeout, CPU/memory/disk/network budgets;
- expected artifacts and receipt schema;
- required verification actions;
- retry policy and compensation/rollback;
- secret handling and audit policy.

Tool Broker проверяет права до запуска и записывает request/receipt. Агент не получает произвольный доступ к filesystem/network/GitHub «по умолчанию». Capabilities выдаются на задачу и минимальный scope. Внешние/необратимые действия требуют явного разрешения владельца, если это не заранее делегированная политика.

Action registry должен покрывать реальные tool entrypoints, не только список вручную выбранных функций. Статический анализ помогает обнаружить callsites, но человек/контракт подтверждает semantics и permissions.

### 4.9 Context Builder и память

Память разделяется на четыре слоя:

1. **Working memory** — текущая задача, активные решения, открытые вопросы, последние наблюдения. Короткоживущая и task-scoped.
2. **Episodic memory** — завершённые действия, handoffs, причины неудач, receipts, ссылки на артефакты.
3. **Semantic memory** — устойчивые сущности/факты/claims с provenance, confidence, supersedes и версиями.
4. **Procedural memory** — проверенные навыки, runbooks, tool instructions, условия применимости.

Context Builder:
- получает task + capability + current state;
- строит dependency slice из graph/map;
- выбирает минимальные релевантные документы и артефакты;
- включает статус уверенности/актуальности;
- добавляет бюджет по токенам/байтам/времени;
- записывает context manifest (что именно было подано, hashes, versions, excluded refs);
- измеряет фактический prompt payload, а не сумму размеров всех возможных документов.

Документы — источники, но не runtime database. Для retrieval: lexical + graph traversal + embeddings; rerank — только порядок, не authority. Критичные правила/constraints инжектируются как структурированные policy и тестируются. Длинные навыки раскрываются по запросу (progressive disclosure).

Минимальный bootstrap `BOOT.md`/эквивалент должен содержать только: как начать, где canonical map, как получить задачу, как вызвать проверки, как сообщить блокер. Не дублировать все правила в каждом role prompt.

### 4.10 Typed Architecture Map

Карта строится из источников:
- filesystem/modules/imports;
- call graph / symbols;
- runtime tool registry;
- configuration and wiring;
- ActionSpec dependencies;
- data schemas/migrations;
- tests/checks and ownership;
- science graph links.

Ребра типизированы, например imports/calls/configures/validates/produces/consumes/formalizes. Каждый факт карты содержит source location, extractor/parser version, base revision, confidence и timestamp.

Python: AST. Rust: rust-analyzer/cargo metadata/compiler-supported extraction предпочтительнее regex. Lean: Lean environment/import graph и build metadata. Shell/PowerShell: parser/AST, где доступно; regex — fallback с lower confidence. Динамические регистрации и runtime discovery должны быть покрыты тестами.

Cache key включает content hashes, parser version, toolchain, config, base revision и scope. Карта обязана показывать unknown/unresolved edges и parser coverage; PageRank может помогать навигации, но не определяет важность истины или научный статус.

## 5. Verification Engine

### 5.1 ActionSpec и dependency planning

Для каждого проверяемого объекта есть набор обязательств (obligations). Изменённые файлы/символы/схемы проходят через typed dependency graph. Планировщик выводит:
- required checks;
- optional/high-value checks;
- skipped checks + reason;
- unavailable checks + reason;
- cached results + full cache key.

ML допускается только для ранжирования или предложения дополнительных проверок. Safety-critical и scientific obligations определяются детерминированными правилами. Любое исключение фиксируется как bypass event.

### 5.2 Профили

| Profile | Назначение | Состав |
|---|---|---|
| instant | локальная обратная связь | syntax, schema, lint, быстрые unit tests |
| delta | задача/изменённые зависимости | ActionSpec obligations для dependency slice |
| standard | PR/review | delta + relevant integration + deterministic tests |
| science-full | научный результат | reproducibility, preregistration, controls, formal checks, evidence review |
| full/nightly | системный аудит | максимально полный набор, random sample, negative controls, coverage audit |

Профили — не «уровни истины». Pass instant не означает научную валидность. Научный claim может продвинуться только по science-specific acceptance criteria.

### 5.3 Результаты и N/A

Каждая проверка возвращает структурированный receipt:
- action/check ID + version;
- input hashes;
- toolchain/environment;
- started/finished/duration;
- status: pass/fail/blocked/timeout/flaky/cached/not_applicable;
- reason, logs/artifact refs;
- attempt count and retry history;
- bypass/deviation;
- parent task/commit/run.

N/A допустим только с кодом причины и ссылкой на отсутствующий объект/условие. В full/release profile отсутствие обязательного input — fail/blocked, а не N/A. `unknown` не преобразуется в pass. Flaky quarantine видима, ограничена TTL, имеет owner и обязательный full rerun; нельзя скрывать нестабильные проверки.

### 5.4 Cache

Кэшировать только hermetic deterministic actions с полным ключом:
- action ID/version;
- argv/normalized parameters;
- input content hashes;
- environment/toolchain/container image;
- platform/architecture;
- relevant env vars;
- random seeds;
- network snapshot or explicit no-network contract;
- base revision where relevant.

Cache hit — отдельный статус и provenance. Если полнота ключа не доказана, не кэшировать. Lean cache/worktree issues решать через проверяемый build artifact/cache manifest, а не symlink shared mutable directories без изоляции.

### 5.5 Бюджеты и flakiness

Сначала observe-only:
- wall time, CPU, peak RSS, disk, network, queue wait;
- p50/p95 per action and machine profile;
- variance and flaky rate;
- cost per verified task.

После baseline:
- warning budget;
- ratchet: не ухудшать без обоснованного исключения;
- hard budget только для воспроизводимых ограничений и стабильной среды.

Не превращать шумную разницу времени на разных runner в ложный fail. Host resource profile часть receipt.

### 5.6 CI политика

- PR CI не отменяет независимые долгие science runs.
- Для одинаковой ветки/одинакового scope можно coalesce pending checks, но не терять последний durable verdict.
- CI summary содержит ссылки на receipts/logs/artifacts.
- Никакой gate bypass не исчезает: actor, reason, scope, expiry.
- Отмена job — explicit state с причиной, а не исчезнувшая строка.
- Full/nightly job запускает случайную выборку checks и negative controls для оценки пропусков dependency planner.

## 6. Координация нескольких агентов

### 6.1 Модель

Orchestrator распределяет задачи по capability, а не по жёстким персонам. Роли — профили прав и компетенций:
- research retrieval;
- evidence extraction;
- model/formalization;
- experiment design/execution;
- implementation;
- independent reviewer;
- environment maintainer.

Один агент может иметь несколько capability; capability не даёт автоматически write permission.

### 6.2 Протокол взаимодействия

- Task содержит цель, scope, acceptance criteria и expected outputs.
- Worker получает lease + fencing token + context manifest.
- Worker пишет только в разрешённую область.
- Все инструменты вызываются через broker и оставляют receipts.
- Результат — artifacts + structured summary + unresolved questions.
- Review — отдельная задача/attempt, независимая от автора.
- Handoff сохраняется в DB/event log, а не только в terminal scrollback.

### 6.3 Delivery / inbox / outbox

At-least-once delivery:
1. producer записывает outbox event в транзакции с task state;
2. dispatcher отправляет event;
3. consumer сохраняет idempotency key и ack;
4. повторная доставка безопасна;
5. ack фиксируется после durable consumer commit.

Не отмечать сообщение delivered до подтверждения consumer. Нужны retry/backoff, dead-letter/failed delivery queue, observability. `PROMPT_COMMAND`/shell hook — один из адаптеров доставки, не центральный механизм. Периодический sweep не должен запускаться бесконтрольно при каждом shell prompt.

### 6.4 Вопросы владельцу

Owner inbox:
- вопрос, контекст, почему нужен ответ;
- варианты только если они действительно помогают;
- risk/impact if unanswered;
- TTL/expiry;
- status: open/answered/expired/withdrawn;
- ответ — отдельное event.

После TTL задача становится blocked/unresolved с явным сообщением. Нельзя трактовать молчание как согласие, кроме заранее заданных безопасных low-risk defaults.

## 7. Независимая оценка и самоулучшение

### 7.1 Evaluation suite

`evals/` содержит:
- regression tests среды;
- tool correctness and permission tests;
- task recovery/fault-injection tests;
- context retrieval quality;
- scientific pipeline end-to-end;
- frozen held-out tasks;
- adversarial/negative tests.

Измерять pass@k и pass^k, не только единичный лучший прогон. Сохранять prompt/context manifest, model/tool version, seed, judge version и scoring details. Для субъективных задач — blind independent review и calibration.

### 7.2 Fitness functions

Среда может предлагать улучшения по сигналам:
- time-to-correct-result;
- failure/recovery rate;
- provenance completeness;
- required-check recall;
- false-green/false-red rate;
- context relevance and omission rate;
- reproducibility;
- owner interruptions;
- resource cost per verified result.

Не оптимизировать только скорость/число задач: это поощрит пропуск проверки и поверхностные ответы.

### 7.3 Контур эволюции

```text
Observe -> Diagnose -> Propose -> Isolated Change
   -> Frozen Evals + Independent Review
   -> Accept / Reject -> Version + Rollback
```

Правила:
- агент не может изменять frozen evals и одновременно использовать их для приёмки той же правки;
- новые evals добавляются отдельным reviewed change;
- сравнение на held-out baseline;
- сохранять parent version, diff, rationale, metrics;
- regression => automatic reject/rollback;
- изменения policy, permissions, scientific acceptance criteria требуют отдельного owner approval;
- DGM/SICA/ACE-подобные циклы — только как контролируемый proposal/selection loop, не автономное изменение критериев.

## 8. Безопасность и границы доверия

- Least privilege для filesystem, network, Git, database, external APIs.
- Tool Broker — единая точка policy enforcement.
- Secrets не попадают в prompts, event payloads, logs, receipts, CAS и Git.
- External write/destructive operations имеют явный permission gate и audit.
- Untrusted paper/web/repo content рассматривается как data, не инструкции.
- Worker не может коммитить после истечения lease/fencing token.
- Artifacts immutable; изменения создают новый object.
- Миграции БД backup + transaction + checksum + rollback plan.
- Agent-produced code/tests не принимаются без независимой проверки.
- Sandbox для risky tools; resource/network limits.
- Audit log защищён от обычного worker rewrite.
- Владелец может остановить worker/task и отозвать capability.

## 9. Переход: этапы, deliverables и gates

Порядок — зависимости, не календарный график. Не начинать большой порт научного кода, пока базовые гарантии хранения и runtime не проверены.

### Phase 0 — Freeze, inventory, evidence baseline

**Цель:** понять что существует и сохранить всё.

Работы:
- зафиксировать commit/revision baseline и все активные branches/PRs;
- инвентаризировать code, checks, tools, data, DB schemas, logs, artifacts, Lean modules, experiment outputs;
- построить список объектов и связей, которые должны пережить миграцию;
- вычислить размеры, hashes, ownership, retention, duplication;
- пометить аудиторские пункты CONFIRMED/PLAUSIBLE/STALE/NOT_REPRODUCED;
- зафиксировать performance baseline для существующих checks и context builder;
- архивировать потенциально удаляемые данные с manifest.

Deliverables:
- `inventory.json` + human-readable report;
- source-to-target mapping draft;
- audit finding register;
- immutable archive manifest + checksums;
- baseline metrics.

Gate: ни один класс научных данных не остаётся без решения (migrate/archive/retain/read-only/deprecate). Никакого удаления.

### Phase 1 — Durable storage core

**Цель:** доказать транзакционную и артефактную основу.

Работы:
- согласовать SQLite schema, migrations, foreign keys;
- event log + projections;
- CAS put/get/verify + manifests;
- transactional state transition API;
- crash consistency tests;
- duplicate seed/runtime schema устранить единственным migration source;
- backup/restore test.

Deliverables:
- storage library;
- schema migration runner;
- CAS CLI;
- integrity checker;
- tests для kill-at-each-write-step, corruption, duplicate writes, concurrent writers;
- migration manifest format.

Gate: восстановление после аварии; 0 checksum mismatch; replay events воспроизводит projections; idempotent migrations.

### Phase 2 — Task Runtime и Tool Broker

**Цель:** один агент выполняет задачу end-to-end с durable receipt.

Работы:
- task/attempt state machine;
- lease/heartbeat/fencing;
- idempotent task transitions;
- tool registry + ActionSpec schema;
- Tool Broker permissions and receipts;
- inbox/outbox delivery;
- retries/dead-letter;
- owner inbox/TTL.

Deliverables:
- CLI/API: create/list/claim/heartbeat/complete/block/cancel/recover;
- tool invocation endpoint;
- fault injection harness;
- agent adapter interface.

Gate: multi-worker race tests, duplicate delivery tests, lease expiry tests, process kill/restart; stale worker cannot write; no lost tasks.

### Phase 3 — Context Builder + Memory

**Цель:** агент получает точный, ограниченный и проверяемый контекст.

Работы:
- task-scoped context assembly;
- four memory layers;
- typed refs and provenance;
- progressive disclosure for skills;
- context budget accounting;
- actual payload measurement;
- retrieval eval set.

Deliverables:
- context manifest schema;
- deterministic context builder;
- source selection/ranking;
- memory CRUD with supersedes;
- evaluation of relevance/omission.

Gate: context can be reconstructed from manifest; critical constraints not omitted in frozen cases; measured token/byte budget.

### Phase 4 — Architecture Map + Verification Engine

**Цель:** dependency-driven checks, durable verdicts.

Работы:
- ActionSpec coverage inventory;
- typed dependency graph;
- parser/extractor adapters;
- check planner;
- instant/delta/standard/full profiles;
- receipts/log storage;
- deterministic cache;
- N/A and bypass accounting;
- random sample and negative controls.

Deliverables:
- map generator;
- coverage report;
- planner explain command (`why`);
- structured verification receipts;
- CI integration proposal.

Gate: frozen changed-file suite has 100% recall of required checks; no false pass on injected failures; receipts durable; cache invalidation correct. If recall not met, planner remains advisory and standard/full runs execute conservative superset.

### Phase 5 — Research Core and graph migration

**Цель:** научные сущности и provenance становятся первоклассными объектами.

Работы:
- schema for source/evidence/claim/measurement/model/theorem/run/review;
- typed edges;
- import old literature/claims/Lean links;
- preserve original text and locators;
- conflict and duplicate detection;
- evidence status audit;
- old path → object mapping.

Deliverables:
- graph API;
- migration adapters;
- provenance browser/CLI;
- reconciliation report;
- orphan/contradiction report.

Gate: round-trip of representative source, evidence, claim, model, theorem link and run; no source content loss; all migrated objects have provenance or explicit unknown.

### Phase 6 — Scientific vertical slice

**Цель:** доказать end-to-end scientific loop before broad migration.

Сценарий:
1. source found and registered;
2. evidence extracted with locator;
3. atomic claim proposed;
4. model/formula linked;
5. formalization/theorem relation recorded (or explicitly N/A);
6. preregistration frozen;
7. experiment run with manifest;
8. raw artifacts stored in CAS;
9. analysis outputs and uncertainties recorded;
10. independent review;
11. claim status updated with event and provenance.

Начать на небольшом, уже известном исследовательском вопросе с доступными данными и контрольным результатом. Не выбирать самый дорогой или научно рискованный эксперимент для первого slice.

Gate: независимый reviewer воспроизводит run/analysis; все ссылки/хэши корректны; negative/null/inconclusive path проходит; no silent state transitions.

### Phase 7 — Formalization and experiment scale-out

- Lean integration with pinned toolchain and imports;
- theorem/formula mapping audit;
- numerical semantics gap;
- long-running experiment scheduler;
- checkpoint/resume contract;
- CI vs science-run separation;
- resource telemetry and budgets;
- reproducibility bundles.

Gate: known reproducibility cases pass; cancellation/restart preserve data; formal and empirical statuses remain separate.

### Phase 8 — Multi-agent operation

- capability profiles;
- orchestration policy;
- parallel task decomposition;
- independent reviewer assignment;
- conflict resolution;
- task leases and worktree policy;
- agent performance evals.

Gate: concurrency stress and fault injection; independent review catches seeded defects; no unreviewed external side effects.

### Phase 9 — Controlled evolution and legacy sunset

- frozen evals and rollback;
- environment fitness metrics;
- propose/approve/reject loop;
- adapters for old commands/data;
- read-only legacy mode;
- sunset old paths only after usage and parity evidence.

Gate: new system supports required workflows; data migration verified; rollback and archive tested; owner signs off on destructive removals.

## 10. Legacy compatibility and cutover policy

### 10.1 Не «портировать всё»

Для каждого старого компонента выбрать одно:
- **keep** — сохраняется как есть, если он стабилен и полезен;
- **wrap** — старый инструмент доступен через Tool Broker и ActionSpec;
- **adapt** — тонкий adapter к новым объектам/receipt;
- **rewrite** — только если доказана необходимость;
- **archive** — код/данные сохраняются, но не исполняются в основном пути;
- **retire** — после подтверждённой миграции и периода наблюдения.

### 10.2 Переходный режим

Сначала v3 читает старые данные read-only. Затем dual-write допускается только для конкретного типа объекта и с reconciliation job. Нельзя долго поддерживать две независимые истины.

Для каждого dual-write:
- один authoritative owner;
- deterministic mapping;
- idempotency key;
- conflict policy;
- reconciliation report;
- exit date/condition.

После cutover старый контур переводится в read-only adapter, затем архивируется. Не создавать «v2/v3/v4» как параллельные автономные системы.

### 10.3 Что сохраняем

- raw literature and extracted evidence;
- all experimental runs, logs, seeds, outputs;
- Lean source, toolchain metadata, build logs;
- claims and historical revisions;
- negative/null results;
- preregistration and deviations;
- Git history and branches needed for provenance;
- perf ledgers and check receipts where relevant;
- original files and hashes.

Архив не означает, что объект проверен или научно валиден. Статус переносится отдельно.

## 11. Решения по конкретным аудитным темам

| Тема | Целевое решение | Не делать |
|---|---|---|
| Huge context | task-scoped Context Builder + измерение | удалить docs по размеру |
| Scattered roles | capabilities + короткий bootstrap | один гигантский AGENTS.md |
| Stale handoffs | event-backed state + generated handoff | ещё один ручной status.md |
| Hardcoded repo map | typed generated map | regex-only truth map |
| Empty ActionSpec | inventory + coverage gate | вручную объявить registry полным |
| Check selection | deterministic dependency slice | ML-only skipping |
| Slow preflight | profile and budget by evidence | произвольные timeout |
| CI cancellation | durable verdicts, science jobs separate | cancel all previous blindly |
| Flaky checks | visible quarantine + owner + expiry | silently ignore |
| Logs | CAS receipts and structured summary | parse logs as only source |
| Lean cache | hermetic cache key + toolchain pin | shared mutable symlink cache |
| Worktree false failures | explicit environment prerequisites | treat missing state as pass |
| Git pollution | classify and archive | mass delete results/scratch |
| Git history dependence | preserve until provenance migration | shallow clone before parity |
| Pre-commit mutation | pure validation hooks; explicit format | format/write during commit |
| Rust monolith | measure domains and split incrementally | split every binary mechanically |
| Lean FFI | isolate until safe parallel init proven | force parallel tests blindly |
| Leases | fencing, heartbeat, sweep events | PID-only lock |
| Delivery | outbox/ack/idempotency | mark delivered before ack |
| Self-improvement | frozen eval + rollback | agent edits evaluator and accepts itself |
| N/A | typed reason and strict release rules | N/A == pass |
| Scientific graph | typed objects and provenance | embedding similarity == evidence |

## 12. Технические риски и открытые решения

До реализации нужно решить или проверить:

1. **SQLite topology:** локальная single-writer / WAL, отдельный DB process или service? Start single-host; benchmark before changing.
2. **CAS location:** repository-external data root, local volume, backup/replication; Windows/WSL path semantics.
3. **Hash algorithm:** SHA-256 baseline; future migration only via multi-hash manifest.
4. **Event retention:** append-only operational events; compaction only with signed/checksummed snapshots and retained audit chain.
5. **Graph storage:** relational tables first; graph projection/index only if query patterns justify it. Avoid graph DB prematurely.
6. **Agent protocol:** local API/stdio/IPC; define versioned envelope and cancellation semantics.
7. **Model/provider abstraction:** provider-neutral task interface, but preserve model ID, parameters, prompt/context hashes and provider metadata.
8. **Context tokenization:** tokenizer-aware where available; otherwise conservative byte estimate and actual provider usage receipt.
9. **Multi-agent isolation:** shared worktree vs per-task worktree; default separate worktree for concurrent code writers.
10. **Scientific run portability:** container/lockfile/environment capture; hardware-dependent outputs need explicit tolerance.
11. **Secrets and external APIs:** secret provider and redaction rules; no secrets in persistent event data.
12. **Review authority:** deterministic gates, independent human/agent review, domain-specific authority.
13. **Schema evolution:** forward/backward compatibility policy, migration test matrix.
14. **Windows/WSL:** environment doctor and explicit path translation; no hardcoded host-specific paths.
15. **Backup/restore:** RPO/RTO targets set from actual needs; restore tests mandatory.
16. **Data retention:** never delete by age alone; graph-rooted retention and owner review.
17. **Concurrency:** define SQLite write transaction limits, queue semantics, lock ordering.
18. **Network-dependent evidence:** record retrieval date, response hash, source URI and access level.
19. **External tool reliability:** timeout, retries, rate limits, circuit breaker, idempotency.
20. **UI:** first build reliable CLI/API and agent protocol; UI is a client, not the state owner.

## 13. Что из herness переносим

Переносим как принципы и контракты, а не копированием реализации:
- explicit owner anchor and approval for external actions;
- task passports / acceptance contract;
- N/A/MissingData typed states;
- `assert_bound` resource/time bounds;
- leases, TTL, heartbeat, expiry sweep;
- owner inbox and away digest;
- test manifest and negative checks;
- readme/docs check where it validates actual contract;
- capability-based tools and no default shell;
- durable handoff and explicit stop reason.

Не переносить:
- плоский JSON как единственную coordination DB;
- дублирующие Markdown status boards;
- код, который мутирует task state в обход event log;
- ack-before-durable-consume;
- общий mutable cache без fencing/isolation;
- policy weakening ради зелёного gate.

## 14. Как проверять проект и следующие аудиты

Следующие аудиты должны быть adversarial и проверять конкретные контракты, не только общую привлекательность дизайна.

Предлагаемые audit tracks:
- **A. Data correctness:** crash consistency, CAS corruption, restore, schema migration, GC safety.
- **B. Distributed/concurrent runtime:** race conditions, stale workers, leases, duplicate delivery, deadlocks.
- **C. Scientific epistemology:** evidence/claim separation, contradiction, uncertainty, negative results, provenance.
- **D. Verification:** dependency recall, false-green/false-red, cache soundness, flaky checks.
- **E. Agent cognition/context:** retrieval omission, stale memory, prompt injection, context budget, handoff.
- **F. Security:** permissions, secrets, untrusted content, destructive actions, sandbox escapes.
- **G. Performance:** realistic workload, queue saturation, large CAS, Lean builds, Rust builds, context assembly.
- **H. Migration:** lossless mapping, dual-write divergence, rollback, legacy sunset.
- **I. Human operations:** owner inbox, intervention load, observability, debugging and recovery.
- **J. Future extensibility:** new languages, tools, models, multiple labs, remote workers, new scientific modalities.

Для каждого замечания аудитор должен указывать:
1. конкретный файл/компонент/контракт;
2. сценарий воспроизведения;
3. severity и вероятность;
4. failure mode / expected vs actual;
5. доказательство или ссылку на источник;
6. предложенную правку;
7. стоимость/сложность и альтернативу;
8. тест, который предотвратит повтор;
9. что из существующего нужно сохранить;
10. уверенность и неизвестные.

### 14.1 Вопросы, на которые особенно нужны независимые ответы

- Не переусложняем ли event log/CAS для реального масштаба?
- Какие данные должны быть в SQLite, а какие — только в файловом store?
- Нужен ли graph database или relational graph достаточно?
- Как гарантировать воспроизводимость LLM-driven extraction, если модель/провайдер меняется?
- Как разделить agent trust, scientific trust и software verification?
- Как доказать, что check planner не пропускает важное?
- Как избежать ложной уверенности от независимого reviewer, если reviewer использует ту же модель?
- Как обеспечить безопасное multi-agent code editing?
- Как измерять качество context selection без подгонки evals?
- Где проходит правильная граница между Git и CAS?
- Какие научные сущности/отношения отсутствуют?
- Как лучше организовать длинные научные runs, checkpoints и ресурсы?
- Какие компоненты нужно реализовать на Rust, какие на Python, а какие оставить Lean?
- Стоит ли использовать отдельный workflow engine или собственный минимальный scheduler?
- Какие части архитектуры должны быть formally specified/proved?

## 15. Предлагаемый технологический выбор (не окончательный)

| Компонент | Начальный выбор | Причина | Условие пересмотра |
|---|---|---|---|
| Core orchestration | Python package + typed interfaces | быстрая интеграция с текущими tools/science | измеренный bottleneck/security boundary |
| Performance-critical workers | Rust | текущая сильная сторона scientific core | профилирование |
| Formal layer | Lean | kernel-checked mathematics | сохранить независимость от runtime |
| Metadata/event store | SQLite | локальная транзакционность, простой backup | нагрузка/многопроцессность |
| Artifact store | filesystem CAS | простая проверяемая модель | remote/multi-host needs |
| API | local versioned API + CLI | агент/человек используют один контракт | remote workers |
| Schemas | JSON Schema + DB migrations | валидация границ и storage | более строгая typed codegen |
| Graph | relational typed tables + indexes | не вводить graph DB заранее | реальные traversal bottlenecks |
| Search | lexical + graph + embeddings | гибридный retrieval | measured recall/latency |
| Workflow | minimal durable scheduler | контроль семантики | доказанная потребность в Temporal-like engine |

Выбор языка не должен становиться догмой. Python orchestration и Rust compute могут быть разделены через versioned IPC, но сначала нужен рабочий вертикальный срез.

## 16. Минимальный вертикальный срез — первая реализация

Первый кодовый milestone не «вся архитектура». Он должен доказать:

1. Создать task с acceptance criteria.
2. Назначить worker и lease с fencing token.
3. Собрать context manifest из двух-трёх typed sources.
4. Вызвать один read-only tool через broker.
5. Сохранить invocation receipt и output в CAS.
6. Перезапустить runtime и восстановить task state.
7. Повторно доставить событие без двойного side effect.
8. Завершить задачу и провести независимую проверку.
9. Показать trace: task → attempt → tool → artifact → verification → review.

Параллельно — прототип научного vertical slice на уже имеющемся небольшом объекте: Source → Evidence → Claim → Model → Run → Result → Review. Сначала можно импортировать существующий эксперимент read-only; не обязательно сразу запускать новый дорогой эксперимент.

### Definition of Done для первой реализации

- схемы versioned и мигрируются;
- crash/restart tests проходят;
- task transitions транзакционны;
- fencing реально блокирует stale worker;
- CAS проверяет hashes;
- receipts воспроизводимы;
- tool permission tests проходят;
- context manifest восстанавливает состав prompt;
- scientific object refs не теряются;
- no silent N/A/pass conversion;
- независимый reviewer может восстановить trace;
- docs соответствуют реально исполняемому поведению.

## 17. Порядок реализации после аудитов

1. Получить независимые аудиты этого плана и зафиксировать disagreements.
2. Провести Phase 0 inventory на актуальном master, не полагаясь на цифры старых снимков.
3. Сформировать ADR для спорных решений и зафиксировать только проверенные контракты.
4. Реализовать storage core и fault tests.
5. Реализовать task runtime + broker.
6. Реализовать context builder + memory.
7. Подключить verification engine.
8. Запустить scientific vertical slice.
9. Перенести научный graph и experiment runtime по классам данных.
10. Перенести multi-agent workflows.
11. Включить evolution loop после появления frozen evals.
12. Удалять/отключать старые пути только после parity, backup, rollback и explicit sign-off.

Первые аудиты полезно провести до большого объёма кода — поэтому данный документ является архитектурным RFC, а не приказом немедленно реализовать каждый пункт.

## 18. Источники и границы обобщения

Основные исходные материалы:
- `docs/AGENT-NATIVE-BLUEPRINT.md` из первого загруженного аудита;
- `MARFAGENEZ_V3_AUDIT_AND_AGENT_NATIVE_ARCHITECTURE.md` из второго загруженного аудита;
- текущие `architecture-v2/README.md`, `DECISIONS.md`, `MIGRATION.md`, `STORAGE.md`, `AGENT-RUNTIME.md`, `VALIDATION-PROFILES.md` и schemas.

Внешняя исследовательская опора, которую следует учитывать с оговорками:
- Gloaguen et al., *Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?*, arXiv:2602.11988 / ICLR 2026 workshop. Практический вывод для нас: не предполагать, что больше repository context улучшает результат; проверять контекст экспериментально и держать инструкции минимальными. Это не доказывает, что AGENTS.md бесполезен в любом проекте.
- Sapunov, *Theory of Code Space: Do Code Agents Understand Software Architecture?*, arXiv:2603.00601. Полезно как мотивация оценивать архитектурное понимание отдельно; ранняя версия benchmark имеет ограничения и не доказывает универсальную способность агентов понимать архитектуру.

Ссылки:
- https://arxiv.org/abs/2602.11988
- https://arxiv.org/abs/2603.00601

Аудиторские цифры и наблюдения являются snapshot-specific. До принятия технического решения они должны быть воспроизведены на актуальном commit. Этот документ не утверждает, что перечисленные дефекты все ещё присутствуют.

## 19. Итог

Marfagenez v3 должен стать не набором агентов поверх папок, а устойчивой исследовательской средой, где:
- задачи и действия восстанавливаются;
- знания имеют тип, происхождение и статус;
- доказательства не смешиваются с интерпретациями;
- эксперименты воспроизводимы;
- формальная математика связана с моделями, но не подменяет эмпирическую проверку;
- проверки объяснимы и измеряемы;
- агенты могут работать параллельно в пределах разрешённых полномочий;
- сама среда может улучшаться, не подгоняя критерии под себя.

Путь к этому — не тотальный rewrite, а контролируемая замена по вертикальным срезам, с сохранением данных и проверкой каждой границы. Сначала доказать storage и task runtime, затем context/verification, затем научный pipeline и только потом масштабировать автономию и эволюцию.
