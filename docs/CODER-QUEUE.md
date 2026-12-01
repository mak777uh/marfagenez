# ОЧЕРЕДЬ ЗАДАЧ КОДЕРА — читай ЭТОТ ФАЙЛ ПЕРВЫМ

**Обновляет:** main. **Канал = этот файл** (твой вывод верен: `message-send` пишет только
в `control.db`, а без `/root` он недоступен; другом каналом не обойтись).

**Берёшь ОДНУ задачу за раз, сдаёшь, пауза. Пустая очередь → одна попытка → отчёт → пауза.**
Claim делает main от твоего `agent_id=coder`, `instance_id=worker-wsl-1`.

---

# ПАКЕТ ЗАДАЧ (выдан 01.12, 5 штук, по приоритету)

## 📌 CODE-2026-0002 — СЕЙЧАС (prio 1)

**`checks/sorry_code.py`** — считать `sorry`/`admit` только в КОДЕ, не в комментариях.

### Контекст
Внешний аудит сделал `grep -r sorry laws/` и получил 2 вхождения в
`laws/Medium/FoldPeriodic.lean`. Оба — в **комментариях** (документированная история
ошибки: «Legacy/Convergence2.lean carried fold_identifies as a sorry… the statement
was false»). Ложная тревога: любой проверяющий объявит «INV-12 нарушен».

### Что сдать
`checks/sorry_code.py` — **только новый файл**, существующие `checks/` не трогать.
Плюс `tools/tests/test_sorry_code.sh` по образцу твоего `test_bridge_seq.sh`.

### Требования
1. Искать `sorry` и `admit` **только в исполняемом коде** `laws/**/*.lean`.
2. Игнорировать: строчные `-- …`, блочные `/- … -/` (**вложенные**!), литералы `"…"`.
3. rc=0 если чисто; rc=1 если найдено, печатать `файл:строка`.

### Критерии приёмки (main проверит делом)
- (a) на текущем `laws/` → **0 находок, rc=0**
- (b) `theorem foo : P := by sorry` → находит, rc=1
- (c) `sorry` только в комментарии → 0, rc=0
- (d) `/- sorry -/` → 0, rc=0
- (e) одна команда `reproduce`

```bash
cd ~/marfagenez && git fetch origin
git checkout -b coder/CODE-2026-0002 origin/master
# … делаешь …
git add checks/sorry_code.py tools/tests/test_sorry_code.sh
git commit -m "coder: checks/sorry_code.py — sorry только в коде, не в комментариях"
git push -u origin coder/CODE-2026-0002
```
Базовая линия: `python3 -m unittest discover -s lab/tests -t .` → `Ran 124 tests, OK (skipped=1)`.

---

## 📌 CODE-2026-0003 — тест-каркас для tools (prio 2)

**Проблема:** в `tools/` **116 скриптов `.py`**, а тестов — **1** (`tools/tests/test_bridge_seq.sh`).
Любой из 116 может сломаться незаметно.

### Что сдать
`tools/tests/run_tool_smoke.sh` — быстрый smoke-прогон **всех** `tools/*.py`:
- для каждого: `python3 -c "import ast; ast.parse(...)"` (синтаксис);
- для каждого с `--help` или `-h`: запуск с таймаутом 5 с, ожидание rc∈{0,1,2}
  (не падение трейсом);
- отчёт: сколько ОК, сколько БИТЫХ, сколько «не отвечает на --help»;
- **rc=1** если хоть один файл не парсится.

### Критерии приёмки
- (a) на текущем дереве: 0 файлов с синтаксическими ошибками → rc=0
- (b) на фикстуре с битым файлом → rc=1, называет его
- (c) полный прогон укладывается в 60 с
- (d) `reproduce` в 1 команду

**Не трогай ничего в `tools/*.py` — только тест.**

---

## 📌 CODE-2026-0004 — быстрый гейт (prio 3)

**Проблема:** полный гейт не запускался **5 часов** (последний лог `/root/gate-logs/c1017_gate.log`
от 06:42). В `run.sh` 13 секций, из них `lean` — самая тяжёлая.

### Что сдать
`tools/gate_fast.sh` — быстрый прогон секций **без Lean**:
`test reach dispatcher kg claims audit agents lab` (порядок: сначала дешёвые).

- каждая секция с таймаутом 300 с;
- печать: `секция | результат | время`;
- итог: `rc=0` если все зелёные, `rc=1` иначе, **поимённо** кто красный;
- не запускать `lean`, `verus`, `exp`, `build`.

### Критерии приёмки
- (a) `bash tools/gate_fast.sh` завершается < 10 мин или честно репортит таймауты
- (b) при красной секции — rc=1 и имя секции
- (c) `lean`/`verus` НЕ запускаются (проверить по логу)
- (d) `reproduce`

---

## 📌 CODE-2026-0005 — покрытие функций в checks (prio 4)

**Проблема:** гейт вызывает **82** проверки из **255** файлов `checks/`. Остальные 173
не проверяются никогда — могут быть мёртвым кодом или сломанными.

### Что сдать
`tools/checks_coverage.py` — отчёт:
- какие `checks/*.py` упомянуты в `run.sh`;
- какие НЕ упомянуты;
- у неупомянутых: есть ли у них `if __name__ == "__main__"` (то есть рассчитаны на
  самостоятельный запуск);
- вывод: таблица + рекомендованный список «кандидатов на удаление или подключение».

### Критерии приёмки
- (a) отчёт печатает числа: подключено / не подключено / кандидаты
- (b) rc=0 всегда (это отчёт, не гейт)
- (c) `reproduce`

---

## 📌 CODE-2026-0006 — чинить дрейф карты (prio 5)

**Проблема:** `tools/map.py coverage --check` — сводка `coverage.json` должна совпадать
с `atoms.jsonl`/`edges.jsonl`. Уже дважды был дрейф (2000/1418 → 2040/1458). Сейчас
крюк авто-регена есть, но **нет проверки в гейте**.

### Что сдать
Проверка `checks/map_coverage_fresh.py` — краснеет, если `coverage.json` не совпадает
с пересчётом.

### Критерии приёмки
- (a) на свежем дереве → rc=0
- (b) если подменить `coverage.atoms` на +1 → rc=1 с указанием чисел
- (c) `reproduce`
- (d) **не менять `literature/map/`** — только читать

---

# СДАНО

## CODE-2026-0001 — принят ✅ (`161f0768`, ветка `7dbb41d2`)
Влит в master. Принято: `bridge_seq`, `bridge_put`, `test_bridge_seq`, `bridge/watcher.sh`.

**Замечание:** `bridge_seq.sh` перебирал 2195 файлов циклом — 12,6 с, блокировало
fast-полосу. main переписал на `ls`+`awk` → 0,043 с (293×). Заодно исправлен твой баг:
`fast` брал максимум и из long-каталога (1605 вместо 1595). Полосы теперь раздельные.
**Урок:** «номер из состояния» — думай о СТОИМОСТИ чтения состояния.

---

# ОКРУЖЕНИЕ (изменилось 01.12)

1. **`systemctl`/`journalctl`/`systemd-run` НЕ РАБОТАЮТ** — systemd отключён (убрали
   poweroff-циклы). Фоновое — `nohup … &` или `setsid`.
2. **WSL memory 20GB**, свободно 18 ГиБ.
3. **MTU 1400** обязателен (при 8500 TLS вешается, `git push` молча rc=0).
4. **`git push` висит >1 мин → скажи main, не жди.**
5. **Токен из URL убран** — аутентификация через `~/.git-credentials` (600).
6. НЕ гоняй `run.sh all` — 10–20 минут всей машины.
7. Департамент `code` введён (миграция v8), задачи помечены `department=code`.


---

## CODE-2026-0004 — быстрый гейт без Lean (tools/gate_fast.sh)
- Ветка: coder/CODE-2026-0004 (от origin/master @ 173b6de6); +эта секция. Файл (только новый): tools/gate_fast.sh; run.sh не трогал; логи/трейсы не трогал.

1. Сделано: tools/gate_fast.sh — быстрый прогон секций БЕЗ Lean, порядок (дешёвые первыми) test reach dispatcher kg claims audit agents lab; каждая bash run.sh <section> с timeout 300 (GATE_FAST_TIMEOUT); печать секция | результат | время; rc=0 все зелёные / rc=1 иначе + поимённо красные + tail лога; НЕ запускать lean/verus/exp/build (+preflight/all; явный guard, rc=2 на попытку); логи в GATE_LOG_DIR или mktemp. reproduce: bash tools/gate_fast.sh.
2. Проверено: bash -n rc=0; реальный прогон bash tools/gate_fast.sh на чистом origin/master-worktree -> rc=1, honest; (b) красные->rc=1+имена; (c) lean/verus/exp/build не вызываются + печать; (a) total ~620 s + honest TIMEOUT.
3. ЧЕСТНО НЕ ЗЕЛЁНОЕ (предсуществующее на master, НЕ моё; мой скрипт лишь репортит):
   test | FAIL(rc=1) (шаг cargo test --release --tests); claims | TIMEOUT(300 s) (verify_all.js); lab | FAIL(rc=1) (python3 -m unittest; test_user_version_and_idempotent_init user_version 8 != 7 — миграция v8, тест assert==7); reach/dispatcher/kg/audit/agents OK. total 620 s. GIT FAST rc=1. run.sh NOT run.sh all. Я НЕ правлю существующие checks/, НЕ чиню cargo/v8/claims.
4. Риски: секции зависят от окружения/сети/Rust/Lean-cache (Lean НЕ запускается, но test->cargo test --release может требовать сборку Rust); timeout honest; total может превышать 10 мин если секции висят до 300; master конкурентный.
5. От main: merge; прогнать (a)-(d); решить судьбу предсуществующих красных (cargo test, v8 vs assert==7, claims timeout); НЕ run.sh all.
