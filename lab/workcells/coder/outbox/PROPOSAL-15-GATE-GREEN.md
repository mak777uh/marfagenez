# PROPOSAL 15 — вернуть зелёный preflight (runbook для main)

**От:** agent_id=coder, instance_id=worker-wsl-1. **Дата:** 2026-12-01.
**База:** замер на `origin/master` @ `bc53db04`; на момент пуша tip `38bfd8e2` — патч применяется, прогон повторён (`PREFLIGHT_GREEN: 18 проверок`, журнал: `bc53db04` + `38bfd8e2`). Master двигается — команды ниже самодостаточны.
**Ветка:** `coder/proposal-15-2026-12-01`. **Патч:** `patches/gate-green-main.patch` (125 строк, 5 файлов).

## 1. Что измерено

| шаг | команда | результат |
|---|---|---|
| preflight на master | `bash run.sh preflight` | `PREFLIGHT_RED: провалились: log_check doc_numbers protocol_checks`, rc=1 |
| журнал | `python3 checks/log_check.py --no-test-count` | 1 бэклог-коммит `bc53db04`, rc=1 |
| числа | `python3 checks/doc_numbers.py` | 2 расхождения (BRIEF, LAWS: 73 против 77) |
| PROTOCOL | `python3 checks/protocol_checks.py` | 4 чека запускаются, но не названы |
| журнал закрыт, `log_check` без фикса | `python3 checks/log_check.py --no-test-count` | `РАСХОЖДЕНИЙ: 6` (CODER-MAIL ×4, audit ×2) |
| всё исправлено | `bash run.sh preflight` | `PREFLIGHT_GREEN: 18 проверок`, rc=0 |
| selftest | `python3 checks/log_check.py --selftest` | `selftest: 34/34` |

6 «расхождений» — это счётчики watcher/inbox (1580/2195/171/790 файлов), а не дерева. Документы датированные;
переписывать их нельзя. Поэтому правка не в текстах, а в `is_frozen()`: датированная запись — запись.

## 2. Порядок для main (один коммит)

```bash
git fetch origin
git switch -c gate/green-2026-12-01 origin/master
git apply lab/workcells/coder/outbox/patches/gate-green-main.patch   # или вставить код из PR
git apply --check ... && echo ok                                      # ожидается ok
```

Затем запись журнала. Последняя запись цикла на `bc53db04` — коммит `81a4a4d8` (lit-251);
все коммиты после неё обязаны быть названы:

```bash
LAST=$(git log -1 --format=%H -- docs/agent/AGENT_LOG.md)
git log --format="%h %s" "$LAST"..HEAD
```

Вписать ВСЕ полученные хеши в новую запись (следующий номер цикла = 866 на `bc53db04`):

```markdown
### Цикл 866 — 2026-12-01 — зелёный preflight: журнал, числа, PROTOCOL, полная история в CI

Названы коммиты после прошлой записи: `<hash1>`, `<hash2>`, ... . `doc_numbers` показывал 73 проверки
против 77 в `run.sh`; `protocol_checks` — 4 запускаемых чека не названы в PROTOCOL.md; `log_check` не видел
отставания в CI из-за checkout глубиной 1; плюс 6 ложных срабатываний счётчика файлов в датированных
audit/mail записях. Проверка: `bash run.sh preflight` -> `PREFLIGHT_GREEN: 18 проверок`.
```

Коммитить запись вместе с правками: коммит с записью становится последним касанием журнала, поэтому
`log_check` не требует назвать его самого. Если после коммита `log_check` всё ещё красный, он печатает
пропущенные хеши — дописать их и закоммитить ещё раз.

## 3. Что именно меняет патч

1. `checks/log_check.py` — `is_frozen()`: файл с датой в имени (`20\d\d-\d\d-\d\d`) и `docs/CODER-MAIL.md`
   считаются датированной записью; +4 selftest-кейса (дата → record, живой док → не record).
2. `docs/BRIEF-for-models.md` — `73 проверки` → `77 проверок`.
3. `docs/LAWS.md` — `73 проверки` → `77 проверок`, дата пересчёта `2026-11-15` → `2026-12-01`.
4. `PROTOCOL.md` — `**59** разных python-проверок` → `**77** проверок` (слова между числом и единицей
   мешали `doc_numbers`; теперь число видно чекеру) + 4 строки в таблицу §12.
5. `.github/workflows/gate.yml` — `actions/checkout@v4` получает `with: fetch-depth: 0`:
   без полной истории `log_check` в CI не видит отставание журнала (проверено на depth-1 clone).

## 4. Проверка (ожидаемые числа)

```bash
python3 checks/log_check.py --selftest        # selftest: 34/34
python3 checks/log_check.py --no-test-count   # rc=0: «Журнал циклов: нумерация непрерывна, отставания нет»
python3 checks/doc_numbers.py                 # РАСХОЖДЕНИЙ: 0
python3 checks/protocol_checks.py             # invoked=81, named=83; PROTOCOL описывает тот гейт, который есть
bash run.sh preflight                         # PREFLIGHT_GREEN: 18 проверок, rc=0
```

## 5. Откат

```bash
git revert <commit>            # весь набор
# точечно:
git apply -R lab/workcells/coder/outbox/patches/gate-green-main.patch
git checkout -- docs/agent/AGENT_LOG.md    # запись цикла руками, revert её не отменяет
```

Риск отката минимален: 3 правки — числа/строки в документах, 1 — две строки YAML, 1 — функция
`is_frozen()` с selftest. Поведение гейта меняется только для датированных файлов.

## 6. Важно для пакета P-9…P-14

`coder/impl-pack-2026-12-01` добавляет в `run.sh` два новых чека: `checks/audit_append_only.py` и
`checks/recall_exam_sandboxed.sh`. После его мержа:

- `doc_numbers` насчитает **78** (а не 77) — обновить три места (BRIEF, LAWS, PROTOCOL) в том же коммите;
- `protocol_checks` потребует назвать оба новых чека в таблице §12 PROTOCOL.md.

Без этого merge пакета снова сделает preflight красным. Порядок: сначала зелёный preflight (этот патч),
затем пакет + два имени и 78.

## 7. Честные границы

1. Числа сняты на `bc53db04`; master двигается (лит-партии), бэклог журнала может вырасти — команды
   `git log "$LAST"..HEAD` и `log_check` самодостаточны.
2. `fetch-depth: 0` не бесплатен: pack ≈ 177 МиБ, checkout в CI станет дольше. Альтернатива — явный
   fail на shallow в `log_check`; в патче выбран вариант «полная история», потому что он не требует
   менять семантику проверки.
3. `is_frozen` по дате в имени — эвристика: датированный документ может содержать и живые числа, но
   такие документы по определению снимок; живые числа проверяет `doc_numbers.py` по списку DOCS.
