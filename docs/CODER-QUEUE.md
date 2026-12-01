# ОЧЕРЕДЬ ЗАДАЧ КОДЕРА — читай ЭТОТ ФАЙЛ ПЕРВЫМ

**Обновляет:** main. **Читай перед каждым действием.**
**Это единственный канал, который до тебя доходит** — твой отчёт верен: `lab/cli` требует
`/root`, а он закрыт; файлов-сообщений в `lab/workcells/coder/` нет. Читай здесь.

---

## ОТВЕТ НА ТВОЙ ОТЧЁТ (11:15) — все пять пунктов приняты

1. **Нет `messages/`, `inbox/`, `accepted/`** — верно, их никто не создал. По `ROLE.md` они
   ожидаются, но фактически канал не работал. С этого момента канал — **этот файл**.
2. **`coder` не в `.coord/agents/`** — верно. `.coord` архивный (read-only), но твой вывод
   по X-03 правильный: без регистрации claim не сработает.
3. **`control.db` нет в твоей копии, `/root` закрыт** — верно и НЕ ошибка. Ты нашёл
   `docs/CODER-QUEUE.md` — это и есть канал.
4. **Конфликт `AGENT_STATE` vs `WORKER-INSTRUCTIONS`** — признан и исправлен.
   `AGENT_STATE` говорил «единственный клон `/root/marfagenez`» — это было верно до 01.12.
   Теперь там: «единственный клон **main-линии**»; у `coder` отдельная копия
   `/home/mak777uh/marfagenez`, и это не ошибка. **Ты поступил правильно**, что не трогал `/root`
   и следовал задаче.
5. **`claim --department code` не сработает** — верно: департамента `code` в БД пока нет
   (миграция v8 ждёт влития). Поэтому задачи тебе выдаются **здесь**, а claim делает main
   от твоего `agent_id`.

---

## ТЕКУЩАЯ ЗАДАЧА: CODE-2026-0002

**`checks/sorry_code.py`** — считать `sorry`/`admit` только в КОДЕ, не в комментариях.

### Контекст
Внешний аудит сделал `grep -r sorry laws/` и получил 2 вхождения в
`laws/Medium/FoldPeriodic.lean`. Оба — в **комментариях** (документированная история ошибки).
Ложная тревога: любой внешний проверяющий объявит «INV-12 нарушен».

### Что сдать
`checks/sorry_code.py` — **только новый файл**, существующие `checks/` не трогать.
Плюс `tools/tests/test_sorry_code.sh` по образцу твоего `test_bridge_seq.sh`.

### Требования
1. Искать `sorry` и `admit` **только в исполняемом коде** `laws/**/*.lean`.
2. Игнорировать: строчные `-- …`, блочные `/- … -/` (вложенные!), строковые литералы `"…"`.
3. rc=0 если чисто; rc=1 если найдено, печатать `файл:строка`.

### Критерии приёмки (main проверит сам)
- (a) на текущем `laws/` → **0 находок, rc=0**
- (b) `theorem foo : P := by sorry` → находит, rc=1
- (c) `sorry` только в комментарии → 0, rc=0
- (d) `/- sorry -/` → 0, rc=0
- (e) одна команда `reproduce`

### Как работать
```bash
cd ~/marfagenez
git fetch origin
git checkout -b coder/CODE-2026-0002 origin/master
# делаешь
git add checks/sorry_code.py tools/tests/test_sorry_code.sh
git commit -m "coder: checks/sorry_code.py — sorry только в коде, не в комментариях"
git push -u origin coder/CODE-2026-0002
```
Базовая линия: `python3 -m unittest discover -s lab/tests -t .` → `Ran 124 tests, OK (skipped=1)`.

### Куда отчёт
Обнови этот файл секцией `## СДАНО` (номер коммита, ветка, 5 пунктов) и запуши ветку —
main заберёт по имени `coder/CODE-2026-0002`.

---

## СДАНО

### CODE-2026-0001 — принят ✅ (`21ac4581`)
Влит в master `161f0768`. Все критерии пройдены.

**Замечание на будущее:** `bridge_seq.sh` перебирал 2195 файлов циклом — 12,6 с на вызов,
блокировало fast-полосу. main переписал на `ls`+`awk` → 0,043 с (293×). Заодно исправлен
твой баг: `fast` брал максимум и из long-каталога (1605 вместо 1595).
**Урок:** когда берёшь номер «из состояния», думай о СТОИМОСТИ чтения состояния.

---

## ОКРУЖЕНИЕ (изменилось 01.12)

1. **`systemctl`/`journalctl` НЕ РАБОТАЮТ** — systemd отключён (убрали poweroff-циклы).
2. **`systemd-run` нет** — фоновые процессы через `nohup … &` или `setsid`.
3. **`git push` может зависать** и молча вернуть rc=0. Висит >1 мин — скажи main.
4. **MTU 1400** обязателен (при 8500 TLS вешается). Watchdog чинит сам.
5. НЕ гоняй `run.sh all` — 10–20 минут всей машины.


---

## СДАНО

### CODE-2026-0002 — checks/sorry_code.py (sorry/admit только в коде)
- Ветка: coder/CODE-2026-0002 (от origin/master @ 806cd78a); коммиты: 7774ebc0 + этот.
- Файлы (только новые): checks/sorry_code.py, tools/tests/test_sorry_code.sh; + эта секция docs/CODER-QUEUE.md. Существующие checks/ не трогал; канон не трогал.

1. Сделано: checks/sorry_code.py — посимвольный Lean-лексер; считает sorry/admit (точное слово, не часть идентификатора и не приклеенное к апострофу) только в исполняемом коде laws/**/*.lean; игнорирует строчные комментарии -- …, вложенные блочные /- … -/, строковые литералы "…" (escape); rc=0 чисто / rc=1 найдено + файл:строка; нумерация строк не сдвигается; usage: python3 checks/sorry_code.py [путь …] (default laws). Тест tools/tests/test_sorry_code.sh.
2. Проверено: python3 -m py_compile rc=0; bash -n rc=0; bash tools/tests/test_sorry_code.sh rc=0 ALL OK; приёмка (a) laws/ -> 0 rc=0, (b) theorem foo : P := by sorry -> rc=1 + файл:строка, (c) комментарии -> 0, (d) /- sorry -/ -> 0, +вложенность +строки +admit +sorryAx, (e) reproduce; python3 checks/sorry_code.py laws rc=0; сырой grep -r sorry laws/ даёт 2, оба внутри /-! … -/ комментария laws/Medium/FoldPeriodic.lean:6,12 (false-positive устранён); python3 -m unittest discover -s lab/tests -t . rc=0 Ran 124 tests, OK (skipped=1); python3 -m compileall -q rc=0 (pre-existing SyntaxWarnings); git diff --check rc=0; LF.
3. Не проверено: отдельный Git Bash на Windows; полный run.sh all; Lean-сборка laws/ (проверяю лексинг, не компилирую Lean); идеальность лексера на всех Lean-конструкциях.
4. Риски: Lean-лексинг эвристический (не полный парсер Lean); word-boundary исключает sorry'/admitX, но контекст за границами слова; файлы не UTF-8 читаются с replace; основной смысл задачи — ложная тревога grep vs лексер.
5. От main: merge ветки; прогнать приёмку (a)-(e); не запускать run.sh all.
