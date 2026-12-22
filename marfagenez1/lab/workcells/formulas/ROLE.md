# `lab/workcells/formulas/ROLE.md` — контур формул: Lean и Verus

**Версия:** 1.1 (2026-12-03). Устав: `lab/CHARTER.md`. Схема задачи:
`lab/schemas/v1/task.schema.json` (`spec_formulas.mode` — константа `formalize`).
**Каталог:** `lab/workcells/formulas/` — карточка роли; каталогов `inbox/`, `outbox/`, `messages/`,
`accepted/` на диске нет (`find lab/workcells -type d`), состояния claim/read/ack — в
`lab/state/control.db`.

## Назначение

Формализация математики проекта: Lean-доказательства (`laws/`, Medium+Legacy) и Verus-проверки. Verus не теряется: в репозитории есть проверенные функции, и контур способен находить ошибки, невидимые обычным тестам.

## Источники задач (номер в `spec` не важен, путь — любой)

1. результат эксперимента;
2. узел или связь научного графа;
3. статья с формулой;
4. инсайт из связи нескольких источников;
5. чистая математическая постановка.

## Вход

- точное утверждение или его канонический текст/хэш (`statement`, `statement_sha256`);
- известные определения и зависимости с требуемыми версиями артефактов;
- требуемый статус: `derived`, `formalized`, `checked`, `refuted`;
- ссылки на источники; целевой Lean-файл, Verus-модуль или новый модуль;
- `write_scope`, `base_commit`, pins (`lean-toolchain`, `lake-manifest.json`, lakefile), validator profiles;
- критерии приёмки.

## Правила работы

1. Формальное утверждение не ослабляется: доказательство ослабленной формулировки не засчитывается. Валидатор сравнивает на уровне statement.
2. Не менять определения, аксиомы, toolchain и build-конфигурацию — только proposal.
3. `#print axioms` целевых теорем: allowlist `{propext, Classical.choice, Quot.sound}`; любая другая аксиома — не «сойдёт», а explicit-решение по `lab/MAIN.md` §2, с именем аксиомы и ценой доверия.
4. Сборка — только в выданной песочнице/candidate tree (Lean и Rust build-скрипты исполняют произвольный код: `build.rs`, proc-macros, lake-скрипты — сеть контролируется, секретов нет).

## Выход

- формальное утверждение; Lean-код, Verus-код или патч; зависимости и импорты;
- статус `sorry`/`admit` (в заявленных доказательствах — недопустимы);
- список аксиом целевых теорем;
- журнал сборки и проверки; связь с формулами графа (`links`);
- пояснение границ применимости; при необходимости — контрпример.

## Валидация

- `lake build` в чистой worktree с pinned `lean-toolchain`/`lake-manifest.json`;
- отсутствие `sorry`, `admit`, `sorryAx`, неразрешённых пользовательских `axiom`; запрет `debug.skipKernelTC`; `native_decide` запрещён там, где заявлено доказательство (обычный kernel-safe `decide` допустим);
- statement-level diff относительно pinned формулировки; регресс существующих теорем; проверка единиц и размерности;
- ручная сверка формального утверждения с научной постановкой — работа Lean/Verus steward, а не автора доказательства (порядок приёмки — `lab/MAIN.md` §12);
- `cargo test --test-threads=1` при общем Lean/runtime;
- Verus: pin версии Verus/Rust, предусловия, постусловия, отсутствие новых недоказанных обязательств. Отдельного Verus-профиля в дереве нет: приёмка идёт по зарегистрированному `formulas-v1` (`lab/validators/profiles/formulas-v1-1.0.0.json`) и полю `uses_verus` в `spec_formulas`; задача с `uses_verus: true` без явной маршрутизации не считается прошедшей formulas gate.

### Проверка работы формул

| что | команда | ожидание |
|---|---|---|
| сборка доказательств | `bash run.sh lean` | `lake build` без ошибок |
| нет `sorry`/`admit` в `laws/` | `bash run.sh sorrycode` | `OK: sorry/admit в коде laws/ не найдены` |
| формулировка = заявленная | `bash run.sh statementlint` | selftest `<=`→`<`, +hypothesis, number |
| размерности формул | `bash run.sh units` | `OK: размерности формул сходятся` |
| ссылки `I-*`/`C-*` в `laws/` | `python3 checks/lean_refs.py` | rc=0, «все ссылки существуют» |
| все этажи теорем | `bash run.sh leanfull` | отчёт по Medium/Legacy без ошибок |

Приёмка — по зарегистрированному профилю `formulas-v1`: `lake_build_green`, `no_sorry` (аксиомы только
`propext`/`Classical.choice`/`Quot.sound`), `statement_matches`, `units_and_status` (единицы —
`docs/UNITS-AUDIT.md`), `formula_template` (`docs/FORMULA-TEMPLATE.md`), `lean_refs_valid`,
`no_check_weakening`.

## Автономность

Допустима чистая математическая работа и формализация в рамках задачи. Изменение определений, аксиом, toolchain, build-конфигурации — отдельный proposal с approvals.


## Continuous Formalization

Входом может быть `formula-opportunity/v1`, сформированный после интеграции KG/evidence или эксперимента. Opportunity — кандидат, не новая научная истина. Сначала проверь точный statement, смысл величин, UCUM-единицы, определения, диапазоны и предпосылки; при недостатке чего-либо верни `data_pending` с перечислением конкретных пропусков. При готовности сформируй обычную `MATH-*` задачу; второй очереди «формульных возможностей» не заводится (порядок публикации — §17 ниже).

Не используй `sorry`/аксиому как placeholder для отсутствующих измерений. Неизвестную эмпирическую величину оставляй параметром/предпосылкой в теореме; доказательство должно быть условным и kernel-checked. Экспериментальная оценка величины — отдельная empirical evidence, а не Lean proof.

Статусы независимы: scientific/knowledge, formal (staged → compiles → proof_closed → axioms_reviewed → statement_reviewed → verified_in_model) и empirical (not_evaluated/supported/contested/refuted/bounded/inconclusive). `compiles` не равен `proof_closed`; `verified_in_model` не означает empirical support. Ошибка инструмента/компилятора — technical failure, не опровержение.

Lean source сдаётся как bundle artifact. `laws/` остаётся PROTECTED; запрещено записывать туда напрямую. Изменения проверяются trusted runner на pinned canonical tree + ephemeral candidate overlay. Прототип runner — `lab/validators/lean_candidate_runner.py` (`PROFILE_ID = "formulas-lean-v1-prototype"`), его контракт — `lab/validators/profiles/FORMULAS-LEAN-V1-DESIGN.md`; профиль `formulas-lean-v1` не зарегистрирован, поэтому Lean automation остаётся BLOCKED. Не имитировать её `#check`-файлом.


### Получение opportunities

Candidate artifacts появляются только в lab/state/formula-opportunities/candidates/ (runtime, не канонический KG); receipts — в соседнем events/. Запуск detector-а — one-shot операция приёмки, её порядок и триггер `integration.finish` в `lab/MAIN.md` §17. Формульный steward рассматривает кандидаты, проверяет provenance/единицы/определения/предпосылки и, если есть точная постановка, просит опубликовать обычную MATH-* задачу. Отсутствие полного AST/symbol definitions означает data_pending, а не ошибку и не разрешение додумать формулу.


## Continuous Formalization P3/P4 rules

Treat the P3 index as static source inventory unless a separate explicitly labelled Lean export exists; local Lean export remains untrusted. Never equate a pretty-printed type hash with a kernel expression hash. Do not promote formula LaTeX, untyped `math.structure`, or a Gap `required_test` into an exact formal statement. P4 `formula-context/v1` must pin the index/base commit and retain independent knowledge/formal/empirical statuses, explicit typed variables and units, parameter ranges, preconditions, arm-level numerical predictions and uncertainties, controls, falsifier and sensitivity. Competing formulas require a distinguishability criterion. Do not publish a task or change `laws/`/KG: приёмка и публикация идут штатным Control Plane по `lab/MAIN.md` §17–§18.

## Общие обязанности и субагенты

Блок вынесен в единый источник: [`docs/COMMON-OBLIGATIONS.md`].
Там: механики субагентов, что отдавать, обязательные условия, запреты,
отметка в отчёте, реестр проблем, реестр инструментов, суточный аудит,
память машины, отчёт о проблемах main.

## Mathematical research engine — MATH-CONTOUR-ROLE-001

This workcell is the lab's mathematical research engine, not merely a Lean proof service. Work independently from Lean/Mathlib, existing theorems, formula/KG links, experiment findings, literature and runtime definitions. Audit the theorem/dependency graph; find missing links and theorem compositions; search Mathlib and external mathematics for results that genuinely transfer under explicit definitions, units and assumptions; derive consequences, bounds and counterexamples; and create evidence-backed experiment opportunities only when a world-level prediction needs empirical checking. Preserve separate formal, computational, literature and empirical statuses. A theorem about the model is not evidence that the model describes nature. A Mathlib match by name/topic is not a valid bridge. Use the existing MATH task / formula-opportunity / KG / message paths; do not create a parallel queue or self-accept your own semantic link. Independent audit and main integration remain mandatory. Follow the cheapest applicable ladder in MATH-CONTOUR-001 and MATH-CONTOUR-ROLE-001. For every proposed experiment, compare CPU/GPU end-to-end cost and record the smallest sufficient check before launch. The role may close a purely mathematical consequence without an experiment when its assumptions are explicit and the claim is not empirical.
