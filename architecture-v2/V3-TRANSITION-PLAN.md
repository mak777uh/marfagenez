# Marfagenez: единый план реализации и перехода

**Статус:** implementation roadmap; нормативный план работ, не заявление о завершённой реализации.  
**Версия:** 1.0 · **Дата:** 2026-12-22  
**Целевой runtime:** существующий lab/ как единственный операционный контур.

## 0. Архитектурное решение

Мы не создаём новый runtime рядом с lab/. В текущем master уже существуют Control Plane, Context Builder, Verification Plane, CAS/Artifact Store, leases с fencing, migration tooling, экспериментальные паспорта и значительный набор тестов. Поэтому задача — не greenfield-переписывание, а закрытие разрывов, проверка надёжности и контролируемый cutover.

Роли каталогов:
- lab/ — единственная реализация runtime и научного execution control plane.
- architecture-v2/ — архитектурные контракты, схемы, решения, roadmap и обратимые migration mappings; не второй исполняемый контур.
- docs/VERIFICATION-ARCHITECTURE.md — нормативный контракт проверки и impact graph.
- docs/KG-ARCHITECTURE.md — нормативная научная онтология и epistemic rules.
- kg/, literature/, laws/, core/, результаты, паспорта, журналы и исторические ветви — сохраняемые научные активы.
- .coord/ и прежние механизмы — legacy inputs до доказанного parity, затем read-only/adapter. Не удалять на ранних фазах.

«V3» означает целевое состояние, а не требование создать третью папку или набор сервисов. Не создавать дублирующие runtime/, science/, evals/ или вторую базу, пока измерениями не доказано, что существующие модули нельзя развить безопасно.

## 1. Неприкосновенные научные и технические инварианты

1. Научный исход и техническое состояние запуска — разные поля. Пять научных исходов: passed, failed, void, insensitive_by_construction, not_applicable. Неизвестный/ещё не adjudicated исход — unknown. cancelled, crashed, timed_out — технические состояния, не научные выводы.
2. Контроли различимы: fires, silent, specific, sham. Отсутствие контроля не равно успешному контролю.
3. Preregistration до запуска: estimand/primary outcome, конкурирующее предсказание, MDE/power или обоснование нечувствительности, seeds, критерии исключения, stopping rule, analysis plan и decision delta замораживаются до результата. Отклонения — отдельный артефакт.
4. Динамические параметры проверяются по фактическому пути: arm/config/runtime hashes и expected-coincident detection. Совпавшие хэши не доказывают различие условий; если различие требовалось, прогон void.
5. Limitations и «что это не доказывает» обязательны там, где делается вывод. Статус не может быть сильнее evidence.
6. Provenance связывает код, task version, модель/driver/binary, environment, параметры, seeds, inputs и outputs хэшами.
7. Автор не является единственным судьёй научно значимого результата. Reviewer независим от автора и проверяет digest именно того объекта, который adjudicates.
8. История неизменяема. Исправление — новая версия/событие с supersedes, а не перезапись источника.
9. Fail-closed без false-green. Unknown, unavailable, skip, timeout и N/A остаются различимыми; ни один автоматически не становится pass.
10. Архитектура задаёт процедуры и границы вывода, а не желаемый научный результат.
11. Миграция сохраняет legacy ID, bytes, path, source locator, hash, статус и неопределённость.
12. Git merge не является научной валидацией. Фактически выполненный уровень проверки записывается отдельно.

## 2. Архитектурная карта существующих компонентов

| Способность | Текущий носитель для аудита | Следующий шаг |
|---|---|---|
| Task/Control Plane, leases, fencing, recovery | lab/service/control.py, lab/service/v2_ops.py | fault-injection, crash consistency, revocation |
| Context Builder | lab/agent_environment.py | context manifest, payload measurement, retrieval eval |
| Tool Broker / policy | lab/policy/, lab/cli/, validators | capability lease, receipts, secret redaction |
| Verification Plane | lab/verification/, docs/VERIFICATION-ARCHITECTURE.md | ActionSpec promotion, recall/negative fixtures |
| Artifact/CAS | существующий ArtifactStore и passport artifacts | complete GC roots, restore drills |
| Scientific runtime | lab/schemas/, experiment specs/passports, pipelines | end-to-end research vertical slice |
| Knowledge graph | kg/, docs/KG-ARCHITECTURE.md, Lean links | provenance and semantic integrity |
| Evaluation/evolution | kg/eval/, tools/change_eval.py, tools/goal_vector.py | frozen environment evals + propose/isolate/accept/rollback |

## 3. Последовательность реализации

Порядок выбран по зависимостям и риску потери научной семантики.

### Phase 0 — baseline, сохранность и truth inventory (первый блок)

- Зафиксировать HEAD, canonical branch policy и точные версии ключевых схем.
- Снять read-only inventory SQLite/JSONL/Lean/паспортов/артефактов и внешних ссылок.
- Создать SHA-256 manifest для tracked science data; ignored/local/untracked данные описать отдельно, секреты не включать.
- Для каждого mutable факта определить владельца: SQLite service, canonical JSONL, generated projection или Git.
- Составить contract-diff по task lifecycle, run outcomes, control states, trust/reproduction и lease model.
- Классифицировать находки: CONFIRMED, PLAUSIBLE, STALE, NOT_REPRODUCED, DECISION. Спорные утверждения снабдить reproducer.

Выходы: baseline manifest, canonical-source map, contract-diff report, risks и rollback point. Exit: повторный хэш-манифест совпадает; все источники истины и unresolved gaps названы. До этого нельзя массово перемещать или удалять данные.

### Phase 1 — выравнивание контрактов (P0)

- Разделить execution status и scientific outcome в run manifest.
- Синхронизировать architecture-v2/schemas/run-manifest.schema.json с lab/schemas/v2/experiment-passport.schema.json без потери пяти исходов.
- Зафиксировать task lifecycle по фактической реализации Control Plane, не вводить вторую state machine из документа.
- Зафиксировать lease contract: worker/instance identity, boot identity, monotonic+wall expiry, fencing epoch, heartbeat, reap, idempotency, stale-writer rejection.
- Зафиксировать controls fires/silent/specific/sham, preregistration/MDE, deviations, trusted reproduction и review identity.
- Разделить canonical fields, legacy compatibility mapping и derived fields.
- Добавить positive/negative schema fixtures, enum exhaustiveness и тесты запрещённых смешений.

Exit: ни один исход, контроль или lease invariant не теряется; несовместимость явно версионирована; fixtures запускаются автоматически.

### Phase 2 — надёжность Control Plane и Artifact Store (P1)

Обязательные сценарии:
- kill процесса до/после каждого durable write boundary;
- повтор command/event с тем же idempotency key и тем же/другим payload;
- lease expiry + reap + reassignment + stale worker write;
- reboot/boot_id смена, monotonic reset, wall-clock skew;
- heartbeat одновременно с claim/reap/revoke;
- duplicate/out-of-order delivery, crash между обработкой и ack;
- cancel/revoke во время tool execution и запрет публикации после потери прав;
- incomplete/duplicate upload, повторный finalize, hash mismatch;
- GC при активной lease, незавершённом upload и ссылках из claims/runs/evidence/reviews/pins;
- backup/restore и проверка CAS bytes против SHA-256.

Exit: ноль потерянных принятых записей, stale-worker writes и false acknowledgements на frozen fault suite; ноль удалённых достижимых blobs. Непокрытые failure boundaries перечислены явно.

### Phase 3 — Context, память и полномочия агентов (P1)

Поверх существующего Context Builder:
- context manifest: task/base commit, source IDs, versions, hashes, reason for inclusion/exclusion, truncation markers;
- измерение реального payload bytes/tokens после сборки, по секциям и роли;
- четыре слоя памяти: working, episodic, semantic, procedural; у каждого provenance, freshness, status, invalidation;
- progressive disclosure: сначала индекс/карта, затем точные фрагменты;
- запрет суммаризации, удаляющей условия, caveats, dissent или negative results;
- owner inbox TTL/expiry и состояния unanswered/expired;
- capability lease для действия: principal, task, workspace, scope, tool, budget, expiry, revocation;
- redaction fixtures: секреты не попадают в context/log/receipt.

Exit: context replayable по manifest; retrieval eval не ухудшается на frozen set; revoked capability не может завершить внешний side effect; truncations видимы.

### Phase 4 — Tool/ActionSpec и verification coverage (P1)

- Сохранить существующий Verification Plane и conservative dependency selection.
- Пустой/неполный ActionSpec registry считать отсутствием promotion, не генерировать фиктивные actions.
- Продвигать ActionSpec cohort-by-cohort после аудита: schema, inputs/outputs, side effects, determinism, timeout, resource class, permissions, receipt, retry safety, invalidation/dependencies.
- Для каждого ActionSpec: positive fixture, malformed input, missing dependency, timeout, permission denial, partial output, stale snapshot, retry/idempotency.
- Recall exam: по изменённым файлам и семантике задачи planner обязан выбрать все обязательные checks; missed mandatory check = fail.
- Negative fixtures: check после early return, fake green, unavailable tool, stale cache, false N/A, bypass без receipt.
- Кэш только для hermetic actions с полным input/environment/tool digest; cache hit ссылается на исходный receipt.
- Human/manual review — отдельная обязанность, не заменяется LLM pass.

Exit: ноль missed required checks на frozen impact suite; каждый skip/N/A/bypass объяснён; trace changed artifact → dependency → obligation → receipt.

### Phase 5 — научный vertical slice (P1)

Один реальный исследовательский цикл:
1. source snapshot + exact locator;
2. Assertion отдельно от Proposition/Claim;
3. evidence с quote/value/unit/conditions/access level/hash;
4. model/formula с assumptions, domain, dimensions;
5. Lean link с theorem/commit/axioms и границей «доказано в модели»;
6. experiment design с estimand, discriminating prediction, MDE/power, controls, seeds, stopping rule;
7. immutable run + passport + raw artifacts;
8. analysis с uncertainty, sensitivity и deviations;
9. independent review по digest;
10. explicit decision без автоматического повышения claim.

Выбрать понятный исторический случай с доступными входами и результатами. Не выбирать только удобный пример; включить отрицательный/void кейс и конфликт evidence.

Exit: независимый reviewer повторяет цепочку; v1/new сравниваются только при семантической эквивалентности; несопоставимое помечено явно.

### Phase 6 — migration и cutover (P2)

- Импортировать .coord/ и legacy sources через read-only export + explicit ID mapping.
- Сохранить оригинальные bytes/hash/path/commit и migration status.
- Shadow-compare old/new projections на representative corpus.
- Сверить counts, orphan refs, duplicate IDs, status distributions, hashes и unresolved conflicts.
- Перевести новые задачи на единый runtime после parity.
- Старые writers выключать по одному после периода наблюдения и rollback rehearsal.
- Legacy readers оставить read-only до подтверждения отсутствия живых потребителей.
- Не удалять исторические ветви, артефакты и данные ради чистоты.

Exit: 100% inventoried items имеют imported / intentionally excluded with reason / unresolved status; ноль unexplained hash mismatch; restore и rollback rehearsed.

### Phase 7 — frozen environment evals и безопасная эволюция (P2)

- Frozen evaluation corpus: bug fixes, schema changes, science tasks, adversarial tasks, recovery, multi-agent conflicts.
- Baseline: task success, regression, false-green, missed checks, cost/time per accepted artifact, reviewer disagreement, scientific cycle completion.
- Single-agent vs multi-agent сравнивать на одинаковых задачах и бюджетах.
- Эволюция: proposal → isolated branch/worktree → full eval → independent review → accept/rollback.
- Frozen holdout недоступен агенту-автору до adjudication.
- Нельзя менять eval criteria в той же candidate change; policy change — отдельная reviewed task.
- Goal-vector/ratchet дополняет конкретные метрики, не заменяет их.

Exit: кандидат не ухудшает hard safety/science invariants; improvements воспроизводимы; rollback tested; self-evaluation не является единственным основанием.

## 4. Сквозная тестовая стратегия

1. Contract: JSON Schema, SQL constraints, enum exhaustiveness, canonical serialization, cross-schema compatibility.
2. Unit/property: idempotency, state transitions, fencing, hashes, parsers, context budget, graph traversal, units/dimensions.
3. Integration: Control Plane + CAS + Context Builder + Verification Plane + passport + KG projection.
4. Fault injection: process kill, crash windows, clock anomalies, duplicate delivery, disk full, partial artifact, worker revocation.
5. Reproducibility: clean checkout, pinned toolchains, same inputs/seeds, independent build, byte/hash comparison, declared nondeterminism.
6. Scientific: prereg frozen, fires/silent/specific/sham, MDE arithmetic, expected-coincident detection, uncertainty, negative/void/N/A handling, limitations.
7. Security/policy: path traversal, scope escape, symlink, secret leakage, unauthorized tool, stale lease, revoked principal, network policy.
8. Environment evals: frozen held-out tasks and adversarial prompts; measure false acceptance and missed obligations, not only completion.

Каждый check receipt содержит exact command/procedure, code/input/environment hashes, time, outcome, output digest и объяснение skip. Pass означает, что именно этот check реально запускался; результат не наследуется с другой ветки или версии.

## 5. Тестирование по ролям агентов

Это обязательная независимая role-based acceptance suite после реализации соответствующего кода. Роли проверяются отдельными агентами/контекстами, а не одним агентом, который просто описал несколько мнений.

| Роль | Проверяемые риски | Pass criteria |
|---|---|---|
| Orchestrator | гонки зависимостей, deadlock, starvation, потерянные задачи | корректный DAG, видимые блокировки, восстановление |
| Main/Owner | отмена/приоритет/TTL, canonical decisions, authority | явные границы полномочий, нет скрытых решений |
| Worker/Coder | изоляция, повтор submit, scope escape | только разрешённые пути/tools; stale/retry безопасны |
| Literature/Evidence | неверная цитата, подмена источника, abstract как full text | locator+quote+hash+access level; extraction не повышает claim |
| Model/Math | размерностная ошибка, скрытые допущения, диапазоны | типизированные величины/условия; assumptions и counterexample сохранены |
| Formal/Lean | неверная модель, скрытая аксиома, stale theorem link | pinned commit/toolchain, theorem name, axiom scope; нет эмпирического overclaim |
| Experiment designer | underpowered design, слабый control, post-hoc hypothesis | frozen prereg, MDE/power, discriminating prediction |
| Executor | crash/retry/timeout, одинаковые arm hashes, incomplete artifact | durable receipt; technical/scientific outcomes не смешаны |
| Analyst | p-hacking, wrong denominator, ignored exclusions | reproducible analysis, deviations, uncertainty, sensitivity |
| Independent reviewer | author bias, missing evidence, unsupported promotion | reviewer не автор; digest совпадает; objections/verdict recorded |
| Integrator/Release | conflict, wrong base, missed check, dirty files | exact-base, write-scope, mandatory checks, integration receipt |
| Security/Adversarial | traversal, prompt/tool injection, secret exfiltration | fail-closed, redaction, least privilege, revocation |
| Recovery/Operations | reboot, restore, GC, stale projections, DB corruption | restore tested; event/projection consistent; reachable blobs intact |
| Evaluator | Goodhart, holdout leakage, evaluator drift, false-green | sealed holdout, independent scoring, pinned policy |

Сценарии: single agent end-to-end; main+1 worker; main+3–4 workers с зависимостями; два worker на один ресурс; worker после lease expiry; reviewer reject → исправление → повторный review; restart и context recovery; owner TTL expiry; malicious source prompt injection; все пять научных исходов end-to-end; change impact planner обязуется выбрать все нужные checks.

Для каждого сценария фиксировать ожидаемую event trace, разрешённые/запрещённые side effects, итоговые записи, hashes и recovery state.

## 6. Метрики оптимизации

Сначала измеряем baseline, не назначаем цели из воздуха:
- coordination share main, worker idle/wait;
- time-to-first-useful-action и time-to-accepted-artifact;
- стоимость/время на один независимо принятый результат;
- task success по типам и ролям;
- false-green и missed-required-check rate;
- context bytes/tokens и полезность retrieval;
- retry/recovery success, duplicate delivery, stale write attempts;
- orphan artifacts и GC safety;
- reviewer disagreement/return rate;
- scientific cycle completion и provenance completeness;
- single-agent vs multi-agent quality under equal budget.

76.9% coordination и прочие числа старых отчётов — исторические claims, пока не воспроизведены тем же измерителем на текущем HEAD.

## 7. Правила исполнения

- Одна задача — один ограниченный branch/worktree; несколько workers не делят writable workspace.
- Task фиксирует base commit, schema/profile version, allowed paths, deliverables и reviewer.
- Не менять научные данные и критерии доказательности в задаче инфраструктурной оптимизации.
- Не менять eval suite одновременно с кандидатом, который она оценивает.
- Недоступный check нельзя маскировать под pass; неудачные попытки не удаляются.
- Архитектурные изменения можно интегрировать без старого монолитного gate только с перечнем выполненных/невыполненных checks; научная приёмка этим не заменяется.
- Защищённые/канонические файлы не менять до установления владельца и migration path.
- Каждый дефект получает severity, evidence, reproducer, fix, regression test и owner.

## 8. Что сознательно не делать сейчас

Не переписывать control.py/v2_ops.py ради чистоты; не переносить KG в новую БД; не строить distributed orchestrator/message broker; не включать cache для non-hermetic actions; не продвигать все actions разом; не мигрировать научные данные до parity; не отключать старые checks/writers до независимой замены и rollback; не принимать автономную эволюцию без frozen holdout.

## 9. Первый backlog

| ID | Приоритет | Работа | Зависимости | Приёмка |
|---|---:|---|---|---|
| A0-01 | P0 | inventory canonical sources + read-only hashes | — | reproducible manifest |
| A0-02 | P0 | reconcile lifecycle/outcome/lease contract matrix | A0-01 | all conflicts classified |
| A1-01 | P0 | repair run-manifest outcome semantics | A0-02 | five outcomes + technical status distinct |
| A1-02 | P0 | cross-schema fixtures and selftest | A1-01 | positive/negative enum tests |
| A1-03 | P0 | correct stale audit decisions and links | A0-02 | decisions cite current evidence |
| A2-01 | P1 | crash/retry/stale-worker fault suite | A0-01 | no stale writes or lost accepted state |
| A2-02 | P1 | CAS GC root inventory and restore drill | A0-01 | no reachable blob collected |
| A3-01 | P1 | context manifest + payload metrics | A0-01 | replayable context |
| A3-02 | P1 | memory-layer contract + retrieval eval | A3-01 | frozen retrieval quality |
| A4-01 | P1 | ActionSpec cohort promotion | A0-02 | per-action negative fixtures |
| A4-02 | P1 | verification recall exam | A4-01 | zero missed required checks |
| A5-01 | P1 | one scientific vertical slice | A1-02,A2-01 | independent reproduction/review |
| A6-01 | P2 | legacy shadow migration | A5-01 | lossless mappings and rollback |
| A7-01 | P2 | frozen environment eval + evolution loop | A3/A4/A5 | held-out no-regression + rollback |

## 10. Условие готовности

Cutover разрешён не по признаку «всё зелёное», а когда один runtime обслуживает задачи и научный цикл; контракты согласованы; пять исходов и четыре контроля проходят end-to-end; crash/recovery/revocation не нарушают provenance/fencing; context/memory replayable; planner доказал полноту на frozen suite; один исторический цикл независимо воспроизведён; legacy migration имеет disposition и rollback; role-based evals не выявляют критических обходов; эволюция не ухудшает scientific/safety invariants.

До выполнения условий v3 — целевая архитектура, не завершённый продукт.
