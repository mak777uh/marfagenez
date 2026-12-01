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

**проблема:** в `run.sh` восемь lane имеют fail-open SKIP: `if [ ! -f checks/X ]; then echo SKIP; return 0`. Удаление файла чекера делает гейт зелёным. Плюс новые защиты (`sorry_code`, `statement_lint`, `finding_lint`, `map_coverage_fresh`, `inbox_gate`, `policy_check`, `audit_append_only`, `units_typed`) вызываются только из on-demand lane и не входят ни в `all`, ни в `preflight`.

**измерение:** `grep -cE 'if [ ! -f (checks|tools)/' run.sh` → 8; `grep -c gate_start run.sh` → 5; `python3 checks/protocol_checks.py` → 6 не названных в PROTOCOL; `bash run.sh preflight` → красный по `log_check`.

**влияние:** «гейт зелёный» не значит, что защиты работают; удаление чекера скрывает дефект вместо того, чтобы его поймать (INV-03).

**предложение:** патч `B-01-gate-wiring-fail-closed.patch` — новый `checks/gate_wiring.py`: (1) fail-open SKIP на `checks/*.py` и `tools/*.py` → FAIL; (2) судящий чекер не в `all`/`preflight` и не в `docs/WIRING-EXEMPTIONS.json` → FAIL; `--selftest` подкладывает оба дефекта.

**риск:** чекер красный на текущем дереве (16 находок) — это измерение, не поломка. Он не подключён к `run.sh` (это зона main), поэтому гейт не краснеет от него.

**проверка:** `python3 checks/gate_wiring.py --selftest` → OK; `python3 checks/gate_wiring.py` → 16 WRONG (8 fail-open + 8 неподключённых).

---

## ПРЕДЛОЖЕНИЕ 25

**проблема:** `MARFAGENEZ_SKIP_PREFLIGHT=1` и `KG_GATE_SELFTEST=1` обходят preflight и KG-selftest, но не оставляют следа: агент может позеленить гейт переменной окружения.

**измерение:** `grep -nE 'MARFAGENEZ_SKIP_PREFLIGHT|KG_GATE_SELFTEST' run.sh` → 2; `ls docs/agent/GATE-BYPASS.md` → нет файла.

**влияние:** обход гейта невидим; «зелёное локально» может быть обходом, а не проверкой.

**предложение:** патч `B-02-bypass-flags-visible.patch` — `checks/bypass_flags.py` (заявленный флаг → молчит, незаявленный → FAIL) и `docs/agent/GATE-BYPASS.md` с двумя реальными флагами.

**риск:** `--selftest` проверяет обе стороны; `GATE-BYPASS.md` — человекочитаемый журнал, не секрет.

**проверка:** `python3 checks/bypass_flags.py` → rc=0; `--selftest` → OK.

---

## ПРЕДЛОЖЕНИЕ 26

**проблема:** реестр производных артефактов (`tools/derived_registry.json`) содержит одну запись и никем не проверяется: `grep -rn derived_registry --include='*.py'` → 0. Класс «сводка отстаёт от источника» (X-07) не закрыт.

**измерение:** `cat tools/derived_registry.json` → 1 артефакт; `head -3 docs/agent/METRICS.md` → `HEAD: 829c76b7` при master `e7503dee`; `grep -n 'Счёт:' docs/QUESTIONS.md` → 14 при 26 записях.

**влияние:** каждый новый генерат добавляет свой чек свежести вручную; число проверок растёт без роста recall.

**предложение:** патч `B-03-derived-registry-meta-check.patch` — реестр v2 (coverage, METRICS, QUESTIONS) и `tools/check_derived.py` с `--selftest`.

**риск:** `generator/check` указаны с аргументами; мета-чек проверяет существование первого токена, не валидность флагов.

**проверка:** `python3 tools/check_derived.py` → rc=0; `--selftest` → OK.

---

## ПРЕДЛОЖЕНИЕ 27

**проблема:** шапка `docs/QUESTIONS.md` заявляет «14 открытых», файл содержит 26. Счёт правится руками.

**измерение:** `grep -n 'Счёт:' docs/QUESTIONS.md` → 14; подсчёт по `### Q-NNN` и `Статус: открыт` → 26.

**влияние:** владелец видит неверную очередь; решения D-01…D-10 адресуют вопросы, которых в шапке нет.

**предложение:** патч `B-04-questions-counter.patch` — `tools/questions_count.py` (check и `--write`) и синхронизированная шапка 14 → 26.

**риск:** запись без `Статус` считается открытой (молчание не есть ответ).

**проверка:** `python3 tools/questions_count.py` → rc=0.

---

## ПРЕДЛОЖЕНИЕ 28

**проблема:** таблица библиотек Lean в README (`| Medium | 61 | 311 |`) не совпадает с деревом (62 файла, 290 теорем) и не попадала ни под один маркер `doc_numbers`.

**измерение:** `sed -n '316,317p' README.md` → 61/311 и 7/27; `python3` подсчёт → Medium 62 файла / 290 теорем, Legacy 8 / 27.

**влияние:** `doc_numbers` зеленели на «317 в 67 файлах», но строка таблицы врала; читатель видит 311 теорем вместо 290.

**предложение:** патчи `B-05-lean-table-in-doc-numbers.patch` (новый `LEAN_TABLE_ROW` в `doc_numbers`) и `B-06-readme-lean-table-true-numbers.patch` (62/290).

**риск:** маркер `LEAN_TABLE_ROW` требует `re.MULTILINE` и точных `; `selftest` `doc_numbers` не покрывает таблицу — нужен отдельный тест (P1).

**проверка:** `python3 checks/doc_numbers.py` → rc=0; `grep -n 'Medium.*62.*290' README.md` → строка есть.

---

## ПРЕДЛОЖЕНИЕ 29

**проблема:** `doc_numbers` красный на master: 73 проверки вместо 79, 371 находка вместо 372.

**измерение:** `python3 checks/doc_numbers.py` → 5 расхождений (`NOT-CLAIMED`, `BRIEF` ×3, `LAWS`).

**влияние:** preflight красный; каждый агент начинает с красного и учится его игнорировать.

**предложение:** патч `B-07-doc-numbers-true-counts.patch` — 79 проверок, 372 находки, дата пересчёта 2026-12-01.

**риск:** числа живые; при следующем добавлении чека `doc_numbers` снова покраснеет — это его работа.

**проверка:** `python3 checks/doc_numbers.py` → rc=0.

---

## ПРЕДЛОЖЕНИЕ 30

**проблема:** метрика «строгая опора ~12%» повторяется как цель (12%→30%), но определения и генератора нет.

**измерение:** `grep -rn 'строгой опоры' tools/*.py` → только `strict_front.py` (M-03, по kg/); `literature/coverage.json` → `by_level.full_text_examined=18`, `records=112`; формул в KG 32; 18/144 = 12,5%.

**влияние:** цель с неопределённой метрикой недостижима и не проверяема.

**предложение:** патч `B-08-strict-support-metric.patch` — `tools/strict_support.py` (check и `--write`) и `docs/agent/STRICT-SUPPORT.md`.

**риск:** определение — кандидат, не канон: `full_text_examined / (records + formulas)`. Если владелец зафиксирует другое, генератор меняется в одном месте.

**проверка:** `python3 tools/strict_support.py` → rc=0; `STRICT-SUPPORT.md` показывает 12,5%.

---

## ПРЕДЛОЖЕНИЕ 31

**проблема:** KG почти двудольный «прогон↔свидетельство»: 12 семантических рёбер на 1212 узлов, `refutes` 1, `supports` 1. Графа научных альтернатив нет.

**измерение:** `kg/meta.json` → `edges_by_type`: has_data 424, generated_by 394, derived_from 18, семантических ~12; `ls kg/contradictions.jsonl` → нет.

**влияние:** граф не отвечает «что противоречит чему» иначе как через провенанс; `contradicts` не ловится.

**предложение:** патч `B-09-contradiction-graph.patch` — `tools/contradiction_graph.py`: строит слой из `kg/contradictions.jsonl` (7 типов рёбер), `--write` → `kg/contradictions.graph.json`.

**риск:** файл `contradictions.jsonl` пуст — граф честно показывает 0 рёбер; заполнение — работа main/knowledge, не кодера.

**проверка:** `python3 tools/contradiction_graph.py` → «узлов: 1212 | рёбер: 0».

---

## ПРЕДЛОЖЕНИЕ 32

**проблема:** `docs/agent/METRICS.md` пиннится к старому SHA (`829c76b7` при master `e7503dee`); `AGENT_STATE.md` 144 строки, `INDEX` обещает 344.

**измерение:** `head -3 docs/agent/METRICS.md` → `HEAD: 829c76b7`; `grep -n '344' docs/INDEX.md` → две строки; `wc -l docs/agent/AGENT_STATE.md` → 144.

**влияние:** сводки описывают вчерашний master; читатель не может доверять числам.

**предложение:** main регенерирует `METRICS` (нужна живая `control.db`): `python3 tools/lab_metrics.py --write`. INDEX правит main (патч 07 в P0-пакете). P1: авто-реген при записи источника.

**риск:** `METRICS` нельзя перегенерировать из worktree без БД; подставлять числа руками запрещено.

**проверка:** `python3 tools/lab_metrics.py --check` → rc=0 после регена.

---

## ПРЕДЛОЖЕНИЕ 33

**проблема:** `docs/agent/AGENT_LOG.md` отстал: 6 коммитов после последней записи цикла не названы (включая `e7503dee`, `35d2790a`, `6d25734d`, `39f376cc`, `829c76b7`).

**измерение:** `python3 checks/log_check.py --no-test-count` → «6 коммитов после последней записи цикла не названы»; последняя запись — `27bb047f` (lit-259).

**влияние:** журнал перестаёт быть записью; preflight красный; история неполна.

**предложение:** main дописывает записи циклов для этих коммитов (журнал — зона main). Не переписывать старые записи.

**риск:** запись должна называть себя и SHA; иначе backlog не закроется.

**проверка:** `python3 checks/log_check.py --no-test-count` → «отставания нет».

---

## ПРЕДЛОЖЕНИЕ 34

**проблема:** `lab/tests/test_strict_front.py` падает с `OperationalError: unable to open database file`: тест вызывает `lab_metrics.collect()`, который читает `/root/marfagenez/lab/state/control.db`.

**измерение:** `python3 -m unittest discover -s lab/tests -t .` → `Ran 131 tests ... FAILED (errors=1)`; `lab/service/v2_ops.py` `lab_metrics.py:429` — жёсткий путь.

**влияние:** тесты не могут пройти ни в worktree, ни у кодера; `OK` недостижим.

**предложение:** патч `B-10-metrics-db-env.patch` (в этом пакете): `MARFAGENEZ_DB`/`MARFAGENEZ_REPO` в `lab_metrics.py`; тест подкладывает временную БД. P1: `--db` аргумент.

**риск:** дефолт остаётся `/root`; забытая переменная снова даст ошибку — это сознательно.

**проверка:** `python3 -m unittest lab.tests.test_strict_front -v` → OK.

---

## ПРЕДЛОЖЕНИЕ 35

**проблема:** `docs/audit/2026-12-01-PLAN.md` K-3 «✅ ВЫПОЛНЕНО» с приёмкой «`CODE-2026-0101` проходит полный цикл», но `CODE-*` отклоняется `TASK_ID_RE`; K-4/5/6 «не начато», хотя `rights.json`, `trust_level` и `lab_metrics` уже есть.

**измерение:** `lab/service/control.py:694` → `TASK_ID_RE` без `CODE`; `ls lab/policy/rights.json`, `tools/lab_metrics.py`, `trust_check.py` — существуют; `sed -n '55,75p' docs/audit/2026-12-01-PLAN.md`.

**влияние:** план заставляет переделывать сделанное и прячет реальный остаток.

**предложение:** патч `B-11-audit-plan-status.patch` (в этом пакете): K-3 → «влито, остаток X-05»; K-4 → остаток `autonomy.json`; K-5 → остаток trusted runner; K-6 → остаток поля v10.

**риск:** отметка «сделано» без остатка снова закроет дефект ложно; каждая строка называет остаток.

**проверка:** таблица статусов содержит остаток для K-4/5/6; K-3 не «выполнен» без пробы `CODE/code`.
