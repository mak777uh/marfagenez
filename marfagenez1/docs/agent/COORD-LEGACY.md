# `.coord/` — legacy, не канон

**Статус:** устаревшее зеркало. **Живое состояние:** `lab/state/control.db`.

`.coord/` — каталог Windows-моста, в котором раньше лежали копии сообщений и задач.
Он больше не является источником истины: read/ack, задачи, версии и сообщения живут в
`lab/state/control.db`, а `docs/MAIN-INBOX.md` / `docs/agent/MAIN-INBOX.md` — его
проекции.

## Что это значит для контура экспериментов

- `DESIGNER.md` и `ANALYST.md` больше не называют `.coord/` каноном; они ссылаются на
  этот файл.
- Правки в `.coord/` не считаются изменением состояния лаборатории.
- Если `.coord/` расходится с `control.db`, прав `control.db`.
- Удалять каталог без решения main не нужно: он остаётся историческим следом.

## Проверка

```bash
python3 - <<'PY'
import sqlite3
c = sqlite3.connect("file:lab/state/control.db?mode=ro", uri=True)
print(c.execute("select count(*) from messages").fetchone()[0], "messages in control.db")
PY
```

Число сообщений в `control.db` — истина; число файлов в `.coord/` — исторический артефакт.
