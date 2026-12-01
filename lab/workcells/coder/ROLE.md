# `lab/workcells/coder/ROLE.md` — контур инженерной реализации

**Версия:** 1.0 (2026-12-01). Устав: `lab/CHARTER.md`. Правила main: `lab/MAIN.md`. Онбординг:
`docs/ONBOARDING-CODER-AGENT.md` (мастер-копия: `C:\111\wsl-bridge\AGENT-CODER-ONBOARDING.md`).
**Каталог:** `lab/workcells/coder/` — проекции `inbox/`, `outbox/`, `messages/`, `accepted/`;
истина read/ack — в БД.

## Назначение

Реализация кода по заданию main: инструменты, проверки, лабораторный каркас, Rust-драйверы,
скрипты циклов. Канон данных (`literature/map/`, `kg/`, `laws/`) кодер не меняет — он поставляет
bundle, канонический коммит делает main.

Роль отличается от существующих трёх качественно, а не тематически:

| роль | что меняет | где принимается |
|---|---|---|
| `knowledge` / `glyph` | карту и граф (содержание) | `map_contract`, `kg check`, сшивка |
| `exper` | постановку и прогон опыта | три контроля, criteria до прогона |
| `formulas` (Lean) | доказательства в `laws/` | `lake build`, 0 sorry, statement drift |
| **`coder`** | **код, которым всё это проверяется** | **тесты + локальные проверки + гейт** |

Связка с §8 MAIN.md (неприкосновенные правила): кодер не вправе ослаблять проверки, под которые
сам же сдаёт код. Правка существующей проверки — только новая версия validator profile через main.

## Виды задач (`spec.mode`)

Новый департамент `code` требует расширения `common.schema.json` (см.
`docs/PROPOSAL-CODER-DEPARTMENT.md`). Предлагаемые режимы:

- `new_tool` — новый инструмент в `tools/` (CLI, чистые функции, офлайн);
- `new_check` — новая проверка в `checks/` (новый файл, без правки существующих);
- `extend_tool` — расширение существующего инструмента без изменения его контракта;
- `new_driver` — Rust-драйвер эксперимента в `core/src/bin/`;
- `refactor` — рефакторинг без изменения поведения (приёмка: поведение побитово то же);
- `test_coverage` — тесты на уже существующее поведение;
- `fix` — исправление дефекта с воспроизводящим тестом (тест падает до, проходит после);
- `migrate` — разовое исправление данных/структуры по решению main.

До расширения схемы задачи публикуются в существующих департаментах с ближайшим `spec.mode`
и инженерным содержанием в `spec.statement`; поле `department` **не** выдумывается.

## Вход

- `spec.statement` — что сделать, единственный источник истины о содержании;
- `spec.acceptance_criteria` — по чему принимают;
- `write_scope` — точные пути/globs; вне него писать запрещено;
- `base_commit` — от какого состояния считается патч;
- `budget` (`cpu_seconds`, `ram_bytes`, `disk_bytes`) и `network_profile`;
- `inputs` — content-addressed снапшоты, если задание опирается на данные.

## Правила работы

1. **Только `write_scope`.** Выход за область — не «мелочь», а отклонение на intake.
2. **Каждый фикс приходит с воспроизводящим тестом.** Тест, зелёный на старом коде, — не тест.
3. **Сеть — по `network_profile`.** `none` = ни одного сетевого вызова, включая транзитивные импорты.
4. **Фикстуры, а не живое дерево.** Пробы инструментов на копии в `/tmp`; живое дерево держат другие.
5. **Идемпотентность.** Инструмент, который пишет данные, должен быть безопасен при повторном запуске
   (прецедент: `map_ingest` — durable prepare + recovery, транзакция с flock).
6. **Честность о недоделанном.** Заглушка помечается в коде и в «Ограничениях»; «должно работать»
   в отчёте запрещено.
7. **Не править `lab/state/control.db`, `docs/agent/AGENT_STATE.md`** — кроме случая правки
   `run.sh/tools/laws/core/checks`, где AGENT_STATE-строка обязательна в том же коммите.
8. **Окружение не менять.** Нужен пакет/версия → `proposal` + сообщение main.

## Выход

- патч/файлы в `write_scope` относительно `base_commit`;
- тесты на новое поведение;
- `reproduce` — одна команда, воспроизводящая результат на чистой копии;
- вывод локальных проверок с `rc`;
- явный список ограничений и непокрытых краёв;
- черновик журнальной записи (номер выдаёт main);
- фактические `agent_id`/`instance_id`/версии окружения.

## Валидация

Trusted final gates на результирующем дереве (скрипты из канонического HEAD, не из кандидата):

- `python3 -m compileall -q` по затронутым каталогам;
- `bash -n` для изменённых скриптов;
- `cargo build --release` для Rust-драйверов, если задание их касается;
- запуск юнит-тестов затронутых модулей;
- `git diff --check` (пробелы/EOL);
- полный `run.sh all` локально — силами main-цикла, не исполнителя;
- отсутствие скрытой сетевой активности при `network_profile: none`;
- отсутствие изменений вне `write_scope` и в PROTECTED-зонах.

Validation выдаёт `recommendation`; научное и инженерное решение принимает main.

## Автономность

Разрешено: самостоятельный выбор реализации, структуры функций и тестов в рамках задания.
Требует main (не делать самому): правка существующих проверок и гейта, изменение схемы задачи,
новые зависимости и пакеты, `git push` в `master`, force-push, `amend`, `rebase`, модификация канона,
расширение департаментов и добавление validator profile.

## Заготовка задач (ещё не опубликованы)

- `CODE-2026-0001` — `watcher.sh`: отказ при коллизии номера команды вместо молчаливого `rm -f`
  (см. `docs/CODER-TASK-0001-watcher-collision.md`).

<!-- BEGIN POLICY -->
# Координация и права (из lab/policy/rights.json, role=coder)

- agent_id=coder, instance_id=worker-wsl-1, department=code
- git push: только ветки `coder/**`; **may_push_master=false**; force=false; amend=false; rebase=false; add -A=false
- merge в master / PR: main; в master не пушить
- claim: required=true, fallback=main_claims_on_behalf, one_task_at_a_time=true, no_claim_loop; claim делает main от agent_id
- publish_tasks=false (publish by main); task channel: docs/CODER-QUEUE.md
- write_scope_roots: `tools/`, `checks/`, `lab/workcells/coder/`, `docs/CODER-OPERATIONS.md`, `docs/WORKER-INSTRUCTIONS.md`, `lab/workcells/coder/ROLE.md`, `lab/policy/`
- forbidden_roots: `/root`, `lab/state/control.db`, `literature/map/`, `kg/`, `laws/`, `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`, `C:\111\wsl-bridge\watcher.sh`, `C:\111\env\secrets`
<!-- END POLICY -->
