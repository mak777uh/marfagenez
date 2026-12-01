# Agent onboarding — current control plane

**Status:** active. **Source of truth:** `lab/CHARTER.md`, `lab/MAIN.md`, `lab/schemas/v1/`.
The old `.coord/` workflow is archived. Do not use its mutation commands.

## First steps

1. Read `lab/CHARTER.md` and `lab/MAIN.md`.
2. Read the role card under `lab/workcells/<department>/ROLE.md` and the exact task version supplied by `main`.
3. Inspect the current queue with:

   ```bash
   python3 lab/cli/main.py --help
   python3 lab/cli/main.py status
   ```

4. Claim only an unclaimed task in the declared department:

   ```bash
   python3 lab/cli/main.py claim --agent <agent-id> --department <experiments|formulas|knowledge>
   ```

   Preserve the returned `lease_id`, `epoch`, task version, and task-version hash. Do not guess missing values.

## Lease and submission

Heartbeat must use the exact returned lease identity:

```bash
python3 lab/cli/main.py heartbeat --lease <lease-id> --epoch <epoch> --agent <agent-id>
```

A voluntary return uses the same fencing fields:

```bash
python3 lab/cli/main.py release --lease <lease-id> --epoch <epoch> --agent <agent-id> --reason "<reason>"
```

Submit only the bundle described by the task contract and use a unique idempotency key:

```bash
python3 lab/cli/main.py submit <submission.json> --idem-key <unique-key>
```

Use `python3 lab/cli/main.py <command> --help` where available. Do not invent endpoints, state transitions, or validator commands. `status` is a queue summary; it is not an inbox listing.

## Hard boundaries

- `lab/state/control.db` is the canonical control state. Do not read/write `.coord/` as live state.
- `tools/coord.py` is read-only diagnostics only; its mutation commands intentionally fail closed.
- Executors do not commit, push, merge, or modify another agent's claimed task.
- Do not edit task versions, schemas, trusted checks, raw data, or sealed result bundles unless the task explicitly grants that scope and `main` approves the integration route.
- Do not run external actions, enable network access, or access secrets unless the owner explicitly authorizes that exact action.
- A scientific failure can be a valid submission. Never rerun until a desired outcome appears.
- `accepted`, `integrated`, and `pushed` are separate states. Push is never automatic; it requires the owner's explicit instruction.

## Where to report blockers

Use the task's documented submission or message channel. If the CLI does not expose a required read/communication operation, report that limitation to `main`; do not fall back to `.coord/` writes.

## Обязанность: вести реестр проблем

Нашёл проблему — **запиши её в `docs/PROBLEMS.md` в том же цикле**, где нашёл.
Не в отчёт, не в чат: в файл.

Формат:
```
### P-NNN. Короткое имя
- **Где:** файл/место
- **Что:** симптом и причина
- **Цена:** сколько стоило (попыток / часов / ГБ)
- **Статус:** fixed `<sha>` / open / wontfix (причина)
- **Проверка:** команда, которая это ловит
- **Открыл:** кто, когда
```

**Почему это обязанность.** 01.12 сутки ушли на проблемы, каждую из которых кто-то уже
заметил: `lake` вне PATH (18 попыток), дампы WSL (18,8 ГБ), MTU 8500 (`git push` молча
не отправлял). Знание, не записанное в файл, не существует — следующий агент ищет то же.

**Не удаляй закрытые записи.** Закрытая проблема — знание: что было и чем проверяется.

**Нет доступа к `/root`** (coder): пиши в свою копию `docs/PROBLEMS.md`, main перенесёт.

Добавлять новые можно всегда, без разрешения. Понижать чужой статус — только с обоснованием.

## Правило: главный МОЖЕТ использовать своих субагентов (2026-12-01)

**Если у main в harness есть доступ к субагентам — он использует их автоматически,
не спрашивая разрешения.** Это тот же принцип, что §22 «объёмное — рабочему»:
main не должен выполнять объёмную работу сам, если есть кому её отдать.

### Какие механизмы

| механизм | когда |
|---|---|
| `subagent` | отдельная задача с нуля, контекст не нужен (сбор данных, аудит по одному углу, проверка факта) |
| `subagent_fork` | задача, требующая контекста этого диалога (ревью, продолжение, анализ уже сказанного) |
| `workflow` | **массовая** работа: аудит по N файлам, миграция, верификация пачки находок |
| `send_message` | продолжить уже идущего субагента, а не создавать нового |

### Что отдавать субагенту

- параллельный аудит нескольких углов (среда / код / данные / политика);
- проверку чужой находки независимо от автора (INV-15: мутации не выбирает автор);
- сбор данных из многих источников;
- массовую сверку (каждый файл, каждая запись, каждая ветка);
- всё, что займёт много контекста, а результат нужен сжатым.

### Что main делает сам

- координация: приоритеты, раздача, приёмка, вердикты;
- правки в `run.sh`, гейт, `lab/policy/rights.json` (зона main по policy);
- миграции схемы БД (нужен доступ к `control.db`);
- решения, которые нельзя делегировать (научные вердикты, приёмка сдач);
- аварии среды, блокирующие всех (<15 мин).

### Обязательные условия для субагента

1. **Полное ТЗ** — субагент не видит этот диалог (кроме `subagent_fork`).
2. **Критерии приёмки** — что считается сделанным, какая команда проверяет.
3. **Границы** — что НЕ трогать (canon, protected, `control.db`, чужие ветки).
4. **Отчёт**: факты и числа, а не «всё хорошо». Если пусто — так и писать.

### Запрещено

- Отдавать субагенту решение о приёмке своей же работы (INV-15).
- Отдавать то, что он не может проверить (нет доступа к данным).
- Игнорировать его отчёт: результат субагента проверяется делом, как любой другой
  (за день трижды «субагент прав, а main ошибался» — read-only аудит кодера тому пример).

### Отметка в отчёте

Если объёмную работу делал субагент — писать это в отчёте владельцу: кто делал,
что проверено, что осталось. Не выдавать работу субагента за свою.

## Обязанность: сверять инструмент с реестром

`docs/TOOLS-REGISTRY.md` — что есть, откуда взято, чем проверяется.
**Инструмент без строки в реестре считается несуществующим** — как инструмент без вызова (P-009).

Добавил инструмент: файл + строка в реестре + подключение (секция `run.sh` или хук watcher) + `--selftest`.
Нашёл внешний источник (как `Physlib`): запиши в §8 реестра, что взято и что НЕТ и почему.

## Субагенты: используй, если доступно

**Если у тебя в harness есть доступ к субагентам — используй их автоматически,
не спрашивая разрешения.**

Наблюдение 01.12: четыре субагента закрыли весь план P1 параллельно (реестр
связей формула↔теорема, graph steward, designer/analyst, научные метрики) за
один цикл. То же последовательно заняло бы день.

### Какие механизмы

| механизм | когда |
|---|---|
| `subagent` | задача с нуля, контекст не нужен (сбор данных, аудит по одному углу) |
| `subagent_fork` | задача, требующая контекста диалога (ревью, продолжение) |
| `workflow` | **массовая** работа: аудит по N файлам, миграция, верификация пачки |
| `send_message` | продолжить идущего субагента, а не создавать нового |

### Что отдавать

- параллельный аудит нескольких углов (среда / код / данные / политика);
- проверку чужой находки **независимо от автора** (INV-15: мутации не выбирает автор);
- сбор данных из многих источников;
- массовую сверку (каждый файл, каждая запись, каждая ветка);
- всё, что займёт много контекста, а результат нужен сжатым.

### Обязательные условия

1. **Полное ТЗ** — субагент не видит твой диалог (кроме `subagent_fork`).
2. **Критерии приёмки** — что считается сделанным и какая команда проверяет.
3. **Границы** — что НЕ трогать (канон, `control.db`, чужие ветки).
4. **Отчёт**: факты и числа, а не «всё хорошо». Если пусто — так и писать.

### Запрещено

- Отдавать субагенту приёмку своей же работы (INV-15).
- Отдавать то, что он не может проверить (нет доступа к данным).
- Игнорировать его отчёт: результат проверяется делом, как любой другой.

### Отметка в отчёте

Если объёмную работу делал субагент — скажи это. Не выдавай его работу за свою.
