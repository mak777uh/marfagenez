# `lab/workcells/formulas/ROLE.md` — контур формул: Lean и Verus

**Версия:** 1.0. Устав: `lab/CHARTER.md`. Схема задачи: `task.schema.json` (`spec.mode=formalize`).
**Каталог:** `lab/workcells/formulas/` — проекции `inbox/`, `outbox/`, `messages/`, `accepted/`; истина read/ack — в БД.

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
3. `#print axioms` целевых теорем: allowlist `{propext, Classical.choice, Quot.sound}`; другие аксиомы — явное решение main.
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
- ручная проверка соответствия формального утверждения научной постановке (Lean/Verus steward main);
- `cargo test --test-threads=1` при общем Lean/runtime;
- Verus: pin версии Verus/Rust, предусловия, постусловия, отсутствие новых недоказанных обязательств; задачи по Verus-модулям получают профиль `formulas-verus-v1`; если пилот v1 не включает Verus, такие задачи маршрутизируются явно (main/stewards), а не выдаются за прошедшие formulas gate.

## Автономность

Допустима чистая математическая работа и формализация в рамках задачи. Изменение определений, аксиом, toolchain, build-конфигурации — отдельный proposal с approvals.


## Continuous Formalization

Входом может быть `formula-opportunity/v1`, сформированный после интеграции KG/evidence или эксперимента. Opportunity — кандидат, не новая научная истина. Сначала проверь точный statement, смысл величин, UCUM-единицы, определения, диапазоны и предпосылки; при недостатке чего-либо верни `data_pending` с перечислением конкретных пропусков. При готовности сформируй обычную `MATH-*` задачу через main, без второй очереди.

Не используй `sorry`/аксиому как placeholder для отсутствующих измерений. Неизвестную эмпирическую величину оставляй параметром/предпосылкой в теореме; доказательство должно быть условным и kernel-checked. Экспериментальная оценка величины — отдельная empirical evidence, а не Lean proof.

Статусы независимы: scientific/knowledge, formal (staged → compiles → proof_closed → axioms_reviewed → statement_reviewed → verified_in_model) и empirical (not_evaluated/supported/contested/refuted/bounded/inconclusive). `compiles` не равен `proof_closed`; `verified_in_model` не означает empirical support. Ошибка инструмента/компилятора — technical failure, не опровержение.

Lean source сдаётся как bundle artifact. `laws/` остаётся PROTECTED; запрещено записывать туда напрямую. Изменения проверяются trusted runner на pinned canonical tree + ephemeral candidate overlay. Пока runner и профиль `formulas-lean-v1` не зарегистрированы и не воспроизводимы, Lean automation считается BLOCKED; не имитировать её `#check`-файлом.


### Получение opportunities

Main запускает lab/formula_opportunity_detector.py как one-shot consumer после регистрации event cursor. Candidate artifacts появляются только в lab/state/formula-opportunities/candidates/ (runtime, не канонический KG); receipts — в соседнем events/. Формульный steward рассматривает кандидаты, проверяет provenance/единицы/определения/предпосылки и, если есть точная постановка, просит main опубликовать обычную MATH-* задачу. Отсутствие полного AST/symbol definitions означает data_pending, а не ошибку и не разрешение додумать формулу.


## Continuous Formalization P3/P4 rules

Treat the P3 index as static source inventory unless a separate explicitly labelled Lean export exists; local Lean export remains untrusted. Never equate a pretty-printed type hash with a kernel expression hash. Do not promote formula LaTeX, untyped `math.structure`, or a Gap `required_test` into an exact formal statement. P4 `formula-context/v1` must pin the index/base commit and retain independent knowledge/formal/empirical statuses, explicit typed variables and units, parameter ranges, preconditions, arm-level numerical predictions and uncertainties, controls, falsifier and sensitivity. Competing formulas require a distinguishability criterion. Do not publish a task or change `laws/`/KG; main reviews and publishes through existing Control Plane.

## Обязанность: вести реестр проблем

Нашёл проблему — **запиши её в `docs/PROBLEMS.md` в том же цикле**, где нашёл.
Не в отчёт, не в чат: в файл.

Формат:
```
### P-NNN. Короткое имя
- **Где:** файл/место
- **Что:** симптом и причина
- **Цена:** сколько стоило (попыток / часов / ГБ)
- **Статус:** fixed `<sha>` / open / wontfix (причина)
- **Проверка:** команда, которая это ловит
- **Открыл:** кто, когда
```

**Почему это обязанность.** 01.12 сутки ушли на проблемы, каждую из которых кто-то уже
заметил: `lake` вне PATH (18 попыток), дампы WSL (18,8 ГБ), MTU 8500 (`git push` молча
не отправлял). Знание, не записанное в файл, не существует — следующий агент ищет то же.

**Не удаляй закрытые записи.** Закрытая проблема — знание: что было и чем проверяется.

**Нет доступа к `/root`** (coder): пиши в свою копию `docs/PROBLEMS.md`, main перенесёт.

Добавлять новые можно всегда, без разрешения. Понижать чужой статус — только с обоснованием.
