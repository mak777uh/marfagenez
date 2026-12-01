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

## ПРЕДЛОЖЕНИЕ 49

**проблема:** четыре новых инструмента (T-P1-4, T-P2-1, T-P2-5, T-P2-6) не подключены к `run.sh`: `trusted_reproducibility`, `translation_notes_lint`, `strict_front`, `front_quota` — 0 вызовов. Их `selftest` зелёные, но гейт их не запускает: регрессия в M-03 или в двух независимых сборках не будет замечена.

**измерение:**

```bash
$ for t in trusted_reproducibility translation_notes_lint strict_front front_quota; do
    printf "%s=%s " "$t" "$(grep -c $t run.sh)"; done
trusted_reproducibility=0 translation_notes_lint=0 strict_front=0 front_quota=0
$ python3 tools/trusted_reproducibility.py --selftest | tail -1
  SELFTEST: 5 ok, 0 bad
$ python3 tools/translation_notes_lint.py --selftest | tail -1
TRANSLATION NOTES LINT SELFTEST OK (6 мутаций поймано)
```

**влияние:** T-P2-1 и T-P2-6 считаются сделанными, но их приёмка не в гейте; M-03 (строгая опора) может сломаться молча. Тот же класс, что B-P0-3, только для P1/P2.

**предложение:** вариант `B-13-wire-new-tools.patch` (не в пакете, описание): четыре вызова в `preflight` — `trusted_reproducibility --selftest`, `translation_notes_lint --selftest`, `strict_front` и `front_quota` через `python3 -c` с import (они библиотеки, не CLI).

**риск:** `strict_front` без БД и без `kg/graph.json` обязан вернуть rc=0 с «нет данных», а не падать; это проверяется selftest.

**проверка:** `bash run.sh preflight` → `PREFLIGHT_GREEN: 23 проверок`; `python3 -m unittest discover -s lab/tests -t .` → OK.

---

## ПРЕДЛОЖЕНИЕ 50

**проблема:** `README.md:106` ссылается на `core/src/organism.rs:297-301`, а `sustains` — на строке 513; `docs/INDEX.md:37,146` обещает AGENT_STATE 344 строки, реально 144. `doc_numbers` это не ловит: ссылки на строки вне его покрытия.

**измерение:**

```bash
$ grep -n 'organism.rs:297-301' README.md
106:не процесс**. `World::sustains()` (`core/src/organism.rs:297-301`) — предикат от
$ grep -n 'fn sustains' core/src/organism.rs
513:    pub fn sustains(&self) -> bool {
$ grep -n '344' docs/INDEX.md
37:| 5 | ... | ~344 |
146:1. ... — **344 строк** ...
$ wc -l docs/agent/AGENT_STATE.md
144 docs/agent/AGENT_STATE.md
```

**влияние:** читатель идёт по ссылке и не находит код; «сколько читать» завышено в 2,4 раза. Класс «сводка отстаёт от источника».

**предложение:** вариант `B-14-index-state-lines.patch` (не в пакете): INDEX 344 → 144 в двух местах, README 297-301 → 513.

**риск:** числа живые; при следующем изменении `sustains` ссылка снова устареет. P1: `checks/line_refs.py` — сверять file:line-ссылки с деревом.

**проверка:** `grep -n 'organism.rs:513' README.md` → строка 106; `grep -c '344' docs/INDEX.md` → 0.

---

## ПРЕДЛОЖЕНИЕ 51

**проблема:** `docs/agent/METRICS.md` пиннится к `829c76b7` при master `85f00597`; `AGENT_LOG.md` отстал на 8 коммитов.

**измерение:**

```bash
$ head -3 docs/agent/METRICS.md
`HEAD`: `829c76b7` · сгенерировано: `2026-12-01T17:17:24Z` · схема: `v9`
$ git log -1 --format=%h origin/master
85f00597
$ python3 checks/log_check.py --no-test-count | tail -2
  docs/agent/AGENT_LOG.md: 8 коммитов после последней записи цикла не названы
```

**влияние:** METRICS описывает вчерашний master; журнал неполон; preflight красный.

**предложение:** main: `python3 tools/lab_metrics.py --write` в живом checkout + коммит; записи циклов для 8 коммитов. Из worktree нельзя: нужна control.db.

**риск:** METRICS нельзя подделать руками — только генератор; log_check проверяет свежесть.

**проверка:** `python3 tools/lab_metrics.py --check` → rc=0; log_check → «отставания нет».

---

## ПРЕДЛОЖЕНИЕ 52

**проблема:** `docs/audit/2026-12-01-PLAN.md` K-3 «✅ ВЫПОЛНЕНО» с приёмкой «CODE-2026-0101 проходит полный цикл», но CODE-* отклоняется TASK_ID_RE; K-4/5/6 «не начато», хотя rights.json, trust_level и lab_metrics уже есть.

**измерение:** `lab/service/control.py:694` → TASK_ID_RE без CODE; `ls lab/policy/rights.json`, `tools/lab_metrics.py`, `trust_check.py` — существуют; `sed -n '55,75p;86,92p' docs/audit/2026-12-01-PLAN.md`.

**влияние:** план заставляет переделывать сделанное и прячет реальный остаток (CODE-идентичность, autonomy.json, trusted runner, поля v10).

**предложение:** готовый патч `B-11-audit-plan-status.patch` (в пакете): K-3 → «влито с остатком X-05»; K-4 → остаток autonomy.json; K-5 → остаток trusted runner; K-6 → остаток поля v10.

**риск:** отметка «сделано» без остатка снова закроет дефект ложно; каждая строка называет остаток.

**проверка:** таблица статусов содержит остаток для K-4/5/6; K-3 не «выполнен» без пробы CODE/code.

---

## ПРЕДЛОЖЕНИЕ 53

**проблема:** `lab/workcells/graph/ROLE.md` есть, но `tools/policy_check.py` проверяет только coder-документы; профиль graph steward не сверяется с rights.json (роли там четыре: coder/main/exper/lit).

**измерение:** `grep -n 'DOCS =' tools/policy_check.py` → три coder-документа; `grep -c graph tools/policy_check.py` → 0; `wc -l lab/workcells/graph/ROLE.md` → 174.

**влияние:** профиль graph steward может разойтись с политикой, и гейт не заметит.

**предложение:** вариант `B-15-policy-check-graph.patch` (не в пакете): добавить `lab/workcells/graph/ROLE.md` в DOCS и проверять, что graph steward не заявляет may_push_master/publish_tasks.

**риск:** ROLE-graph-steward.md уже заявляет «не пятая роль», поэтому проверка не должна требовать agent_id graph.

**проверка:** `python3 tools/policy_check.py` → rc=0; подложенный may_push_master: true → FAIL.

---

## ПРЕДЛОЖЕНИЕ 54

**проблема:** T-P2-19 (f64-разрыв) не имеет плана: Lean доказывает о ℝ, Rust считает f64. NOT-CLAIMED честен, но дешёвый шаг (интервальная арифметика для 5 held-out законов) не сделан.

**измерение:** `grep -rn 'interval\|mpmath' checks/*.py` → 0; `grep -c f64 docs/NOT-CLAIMED.md` → 1.

**влияние:** f64-ошибка может дать «верное число по неверной причине» на held-out законах; INV-12 держится, но проверка не численная.

**предложение:** вариант `B-16-f64-interval.patch` (не в пакете): `checks/f64_interval.py` — считает 5 held-out законов в интервальной арифметике (mpmath, fallback на decimal) и сравнивает с Rust-значениями; --selftest подкладывает ошибку 1e-12.

**риск:** mpmath может быть недоступен; fallback на decimal с явной пометкой «не интервальная».

**проверка:** `python3 checks/f64_interval.py --selftest` → OK; `python3 checks/f64_interval.py` → rc=0 или список расхождений.

---

## ПРЕДЛОЖЕНИЕ 55

**проблема:** T-P2-20 (dsh-stuck-guard → exper) не подключён: 18 попыток S3 — ровно тот застой, который ловит плагин.

**измерение:** `grep -rn stuck tools/*.py` → 0; `docs/agent/AGENT_LOG.md` → «18 попыток» в записи S3.

**влияние:** exper может жечь попытки в петле, не меняя стратегию.

**предложение:** вариант `B-17-stuck-guard.patch` (не в пакете): `tools/stuck_guard.py` — читает control.db, считает попытки на задачу; при > N и неизменном body → escalate_to_main; --selftest.

**риск:** control.db вне worktree; аргумент --db, дефолт /root.

**проверка:** `python3 tools/stuck_guard.py --selftest` → OK.

---

## ПРЕДЛОЖЕНИЕ 56

**проблема:** T-P2-16 (импорт слепых зон) не сделан: 8 отсутствующих узлов литературы (Ashby, Di Paolo, Barandiaran, von Neumann, Pattee, Michod, Droop, аллометрия) не промотированы.

**измерение:** `grep -c 'Ashby\|Di Paolo\|von Neumann' literature/map/atoms.jsonl` → 0; `grep -c 'requisite variety' literature/map/atoms.jsonl` → 0.

**влияние:** T-P2-16 остаётся открытым; closure-world не имеет кибернетического языка.

**предложение:** вариант `B-18-blind-spots.patch` (не в пакете): `tools/blind_spots.py` — список 8 узлов с DOI-полями и --check, который краснеет, пока узел не в реестре.

**риск:** DOI-hard-gate: без первичного текста узел не промотируется.

**проверка:** `python3 tools/blind_spots.py` → 8 WRONG; после промоции → rc=0.

---

## ПРЕДЛОЖЕНИЕ 57

**проблема:** `docs/agent/CONTOURS.md` (14 строк) не связан с METRICS: T-P1-7 требует «долю времени по контурам», но lab_metrics не читает CONTOURS.

**измерение:** `grep -c CONTOURS tools/lab_metrics.py` → 0; `head -6 docs/agent/CONTOURS.md` → таблица координация/качество/обработка.

**влияние:** T-P1-7 не проверяем: доля времени по контурам не в METRICS.

**предложение:** вариант `B-19-metrics-contours.patch` (не в пакете): lab_metrics читает CONTOURS.md и печатает секцию «Контуры main» с долями; --check.

**риск:** CONTOURS.md может быть пуст — тогда «нет данных», не 0.

**проверка:** `python3 tools/lab_metrics.py --science` → секция «Контуры main».

---

## ПРЕДЛОЖЕНИЕ 58

**проблема:** `docs/agent/DECISION-DIGEST.md` не содержит consent agenda (D-01…D-10): T-P0-7 требует «одна страница + дефолты».

**измерение:** `grep -c 'consent agenda' docs/agent/DECISION-DIGEST.md` → 1 (только шапка); `wc -l` → 54.

**влияние:** D-01…D-10 теряются между QUESTIONS, DECISION-superagent и PLAN; владелец не может ответить одним сообщением.

**предложение:** вариант `B-20-decision-consent.patch` (не в пакете): таблица D-01…D-10 с дефолтами и датами в DECISION-DIGEST.md.

**риск:** дефолт при молчании — это consent, а не согласие; INV-07 не затрагивается.

**проверка:** `grep -c 'D-01' docs/agent/DECISION-DIGEST.md` → 1.

---

## ПРЕДЛОЖЕНИЕ 59

**проблема:** METRICS не содержит операционных полей v10: латентность submission→decision, idle исполнителей, first-pass rate, возвраты lease, стоимость принятого результата.

**измерение:** `grep -c 'латентность' docs/agent/METRICS.md` → 0; `grep -c 'first-pass' docs/agent/METRICS.md` → 0; `grep -n 'active_leases' tools/lab_metrics.py` → 1 (только счётчик).

**влияние:** «main перегружен» и «простой исполнителей» — утверждения, а не измерения (C-06).

**предложение:** вариант `B-21-metrics-v10.patch` (не в пакете): lab_metrics добавляет p50/p95 латентности, first-pass rate, долю возвратов lease, idle-агентов; --check.

**риск:** без БД поля = «нет данных», не 0; подставлять числа руками запрещено.

**проверка:** `python3 tools/lab_metrics.py --check` → rc=0 после регена у main.

