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

## ПРЕДЛОЖЕНИЕ 48

**проблема:** на чистом "origin/master 85f00597" тесты падают: "python3 -m unittest discover -s lab/tests -t ." → "Ran 131 tests ... FAILED (errors=1, skipped=1)". Причина — "tools/lab_metrics.py:429": "collect()" открывает "lab/state/control.db" жёстко и падает с "OperationalError: unable to open database file", а тест "test_strict_front.test_metrics_render_never_hides_error" требует, чтобы render() печатал "НЕ ПОСЧИТАНО", а не падал. То есть гейт не может быть зелёным ни в worktree, ни у кодера, ни в CI без живой БД.

**измерение:**

```bash
$ git log -1 --format=%h origin/master
85f00597
$ python3 -m unittest discover -s lab/tests -t . 2>&1 | tail -2
Ran 131 tests in 14.806s
FAILED (errors=1, skipped=1)
$ python3 tools/lab_metrics.py --check; echo rc=$?
sqlite3.OperationalError: unable to open database file
rc=1
```

**влияние:** "OK" недостижим; CI и preflight не могут пройти; гейт красный, тесты падают.

**предложение:** патч "lab/workcells/coder/outbox/patches5/B-10-metrics-db-env.patch" (в этом пакете): (1) "MARFAGENEZ_REPO"/"MARFAGENEZ_DB" с дефолтом "/root/marfagenez"; (2) fail-soft в "collect()": при недоступной БД возвращать "{"db_error": ..., "strict_front": {"error": ...}, "science": science()}"; (3) "render()" печатает "НЕ ПОСЧИТАНО" и секцию "Строгая опора на активном фронте", а не падает.

**риск:** дефолт остаётся "/root" — забытая переменная снова даст ошибку, но уже как "НЕ ПОСЧИТАНО", а не traceback. Тест проверяет именно это.

**проверка:** после патча "python3 -m unittest lab.tests.test_strict_front -v" → OK; "python3 -m unittest discover -s lab/tests -t ." → OK (skipped=1); "python3 tools/lab_metrics.py --check" → "METRICS: файла нет" или "устарел", но rc=1 без traceback.
