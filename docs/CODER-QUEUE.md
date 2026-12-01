## 🔴 ОЧЕРЕДЬ НА СЕЙЧАС (обновлено 01.12 13:47)

| id | задача | prio | что ждёт |
|---|---|---|---|
| ~~**0010**~~ | **T-P1-1: закрыть оба слепых класса recall** — ✅ **закрыто** | — | `checks/statement_lint.py` и `checks/finding_lint.py` влиты и стоят в `run.sh` (preflight). Recall 6/8 -> 8/8 — отдельный экзамен `gate_recall_exam.py`; без него не заявлять. |
| 0008 | T-P0-4: `trust_level` — **уже сделано main** | 1 | миграция v9 применена, `trust_check.py` принят. **Закрыто, не бери.** |
| 0009 | T-P0-6: метрики — **уже сделано main** | 2 | `tools/lab_metrics.py` влит. **Закрыто, не бери.** |

### Что было в 0010 (закрыто)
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
| **0010 statement_lint** | ✅ влито: `statement_lint` + `finding_lint` в preflight |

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

## ПРЕДЛОЖЕНИЕ 73

**проблема:** `tools/lab_metrics.py` падает при запуске из любого worktree, кроме главного клона: REPO/DB/OUT зашиты в `/root/marfagenez`, а БД открывается без fail-soft. Тест `test_strict_front.test_metrics_render_never_hides_error` требует «НЕ ПОСЧИТАНО» вместо traceback — он падает. Итог: на master `unittest` → `FAILED (errors=1)`, и `lab_metrics` нельзя запустить ни из worktree, ни у кодера.

**измерение:**

```bash
$ cd /tmp/wtM && python3 -m unittest discover -s lab/tests -t . 2>&1 | tail -2
Ran 195 tests in 71.608s
FAILED (errors=1, skipped=1)
$ python3 tools/lab_metrics.py --check; echo rc=$?
sqlite3.OperationalError: unable to open database file
rc=1
```

**влияние:** гейт не может быть зелёным ни в worktree, ни у кодера, ни в CI без живой БД.

**предложение:** готовый патч `B-10-metrics-db-env.patch` (в пакете patches6): `MARFAGENEZ_REPO`/`MARFAGENEZ_DB` с дефолтом `/root/marfagenez` + fail-soft в `collect()`: при недоступной БД возвращать `db_error` + `strict_front.error`, а `render()` печатает «НЕ ПОСЧИТАНО».

**риск:** дефолт остаётся `/root` — забытая переменная даст «НЕ ПОСЧИТАНО», а не traceback. Тест проверяет именно это.

**проверка:** `python3 -m unittest lab.tests.test_strict_front -v` → OK; `python3 -m unittest discover -s lab/tests -t .` → OK (skipped=1); `MARFAGENEZ_REPO=/tmp/fakerepo python3 tools/lab_metrics.py --check` → «METRICS: свежий».



---

## ПРЕДЛОЖЕНИЕ 74

**проблема:** `tools/lab_metrics.py` падает из любого worktree, кроме главного клона: REPO/DB/OUT зашиты в `/root/marfagenez`, БД открывается без fail-soft. Тест `test_strict_front.test_metrics_render_never_hides_error` требует «НЕ ПОСЧИТАНО» вместо traceback — падает. На master `unittest` → `FAILED (errors=1)`.

**измерение:**

```bash
$ cd /tmp/wtM && python3 -m unittest discover -s lab/tests -t . 2>&1 | tail -2
Ran 195 tests in 478.437s
FAILED (errors=1, skipped=1)
$ python3 tools/lab_metrics.py --check; echo rc=$?
sqlite3.OperationalError: unable to open database file
rc=1
```

**влияние:** гейт не может быть зелёным ни в worktree, ни у кодера, ни в CI без живой БД.

**предложение:** готовый патч `B-10-metrics-db-env.patch` (patches6): `MARFAGENEZ_REPO`/`MARFAGENEZ_DB` с дефолтом `/root/marfagenez` + fail-soft в `collect()`: при недоступной БД возвращать `db_error` + `strict_front.error`, а `render()` печатает «НЕ ПОСЧИТАНО».

**риск:** дефолт остаётся `/root` — забытая переменная даст «НЕ ПОСЧИТАНО», а не traceback. Тест проверяет именно это.

**проверка:** `python3 -m unittest lab.tests.test_strict_front -v` → OK; `python3 -m unittest discover -s lab/tests -t .` → OK (skipped=1); `MARFAGENEZ_REPO=/tmp/fakerepo python3 tools/lab_metrics.py --check` → «METRICS: свежий».

---

## ПРЕДЛОЖЕНИЕ 75

**проблема:** машинного реестра Lean-теорем нет: 317 теорем в 72 файлах не связаны в единый индекс с SHA и статусами доверия. Приёмка K-3 и T-P1-2 опирается на ручные реестры.

**измерение:**

```bash
$ python3 tools/lean_registry.py scan
LEAN-REGISTRY: записано 317 теорем, 72 файлов
$ python3 tools/lean_registry.py check
LEAN-REGISTRY: реестр свежий (317 теорем, 72 файлов)
$ python3 tools/lean_registry.py selftest
  OK   two declarations -> 2
  OK   commented -> 0
selftest: OK
```

**влияние:** без реестра нельзя проверить транзитивные зависимости и инвалидацию; T-P1-2 не имеет машины.

**предложение:** готовый патч `B-24-lean-registry-p0.patch` (patches8): `tools/lean_registry.py` + `kg/lean/theorems.jsonl` + `registry_manifest.json`. Семь отдельных статусов, не Boolean `verified`.

**риск:** `kg/lean/` — новый путь; если main использует другой канон,路径 меняется в одном месте (OUT_DIR).

**проверка:** `python3 tools/lean_registry.py check` → rc=0; `selftest` → OK.

---

## ПРЕДЛОЖЕНИЕ 76

**проблема:** четыре инструмента P1/P2 не в гейте: `trusted_reproducibility`, `translation_notes_lint`, `strict_front`, `front_quota` — 0 вызовов в `run.sh`. Их selftest зелёные, но гейт их не запускает.

**измерение:** `for t in ...; do grep -c $t run.sh; done` → 0 0 0 0; `python3 tools/trusted_reproducibility.py --selftest` → 5 ok, 0 bad.

**влияние:** T-P2-1 и T-P2-6 считаются сделанными, но приёмка не в гейте.

**предложение:** готовый патч `B-13-wire-new-tools.patch` (patches6): 4 вызова в preflight.

**риск:** strict_front/front_quota — библиотеки, вызываются через `python3 -c`; без БД дают «нет данных», rc=0.

**проверка:** `bash run.sh preflight` → `PREFLIGHT_GREEN: 23 проверок`.

---

## ПРЕДЛОЖЕНИЕ 77

**проблема:** `docs/agent/METRICS.md` pin `829c76b7` при master `b6bccbe3`; `docs/QUESTIONS.md` заявляет 14 открытых при 26.

**измерение:** `head -3 docs/agent/METRICS.md` → HEAD 829c76b7`; `grep 'Счёт:' docs/QUESTIONS.md` → 14; `python3 tools/questions_count.py` → 26.

**влияние:** сводки описывают вчерашний master; владелец видит неверную очередь.

**предложение:** main: `python3 tools/lab_metrics.py --write` + `python3 tools/questions_count.py --write` (патчи B-04/B-10).

**риск:** нужна живая control.db; подставлять числа руками запрещено.

**проверка:** `python3 tools/lab_metrics.py --check` → rc=0; `python3 tools/questions_count.py` → rc=0.



---

## ПРЕДЛОЖЕНИЕ 78

**проблема:** два приложенных аудита (A «Научный аудит marfagenez» 13 разделов и B «mak777uh» 8 разделов) не сведены в единый план: 61 пункт не имеет строки трассировки, и часть требований (Minimum Organizational Closure, удаление отходов, адаптация ≠ самоподдержание, 8 слепых зон) не отражена в `MARFAGENEZ-RESEARCH-ENGINE-PLAN.md`.

**измерение:**

```bash
$ grep -cE '^#{1,4} ' message.txt message\ \(2\).txt
message.txt:70
message (2).txt:28
$ grep -cE '^\| [0-9A-Z]' MARFAGENEZ-RESEARCH-ENGINE-PLAN.md
77
```

**влияние:** план не покрывает 61 пункт; владелец не может проверить, что учтено всё.

**предложение:** патч `B-25-audit-coverage.patch`: добавить `lab/workcells/coder/outbox/AUDIT-COVERAGE.md` — 61 строка трассировки (A 1–13, B 1–8) + что добавлено сверх аудитов.

**риск:** документ read-only, ничего не меняет в коде; приёмка — полнота таблицы.

**проверка:** `grep -cE '^\| ' lab/workcells/coder/outbox/AUDIT-COVERAGE.md` ≥ 61.

---

## ПРЕДЛОЖЕНИЕ 79

**проблема:** `tools/lab_metrics.py` падает из worktree: REPO/DB зашиты в `/root/marfagenez`, БД без fail-soft. На master `unittest` → `FAILED (errors=1)` (195 тестов).

**измерение:** `python3 -m unittest discover -s lab/tests -t .` → `Ran 195 tests`, `FAILED (errors=1, skipped=1)`; `python3 tools/lab_metrics.py --check` → `OperationalError: unable to open database file`.

**влияние:** гейт не зелёный ни в worktree, ни у кодера, ни в CI.

**предложение:** готовый патч `B-10-metrics-db-env.patch` (patches6): `MARFAGENEZ_REPO`/`MARFAGENEZ_DB` + fail-soft.

**риск:** дефолт `/root` остаётся; забытая переменная даст «НЕ ПОСЧИТАНО», не traceback.

**проверка:** `python3 -m unittest lab.tests.test_strict_front -v` → OK; `MARFAGENEZ_REPO=/tmp/fakerepo python3 tools/lab_metrics.py --check` → «свежий».

---

## ПРЕДЛОЖЕНИЕ 80

**проблема:** машинного реестра Lean-теорем нет: 317 теорем в 72 файлах без SHA и статусов доверия (ТЗ `3, P0).

**измерение:** `python3 tools/lean_registry.py scan` → «записано 317 теорем, 72 файлов»; `check` → «реестр свежий»; `selftest` → OK.

**влияние:** нельзя проверить транзитивные зависимости и инвалидацию.

**предложение:** готовый патч `B-24-lean-registry-p0.patch` (patches8): `tools/lean_registry.py` + `kg/lean/theorems.jsonl` + манифест; 7 отдельных статусов.

**риск:** `kg/lean/` новый путь; меняется в одном месте (OUT_DIR).

**проверка:** `python3 tools/lean_registry.py check` → rc=0.

---

## ПРЕДЛОЖЕНИЕ 81

**проблема:** 4 инструмента P1/P2 не в гейте (`trusted_reproducibility`, `translation_notes_lint`, `strict_front`, `front_quota` — 0 вызовов); fail-open SKIP ×8; bypass без следа.

**измерение:** `grep -c $t run.sh` → 0; `grep -cE 'if \[ ! -f (checks|tools)/' run.sh` → 8; `grep -cE 'MARFAGENEZ_SKIP_PREFLIGHT|KG_GATE_SELFTEST' run.sh` → 2.

**влияние:** приёмка T-P2-1/T-P2-6 не в гейте; удаление чекера зелень.

**предложение:** готовые патчи `B-01`, `B-02`, `B-13` (patches6) + `B-22` (patches7).

**риск:** `strict_front`/`front_quota` — библиотеки, вызываются через `python3 -c`; без БД «нет данных», rc=0.

**проверка:** `bash run.sh preflight` → `PREFLIGHT_GREEN: 23 проверок`; подложенный вызов без PROTOCOL → pre-commit rc=1.

