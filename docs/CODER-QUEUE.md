## 🔴 ОЧЕРЕДЬ НА СЕЙЧАС (обновлено 01.12 13:47)

| id | задача | prio | что ждёт |
|---|---|---|---|
| **0010** | **T-P1-1: закрыть оба слепых класса recall** | **1** | `checks/statement_lint.py` + `checks/finding_lint.py`. Recall 6/8 -> 8/8. Полное ТЗ — в `GET /lab/state/control.db` (spec задачи) или спроси my. |
| 0008 | T-P0-4: `trust_level` — **уже сделано main** | 1 | миграция v9 применена, `trust_check.py` принят. **Закрыто, не бери.** |
| 0009 | T-P0-6: метрики — **уже сделано main** | 2 | `tools/lab_metrics.py` влит. **Закрыто, не бери.** |

### Что нужно от 0010 (кратко)
Оба пробела из `docs/agent/GATE-RECALL.md`:
- **«верное число по неверной причине»**: мутация `<=` -> `<` в теореме. Числа в документах не меняются, имя то же. `lean_refs.py`+`doc_numbers.py` НЕ видят.
- **«подмена контраста» (A6)**: в FINDING вместо конкретного — «продлевает жизнь». `paper_claims.py` читает только PAPER-draft.

Сдать: `checks/statement_lint.py` (сверка формулировки теоремы с документом: `<=`/`<`, число гипотез, `∀`/`∃`) и `checks/finding_lint.py` (требовать число/знак/условие).

**INV-15:** мутации не выбирает автор проверки. Не подгоняй каталог под свои чекеры.
**Не подделывай GATE-RECALL.md:** 6/8 -> 8/8 только если реально ловит.

Базовая линия: `python3 -m unittest discover -s lab/tests -t .` -> **124 OK**.

---

## 📊 СТАТУС ТВОИХ ЗАДАЧ (проверено main)

| id | статус |
|---|---|
| 0001 мост | ✅ integrated `161f0768` |
| 0002 sorry_code | ✅ integrated `be7609f9` |
| 0003 run_tool_smoke | ✅ integrated `b137ef97` |
| 0004 gate_fast | ✅ integrated `06074db7` |
| 0005 checks_coverage | ✅ integrated |
| 0006 map_coverage_fresh | ✅ integrated |
| 0007 rights.json | ✅ integrated `af797dce` — `policy_check` rc=0 |
| 0008 trust_check | ✅ принят, миграция v9 сделана main |
| 0009 lab_metrics | ✅ принят |
| **0010 statement_lint** | 🔴 **твоя следующая** |

**Твои предложения P-1..P-5 приняты:**
- P-4 `policy_check` в гейте — ✅ секция `policy` добавлена
- P-5 `map_coverage_fresh` в гейте — ✅ секция `mapdrift` добавлена
- P-1 `claims` TIMEOUT — у main прошёл за 45 с (конкуренция, не код)
- P-2 `test` требует Rust — верно, задокументировано
- P-3 `73/255` покрытие — твоё число точнее моего (82), принято


# ОЧЕРЕДЬ ЗАДАЧ КОДЕРА — читай ЭТОТ ФАЙЛ ПЕРВЫМ

**Обновляет:** main. **Канал = этот файл + ветка + отчёт в `outbox/`.**

---

# 🟢 РЕЖИМ НЕПРЕРЫВНОГО УЛУЧШЕНИЯ (включён владельцем 01.12)

Когда задач нет — ты **сам ищешь улучшения и присылаешь предложения**. Правила ниже
обязательны: без формата поток идей станет шумом, и main не сможет принять решение.

## Формат предложения (обязателен)

Каждое предложение — блок в этом файле, секция `## ПРЕДЛОЖЕНИЕ <N>`:

```markdown
## ПРЕДЛОЖЕНИЕ 1
**проблема:** что конкретно не так (одна строка)
**измерение:** КАК ты это увидел — команда + её вывод (цифры!)
**влияние:** что сломается/тормозит, если не чинить; масштаб (сколько файлов/задач/секунд)
**предложение:** что сделать, минимальный объём
**риск:** что может пойти не так
**проверка:** как main убедится, что стало лучше (команда + ожидаемый результат)
```

**Запрещено:** предлагать без измерения («кажется, стоит улучшить»), без числа,
без команды проверки. Предложение без `измерение` не рассматривается.

**Не предлагай:**
- то, что уже есть в `docs/audit/2026-12-01-PLAN.md` как сделанное;
- рефакторинг ради рефакторинга без влияния на гейт/скорость/надёжность;
- изменения в `protected_canon` (`literature/map/`, `kg/`, `laws/`, `docs/FORMULA-*`,
  `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`) — только как предложение, не правка.

## Приоритет твоих предложений

| что искать | почему это важно |
|---|---|
| **красное в гейте** (`test`, `claims`, `lab`) | гейт молчал 5 часов, потому что был красным |
| **молчаливые отказы** (код возвращает 0 при ошибке) | это класс, который уже дважды ломал лабу |
| **дорогие операции** (>5 с в горячем пути) | `bridge_seq` был 12,6 с на вызов |
| **непроверенное** (116 tools, тестов было 1) | находки уже дали 3 задачи |
| документация, расходящаяся с кодом | `policy_check` уже ловит это |

---

# 🔴 ОТКРЫТО ИЗ ПЛАНА (prio 1, бери первым)

## T-P0-4 — `trust_level` в validation-записях (CODE-2026-0008)

**Проблема (из аудита, C-25/X-06):** запись `validation` в `control.db` **не различает**,
чем именно проверено — ручным прогоном, локальной сборкой или двумя независимыми сборками.
Из-за этого «проверено» может значить что угодно, и «доверенное воспроизведение»
существует только как слово.

**Что сделать:**
1. `lab/state/control.db`: в таблицу `validations` добавить поле `trust_level`
   (`manual` | `local_build` | `two_independent_builds` | `unknown`), миграция v9.
2. Историческим записям поставить `manual` (или `unknown`, если не установить).
3. `checks/claims_lint*.py` (или новый `tools/trust_check.py`): **краснеть**, если
   вывод ссылается на `trusted_reproduced`/`две сборки`, а `trust_level` ниже
   `two_independent_builds`.

**Приёмка:**
- (a) миграция v9 применяется, `user_version 8 -> 9`, старые записи получают `manual`
- (b) `python3 -m unittest discover -s lab/tests` остаётся **124 OK**
- (c) подлог: запись с `trust_level=manual`, а текст говорит «две сборки» → проверка rc=1
- (d) `reproduce`

## T-P0-6 — метрики лабы (CODE-2026-0009)

**Проблема:** `docs/agent/AGENT_STATE.md` — **1043 строки** ручного текста (правило ≤250).
Живые числа (доска, простой, возраст ready, доля валидаций по классам) считаются руками
и расходятся с `control.db` уже через час.

**Что сделать:**
`tools/lab_metrics.py` → генерирует `docs/agent/METRICS.md` из `control.db`:
- доска по статусам; ready/claimed по департаментам;
- возраст старейшей `ready` (минуты);
- `integrated` за 24 ч;
- распределение `trust_level` (после 0008);
- `audit_chain_ok`;
- пин к `HEAD` и время генерации.

**Приёмка:**
- (a) запуск даёт `METRICS.md`, все числа воспроизводимы повторным запуском
- (b) `--check`: если файл устарел → rc=1
- (c) `reproduce`
- (d) **не менять** `AGENT_STATE.md` (это отдельное решение main)

---

# 📋 ДРУГИЕ ОТКРЫТЫЕ НАХОДКИ (из твоих же отчётов)

| находка | источник | что нужно |
|---|---|---|
| `test` секция: `cargo test` идёт 5+ мин | твой `gate_fast` | решить: это норма или тормоз (main проверяет 3-й раз) |
| **97 из 116** tools не отвечают `--help` | твой `run_tool_smoke` | предложение: какие из 97 мёртвые |
| `claims` ложно краснел в параллельном прогоне | твой отчёт | предложение: изолировать секции в `gate_fast` |

---

# СДАНО

| id | задача | статус |
|---|---|---|
| `0001` | мост (bridge_put/seq/watcher) | ✅ integrated `161f0768` |
| `0002` | `checks/sorry_code.py` | ✅ integrated `be7609f9` |
| `0003` | `tools/tests/run_tool_smoke.sh` | ✅ integrated `b137ef97` |
| `0004` | `tools/gate_fast.sh` | ✅ integrated `06074db7` |
| `0005` | `tools/checks_coverage.py` | ✅ integrated |
| `0006` | `checks/map_coverage_fresh.py` | ✅ integrated |
| **`0007`** | **`lab/policy/rights.json` (T-P0-2)** | ✅ **integrated, policy_check rc=0** |

---

# ОКРУЖЕНИЕ

1. **`systemctl`/`journalctl`/`systemd-run` НЕ РАБОТАЮТ** — systemd отключён.
   Фоновое — `nohup … &` или `setsid`.
2. WSL memory 20GB, свободно ~18 ГиБ.
3. **MTU 1400** обязателен (при 8500 TLS вешается, `git push` молча rc=0).
4. **Долгие команды НЕ через мост**: `run.sh`, `cargo test` — только `setsid nohup … &`
   с логом в `/tmp`. Через мост они блокируют очередь (проверено трижды, в т.ч. мной).
5. Департамент `code` действует (миграция v8).
6. **Гейт теперь знает про твои инструменты:** `tools/gate_fast.sh`, `tools/checks_coverage.py`,
   `checks/map_coverage_fresh.py` — влиты в master.



---

## ПРЕДЛОЖЕНИЕ 24

**проблема:** реестр производных артефактов (`tools/derived_registry.json`) существует, но `1` записью и **никем не проверяется**: `git grep derived_registry` в коде — 0 совпадений. Класс «сводка отстаёт от источника» (X-07) закрыт только для `coverage.json`; `METRICS`, `AGENT_STATE`, счёт открытых Q не имеют ни генератора-часового, ни мета-чека.

**измерение:** `cat tools/derived_registry.json` → одна запись `literature/map/coverage.json`; `git grep -n derived_registry -- '*.py'` → пусто; `wc -l docs/agent/AGENT_STATE.md` → 144 при правиле ≤250 (соблюдён), но `AGENT_LOG.md` → 12 627 строк; `head -3 docs/agent/METRICS.md` → `HEAD: fdbe85fc` при master `2215b0ba`.

**влияние:** каждый новый генерируемый файл добавляет свой `check` свежести вручную; число проверок растёт без роста recall (INV-10). Реестр есть, но не работает как реестр.

**предложение:** патч `10-derived-registry-meta-check.patch`: реестр v2 с двумя записями (coverage, METRICS) и `tools/check_derived.py` — один обход вместо N проверок; `--selftest` подкладывает missing generator, отсутствие `recall_class` и проверяет чистую запись. Запись без `recall_class` — FAIL: проверка обязана доказать, что ловит свой класс.

**риск:** `generator/check` в реестре указаны с аргументами (`tools/map.py coverage --check`); мета-чек проверяет только существование первого токена, не валидность флагов — это контракт, а не ошибка. `auto_regen_hook` проверяется как `модуль::функция`.

**проверка:** `python3 tools/check_derived.py` rc=0; `--selftest` OK; подложенная запись без `recall_class` краснеет.

---

## ПРЕДЛОЖЕНИЕ 25

**проблема:** `validation.schema.json` не содержит `trust_level`, хотя `lab/service/v2_ops.py``:386–395`` добавляет колонку в БД (миграция), а `tools/lab_metrics.py``:53`` её считает. Схема и база расходятся: запись валидатора может не иметь уровня доверия, а `claim/FINDING` — сослаться на `trusted_reproduced`, которого нет (X-06, INV-16).

**измерение:** `python3 -c` по `validation.schema.json` → `required` без `trust_level`; `git grep -n trust_level -- 'lab/schemas/**'` → 0; `grep -n trust_level lab/service/v2_ops.py` → миграция `ALTER TABLE ... DEFAULT 'manual'`.

**влияние:** ложная атрибуция доверия: `manual`-запись выглядит как `trusted_reproduced`. Это эпистемический риск, а не операционный.

**предложение:** патч `11-validation-trust-level.patch`: `trust_level ∈ {manual, automated_local, trusted_reproduced, unknown}`, `runner_identity`, `gate_sha`, `evidence_ref`; `trust_level` обязателен. Исторические записи остаются `manual/unknown` — без повышения задним числом.

**риск:** новые validation-записи без поля не пройдут валидацию. Это и есть цель (fail-closed), но `main` должен обновить `validator profiles`, которые пишут записи.

**проверка:** `json.load` схемы — ок; `python3 tools/lab_metrics.py` показывает распределение `trust_level`; запись без поля отклоняется.

---

## ПРЕДЛОЖЕНИЕ 26

**проблема:** `manual_review` — тупик: задача, у которой `max_attempts` исчерпаны, попадает в `manual_review` и выйти может только через `cancel` (X-09). `CLI` не имеет команды явного решения; ``lab/cli/main.py``:84`` — только `cancel`. `31 SUB-DEVIN` и другие задачи ждут владельца без инструмента.

**измерение:** `grep -n manual_review lab/cli/main.py` → одна строка `cancel`; `grep -n 'manual_review' lab/service/control.py` → `1101: UPDATE tasks SET status='manual_review'`; `sqlite` `CHECK` допускает `accepted/rejected/waiting_main`, но `needs_work` в enum статусов **нет**.

**влияние:** `main` не может закрыть тупик, не отменяя задачу; `owner`-очередь растёт; `D-07` (31 SUB-DEVIN) нечем разбирать.

**предложение:** патч `12-resolve-manual-review.patch`: `resolve-review --task --decision {accepted,rejected,waiting_main} --reason`. `accepted` → `waiting_main` (в очередь), `rejected` → `rejected`; решение аудируется, `trust_level=manual`. `needs_work` не принимается: `CHECK constraint` БД его не допускает.

**риск:** `accepted` не означает `integrated` — `INV-08`: решение `main` не равно интеграции. Поэтому `accepted` возвращает в `waiting_main`, а не в `integrated`.

**проверка:** на временной БД: `accepted` → `waiting_main`; `rejected` → `rejected`; повтор → `Conflict`; несуществующая → `NotFound`. Прогнано.

---

## ПРЕДЛОЖЕНИЕ 27

**проблема:** шапка `docs/QUESTIONS.md` заявляет «14 открытых», файл содержит `26` открытых записей (`Q-002…Q-029`). Счёт — производный артефакт, правится руками (X-07).

**измерение:** `grep -n 'Счёт:' docs/QUESTIONS.md` → «14 открытых»; подсчёт по `### Q-NNN` + `Статус: открыт` → 26.

**влияние:** `owner` видит неверную очередь; `D-01…D-10` адресуют вопросы, которых в шапке нет.

**предложение:** патч `13-questions-counter.patch`: `tools/questions_count.py` (check / `--write`) и синхронизированная шапка 14 → 26.

**риск:** `Статус` может отсутствовать у записи — тогда она считается открытой (fail-open в сторону «открыт»), потому что молчание не есть ответ.

**проверка:** `python3 tools/questions_count.py` rc=0; `--write` идемпотентен.

---

## ПРЕДЛОЖЕНИЕ 28

**проблема:** `lab/workcells/graph/ROLE.md` отсутствует, хотя граф ведёт `knowledge` (X-08). `C-36` аудита: `graph/ROLE.md` нет; `formulas-v1``` уже ссылался до появления файла.

**измерение:** `ls lab/workcells/*/ROLE.md` → coder, experiments, formulas, knowledge; `graph` нет. `tools/policy_check.py` проверяет только `coder`-документы.

**влияние:** у профиля `graph steward` нет ROLE-карточки и проверяемых прав; `reachability` ведётся без явного контракта.

**предложение:** патч `14-graph-steward-role.patch` + `20-knowledge-onboarding-graph-profile.patch`: `lab/workcells/knowledge/ROLE-graph-steward.md` (режим внутри knowledge, не департамент) и ссылка из онбординга. Новый `agent_id` не появляется.

**риск:** `policy_check` не проверяет `graph steward` (нет `rights.json`-роли) — ROLE-карточка не должна заявлять права, которых нет в `rights.json`; она ссылается на `knowledge`.

**проверка:** `python3 tools/policy_check.py` rc=0; `ROLE-graph-steward.md` существует; `kg_edges` rc=0.

---

## ПРЕДЛОЖЕНИЕ 29

**проблема:** `60` PDF в `papers/` (72 МБ), `237` файлов `scratch/` (29 МБ), `34` CSV в `results/` — в git. `.git` 197 МБ; `clone/fetch` замедлен (X-07, инвентарь не должен расти).

**измерение:** `git ls-files | grep -c '\.pdf$'` → 60; `git ls-files | grep -c '^scratch/'` → 237; `git ls-files | grep -c '\.csv$'` → 34; `du -sh papers scratch` → 72M / 29M.

**влияние:** каждый клон тянет 100+ МБ производных данных; история растёт; `INV-09` (content-addressed) не соблюдён для бинарников.

**предложение:** патч `15-artifacts-out-of-git.patch`: `.gitignore` покрывает `papers/*.pdf`, `scratch/*`, `results/**/*.csv`; `docs/ARTIFACTS-EXTERNAL.md` — манифест и одна команда `git rm --cached` для `main`. Историю не переписывать.

**риск:** `.gitignore` не убирает файлы из индекса; `git status` чистый, но `.git` остаётся 197 МБ. Чистка истории — отдельное решение владельца (no force/amend/rebase).

**проверка:** `git status` чистый; `docs/ARTIFACTS-EXTERNAL.md` содержит `git rm --cached`; `du -sh .git` не растёт от новых коммитов.

---

## ПРЕДЛОЖЕНИЕ 30

**проблема:** `62` места в `34` файлах с `except: pass` / `except: ...` — молчаливый отказ rc=0. Класс «гейт, который не может провалиться» (INV-03); `P-1..P-6`, `P-017`/`P-018`` — те же грабли.

**измерение:** `python3`-скан `except` + следующая строка `pass/...` → 62 в 34 файлах; `tools/coord.py` 5, `lab/service/v2_ops.py` 4, `tools/kg_inbox.py` 4.

**влияние:** ошибка глотается, прогон зелёный; ``rc=0`` при сломанном шаге.

**предложение:** патч `16-silent-except-guard.patch`: `tools/silent_except.py` с базовым списком (`--write` принимает текущие, новый `except-pass` — FAIL) и `--selftest` на четырёх формах. Обнуление базы — отдельное решение.

**риск:** `62` базовых остаются: сторож запрещает **новые**, не требует `0`. `except ... as e: pass` не ловится (есть имя) — это сознательно: сужение до `except: pass`.

**проверка:** `python3 tools/silent_except.py` rc=0; `--selftest` OK; подложенный новый `except-pass` краснеет.

---

## ПРЕДЛОЖЕНИЕ 31

**проблема:** `260` файлов `checks/*.py`, к `run.sh` подключено `78`, вне гейта `182`. `C-20` аудита: «71 проверка» устарело; `tools/checks_coverage.py` даёт точную картину, но `triage` нет.

**измерение:** `ls checks/*.py | wc -l` → 260; `grep -oE 'checks/[a-z_0-9]+\.py' run.sh | sort -u | wc -l` → 78; `python3 tools/checks_coverage.py` → 186 строк `False`.

**влияние:** «гейт зелёный» не покрывает `182` проверки; `INV-10` (счётчики — инвентарь) требует не «подключить всё», а разделить классы.

**предложение:** патч `17-checks-coverage-triage.patch`: `docs/CHECKS-COVERAGE.md` — три класса (`judging` / `experimental` / `selftest`) и `wiring_audit --strict` как приёмка. Ничего не подключается вслепую.

**риск:** `wiring_audit` может краснеть на `182` файлах; это ожидаемо и должно быть закрыто `docs/WIRING-EXEMPTIONS.json`` с датой, а не удалением проверок.

**проверка:** `python3 tools/wiring_audit.py --strict` — rc=0 или список исключений; `checks/tree_contract.py` rc=0.

---

## ПРЕДЛОЖЕНИЕ 32

**проблема:** `5` инструментов умеют ходить в сеть, `4` из них не проверяют `network_profile`. Задача с `network_profile=none` может транзитивно вызвать сеть.

**измерение:** `tools/network_inventory.py` → `semantic_search`, `epmc`, `kg_check_verify`, `doi_cache_update` — «НЕТ» проверки профиля.

**влияние:** `INV``-нарушение offline-режима; ``none`` становится декоративным.

**предложение:** патч `18-network-tools-inventory.patch`: `tools/network_inventory.py` + `docs/NETWORK-TOOLS.md` (инвентарь и правило). Правка самих инструментов — отдельная задача, не в этом патче.

**риск:** `inventory` сам содержит `socket.` в списке `NET` и попадает в вывод — это не дефект, а самопроверка; `4` «НЕТ» — измерение, не приговор.

**проверка:** `python3 tools/network_inventory.py` rc=0; список совпадает с деревом.

---

## ПРЕДЛОЖЕНИЕ 33

**проблема:** «независимое ревью» существует только как декларация: `review.json` нет ни в `lab/schemas`, ни в `tools` (X-09, `4.7). `reviewer_id` может совпасть с `author_id`, `counterexamples` не фиксируются.

**измерение:** `ls lab/schemas/v1/` → 18 схем, `review` нет; `git grep -ln 'review.json' -- 'lab/**' 'tools/**'` → пусто.

**влияние:** `T-P1-5` (режимы designer/analyst, math critic) нечем проверить; `INV-15` (мутации не выбирает автор) не обеспечен.

**предложение:** патч `19-review-json-schema.patch`: `review/v1` с `reviewer_id != author_id`, `reviewed_object_sha`, `axiom_list`, `counterexamples_tried`, `verdict`, `trust_level`; `confirmed` требует `automated_local`/`trusted_reproduced`.

**риск:** `allOf/if/then` не поддерживается кастомным `_validate_schema_subset``` задач, но `review` — отдельная схема, её `main` валидирует `jsonschema``; если `main` использует тот же subset-валидатор, `allOf`` надо снять. Помечено как риск.

**проверка:** `json.load` схемы — ок; `jsonschema`` (если есть) — валидна; `reviewer_id == author_id` отклоняется.

---

## ПРЕДЛОЖЕНИЕ 34

**проблема:** `scoreboard` предрегистрационных предсказаний (`M-02`) не существует: `docs/PREDICTIONS.md` есть, но `docs/agent/PREDICTIONS.md``` нет, `prereg_sha`/`held_out`/`log_bf` не связаны в таблицу. Постдикция не отличается от предсказания.

**измерение:** `ls docs/agent/PREDICTIONS.md` → нет; `grep -c 'prereg_sha' docs/PREDICTIONS.md` → 0.

**влияние:** `M-02` неизмерима; `D-08` (мера понимания) нечем наполнить.

**предложение:** патч `21-predictions-scoreboard.patch`: `docs/agent/PREDICTIONS.md` (пустая таблица — честный `0`) + `tools/predictions_score.py`: `prereg_sha` обязателен, `void`/`failed` в знаменателе, `pending` не считается подтверждением.

**риск:** `0` строк — это не «хорошо», а «не начато»; заполнение — работа `main`/`exper`, не кодера. `--write``` не подставляет выдуманные строки.

**проверка:** `python3 tools/predictions_score.py` rc=0; строка без `prereg_sha` краснеет.

---

## ПРЕДЛОЖЕНИЕ 35

**проблема:** `docs/agent/DECISION-DIGEST.md` существует, но `consent agenda` (D-01…D-10) в нём нет; `owner`-решения ``` `7``` консолидированного аудита не сведены в один экран.

**измерение:** `grep -c 'consent agenda' docs/agent/DECISION-DIGEST.md` → 0; `wc -l` → 54.

**влияние:** `D-01…D-10` теряются между `QUESTIONS`, `DECISION-superagent``` и `PLAN`; `owner` не может ответить одним сообщением.

**предложение:** патч `22-decision-digest-consent.patch`: таблица D-01…D-10 с дефолтами и датами; `questions_count``` как генератор счёта (не руками).

**риск:** дефолт применяется при молчании — это ``` consent```, а не согласие; `INV-07` (авто-push запрещён) не затрагивается.

**проверка:** `python3 tools/questions_count.py` rc=0; `DECISION-DIGEST``` содержит `consent agenda```; `D-06``` ссылается на патчи 02/03.
