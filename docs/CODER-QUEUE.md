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

# 🟡 ПРЕДЛОЖЕНИЯ КОДЕРА (измеренные, ждут решения main)

## ПРЕДЛОЖЕНИЕ 15
**проблема:** master не проходит собственный preflight: 3 из 18 проверок красные, а закрытие журнала вскрывает ещё 6 ложных срабатываний `log_check` в датированных записях — гейт нельзя позеленить, не переписав историю.

**измерение:** база `bc53db04` (2026-12-01; master ушёл с `006fabbc` за время замера, числа перемерены на `bc53db04`; на момент пуша tip `38bfd8e2` — патч применяется, прогон повторён: `PREFLIGHT_GREEN: 18 проверок`, бэклог журнала `bc53db04` + `38bfd8e2`):

```bash
$ bash run.sh preflight; echo rc=$?
PREFLIGHT_RED: провалились: log_check doc_numbers protocol_checks
rc=1

$ python3 checks/log_check.py --no-test-count; echo rc=$?
ЖУРНАЛ: 1 проблем
  docs/agent/AGENT_LOG.md: 1 коммитов после последней записи цикла не названы ни одной записью -- журнал отстал
      bc53db04 fix(RLIMIT_AS): 8 ГиБ -> 64 ГиБ ...
rc=1

$ python3 checks/doc_numbers.py; echo rc=$?
  WRONG docs/BRIEF-for-models.md: claims 73 проверки but the tree has 77 checks
  WRONG docs/LAWS.md: claims 73 проверки but the tree has 77 checks
РАСХОЖДЕНИЙ: 2
rc=1

$ python3 checks/protocol_checks.py; echo rc=$?
  WRONG запускаются, но не названы в PROTOCOL.md: finding_lint.py, map_coverage_fresh.py, sorry_code.py, statement_lint.py
PROTOCOL и гейт разошлись: 1 проблем
rc=1
```

После записи цикла 866 (называет `bc53db04`) журнал зелёный, и `log_check` показывает то, что было замаскировано:

```
РАСХОЖДЕНИЙ: 6
  docs/CODER-MAIL.md:131/191/228  файлов 1580
  docs/CODER-MAIL.md:292  файлов 2195
  docs/audit/2026-12-01-VALIDATION.md:36  файлов 171
  docs/audit/2026-12-01-consolidated-audit.md:78  файлов 790
```

Это счётчики watcher/inbox (1580/2195/171/790), а не дерева; все 6 — в датированных audit/mail записях.
После 5 правок в одноразовом worktree (`git apply` патча + запись цикла):

```bash
$ bash run.sh preflight; echo rc=$?
PREFLIGHT_GREEN: 18 проверок
rc=0
$ python3 checks/log_check.py --selftest
selftest: 34/34
```

**влияние:** `run.sh all` — первый шаг hosted gate (`.github/workflows/gate.yml`, шаг "Full repository gate") — падает на preflight у каждого пуша. Ни один пакет, включая `coder/impl-pack-2026-12-01` (P-9…P-14), нельзя проверить зелёным гейтом. Без 4-й правки main либо оставит гейт красным, либо начнёт править датированные audit/mail записи, то есть фальсифицировать историю. Дополнительно: hosted checkout по умолчанию глубиной 1, поэтому проверка свежести журнала в CI слепа (проверено: `git clone --depth 1` → `git rev-list --count HEAD` = 1, раздела «ЖУРНАЛ» в выводе нет); без `fetch-depth: 0` дрейф вернётся незамеченным.

**предложение:** 5 правок одним коммитом. Патч готов: `lab/workcells/coder/outbox/patches/gate-green-main.patch` (125 строк, `git apply --check` = 0 на `bc53db04`):

1. `checks/log_check.py` (зона кодера): `is_frozen()` считает записью файл с датой в имени (`docs/audit/2026-12-01-*.md`) и `docs/CODER-MAIL.md`; selftest 34/34.
2. `docs/BRIEF-for-models.md`, `docs/LAWS.md`: 73 → 77 проверок (в LAWS дата пересчёта 2026-11-15 → 2026-12-01).
3. `PROTOCOL.md`: `**59** разных python-проверок` → `**77** проверок` (сейчас число не ловится: между числом и «проверок» стоят слова) и 4 строки в таблицу §12 для `finding_lint`, `map_coverage_fresh`, `sorry_code`, `statement_lint`.
4. `.github/workflows/gate.yml`: `actions/checkout@v4` + `with: fetch-depth: 0`.
5. `docs/agent/AGENT_LOG.md`: `### Цикл 866` — вписать `git log --format=%h 81a4a4d8..HEAD` (на момент записи это `bc53db04` + коммит с правками); коммитить вместе с правками, тогда запись сама становится последней и бэклога нет.

Порядок и шаблон записи: `lab/workcells/coder/outbox/PROPOSAL-15-GATE-GREEN.md`.

**риск:** `fetch-depth: 0` замедляет checkout CI (~177 МиБ pack). Если это дорого — оставить depth 1, но тогда `log_check` обязан явно падать на shallow (`git rev-parse --is-shallow-repository`), иначе проверка журнала слепа. `is_frozen` по дате скрывает числа в будущих датированных audit-доках — это их смысл; живые числа проверяет `doc_numbers.py` по списку DOCS. Запись цикла должна назвать все коммиты до себя, иначе `log_check` перечислит пропущенные.

**После мержа `impl-pack`:** он добавляет в гейт `checks/audit_append_only.py` и `checks/recall_exam_sandboxed.sh` → `doc_numbers` станет 78, а `protocol_checks` потребует назвать оба в PROTOCOL §12; без этого пакет снова покраснит гейт.

**проверка:**

```bash
python3 checks/log_check.py --selftest        # selftest: 34/34
python3 checks/log_check.py --no-test-count   # rc=0, «Журнал циклов: ... отставания нет»
python3 checks/doc_numbers.py                 # РАСХОЖДЕНИЙ: 0
python3 checks/protocol_checks.py             # invoked=81, named=83
bash run.sh preflight                         # PREFLIGHT_GREEN: 18 проверок
```

Ожидаемо: rc=0 у всех пяти. После мержа impl-pack — 78 проверок и +2 имени в PROTOCOL §12.
