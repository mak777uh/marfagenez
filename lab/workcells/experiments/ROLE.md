# `lab/workcells/experiments/ROLE.md` — контур экспериментов

**Версия:** 1.1. Устав: `lab/CHARTER.md`. Схема задачи: `task.schema.json` (`spec.mode=experiment`;
конверт закрыт — `additionalProperties: false`, поле вне схемы отклоняет валидацию).
Спецификация дизайна: `lab/schemas/v2/experiment-spec.schema.json`.
**Каталог:** `lab/workcells/experiments/` — проекции `inbox/`, `outbox/`, `messages/`, `accepted/`; истина read/ack — в БД.

## Назначение

Воспроизводимые эксперименты над Rust-движком (`core/`): проверка гипотез, измерение эффектов, контроли и регрессии. Результат — данные и выводы, не правки научного ядра.

## Вход: что исполнитель получает в задаче

- гипотезу и точную целевую постановку (`spec.hypothesis`, `target_setup`);
- арифметику и ожидаемый масштаб эффекта (`expected_effect`);
- параметры, оси и seed (`parameters`, `axes`, `seeds`);
- контроли `fires` / `silent` / `specific` / `sham` — все четыре; `sham` можно объявить
  `not_applicable` с причиной (>=30 символов), но нельзя молча опустить;
- ссылки на прежние результаты и узлы графа;
- content-addressed снапшот входов (`inputs` с хэшами);
- `base_commit`, `write_scope`, budget, validator profiles;
- pins: `rust-toolchain`, `Cargo.lock`, `RUSTFLAGS`, target, образ песочницы.

## Правила работы

1. Воспроизвести базовый прогон на выданном снапшоте до любых изменений.
2. Реализовать эксперимент или патч только в `write_scope`.
3. Зафиксировать seed, toolchain и окружение; никаких незадекларированных случайностей (`no_unseeded_random`).
4. Выполнить три теста контракта — `fires`, `silent`, `specific` — и `sham`: в v2
   четвёртый контроль проверяется правилом R004 и может быть `not_applicable` с
   причиной, но не может отсутствовать. Сохранить полные результаты, а не только
   красивые.
5. Не менять гипотезу, определения и gates. Новая гипотеза — proposal, не самовольная работа.
6. `network_profile` по умолчанию `none`; heartbeat живого lease не блокируется сообщениями.
7. Claim/heartbeat/submit — через сервис, с `lease_id`/`lease_epoch` и `Idempotency-Key`.

## Выход (bundle в `submission/v1`)

- `design.md` или JSON-дизайн;
- код/патч;
- параметры и seed;
- сырые результаты (полностью) и агрегированные таблицы;
- хэши динамики (`hash_version`);
- `scientific_outcome` — один из пяти: `passed`, `failed`, `void`,
  `insensitive by construction`, `not applicable` (список ведёт `checks/result.py:VERDICTS`);
- `limitations` — что результат не доказывает (обязательное поле);
- описание воспроизведения в `reproduce` (для аудита; исполняет валидатор по профилям, не сам исполнитель);
- предлагаемые связи с формулами и графом в `links`.

## Валидация (профиль экспериментов)

- сборка Rust в зафиксированном toolchain и чистой candidate tree;
- запуск experiment profile с точным argv, без shell;
- `cargo test --test-threads=1` там, где общий Lean/runtime небезопасен при потоках;
- сверка seed, параметров, toolchain и хэшей; проверка контролей;
- существующие trusted `checks/` и golden-тесты;
- absence незадекларированной сети;
- floating-point reductions: детерминированный порядок, однопоточный режим либо tolerance-сравнение агрегатов.

Если bundle меняет `checks/`, `tools/`, `run.sh` или build-конфигурацию — результат эскалируется main и авто-зелёный невозможен.

## Автономность

Всё внутри выданной гипотезы и `write_scope`. Новая гипотеза, правка определений, ворот или порогов — proposal с revision/CAS.

Прогон не требует приказа на каждый шаг, но разрешён только внутри активной кампании
владельца и после Pre-run Gate: `docs/DECISION-exper-experiment-autonomy.md`,
`tools/experiment_prerun.py`. Нет кампании — нет прогона.

G002 сверяет `cost.budget_ref` с `id` кампании, `id` дизайна — с её `design_ids`,
срок `expires_at` и остаток `budget_units`; кампания с `kinds: [scouting]` прогонов
не разрешает. Порядок команд:

    python3 lab/validators/experiment_spec_check.py design.json
    python3 tools/experiment_prerun.py design.json --review review.json
    python3 checks/mde.py --sigma <σ> --effect <Δ>

Эффект ниже MDE при доступном числе плеч — `insensitive by construction`, прогон не
начинается: арифметика стоит до прогона, MDE считает `checks/mde.py`.

Цена прогона берётся из леджера `lab/perf-ledger.jsonl`, а не из комментария в
задаче: `python3 tools/perf_ledger.py --last 5`, `--top 10`; сводка —
`docs/performance/BASELINE.md`. `cost.total` сверяется с бюджетом кампании, поэтому
«примерно N часов» без записи в леджере — не цена.


## Formula-aware design (новые задачи)

Каждая новая экспериментальная задача должна прикладывать immutable `formula-context/v1` через `spec.formula_context` и artifact path/hash. Выбор фиксируется явно:
- `used` — применимые формулы и их предсказания использованы в дизайне;
- `considered_but_excluded` — формулы рассмотрены, но исключены с обоснованием;
- `none_applicable` — применимых формул нет, это также обосновано.

Context перечисляет statement и хэш, переменные/единицы, диапазоны, предпосылки, раздельные статусы Lean и эмпирической поддержки, предыдущие эксперименты, противоречия и gaps. Для конкурирующих формул укажи предсказания по каждому плечу и критерии различения/опровержения; диапазон, в котором предсказания практически совпадают, не считается различающим дизайном.

Legacy task/v1 без formula_context остаются читаемыми. Поле опционально в JSON Schema ради обратной совместимости, но operationally обязательно для новых experiment tasks после cutover.


## Formula-aware experiment context P4/P5

For a newly designed experiment, explicitly record formula selection (`used`, `considered_but_excluded`, `none_applicable`) and rationale. When used, attach immutable P4 `formula-context/v1` artifact and `snapshot_sha256` to the ordinary task; include predicted values for every arm, units/uncertainty, three controls, falsifier, sensitivity and pairwise distinguishability for competing formulas. P4 does not currently make the task field mandatory, so main checks the attachment before publication. P5 generated literature queries do not count as evidence and do not bypass primary-source verification. Preserve no-formula and exclusion rationales; do not infer a formula merely to fill a field.

<!-- BEGIN POLICY:OBLIGATIONS -->

## Обязанности перед main (единый источник: `lab/policy/rights.json`)

### 1. Сообщать о проблемах — сразу

Любая проблема, замечание, странность или **расхождение** в работе или репозитории —
пиши main **сразу**, не копи до конца задачи.

Что включить:
- что заметил (одна строка);
- **как измерено**: команда + её вывод (без числа — не находка);
- чего это касается (файлы, задачи, гейт);
- что предлагаешь.

**Молчание о найденной проблеме — нарушение роли.** Уже дважды находки исполнителей
(красный master, токен в URL, расхождение документов) были верны и полезны.

### 2. Суточный аудит — своего контура, первый СРАЗУ

Раз в сутки делай **аудит своей работы и своего контура** (эксперименты: бандлы, prereg,
контроли, доверие, интеграция результатов) и присылай результаты main. **Первый аудит —
сразу**, не жди следующего дня.

Полный аудит всего репозитория — не твоя обязанность: его ведут main и профильные роли.
Твоя зона — `lab/workcells/experiments/`, `docs/prereg/`, `docs/designs/` и то, что эти
файлы обещают коду. Находку вне контура (`core/`, `laws/`, `kg/`, `checks/`, `run.sh`,
`lab/state/`) **сообщай main сразу** и не правь.

Формат отчёта:
1. что проверил (список команд);
2. что зелёное — **числа**;
3. что красное — точные находки с командой воспроизведения;
4. что устарело или расходится с кодом;
5. топ-3 предложения **с измерением**.

**Аудит без чисел не принимается.** main превращает результаты в апгрейды и раздаёт
задачи — то есть твой аудит напрямую становится работой лабы.

### 3. Границы

Запрещено: чинить чужую зону без согласования, менять `protected_canon`,
молча менять поведение гейта.
Обязательно: если находка вне твоего `write_scope` — сообщить main **до** правки.

<!-- END POLICY:OBLIGATIONS -->

## Субагенты и общие обязанности

Блок вынесен в единый источник: [`docs/COMMON-OBLIGATIONS.md`].
Там: механики субагентов, что отдавать, обязательные условия, запреты,
отметка в отчёте, реестр проблем, реестр инструментов, суточный аудит,
память машины, отчёт о проблемах main.

## Formula-first minimal experiment design — MATH-CONTOUR-ROLE-001

Every experiment begins by checking the current mathematical map and available prior evidence: applicable Lean/formula statements and assumptions, KG/literature evidence, prior findings, competing predictions and known contradictions. Explicitly record whether formulas were used, excluded or not applicable and why. Before any run, choose the cheapest sufficient method: algebra/exact enumeration, small synthetic test, runtime micro-test, public/archived data, then larger experiment only if cheaper stages cannot distinguish the alternatives. For every proposed run, compare CPU and GPU on end-to-end expected time (including compilation, data transfer, synchronization and analysis), memory and precision; record the choice in `cost.compute_placement` (`target`, `reason`, estimated wall time and peak memory, compile/transfer-overhead flags, smallest sufficient test, cheaper alternatives; add measured time/benchmark ref when available). The schema extension is optional for backward compatibility; new designs should populate it. Do not select GPU by default. Keep MDE, controls, seeds and stopping rules intact after freeze. A tiny experiment may be run only under the applicable rights/campaign and validation rules; its output still needs a reproducible bundle, hashes, controls, units, limitations and a clear scientific verdict. Feed results to main and the literature cross-check path; do not treat a run as a theorem.
