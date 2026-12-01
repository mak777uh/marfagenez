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

## ПРЕДЛОЖЕНИЕ 60

**проблема:** четыре инструмента P1/P2 не в гейте: `trusted_reproducibility`, `translation_notes_lint`, `strict_front`, `front_quota` — 0 вызовов в `run.sh`. Их selftest зелёные, но регрессия M-03 или двух сборок не будет замечена.

**измерение:**

```bash
$ for t in trusted_reproducibility translation_notes_lint strict_front front_quota; do
    printf "%s=%s " "$t" "$(grep -c $t run.sh)"; done
trusted_reproducibility=0 translation_notes_lint=0 strict_front=0 front_quota=0
```

**влияние:** T-P2-1 и T-P2-6 считаются сделанными, но приёмка не в гейте.

**предложение:** готовый патч `B-13-wire-new-tools.patch` (в пакете): 4 вызова в preflight.

**риск:** strict_front/front_quota — библиотеки, вызываются через python3 -c; без БД возвращают «нет данных», rc=0.

**проверка:** `bash run.sh preflight` → 23 проверок, rc=0.

---

## ПРЕДЛОЖЕНИЕ 61

**проблема:** `README.md:106` → `organism.rs:297-301`, а `sustains` на 513; `docs/INDEX.md` обещает 344 строки, реально 144.

**измерение:** `grep -n 'fn sustains' core/src/organism.rs` → 513; `wc -l docs/agent/AGENT_STATE.md` → 144; `grep -c 344 docs/INDEX.md` → 2.

**влияние:** «сколько читать» завышено в 2,4 раза; ссылка ведёт в пустоту.

**предложение:** вариант `B-14-index-state-lines.patch` (не в пакете): INDEX 344→144, README 297-301→513.

**риск:** числа живые; P1: `checks/line_refs.py`.

**проверка:** `grep -c 344 docs/INDEX.md` → 0.

---

## ПРЕДЛОЖЕНИЕ 62

**проблема:** `tools/policy_check.py` проверяет только coder-документы; `lab/workcells/graph/ROLE.md` (174 строки) не сверяется с rights.json.

**измерение:** `grep -c graph tools/policy_check.py` → 0; `grep -n 'DOCS =' tools/policy_check.py` → три coder-документа.

**влияние:** профиль graph steward может разойтись с политикой.

**предложение:** вариант `B-15-policy-check-graph.patch` (не в пакете).

**риск:** ROLE уже заявляет «не пятая роль» — проверка не требует agent_id graph.

**проверка:** `python3 tools/policy_check.py` → rc=0; подложенный may_push_master → FAIL.

---

## ПРЕДЛОЖЕНИЕ 63

**проблема:** T-P2-19 f64-разрыв без плана: Lean о ℝ, Rust f64.

**измерение:** `grep -rn 'mpmath\|interval' checks/*.py` → 0.

**влияние:** «верное число по неверной причине» на held-out законах.

**предложение:** вариант `B-16-f64-interval.patch` (не в пакете): `checks/f64_interval.py`.

**риск:** mpmath может быть недоступен — fallback на decimal.

**проверка:** `python3 checks/f64_interval.py --selftest` → OK.

---

## ПРЕДЛОЖЕНИЕ 64

**проблема:** T-P2-20 dsh-stuck-guard не подключён: 18 попыток S3.

**измерение:** `grep -rn stuck tools/*.py` → 0.

**влияние:** exper жжёт попытки в петле.

**предложение:** вариант `B-17-stuck-guard.patch` (не в пакете): `tools/stuck_guard.py`.

**риск:** control.db вне worktree — аргумент --db.

**проверка:** `python3 tools/stuck_guard.py --selftest` → OK.

---

## ПРЕДЛОЖЕНИЕ 65

**проблема:** T-P2-16 слепые зоны не импортированы: 8 узлов (Ashby, Di Paolo, Barandiaran, von Neumann, Pattee, Michod, Droop, аллометрия).

**измерение:** `grep -c 'Ashby\|von Neumann' literature/map/atoms.jsonl` → 0.

**влияние:** closure-world без кибернетического языка.

**предложение:** вариант `B-18-blind-spots.patch` (не в пакете): `tools/blind_spots.py`.

**риск:** DOI-hard-gate.

**проверка:** `python3 tools/blind_spots.py` → 8 WRONG.

---

## ПРЕДЛОЖЕНИЕ 66

**проблема:** `CONTOURS.md` (14 строк) не связан с METRICS: T-P1-7 требует долю времени по контурам.

**измерение:** `grep -c CONTOURS tools/lab_metrics.py` → 0.

**влияние:** T-P1-7 не проверяем.

**предложение:** вариант `B-19-metrics-contours.patch` (не в пакете).

**риск:** CONTOURS может быть пуст — «нет данных».

**проверка:** `python3 tools/lab_metrics.py --science` → секция «Контуры main».

---

## ПРЕДЛОЖЕНИЕ 67

**проблема:** `DECISION-DIGEST.md` без consent agenda (D-01…D-10).

**измерение:** `grep -c 'consent agenda' docs/agent/DECISION-DIGEST.md` → 1 (шапка); `wc -l` → 54.

**влияние:** D-01…D-10 теряются; владелец не ответит одним сообщением.

**предложение:** вариант `B-20-decision-consent.patch` (не в пакете).

**риск:** дефолт при молчании — consent, не согласие.

**проверка:** `grep -c D-01 docs/agent/DECISION-DIGEST.md` → 1.

---

## ПРЕДЛОЖЕНИЕ 68

**проблема:** METRICS без операционных полей v10: латентность, idle, first-pass, возвраты lease.

**измерение:** `grep -c 'латентность' docs/agent/METRICS.md` → 0; `grep -c 'first-pass'` → 0.

**влияние:** «main перегружен» — утверждение, не измерение (C-06).

**предложение:** вариант `B-21-metrics-v10.patch` (не в пакете).

**риск:** без БД — «нет данных».

**проверка:** `python3 tools/lab_metrics.py --check` → rc=0.

---

## ПРЕДЛОЖЕНИЕ 69

**проблема:** `AGENT_LOG.md` отстал: 10 коммитов не названы (последняя запись 27bb047f).

**измерение:** `python3 checks/log_check.py --no-test-count` → «10 коммитов после последней записи цикла не названы».

**влияние:** журнал неполон; preflight красный.

**предложение:** main дописывает записи циклов; не переписывать старые.

**риск:** запись должна называть SHA.

**проверка:** `log_check` → «отставания нет».

---

## ПРЕДЛОЖЕНИЕ 70

**проблема:** `METRICS.md` pin `829c76b7` при master `df7a9d81`.

**измерение:** `head -3 docs/agent/METRICS.md` → `HEAD: 829c76b7`; `git log -1` → df7a9d81.

**влияние:** сводка описывает вчерашний master.

**предложение:** main: `python3 tools/lab_metrics.py --write` + коммит.

**риск:** нужна живая control.db.

**проверка:** `python3 tools/lab_metrics.py --check` → rc=0.

---

## ПРЕДЛОЖЕНИЕ 71

**проблема:** `docs/audit/2026-12-01-PLAN.md` K-3 «✅ ВЫПОЛНЕНО» с ложной приёмкой; K-4/5/6 «не начато», хотя rights.json, trust_level, lab_metrics есть.

**измерение:** `lab/service/control.py:694` TASK_ID_RE без CODE; `TAB``.

**влияние:** план прячет реальный остаток.

**предложение:** готовый патч `B-11-audit-plan-status.patch` (в пакете).

**риск:** отметка без остатка снова закроет дефект.

**проверка:** таблица статусов содержит остаток для K-4/5/6.
