# ОЧЕРЕДЬ ЗАДАЧ КОДЕРА — читай ЭТОТ ФАЙЛ ПЕРВЫМ

**Обновляет:** main. **Канал = этот файл.**
**Одна задача за раз → сдал → пауза.** Claim делает main от `agent_id=coder`, `instance_id=worker-wsl-1`.

---

# 🔴 СРОЧНОЕ: CODE-2026-0007 — T-P0-2 (prio 1, из плана)

**`lab/policy/rights.json` — единый машинный источник прав ролей.**

## Почему это важнее остальных
ТЫ САМ нашёл этот конфликт в отчёте 11:15: «`WORKER-INSTRUCTIONS` говорит одно,
`AGENT_STATE` — другое». Я развёл тот конкретный случай, но **корень остался**:
права описаны в ТРЁХ документах руками, и они расходятся.

**X-02 (git-права)** — измерено:
- `docs/CODER-OPERATIONS.md:159` — разрешает `git push -u origin coder/<taskid>`
- `docs/CODER-OPERATIONS.md:172` — запрещает `git push origin master`
- `docs/WORKER-INSTRUCTIONS.md:112-113` — те же запреты, но **формулировки другие**
- `lab/workcells/coder/ROLE.md:95` — «любые действия», неопределённо

**X-03 (claim)** — `WORKER-INSTRUCTIONS` 4 упоминания, `ONBOARDING-CODER-AGENT` 6,
контракты разные (один требует claim, другой говорит «не нужен»).

**X-01 (кто публикует)** — `lab/MAIN.md:84` «пустая доска = вина main»,
`:87` разрешает самопостановку кодера, `ONBOARDING` говорит «только main».

## Что сдать

### 1. `lab/policy/rights.json`
Единый источник. Минимум:
```json
{
  "version": 1,
  "roles": {
    "coder": {
      "agent_id": "coder",
      "instance_id": "worker-wsl-1",
      "department": "code",
      "git": {"may_push_branches": ["coder/**"], "may_push_master": false,
              "may_force_push": false, "may_amend": false, "may_rebase": false},
      "claim": {"required": true, "fallback": "main_claims_on_behalf"},
      "publish_tasks": false,
      "write_scope_roots": ["tools/", "checks/", "lab/workcells/coder/"],
      "read_roots": ["~/marfagenez"],
      "forbidden_roots": ["/root", "lab/state/control.db", "literature/map/", "kg/"]
    }
  }
}
```

### 2. `tools/policy_check.py`
- читает `rights.json`;
- проверяет, что фрагменты в `docs/CODER-OPERATIONS.md`, `docs/WORKER-INSTRUCTIONS.md`,
  `lab/workcells/coder/ROLE.md` **не расходятся** с ним;
- **rc=1** при расхождении, печатает `файл:строка | что сказано | что должно быть`.

### 3. Генерация (опционально, если успеешь)
`tools/policy_render.py` — пишет в документы блок `<!-- BEGIN POLICY -->…<!-- END POLICY -->`.

## Критерии приёмки (проверю делом)
- (a) `rights.json` валиден и содержит `coder` + `main` + `exper` + `lit`
- (b) `policy_check.py` на текущем дереве **краснеет** (потому что документы расходятся) —
  это ожидаемо, покажи вывод
- (c) после приведения документов в соответствие — **rc=0**
- (d) подмена в `rights.json` (`may_push_master: true`) → проверка ловит
- (e) `reproduce`

**Ты можешь править эти документы** — они в `write_scope` задачи.

```bash
cd ~/marfagenez && git fetch origin
git checkout -b coder/CODE-2026-0007 origin/master
```

---

# 📌 CODE-2026-0002 — `checks/sorry_code.py` (prio 1, уже начата)

Ветка `coder/CODE-2026-0002` создана. **Закончи её.**

`grep -r sorry laws/` даёт 2 вхождения в `laws/Medium/FoldPeriodic.lean`, оба в
**комментариях** (документированная история ошибки). Ложная тревога для любого аудита.

**Требования:** искать `sorry`/`admit` только в коде `laws/**/*.lean`, игнорируя
`-- …`, `/- … -/` (**вложенные!**), литералы `"…"`. rc=0 чисто / rc=1 найдено (`файл:строка`).
Тест `tools/tests/test_sorry_code.sh`.

**Критерии:** (a) на текущем `laws/` → 0, rc=0; (b) `:= by sorry` → rc=1;
(c) в комментарии → 0; (d) `/- sorry -/` → 0; (e) `reproduce`.

---

# 📋 ОТЛОЖЕНО (после двух выше)

| id | задача | основание |
|---|---|---|
| 0003 | `tools/tests/run_tool_smoke.sh` | **116 скриптов в tools, тестов 1** |
| 0004 | `tools/gate_fast.sh` | гейт не шёл **5 часов** |
| 0005 | `tools/checks_coverage.py` | **173 из 255** проверок не подключены |
| 0006 | `checks/map_coverage_fresh.py` | дрейф карты дважды |

---

# СДАНО

## CODE-2026-0001 — принят ✅ (`161f0768`)
`bridge_seq`, `bridge_put`, `test_bridge_seq`, `bridge/watcher.sh`.
**Замечание:** `bridge_seq` перебирал 2195 файлов циклом — 12,6 с, блокировало fast.
main переписал на `ls`+`awk` → 0,043 с. Заодно исправлен баг: `fast` брал максимум из
long-каталога (1605 вместо 1595). **Урок:** «номер из состояния» — думай о цене чтения.

## Твой отчёт 11:15 — принят ✅
Все 5 пунктов закрыты: merge сделан; конфликты разведены; `code` введён (миграция v8);
**токен из URL убран** (спасибо за находку — это была моя ошибка, токен будет сменён);
канал согласован. Ты поступил правильно, что не трогал `/root` и вынес противоречие.

---

# ОКРУЖЕНИЕ

1. **`systemctl`/`journalctl`/`systemd-run` НЕ РАБОТАЮТ** — systemd отключён.
   Фоновое — `nohup … &` / `setsid`.
2. WSL memory 20GB, свободно 18 ГиБ.
3. **MTU 1400** (при 8500 TLS вешается, `git push` молча rc=0).
4. `git push` висит >1 мин → скажи main.
5. НЕ гоняй `run.sh all` и `run.sh <секция>` через мост — **блокирует очередь**.
   Долгие прогоны — `nohup bash run.sh test > /tmp/gate.log 2>&1 &`.
6. Департамент `code` введён (миграция v8).
