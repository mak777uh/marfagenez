# AGENT-CODER-OPERATIONS.md — как брать задачи, как делать, как отчитываться

**Версия:** 1.0 (2026-12-01). **Роль:** `coder`. **Кто пишет задачи:** `main`.
**Мастер-копия:** `C:\111\wsl-bridge\AGENT-CODER-OPERATIONS.md`.
**Зеркало в репо:** `docs/CODER-OPERATIONS.md`.
**Читать вместе с:** `docs/ONBOARDING-CODER-AGENT.md` (границы и запреты), `lab/workcells/coder/ROLE.md` (кадр роли).

Этот файл отвечает на четыре вопроса: **где готовить**, **как брать**, **как делать**, **как отчитываться**.
Он же описывает твои права на GitHub — они шире, чем у остальных исполнителей, и потому обвешаны
предохранителями.

---

## 1. Три режима работы: локальная подготовка, коммит, отчёт

| режим | где | что можно | что НЕЛЬЗЯ | кто принимает |
|---|---|---|---|---|
| **A. Локальная подготовка данных** | `/tmp` или `worktrees/` — **вне** канона | читать что угодно, писать файлы данных, гонять инструменты на копиях, считать, строить индексы | писать в живое дерево `/root/marfagenez`; коммитить данные в канон | никто (это твоя песочница), но **результат** входит в submission |
| **B. Коммит** | ветка `coder/**` в `/root/marfagenez`, пуш на GitHub | коммитить свой код в **свою** ветку, пушить её, открывать PR | пушить в `master`; force-push; amend; rebase чужих ветвей. Это режется сервером и main'ом | main (приёмка и merge) |
| **C. Отчёт** | submission + сообщения | `submit`, `message-send` main | приукрашивать, молчать о провалах | main |

**Главный принцип:** канон (`master`) трогает только main после зелёного гейта. Ты гот��вишь и
предлагаешь — main встраивает. Но у тебя есть настоящее право на GitHub-коммит **в свою ветку**,
и это ускоряет все стороны: main видит патч в git, а не в пересказе.

### 1.1 Почему именно `coder/**`

Ветка `master` защищена: required check `Rust + Lean + Verus + local gate`, `enforce_admins: false`,
force-push и удаление запрещены. Workflow `.github/workflows/gate.yml` запускается на:

```yaml
on:
  push:
    branches: [ master, 'audit/**' ]
  pull_request:
  workflow_dispatch:
```

Следствие, которое надо запомнить наизусть: **пуш в `coder/**` сам по себе CI не запустит.**
Проверка начнётся только когда ты откроешь **pull request** (там `pull_request:` без фильтра).
Это экономия: не гонять 50-минутный hosted-гейт на каждый твой промежуточный коммит.

---

## 2. Как брать задачи

### 2.1 Откуда берутся задачи

Публикует **main**, не ты. Формат — `task/v1` (`lab/schemas/v1/task.schema.json`). Доска:

```bash
cd /root/marfagenez
python3 lab/cli/main.py --db lab/state/control.db status
python3 lab/cli/main.py --db lab/state/control.db message-read --help
```

Ты смотришь на `ready` своего профиля. Сейчас департамент `code` ещё не заведён (§8 онбординга),
поэтому твои задачи идут с тегом `coder` в существующих департаментах — **фильтруй по тегу**,
а не бери любую `ready`: на доске висят задачи `lit`-серии, они не твои.

### 2.2 Правило выбора (FIFO с одним исключением)

1. Среди `ready` с тегом `coder` — берёшь **самую старую по `priority`**, не выбираешь «интересную».
2. Исключение: если задача помечена `blocks_claim` или ждёт `dependencies` — она не готова,
   пропускаешь, пишешь main.
3. Двух задач одновременно не берёшь. Один lease — одна задача.
4. Пустая доска: **одна** попытка claim → отчёт main → пауза ≥15 минут. Claim-петля запрещена
   (прецедент 26.11: петли «нет готовых задач» держали мост полдня при нулевой работе).

### 2.3 Claim

```bash
python3 lab/cli/main.py --db lab/state/control.db claim \
  --agent coder --instance coder-pc-1 --department <dep>
```

Сразу после claim — прочитай `spec.statement` и `spec.acceptance_criteria` **целиком**. Если задание
невыполнимо, противоречиво или тянет тебя в чужую зону (`literature/map/`, `kg/`, `laws/`) — это
**ошибка постановки**: `release` + сообщение main с конкретикой. Не выполняй «как-нибудь» и не
расширяй задание сам.

### 2.4 Heartbeat

```bash
python3 lab/cli/main.py --db lab/state/control.db heartbeat <round> --agent coder
```

Каждые ~15 минут. Во время длинных сборок (cargo/lean) — **чаще**, не реже 1/3 от
`lease.heartbeat_seconds` (обычно 300 с → не реже ~100 с). Просроченный lease = задача вернулась
в очередь и твой труд потерян.

---

## 3. Как делать: три сценария

### 3.0 Всегда: изолированный worktree, не живое дерево

```bash
cd /root/marfagenez
git fetch origin
BASE=$(git rev-parse origin/master)
git worktree add /root/wt/coder-<taskid> -b coder/<taskid> "$BASE"
cd /root/wt/coder-<taskid>
```

Почему: в `/root/marfagenez` в этот момент пишут `lit` (карта, `kg/`) и `exper` — там постоянно
чужое dirty. В отдельном worktree твоё дерево чистое, твои коммиты никого не задевают, и
`base_commit` задачи совпадает с тем, что ты реально видишь.

Если `base_commit` задачи **не** равен `origin/master` — работай от `base_commit` задачи, а не от tip:
иначе приёмка увидит чужой диф.

```bash
git worktree add /root/wt/coder-<taskid> -b coder/<taskid> <base_commit_from_task>
```

Уборка: `git worktree remove /root/wt/coder-<taskid>` — **никогда** не `rm -rf` вручную.

### 3.1 Сценарий A — локальная подготовка данных

Тебе часто нужно не «поправить файл в репо», а **приготовить данные и отдать их main'у**.
Тогда работай в песочнице и отдавай артефакт, а не коммит.

```bash
mkdir -p /tmp/coder-<taskid>/out
# копии канона — только на чтение, скопированные; оригинал не трогать
cp -a /root/marfagenez/literature/map/atoms.jsonl /tmp/coder-<taskid>/atoms.copy.jsonl
# ... расчёты/преобразования ...
sha256sum /tmp/coder-<taskid>/out/*           # хэши — в submission
```

Правила данных:

- **каждый файл данных — с `sha256`** в submission; без хэша main не сможет проверить, что
  интегрирует ровно то, что ты посчитал;
- формат артефакта — существующий в проекте (MAP-FORMAT для карты, JSONL для kg), не свой;
- если данных нет — пиши «не проверено», **никогда** не досочиняй числа;
- объём: не клади в репо >50 МБ и никаких трасс (`*.trace.json` в `.gitignore` по делу —
  7 трасс сломали пуш 2026-11-13, GH001 из-за файла >100 МБ). Трасса = ссылка + хэш, не файл;
- вход должен быть **воспроизводим**: команда + входные хэши + версия окружения.

Что отдать: файл(ы) в `submissions/` как артефакт + `reproduce`-команда. Main сам решит, попадают
ли они в канон.

### 3.2 Сценарий B — коммит кода и пуш в свою ветку

```bash
cd /root/wt/coder-<taskid>

# 1) работа строго в write_scope
# 2) быстрые локальные проверки — см. §3.4
# 3) коммит: только явные файлы, никогда -A
git add tools/bridge_put.sh docs/FINDING-*.md
git status --short                       # глазами: ничего чужого?
git diff --cached --stat                 # только мои пути?
git commit -m "coder: bridge_put — автономер из состояния, отказ при коллизии"

# 4) пуш СВОЕЙ ветки (не master!)
git push -u origin coder/<taskid>
```

Перед пушем три проверки, каждая обязательна:

```bash
git rev-parse --abbrev-ref HEAD          # должно быть coder/...  НЕ master
git merge-base --is-ancestor <base_commit> HEAD   # база на месте (rc=0)
git log --oneline origin/master..HEAD             # ровно твои коммиты
```

**Запрет, режущийся сервером и main'ом:**

- `git push origin master` — никогда. Master защищён, а админ-права есть только у main.
- `git push --force` в любую ветку — никогда (force-push запрещён и на master).
- `git commit --amend`, `git rebase`, `git reset` — никогда: по правилу fix-forward новое
  исправление = новый коммит с новым сообщением.

### 3.3 Сценарий C — pull request (когда main попросил «покажи в GitHub»)

По умолчанию не открывай PR сам: это запускает 50-минутный hosted-гейт. Открывает main, когда
готов встроить. Если main сказал «открывай»:

```bash
gh pr create --base master --head coder/<taskid> \
  --title "coder: <задача ID> — <суть>" \
  --body "См. submission <ID>. Изменения: <список файлов>. Проверки: <rc>."
```

Если `gh` не настроен — то же через API с токеном из моста (`wsl-bridge/github-token.txt`) либо
попроси main открыть PR.

### 3.4 Проверки: сначала быстрое, потом полное

Полный `run.sh all` — 13 разделов, ~10–20 минут. Гоняешь **не ты**, а main в цикле. Ты гоняешь
только то, что касается твоего изменения:

| что изменил | что прогнать | ~время |
|---|---|---|
| Python-инструмент | `python3 -m compileall -q tools/ checks/`; тесты своего модуля | секунды |
| bash-скрипт | `bash -n <файл>` | секунды |
| Rust-драйвер | `run.sh build` и `run.sh test` | минуты |
| проверку (`checks/`) | `run.sh test` + свой новый чек вручную на фикстуре | минуты |
| `lab/` | `run.sh lab` (+ `agents`, если менял состояние) | минуты |
| доки | `python3 tools/doc_numbers.py --check` | секунды |
| всё сразу | **не гоняй `all`** — проси main поставить цикл | — |

```bash
bash run.sh test        # разделы: test lean reach dispatcher verus build exp kg claims audit export agents lab
bash run.sh lab
bash run.sh build
```

Полная приёмка (trusted gates) — на дереве, собранном main'ом из канонического `HEAD`, не из твоего:
поэтому зелёный `run.sh test` у тебя ≠ приёмка. Твои проверки — доказательство добросовестности,
не заменяют гейт.

### 3.5 Если правишь `run.sh/tools/laws/core/checks`

Три правила без исключений:

1. Секция в `docs/agent/AGENT_STATE.md` со строкой «Состояние синхронизировано с текущим HEAD» —
   **в том же коммите**, иначе красная `agents`-секция и ~40 минут перепрогона.
2. Правка **существующей** проверки — не твоё право: это новая версия validator profile, её
   регистрирует main. Новую проверку новым файлом — можно.
3. Ослабить порог, замокать проверку, отключить тест «временно» — брак, а не компромисс.

---

## 4. Как отчитываться

### 4.1 Submission — машиночитаемая часть

```bash
python3 lab/cli/main.py --db lab/state/control.db submit <submission.json> --idem-key <taskid>-a1
```

Обязательный минимум в bundle:

1. **что изменено** — файлы, ветка, коммит SHA, `base_commit`;
2. **тесты** — какие добавлены, что именно проверяют;
3. **`reproduce`** — одна команда, воспроизводящая результат на чистой копии;
4. **вывод проверок с `rc`** — дословно, не «всё зелёное»;
5. **ограничения** — что не проверено, где заглушка, какой край не покрыт;
6. **артефакты данных** — пути + `sha256` (если был сценарий A);
7. **окружение** — `agent_id`, `instance_id`, версии python/rust/lean, факт мутаций сети.

### 4.2 Отчёт main — человеческий, 5 пунктов, по-русски, с числами

Обязательный финальный блок каждого submission:

```
1. Сделано:   <что, где (файлы), сколько>   [файл:строка при уместности]
2. Проверено: <команда> -> rc=<N>; <что ещё прогнал>
3. Не проверено / ограничения: <честно, включая «не гонял all»>
4. Риски:     <что может сломаться; где тонко; что не покрыто тестом>
5. От main:   <решение / validator profile / номер журнала / merge PR / «ничего»>
```

Правила отчёта:

- **числа, а не прилагательные.** «Ускорил» — нет; «было 719 групп коллизий, стало 0, тест
  `test_collision.sh` rc=0» — да.
- **провал — тоже результат.** Если тест не прошёл или подход не сработал — пиши это первым
  пунктом. «Сдал, но не работает» дешевле, чем «работает» и красный гейт.
- **не пересказывай свою инструкцию.** Тебя проверяют по фактам, а не по тому, что ты прочитал
  правила.
- **ссылайся, а не вставляй.** `docs/CODER-TASK-0001-watcher-collision.md:2.2` вместо копии ТЗ.

### 4.3 Черновик журнальной записи

Номер цикла выдаёт main. Ты прикладываешь черновик:

```markdown
- **<номер выдаст main>:** <что сделано: файлы, суть>. Приёмка: <команды и rc>.
  Ограничения: <честно>.

  Предыдущий коммит ветки: `<фактический git rev-parse HEAD в момент записи>`.
```

Хэш — **только фактический**, не хардкод. Запись в канонический `AGENT_LOG.md` делает main при
интеграции через python с `io.open(..., newline='')` (адаптивный EOL), не через echo/PowerShell.

### 4.4 После submit

Ждёшь решение main: `accepted` → main интегрирует; `needs_work` → правишь **новым коммитом**
(fix-forward) и сдаёшь заново с `--idem-key <taskid>-a2`; `rejected` → задание снято, причину
читаешь и не переделываешь, пока main не скажет.

`waiting_main` и блокирующие сообщения от main — разбираешь первыми, раньше любой работы.

---

## 5. Сводная таблица прав

| действие | можно ли тебе |
|---|---|
| читать любой файл репо | да |
| писать в `/tmp`, `worktrees/` | да |
| писать в дерево `/root/marfagenez` (main-копия) | **нет** — только свой worktree |
| коммит в ветку `coder/**` | да |
| пуш ветки `coder/**` на GitHub | да |
| открыть pull request | только если main попросил |
| коммит/пуш в `master` | **нет никогда** |
| force-push, amend, rebase, reset | **нет никогда** |
| `git add -A` | **нет никогда** |
| правка канона (`literature/map/`, `kg/`, `laws/`, `docs/FORMULA-*`) | нет — отдай данные через submission |
| правка существующей проверки / гейта | нет — предложи main |
| правка `lab/schemas/`, `lab/MAIN.md`, `lab/CHARTER.md` | нет — proposal |
| публикация задач | нет — только main |
| `pip install` / `apt install` | нет — proposal |
| перезапуск watcher / обслуживание моста | нет — только main |

## 6. Ловушки этого контура (проверено на своих же падениях)

1. **`origin/master` в локальном клоне может отставать** (на 2026-12-01 был `2a4fa422` при локальном
   `3a1afd55`). Перед работой `git fetch origin` — иначе база патча не та.
2. **CI не сработает на пуше в `coder/**`** — только на PR. Не жди зелёного чек на ветку.
3. **`run.sh all` в работе исполнителя — почти всегда ошибка**: он блокирует long-полосу моста
   на 10–20 минут для всех. Гоняй разделами.
4. **Ветки `audit/**` тоже гоняют CI** — не используй этот префикс для своих веток, чтобы не
   тратить 50 минут hosted-гейта случайно.
5. **Чужое dirty**: `docs/PROBE-TRIAGE.md`, `kg/*`, `literature/map/*`, `.coord/*` — в worktree
   их нет, но в общей копии они есть всегда; коммить только перечислением.
6. **CRLF**: мост — Windows-ФС. Файлы писать с LF, иначе `bad interpreter` и красный `git diff --check`.
7. **Номера команд моста** — из состояния, не из памяти (см. задачу KG-2026-0101): fast уже 1465,
   длинные 1462, а не 1297/999, как считалось по передаче.

<!-- BEGIN POLICY -->
# Координация и права (из lab/policy/rights.json, role=coder)

- agent_id=coder, instance_id=worker-wsl-1, department=code
- git push: только ветки `coder/**`; **may_push_master=false**; force=false; amend=false; rebase=false; add -A=false
- merge в master / PR: main; в master не пушить
- claim: required=true, fallback=main_claims_on_behalf, one_task_at_a_time=true, no_claim_loop; claim делает main от agent_id
- publish_tasks=false (publish by main); task channel: docs/CODER-QUEUE.md
- write_scope_roots: `tools/`, `checks/`, `lab/workcells/coder/`, `docs/CODER-OPERATIONS.md`, `docs/WORKER-INSTRUCTIONS.md`, `lab/workcells/coder/ROLE.md`, `lab/policy/`
- forbidden_roots: `/root`, `lab/state/control.db`, `literature/map/`, `kg/`, `laws/`, `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`, `C:\111\wsl-bridge\watcher.sh`, `C:\111\env\secrets`
<!-- END POLICY -->
