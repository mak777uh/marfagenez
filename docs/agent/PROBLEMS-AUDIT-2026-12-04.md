# Аудит открытых записей `docs/PROBLEMS.md` — 04.12.2026

**Предмет:** `insurance/F-016`, HEAD `a8514e58`, ветка `vibe/problems-audit`, дерево `/root/wt/problems`.
**Метод:** для каждой записи со словом `open` в строке статуса — команда из самой записи (или
равносильная ей) и её вывод. Классификация сделана по выводу, не по прозе записи. Приборы, на
которые опираются числа, проверены их же selftest'ами с посаженным дефектом (§6).

## 1. Счёт

| что | число |
|---|---|
| записей-заголовков в файле | 101 |
| со статусом `open` (в т.ч. «частично open», «вопрос о приборе — open») | **25** |
| FIXED | **4** |
| STILL_OPEN | **21** |
| UNCLEAR | **0** |

Раскладка по разделам файла: «Открытые» — 8 (P-001, P-002, P-023, P-026…P-030); «Закрытые» — 14
(P-019, P-031…P-034, P-041…P-045, P-050, P-051, P-057, P-073, P-074); «Как добавить проблему» — 3
(P-099, P-100, P-101). То есть раздел, в котором лежит запись, о её статусе не говорит ничего.

**Канон сдвинулся во время аудита:** `insurance/F-016` ушёл `a8514e58` → `42c383d3` и прибавил
P-102, P-103 (закрыт), P-104. Статусы 25 аудированных записей при этом не менялись
(`git diff a8514e58..insurance/F-016 -- docs/PROBLEMS.md` — только добавления), поэтому таблица
ниже верна и для нового HEAD; три новые записи в аудит не входят.

## 2. Таблица

| id | класс | доказательство (одной строкой) |
|---|---|---|
| P-001 | STILL_OPEN | 152 точки `except→pass` в 83 файлах (в записи — 91 в 47); в `tools/` — 97 в 47 |
| P-002 | STILL_OPEN | 39 ветвей `origin/(agent\|audit)`; вне канона 27/24/19/17/15 коммитов |
| P-019 | FIXED | `bc53db04`: `address_space = 64 ГиБ`, `lab/validators/lean_candidate_runner.py:551` |
| P-023 | STILL_OPEN | `df -h /` → 915G avail, а `ext4.vhdx` = 67.5 ГиБ и на `C:` 17.0 ГБ |
| P-026 | STILL_OPEN | `бандлов: 11, с controls.json: 2, с GATE 4 в FINDING: 0`; в DQ7I…DQ7Q — ни у одного |
| P-027 | STILL_OPEN | `строк без каталога: 14` (в т.ч. DQ10/DQ12/DQ13/DQ14); MSG-* нет в БД: 76 из 145 |
| P-028 | STILL_OPEN | `results/experiments/` = 4106…4111,4115; `EXP-2026-4101` нет; `summary.json` у 3 |
| P-029 | FIXED | `git ls-tree HEAD …/DQ7O` → 23 файла; отчёт: `в git: 11, вне git: 0` |
| P-030 | FIXED | `REGISTRY.md:47` «поправка… верна для 9 строк из 23» + легенда 14 строк «артефакта нет» |
| P-031 | STILL_OPEN | `настоящим вызовом: 0 / только --selftest: 3 / исключено: 0` |
| P-032 | FIXED | `instruction_lint` rc=0, «ЗЕЛЕНО по гейту: чужих правил в карточках рабочих нет» |
| P-033 | STILL_OPEN | файл на месте, 24/24 теоремы те же, импортов 0; `reach` зелёный записью `OUT_OF_SCOPE` |
| P-034 | STILL_OPEN | `18 дефектов из 18 записанных в долге` (= `DEBT_LIMIT`), `--strict` rc=1 |
| P-041 | STILL_OPEN | `task_schema_contract` на живой БД: rc=1, `долг 34 > DEBT_LIMIT 26` |
| P-042 | STILL_OPEN | 84 документа `task/v1`, не проходят схему 44, по содержанию — 32 (в записи 32 из 73) |
| P-043 | STILL_OPEN | `PROTOCOL.md:205` «**59** разных python-проверок»; в `run.sh` — 104 |
| P-045 | STILL_OPEN | `ext4.vhdx` = 72 522 661 888 B при 42G занято; `disk_guard` размер vhdx не меряет |
| P-050 | STILL_OPEN | `CapScale.lean` «ГЛАВНЫЙ», «СКЕЙЛИНГ-ТЕОРЕМА»; `TailLaw.lean` «разброс ≤ 0.3%» |
| P-051 | STILL_OPEN | чистое дерево: `PREFLIGHT_RED: провалились: doc_numbers prose_numbers` |
| P-057 | STILL_OPEN | `lab/lean_formula_index.py --dry-run` → rc=2, 10 имён `Medium.*` |
| P-073 | STILL_OPEN | 99 записей, ключ `declaration`; `TailCapComposition`/`Dq7Chain`/`SafePressure` — 0; прибора нет |
| P-074 | STILL_OPEN | `/root/wt/lit 459b0677 [master]`; `master` впереди канона на 167 |
| P-099 | STILL_OPEN | `findings: 376 со сметой: 1` |
| P-100 | STILL_OPEN | 138 модулей: `EXP-/D-Q7` 19, `I-NNN` 4, `C-NNN` 1; проверки нет |
| P-101 | STILL_OPEN | sha `768733cd…`; O2 `3.44e-07 ≤1e-9` FAIL, O4 `−1.80e-03 ≤1e-6` FAIL, `outcome = failed` |

## 3. STILL_OPEN: точные команды и вывод

### P-001 — 91 `except → pass` в 47 файлах
```
$ python3 /tmp/p001c.py /root/wt/problems | head -1
ТОЧЕК: 152 ФАЙЛОВ: 83
$ ... по областям: tools/ точек 97 файлов 47 | checks/ 26/18 | lab/ 14/7
```
Долг вырос, а не уменьшился: число точек 91 → 152, файлов 47 → 83. В `tools/` точек 97 при тех же
47 файлах, то есть плотность выросла.

### P-002 — удалённые ветви с невлитыми коммитами
```
$ git branch -r | grep -cE "origin/(agent|audit)/"
39
$ git rev-list --count insurance/F-016..origin/agent/life-hot-loop-allocation-2026-11-28   # и т.д.
27  24 (trace-config-provenance)  19 (experiment-result-identity)  17 (audit/audit-merge)  15 (lab-queue-expiry)
```
Ветви не удалены и не разобраны; 12 из 39 несут коммиты вне канона (в записи — «10+»).

### P-023 — `df` в WSL врёт
```
$ df -h /            # внутри WSL
/dev/sdc  1007G  42G  915G  5% /
$ find /mnt/c/Users/Admin/AppData/Local -name "*.vhdx" -printf "%s\n"
72522661888          # 67.5 ГиБ
$ python3 tools/disk_guard.py   →   C: свободно 17.0 ГБ
```
Ложь на месте: 915 «свободных» гигабайт против 17.0 ГБ на хосте. Правило при этом инструментовано:
`tools/disk_guard.py:191` печатает «реальный индикатор; df в WSL врёт — P-023». Запись можно
закрыть переводом в `wontfix` (данные не чинятся), но как «open» она бессмертна.

### P-026 — девять бандлов DQ7 без контролей
```
$ python3 tools/controls_extract.py --report
бандлов: 11, с controls.json: 2, с GATE 4 в FINDING: 0
$ for d in lab/workcells/experiments/results/DQ7*; do [ -f "$d/controls.json" ] && echo "$d YES" || echo "$d no"; done
DQ7I..DQ7Q — все no; DQ7S YES; DQ7X YES
```
Ни один из девяти названных бандлов контроля не получил; два новых (`DQ7S`, `DQ7X`) — получили.

### P-027 — вердикт «in-model confirmed» без прогона и без следа в БД
```
$ python3 tools/reg_artifact_audit.py --report
строк без каталога: 14 -> DQ7, DQ8, DQ10, DQ12, DQ13, DQ14, DQ7B, DQ7C, DQ7D, DQ7E, DQ7F, DQ7G, DQ7H, DQ8B
ссылок MSG-* в реестре: 145, из них отсутствуют в control.db: 76
$ python3 tools/reg_artifact_audit.py --check  → rc=0 («легенда реестра совпадает с деревом»)
```
Четыре строки по-прежнему без каталога. `--check` зелёный: легенда честно описывает отсутствие, то
есть прибор фиксирует долг, а не закрывает его.

### P-028 — FINDING-457 без машинного `summary.json`
```
$ ls results/experiments
EXP-2026-4106 4107 4108 4109 4110 4111 4115
$ ls results/experiments/EXP-2026-4101
ls: cannot access ...: No such file or directory
$ ... с analysis/summary.json: 3 -> EXP-2026-4106, EXP-2026-4107, EXP-2026-4109
```
`EXP-2026-4101` так и нет; прогонов стало 7, машинный след у 3.

### P-031 — принятые инструменты вне гейта
```
$ python3 checks/accepted_tools_wired.py
принятых инструментов (git, последние коммиты): 3
  подключено настоящим вызовом: 0
  подключено только --selftest: 3
РАСХОЖДЕНИЙ: 0 ... rc=0
```
Гейт зелёный, но настоящих вердиктов по-прежнему **ноль**: все три — `--selftest`. Остаток записи
(нужен `lab/state/lean-index`, нужны `controls.json`) не снят.

### P-033 — `laws/ShockShape.integration.lean`
```
$ grep -c "^theorem\|^lemma" laws/ShockShape.integration.lean laws/Medium/ShockShape.lean
laws/ShockShape.integration.lean:24
laws/Medium/ShockShape.lean:24
$ diff <(grep -oE "^(theorem|lemma) [A-Za-z0-9_]+" ...integration.lean) <(...Medium/ShockShape.lean)   # пусто
$ grep -rn "ShockShape.integration" laws/*.lean laws/Medium/*.lean laws/lakefile.toml | wc -l
0
$ python3 checks/reach.py  → OK ... rc=0 (решение «ShockShape.integration», владелец formalizer)
```
Дубликат 24/24 на месте, не импортируется никем; `reach` зелёный, потому что запись `OUT_OF_SCOPE`
существует с `88b1275d` (02.12) — то есть ещё до записи. Записи решения владельца
(`grep -rn "ShockShape.integration" docs/`) нет: только аудиты, ни одного «оставляем/удаляем».

### P-034 — FINDING без артефакта
```
$ python3 checks/finding_artifacts.py | tail -1
FINDING_ARTIFACTS_WARN: 18 дефектов из 18 записанных в долге — унаследованный долг, не отказ (строгий режим: --strict)
$ python3 checks/finding_artifacts.py --strict  → rc=1
FINDING_ARTIFACTS_RED: 18 находок ссылаются на прогон без машинного следа и без 'artifact: none — причина'
```
Было 22, стало 18, граница `DEBT_LIMIT = 18` — гейт зелёный ровно на границе. Долг не закрыт.

### P-041 — обязательные поля дизайна experiments
```
$ python3 checks/task_schema_contract.py --db /tmp/control-ro.db   (копия живой БД)
== 3. Дефекты контракта (долг P-036) ==
  дефектов контракта: 34, граница DEBT_LIMIT=26
ИТОГ: rc=1 — рост долга: 34 > DEBT_LIMIT 26 (это новый дефект)
TASK_SCHEMA_RED
$ bash run.sh taskschema    # в дереве без БД
      замер пуст: нет ни одной mode=experiment версии — проверять нечего
ВСЁ ЗЕЛЁНОЕ   (rc=0)
```
**Гейт красный** там, где состояние есть, и зелёный в чистом клоне («замер пуст»). Долг вырос
26 → 34 при неизменной границе 26.

### P-042 — опубликованный `task/v1` не проходит собственную схему
```
$ python3 /tmp/p042e.py /tmp/control-ro.db
документов task/v1: 84 | не проходят схему: 44
  по полю: task_version_sha256 44, spec 22, base_commit 18, validators 18, dependencies 18,
           budget 18, network_profile 18, <root> 6, write_scope 2, lease 2
$ python3 /tmp/p042f.py       # без артефакта колонки task_version_sha256
документов task/v1: 84 | не проходят схему: 44 | из них по содержанию: 32
```
Содержательных нарушений 32 — ровно столько же, сколько в записи (32 из 73): класс не тронут, корпус
вырос. Сам чекер это не меряет и не собирается: `checks/task_schema_contract.py:88` —
«валидность полного документа task/v1 в БД (32 из 73 не проходят…) — это P-037», а `P-037` в этом
файле про «ревью не записано ни для одного решения». Прибор слеп, ссылка ведёт не туда.

### P-043 — PROTOCOL §12: 59 против 104
```
$ sed -n 205p PROTOCOL.md
Гейт запускает **59** разных python-проверок `checks/*.py` плюс JS/SH, Rust и Lean. ...
$ grep -oE 'checks/[a-z_0-9]+\.py' run.sh | sort -u | wc -l
104
$ python3 checks/doc_numbers.py  → rc=1, РАСХОЖДЕНИЙ: 1 (но про NOT-CLAIMED.md:128: 375 vs 376)
```
Расхождение 59 → 104 выросло (в записи было 98), и `doc_numbers` его по-прежнему не видит: его
единственное расхождение — другое (см. P-051).

### P-045 — диск WSL раздут, `disk_guard` этого не видит
```
$ find /mnt/c/Users/Admin/AppData/Local/wsl -name "*.vhdx" -printf "%s\n"
72522661888     # 72.5 ГБ файла при 42G занято внутри → ~27 ГБ «в никуда»
$ python3 tools/disk_guard.py
  нечего чистить
  C: свободно 17.0 ГБ
$ grep -n "vhdx" tools/disk_guard.py    # пусто
```
Половина записи (сжать диск) требует прав администратора, вторая половина (мерить размер vhdx в
коде) не сделана: инструмент по-прежнему молчит о раздутости.

### P-050 — надписи в `laws/Medium/*.lean` обещают больше доказанного
```
$ sed -n "33,39p;46,49p" laws/Medium/CapScale.lean
/-- ГЛАВНЫЙ (D-Q7m): ...
/-- СКЕЙЛИНГ-ТЕОРЕМА: закон с CAP-структурой = квадратичный закон хвоста ...
$ sed -n "52,56p;84,89p" laws/Medium/TailLaw.lean
Ядро опровержения «экспоненциального распада» ...   |   разброс ≤ 0.3%
```
Надписи не тронуты: «СКЕЙЛИНГ-ТЕОРЕМА», «ГЛАВНЫЙ», «Ядро опровержения», «≤ 0.3 %» (измерено
0.366 %). Владелец — formalizer, правка не сделана.

### P-051 — «зелёный preflight» не воспроизводится из коммита
```
$ git worktree add /root/wt/pf-audit HEAD && cd /root/wt/pf-audit && bash run.sh preflight
  [preflight instruction_consistency: 2с, rc=0]
  [preflight fnv_parity: 52с, rc=0]
  [preflight doc_numbers: 4с, rc=1]   PREFLIGHT_FAIL doc_numbers (rc=1)
  [preflight prose_numbers: 3с, rc=1] PREFLIGHT_FAIL prose_numbers (rc=1)
  [preflight reg_artifact_audit: 1с, rc=0]
  [preflight review_integrity: 1с, rc=3]  PREFLIGHT_SKIP review_integrity (нет состояния)
PREFLIGHT_RED: провалились: doc_numbers prose_numbers
```
**Ответ изменился.** Четыре проверки, названные в записи, больше не красные: `fnv_parity` собирает и
сверяет сторону сама (52 с, rc=0), `instruction_consistency` зелёная, `reg_artifact_audit` зелёная,
`review_integrity` переведена в `SKIP с причиной` — то есть вариант (а)/(в) из записи частично
реализован. Но чистый клон всё равно не зелёный, и причина новая: `doc_numbers` и `prose_numbers`
краснеют на живых числах (`NOT-CLAIMED.md:128`, `LEAN-RESEARCH.md:52,57`: «375 FINDING» при 376).
Запись остаётся открытой, но её диагноз надо переписать.

### P-057 — индекс Lean-деклараций не собирается
```
$ python3 lab/lean_formula_index.py --dry-run ; echo rc=$?
rc=2
lean_formula_index: duplicate source declaration names: Medium.bm_g_deriv, Medium.bm_psi_deriv,
Medium.bm_spectrum, Medium.bm_spectrum_core, Medium.const_of_deriv_zero, Medium.hyp_zero,
Medium.lin_zero, Medium.master_exp_sol, Medium.osc_charac, Medium.osc_zero_of_zero_init
```
Те же десять имён, rc=2. Всё, что читает индекс (`checks/lean_graph.py` и соседи), слепо.

### P-073 — «связи с формулами» проверяются не тем ключом
```
$ python3 /tmp/p.py    # ключ declaration, 99 записей
keys: ['assumptions','declaration','formula_id','lab_implication','relation','review_note','review_status']
TailCapComposition: 0 записей | Dq7Chain: 0 | SafePressure: 0
$ grep -rln "lean-formula-links" checks/   # только потребители; проверки покрытия нет
```
Измерение воспроизводится (99 записей, у трёх модулей связей ноль), прибора нет — и по записи он
не заводится намеренно. Остаётся вопрос о приборе, то есть запись честно `open`/`wontfix`.

### P-074 — `lit` коммитит в `master`
```
$ git worktree list | grep wt/lit
/root/wt/lit        459b0677 [master]
$ git rev-list --count insurance/F-016..master   → 167
$ git rev-list --count master..insurance/F-016   → 111
```
Ровно как в записи (167 вперёд). Расхождение не растёт, но и не решено.

### P-099 — результат без цены
```
$ ... regex CPU-ч|смета|стоимость прогона по docs/FINDING-*.md
findings: 376 со сметой: 1
```
Одна находка со сметой на 376 — то же состояние, что в записи (375/1).

### P-100 — модуль не говорит, какое измерение кодирует
```
$ ... обход laws/**/*.lean (138 модулей)
EXP-\d{4}-\d+|D-Q7 : 19 | I-\d{3} : 4 | C-\d{3} : 1
$ grep -rln "provenance:" checks/ tools/   → tools/claim_inventory.py (другой класс)
```
Числа те же, что в записи (19/4/1); проверки, требующей блок `provenance:`, нет.

### P-101 — допуск контроля ниже пола решателя
```
$ sha256sum lab/workcells/experiments/results/DQ7X/controls.json
768733cdd43c17ca2b846aef5c597db3b356f38dd22bf64b33451d92d557b5b0
$ grep -nE "3.44e-7|1.80e-3|≤1e-9|≤1e-6" docs/FINDING-EXP-2026-4115.md
42: | O2 sham max (gb=0.8) | rel_diff(N128,N64) = 3.44e-07 | ≤1e-9 | **FAIL** |
45: | O4 specific lscale=2.0 | rel_dev = −1.80e-03 | ≤1e-6 | **FAIL** |
$ grep -rlnE "пол инструмента|tool_floor" checks/ tools/ lab/validators   # пусто
```
Дефект записи на месте, правила «пол инструмента» нет ни в одном чекере: класс допусков не
удерживается ничем.

## 4. Ранжирование STILL_OPEN

### Гейт красный
1. **P-041** — раздел `taskschema` красный на живой БД (34 > 26), при этом в чистом клоне зелёный с
   «замер пуст». Блокирует зелёный гейт у владельца и маскируется в CI.
2. **P-051** — `preflight` в чистом дереве красный (`doc_numbers`, `prose_numbers`). Блокирует
   воспроизводимость главной проверки проекта; причина с 02.12 сменилась.

### Обманывает читателя / прибор слеп
3. **P-042** — 32 из 84 опубликованных `task/v1` не проходят собственную схему, и чекер это не
   меряет, отсылая к `P-037`, которая про другое.
4. **P-027** — четыре строки реестра читаются как подтверждённый результат без прогона; MSG-ссылок
   нет в БД 76 из 145.
5. **P-026** — девять бандлов DQ7 без контролей: «работает» и «не проверяли» неразличимы.
6. **P-034** — 18 находок без машинного следа, `--strict` rc=1; гейт зелёный на самой границе.
7. **P-043** — PROTOCOL обещает 59 проверок при 104; прибор этого не видит.
8. **P-050** — надписи в `laws/` называют раскрытие скобок «теоремой».
9. **P-057** — индекс не собирается, зависящие от него проверки слепые.
10. **P-101** — допуск контроля ниже пола решателя; правила нет.
11. **P-100** — 114 из 138 модулей не говорят, какое измерение кодируют.
12. **P-099** — 1 находка из 376 несёт цену.
13. **P-031** — настоящих вердиктов у принятых инструментов ноль (все `--selftest`).
14. **P-074** — `lit` коммитит в `master`: 167 коммитов вне канона.
15. **P-028** — числа FINDING-457 только в прозе.
16. **P-001** — 152 заглушённые ошибки (было 91).
17. **P-002** — 39 унаследованных ветвей, 12 с коммитами вне канона.
18. **P-045** — диск раздут на ~27 ГБ, `disk_guard` об этом молчит.

### Косметика
19. **P-073** — прибор не заводится намеренно, число воспроизводится; честнее `wontfix`.
20. **P-023** — `df` в WSL будет врать всегда; правило записано и инструментовано.
21. **P-033** — дубликат в `laws/` не собирается; нужен только один абзац решения владельца.

## 5. Где текст задачи разошёлся с реальностью

- **«около двадцати девяти»** — фактически **25**. Арифметика: 25 строк статуса со словом `open`;
  ещё 9 записей (P-024, P-025, P-035…P-040, P-080) строки статуса не имеют вовсе, их я не
  классифицировал.
- **«некоторые закрыты позже, а шапка не обновлена»** — верно лишь отчасти: 14 записей со статусом
  `open` лежат в разделе «Закрытые», 3 — в «Как добавить проблему», и только 8 — в «Открытые».
  Сами заголовки разделов тоже врут.
- **`P-019` существует дважды** (L91 «Tempfile финализации» — fixed; L243 «RLIMIT_AS» — open):
  один id на две разные проблемы, ссылаться на `P-019` нельзя.
- **`P-037`** в файле — «Ревью не записано ни для одного принятого решения», а `checks/
  task_schema_contract.py:88` ссылается на «P-037» как на класс «документы `task/v1` не проходят
  схему». Ссылка ведёт не туда (вероятно, имелся в виду P-042).
- **`doc_numbers` на HEAD красный** не из-за записи из PROBLEMS.md, а из-за `NOT-CLAIMED.md:128`
  (375 FINDING против 376 в дереве). Это чужой долг, который делает красным чистый `preflight`
  (см. P-051).

## 6. Двусторонняя проверка: приборы и мои собственные замеры

Приборы, на которых стоят выводы (все — с посаженным дефектом в selftest'ах, все зелёные на HEAD):
```
$ python3 checks/accepted_tools_wired.py --selftest   rc=0  1с
  ok   исключение без владельца -> красное
  ok   вызов заменён комментарием -> красное
$ python3 checks/finding_artifacts.py --selftest      rc=0  0с
  OK   рост долга сверх DEBT_LIMIT → rc=1 без --strict
$ python3 checks/reach.py --selftest                  rc=0  1с
  ok   мёртвая запись исключения -> rc=1
$ python3 tools/reg_artifact_audit.py --selftest      rc=0  1с   selftest: 15/15
$ python3 tools/controls_extract.py --selftest        rc=0  0с   SELFTEST: 8 ok, 0 bad
$ python3 checks/task_schema_contract.py --selftest --db /tmp/control-ro.db  rc=0  2с
  SELFTEST: 32 ok, 0 bad
```

Свои ad-hoc замеры (у них нет встроенного selftest'а) я проверил вручную, туда и обратно:
```
# P-001, счётчик «except → pass»
$ python3 /tmp/p001c.py /tmp/fx            # фикстура с посаженным дефектом
ТОЧЕК: 1 ФАЙЛОВ: 1     a.py:4
$ ... дефект заменён на raise
ТОЧЕК: 0 ФАЙЛОВ: 0
$ python3 /tmp/p001c.py /root/wt/problems | head -1
ТОЧЕК: 152 ФАЙЛОВ: 83

# P-042, валидация опубликованных task/v1 по lab/schemas/v1/task.schema.json
$ python3 /tmp/p042e.py /tmp/control-ro.db
документов task/v1: 84 | не проходят схему: 44   (base_commit 18)
$ python3 /tmp/plant042.py     # посаженный дефект: копия EXP-2026-4118 v1 без base_commit
вставлено, строк: 271
$ python3 /tmp/p042e.py /tmp/planted.db
документов task/v1: 85 | не проходят схему: 45   (base_commit 19)
$ python3 /tmp/p042e.py /tmp/control-ro.db      # дефект откачен
документов task/v1: 84 | не проходят схему: 44
```

## 7. Цена в гейте (измерено, не оценено)

| что | время |
|---|---|
| полный `preflight` в чистом дереве (62 шага) | 117 с стены (00:41:58 → 00:43:55), сумма шагов 115 с |
| в нём `fnv_parity` | 52 с |
| в нём `doc_numbers` / `prose_numbers` | 4 с / 3 с |
| `bash run.sh taskschema` | 2 с |
| `bash run.sh findingartifacts` | 1 с |
| selftest'ы приборов (6 штук, §6) | 5 с суммарно |
| мой замер P-042 (84 документа + 1 посаженный) | < 5 с |

## 8. Чего этот аудит не покрывает

- **P-002**: считал коммиты вне канона, не смотрел, что из них полезно, — «влить полезное»
  осталось непроверенным.
- **P-027**: MSG-ссылки сверены с **копией живой** `lab/state/control.db` (в git её нет), а не с
  состоянием, восстанавливаемым из коммита: в чистом дереве прибор печатает «control.db нет:
  НЕ ПРОВЕРЕНО» (это и есть P-051).
- **P-042**: сверял `payload_json` без колонок БД, поэтому 44 включает артефакт
  `task_version_sha256` (колонка). Число «по содержанию» — 32; какое из них «правильное», решает
  владелец схемы.
- **P-026**: проверял наличие `controls.json`/`GATE 4`, а не качество четырёх плеч внутри.
- **P-050**: читал надписи, не пересобирал Lean и не перемерял 0.366 %.
- **P-045**: не пытался сжимать vhdx (нужны права администратора и остановка WSL).
- **P-023**: не проверял, следует ли кто-нибудь записанному правилу; проверял только, что индикатор
  врёт.
- **P-051**: мерил чистый `preflight`, но не `run.sh gate` целиком — это отдельная цена.
