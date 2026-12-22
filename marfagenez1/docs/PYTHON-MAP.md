# КАРТА PYTHON-ЗАВИСИМОСТЕЙ

Измерено 2026-12-02 на `/root/marfagenez` (HEAD `735c6f94` + незакоммиченные файлы).
Все числа получены командами из §0. Python-код не изменён: только чтение, `git ls-files`, `git log`, `grep`.

Объект карты: **663 .py файла** = 658 закоммиченных (`git ls-files "*.py"`) + 5 неотслеживаемых
(`checks/lint_runner.py`, `gap16cw.py`, `gap16cx.py`, `lab/workcells/experiments/results/DQ7O/atlas_run.py`,
`lab/workcells/experiments/results/DQ7O/h03125_run.py`). Классификация по роли — для всех `.py` в
`checks/` (268) и `tools/` (169) = **437 файлов**.

---

## 0. Как измерено (воспроизводимо)

| что | команда |
|---|---|
| список файлов | `git ls-files "*.py"` + `git ls-files --others --exclude-standard "*.py"` |
| строки/байты | для каждого файла `bytes=len(open(f,"rb").read())`, `lines=count("\n")+1` |
| живое дерево | `find . -name "*.py" -not -path "*/.git/*" -not -path "*/__pycache__/*"` → **1239** |
| churn | `git log --since=3.months --format=%h -- <file> \| wc -l` (по каждому файлу) |
| вызовы | `grep -oE "python3 [A-Za-z0-9_./-]+\.py" run.sh`, затем разбор всех `*.sh` |
| роль | первые 20 строк + импорты (`numpy\|scipy\|sympy\|pandas`), `re.compile`, `subprocess`, `git`, docstring-маски |

Почему 1239 ≠ 663: `git ls-files --others --ignored --exclude-standard "*.py"` = **575** игнорируемых:
564 в `.dsh-switchman/` (`.gitignore:43`) и 11 одноразовых в корне (`/wire_*`, `/fix_*`, `/verify_*`,
`.gitignore:57-66`). В корне репозитория **0 отслеживаемых** `.py` (`git ls-files | grep -cE "^[^/]+\.py$"` = 0).

---

## 1. Сводка по каталогам

| каталог | файлов | строк | байт |
|---|---:|---:|---:|
| `checks/` | 268 | 56 726 | 2 323 937 |
| `tools/` | 169 | 32 536 | 1 585 636 |
| `lab/` | 47 | 14 288 | 719 649 |
| `results/` | 15 | 6 740 | 336 003 |
| `pipelines/` | 12 | 5 970 | 301 857 |
| `scratch/` | 87 | 3 241 | 270 051 |
| `kg/` | 7 | 2 470 | 114 492 |
| `literature/` | 15 | 2 022 | 74 844 |
| `.dsh-switchman/` | 30 | 1 402 | 53 832 |
| `docs/` (`docs/prereg/_generate.py`) | 1 | 805 | 58 532 |
| корень (только untracked) | 2 | 608 | 72 763 |
| `probes/` | 10 | 347 | 14 478 |
| **ИТОГО** | **663** | **127 155** | **5 926 074** |

Вне `checks/`+`tools/` роль не присваивалась (не входило в задачу). Наблюдения:
* `pipelines/4106,4107` ≡ `results/experiments/EXP-2026-4106,4107` — **побайтовые копии** (§5);
* `literature/verify/*.py` (15), `lab/workcells/experiments/results/DQ7*/*.py`, `kg/eval/*.py` — по docstring
  это свидетельства конкретных прогонов;
* `scratch/` (87), `probes/` (10), `.dsh-switchman/` (30), `pipelines/` (12), `results/` (15) — **0 коммитов на
  изменение** за всё время (`git log --diff-filter=M` = 0), т.е. созданы целиком и больше не менялись.

---

## 2. Классификация ПО РОЛИ (checks/ + tools/, 437 файлов)

Критерии, применённые к каждому файлу:

* **ОРАКУЛ** — независимая численная реализация (`math`/`numpy`), проверяющая то, что модель считает отдельно;
  либо воспроизведение таблицы Lean на числах (`budget_model.py`, `corrected_model.py`, `room_model.py`).
* **СВИДЕТЕЛЬСТВО** — эксперимент/проба, породившая находку: имена `expNN_*`, `exp_*`, `barkley_*`, `probe_*`,
  `field_*`, `front_*`, `kappa_*`, `fold_width.py`, `transition3.py`; в `tools/` — docstring «`F-0NN`: … на числах».
* **ЛИНТ/ГЕНЕРАТОР** — проверка текста/чисел документов: `re.compile` + проверки строк, `finding_lint`,
  `doc_numbers`, `paper_*`, `statement_lint`, `units_typed`, `readme_regen`, `live_numbers`.
* **ИНФРАСТРУКТУРА** — контракты/схемы/версии/git-привязка: `checks/result.py`, `checks/contract.py`,
  `hash_version.py`, `literature_contract.py`, приём в KG/карту (`kg_inbox`, `map_ingest`, `ingest_safe`).
* **КЛЕЙ/ОРКЕСТРАЦИЯ** — `coord`, `inbox*`, `dispatcher`: `tools/coord.py`, `tools/probe_bridge.py`,
  `tools/win_bridge.py`. `checks/dispatcher.py` в дереве, но отнесён к ИНФРА — это диагностика `run.sh`,
  а не диспетчер; `inbox`-семейство — тоже ИНФРА (файловая почта с контрактами).
* **ГОРЯЧЕЕ ВЫЧИСЛЕНИЕ** — эмбеддинги/поиск: `build_embeddings.py`, `semantic_search.py`; плюс 4 файла
  внешних API/сети (`budget`, `dip`, `ask_owner`, `doctor`) — не «тяжёлые», а внешние; отмечено в §8.

### 2.1 Вызовы сверху вниз

| откуда | сколько | состав |
|---|---:|---|
| `run.sh`, буквальный `python3 <path>.py` | **119** уникальных путей: 82 `checks/`, 35 `tools/`, 2 `kg/` | ИНФРА 72, ЛИНТ 28, СВИДЕТ 14, ОРАКУЛ 3 |
| из них `preflight_check` (в `run.sh` 32 вызова) | 30 уникальных `.py` + 2 через `python3 -c` (`strict_front`, `front_quota`) | ИНФРА 21, ЛИНТ 9 |
| другие `.sh` | 7 | `test_statement_finding_lint.sh`→2, `recall_exam_sandboxed.sh`, `test_sorry_code.sh`, `stub_links.sh`, `dq5_run.sh`, `dq6_run.sh` |
| `tools/bridge/watcher.sh` | **0** | watcher исполняет только `cmd/*.sh` (`bash "$f"`, стр. 64) — Python напрямую не запускает |
| `python3 -m unittest discover -s lab/tests` | — | 14 файлов `lab/tests/*.py` (не идут через путь файла) |
| **никто** | **318** (72.8 % из 437) | СВИДЕТ 235, ИНФРА 38, ОРАКУЛ 21, ЛИНТ 15, ГОРЯЧЕЕ 6, КЛЕЙ 3 |

«Никто» = ни один `.sh` в дереве не запускает файл буквально. Ключевые «никто», работающие иначе:
`checks/result.py` (импортируется `checks/contract.py`), `tools/coord.py` (тест `checks/coord_cutover.py`),
`tools/probe_bridge.py` / `tools/win_bridge.py` (ручной запуск агентами по `docs/PROBE-BRIDGE.md`,
`docs/AGENT-WINDOWS-BRIDGE.md`), `tools/kg_inbox.py` (регрессии `checks/kg_transaction_integrity.py`).

### 2.2 Сводка по ролям

| роль | файлов | строк | байт | Σchurn | средний churn | решение |
|---|---:|---:|---:|---:|---:|---|
| СВИДЕТЕЛЬСТВО | 251 | 51 281 | 2 210 522 | 380 | 1.51 | заморозить, read-only |
| ИНФРАСТРУКТУРА | 110 | 24 684 | 1 135 299 | 240 | 2.18 | кандидат на Rust |
| ЛИНТ/ГЕНЕРАТОР | 43 | 6 168 | 262 624 | 95 | 2.21 | код → данные |
| КЛЕЙ/ОРКЕСТРАЦИЯ | 3 | 3 509 | 164 662 | 26 | **8.67** | кандидат на Rust |
| ОРАКУЛ | 24 | 2 717 | 97 985 | 26 | 1.08 | остаётся Python навсегда |
| ГОРЯЧЕЕ ВЫЧИСЛЕНИЕ | 6 | 903 | 38 481 | 9 | 1.50 | Rust только по профилю |
| **ИТОГО** | **437** | **89 262** | **3 909 573** | **776** | 1.78 | |

`numpy|scipy|sympy|pandas` найден у **47** файлов checks+tools: 44 попали в ОРАКУЛ/СВИДЕТЕЛЬСТВО, 3 — в горячие.
`re.compile` — у **70** файлов; `subprocess` — у **194**; обращение к `git` — у **51**.

Полный реестр: §8 (437 строк, таблица по ролям) и `docs/PYTHON-MAP.tsv` (машиночитаемый).

---

## 3. Churn

`Σ` изменений `.py` за 3 месяца = **1 716**; коммитов, затронувших `.py` — **711**; окно репозитория начинается
2026-11-10, т.е. практически вся история укладывается в «3 месяца».

**Топ-20 (checks + tools):**

| # | файл | роль | churn | строк | вызывает |
|---|---|---:|---:|---:|---|
| 1 | `checks/result.py` | ИНФРА | **17** | 869 | никто (импорт из `contract.py`) |
| 2 | `checks/log_check.py` | ЛИНТ | 15 | 765 | run.sh:620 (preflight) |
| 3 | `checks/contract.py` | ИНФРА | 14 | 499 | run.sh:203 |
| 4 | `tools/coord.py` | КЛЕЙ | 11 | 1 210 | никто |
| 5 | `tools/map_ingest.py` | ИНФРА | 10 | 963 | никто |
| 6 | `checks/dispatcher.py` | ИНФРА | 9 | 239 | run.sh:570 |
| 6 | `tools/probe_bridge.py` | КЛЕЙ | 9 | 718 | никто |
| 6 | `tools/stitch_maps.py` | СВИДЕТ | 9 | 358 | никто |
| 9 | `checks/doc_numbers.py` | ЛИНТ | 8 | 470 | run.sh:621 |
| 10 | `checks/exp05_frozen.py` | СВИДЕТ | 7 | 408 | run.sh (Lane 2) |
| 10 | `tools/stitch_audit.py` | СВИДЕТ | 7 | 208 | никто |
| 12 | `checks/experiment.py` | ИНФРА | 6 | 206 | никто (шаблон; echo run.sh:499) |
| 12 | `checks/map_contract.py` | ИНФРА | 6 | 199 | run.sh:624 |
| 12 | `tools/dcritical2.py` | СВИДЕТ | 6 | 254 | никто |
| 12 | `tools/kg_reach.py` | ИНФРА | 6 | 183 | никто |
| 12 | `tools/win_bridge.py` | КЛЕЙ | 6 | 1 581 | никто |
| 17 | `checks/exp99_protocol_capacity.py` | СВИДЕТ | 5 | 855 | run.sh:180 |
| 17 | `checks/literature_contract.py` | ИНФРА | 5 | 477 | run.sh:627 |
| 17 | `checks/results_allowlist.py` | ИНФРА | 5 | 189 | run.sh:631 |
| 17 | `checks/test_kg_reach.py` | ИНФРА | 5 | 93 | run.sh:215 |

**Нуль изменений за 3 месяца:** ровно **1** файл — `tools/migration_prereg.py` (untracked, поэтому у него
`git log` = 0), плюс `gap16cw.py`/`gap16cx.py` (untracked, созданы 02.12). Среди 658 отслеживаемых — **0**:
минимум churn = 1. Второй способ посмотреть на мёртвое: `git log --diff-filter=A` против `--diff-filter=M` по
каталогам — `checks/` 283 добавления / 215 изменений, `tools/` 169 / 118, `lab/` 45 / 134, `kg/` 7 / 66,
а `scratch/`, `probes/`, `pipelines/`, `results/`, `.dsh-switchman/` — **добавлены и ни разу не изменены**
(250/0, 10/0, 12/0, 15/0, 30/0): настоящая археология.

---

## 4. Свидетельства (заморозить, read-only) — 251 файл, 51 281 строка

58 % всех строк в `checks/`+`tools/` — это разовые скрипты, породившие находки. Привязка «свидетельство → находка»:

* 380 файлов `docs/FINDING-*.md` (`find . -name "FINDING-*"` без `.dsh-switchman` = 380);
* docstring-маски: `EXP-xx:`, «`F-0NN`: …», `kappa_*`, `barkley_*`, `fold_width`, `transition*`;
* Lane1/Lane2 `run.sh` крутит **14 свидетельских** скриптов в каждом прогоне гейта.

| маска | файлов | в run.sh | комментарий |
|---|---:|---:|---|
| `checks/expNN_*`, `checks/exp_*` | 165 | 14 | «EXP-xx: …», результат ушёл в FINDING |
| `checks/{barkley,field,front,fhn,probe,feed,cap,shape,synthesis,structure,perception,rho,measure}_*` | 31 | 0 | пробы одиночных вопросов; `cap_dbg.py`, `cap_probe.py`, `peek.py` — без докстринга |
| `tools/*` с докстрингом «`F-0NN`: …» + `stitch_*`, `kappa_*`, `dq5/*`, `dq6/*` | 55 | 0 | цепочка `dq6_run_leased → dq6_analyze → dq6_make_finding` |

Спорные (churn 1, роль оспорима — отметить владельцу): `checks/transition.py`, `transition2.py`,
`transition3.py`, `viability.py`, `width.py` — одновременно numpy-оракул и свидетельство гипотезы.
Аналогично `tools/stitch_maps.py` (churn 9) и `tools/stitch_audit.py` (churn 7) формально свидетельства,
но правятся регулярно вместе с данными карты — «свидетельство с живыми данными», а не замороженный код.

---

## 5. Дубли

| что дублируется | где | проверка |
|---|---|---|
| Пайплайн EXP-2026-4106 | `pipelines/4106/*.py` (6) ≡ `results/experiments/EXP-2026-4106/*.py` (6) | sha256 совпал у всех 6 пар (`we_analyze.py 00ec8c1c…`, `we_submit.py 0061e0ec…`) |
| Пайплайн EXP-2026-4107 | `pipelines/4107/*.py` (6) ≡ `results/experiments/EXP-2026-4107/*.py` (6) | sha256 совпал у всех 6 пар (`b_analyze.py 3a7a0551…`) |
| `test_analyzer.py` | 4 копии (`pipelines/4106/tests`, `pipelines/4107/tests`, `results/.../4106/tests`, `results/.../4107/tests`) | 2 уникальных sha: `d280b61c…` (4106), `a35c246e…` (4107) |
| `dq5_analyze.py` | `tools/dq5/dq5_analyze.py` ≡ `results/experiments/EXP-2026-4109/harness/dq5_analyze.py` | sha256 `c41efa19…` |
| **Валидатор схемы результата** | `checks/result.py` (869) + `checks/contract.py` (499) + `checks/results_allowlist.py` (189) + `tools/markup_legacy.py` (144) | 3 читателя одного `run-*.json`; `contract.py` и `results_allowlist.py` оба обходят `results/**` |
| **Чтение git-хедера** | 20 файлов: `checks/{result,result_commit_test,audit_append_only,accepted_tools_wired,log_check,gate_files_exist,gate_recall_exam,gate_pin_clean}.py`, `tools/{gen_status,main_inbox,openness_metrics,coder_sync,policy_render,lab_metrics,guard_lit,readme_regen,litsearch,repo_map,executor_idle,policy_closure}.py` | grep `git (rev-parse\|status\|log\|show\|diff)`; 15 из 20 вызывают git через `subprocess` |
| **Чтение docs/\*.md и чисел** | `log_check.py` (765) + `doc_numbers.py` (470) + `live_numbers.py` (187) + `readme_regen.py` (239) + `fix_prose_numbers.py` (68) | одни и те же цели: `TASK.md` 24 упоминания, `README.md` 17, `ELEPHANT-LITERATURE.md` 11 |
| **Линты как код** | `finding_lint`, `no_conflict_markers`, `sorry_code` уже читают `lab/lints/*.json`; остальные линты держат правила в коде | `ls lab/lints` = 3 json |
| `coord` | `tools/coord.py` (1 210) + `checks/coord_cutover.py` (111) — один протокол, две реализации | docstring + grep `coord.py` |
| имя `room_model` | `checks/room_model.py` и `.dsh-switchman/room_model.py` | разные модули, сравнение не делалось |
| имя `epmc` | `tools/epmc.py` и `scratch/dip59/epmc.py` | одинаковое имя |

---

## 6. Итог: где выигрыш от переноса

| роль | файлов | строк | что даёт перенос |
|---|---:|---:|---|
| СВИДЕТЕЛЬСТВО | 251 | 51 281 | **ничего** — заморозить. Убрать из гейта 14 исполняемых свидетельств — решение о научной политике, не оптимизация |
| ИНФРАСТРУКТУРА | 110 | 24 684 | **основной выигрыш**: контракт результата, версии/хэши, приём в KG/карту (4 003 строки в `kg_inbox`+`kg_mining`+`map_ingest`+`ingest_safe`+`ingest_integrity`); 21 файл сидит в preflight и держит гейт |
| ЛИНТ/ГЕНЕРАТОР | 43 | 6 168 | **самый дешёвый перенос**: правила → `lab/lints/*.json`, исполнитель один. `log_check`+`doc_numbers` = **1 235 строк** и **23 коммита** за 3 мес — самое часто ломающееся |
| КЛЕЙ/ОРКЕСТРАЦИЯ | 3 | 3 509 | средний churn **8.67** — самое живое; `coord.py` переносить первым |
| ОРАКУЛ | 24 | 2 717 | **ничего** — независимая реализация обязана быть в другом языке, чем модель |
| ГОРЯЧЕЕ ВЫЧИСЛЕНИЕ | 6 | 903 | пока «не измерено»: нужен профиль прогона гейта |

Наибольший выигрыш: **ЛИНТ/ГЕНЕРАТОР → данные** (6 168 строк в 3–5 json-таблиц, минус 26 вызовов `run.sh`),
затем **ИНФРАСТРУКТУРА → Rust** (24 684 строки; ошибка там стоит данных, а не секунд).
Наименьший смысл: ОРАКУЛ и 251 свидетельство.

---

## 7. Что не измерено и почему

1. **Профиль/время выполнения.** Профилирование гейта не запускалось: это прогон `run.sh` (пишет `out`, диск,
   результаты), а задача — карта зависимостей. Поэтому «Rust только по профилю» — решение по роли, не по секундам.
2. **Роли в `lab/` (47 файлов).** Не присваивались: в задаче — только `checks/` и `tools/`.
3. **Фактический ручной запуск.** «Никто» = «ни один `.sh` не запускает буквально». Ручной запуск
   `probe_bridge`, `win_bridge`, `map_ingest` по `docs/` бывает, но командой не измеряется.
4. **Полнота привязки «свидетельство → FINDING».** Имена говорят об эксперименте, но какой номер FINDING
   получил результат, скрипт не всегда записывает; связь по имени — эвристика. У 380 найденных
   `docs/FINDING-*.md` (из них 380 без `.dsh-switchman`) счётчик файлов совпадает с числом, но построчного
   сопоставления «251 свидетельство ↔ 380 находок» **я не делал** — это отдельная задача.
5. **Срок 3 месяца.** Репозиторий начинается 2026-11-10, первое изменение любого отслеживаемого `.py` — в окне,
   поэтому «churn 1» у 400+ файлов значит «создан и, возможно, тронут один раз», а не «не менялся».

---

## 8. Классификация: churn, вызовы и решение по каждому файлу (437 строк)

Сгруппировано по роли, внутри — по пути. «вызывает» — буквальный запуск из `.sh`; «никто» — ни один `.sh`
не запускает файл буквально. Колонка «решение» — из §2.

### ОРАКУЛ — 24 файла, 2 717 строк (все: остаётся Python навсегда)

| файл | строк | вызывает | churn | файл | строк | вызывает | churn |
|---|---:|---|---:|---|---:|---|---:|
| `checks/alpha_fit.py` | 101 | никто | 1 | `checks/energy_range.py` | 77 | никто | 2 |
| `checks/alpha_limit.py` | 108 | никто | 1 | `checks/exp_env_map.py` | 354 | никто | 1 |
| `checks/ball_measure.py` | 106 | никто | 1 | `checks/growing.py` | 95 | никто | 1 |
| `checks/ball_measure2.py` | 80 | никто | 1 | `checks/observe_vs_act.py` | 139 | никто | 2 |
| `checks/box_measure.py` | 70 | никто | 1 | `checks/one_vs_population.py` | 130 | никто | 1 |
| `checks/budget_model.py` | 138 | run.sh:299 | 1 | `checks/room_model.py` | 73 | run.sh:305 | 1 |
| `checks/capacity_check.py` | 100 | никто | 1 | `checks/sample_bias.py` | 86 | никто | 1 |
| `checks/consistency.py` | 193 | никто | 1 | `checks/tilt.py` | 116 | никто | 1 |
| `checks/contradiction.py` | 103 | никто | 1 | `checks/transition.py` | 96 | никто | 1 |
| `checks/corrected_model.py` | 121 | run.sh:302 | 1 | `checks/transition2.py` | 97 | никто | 1 |
| `checks/counts.py` | 52 | никто | 1 | `checks/transition3.py` | 111 | никто | 1 |
| `checks/viability.py` | 95 | никто | 1 | `checks/width.py` | 76 | никто | 1 |

Вне `checks/`: `literature/verify/iti_*.py` (15 файлов, 2 022 строки) по docstring — численные проверки,
но роль не присваивалась («не классифицировано», см. §7.2).

### СВИДЕТЕЛЬСТВО — 251 файл, 51 281 строка (все: заморозить, read-only)

`checks/` — **166 файлов, 39 304 строки**: `barkley_*` (5), `cap_dbg`, `cap_probe`, `capacity_law`,
`capacity_two_answers` (225, ch3), `damage_clock` (287), `env_prior_tails` (113), `exp02…exp98` (139 файлов
`expNN_*`), `exp_b3_tiebreak`, `exp_capacity_edge`, `exp_closure`, `exp_competition_edge`, `exp_env_prior`,
`exp_exit_rule`, `exp_map_sensitivity`, `exp_price_kinks`, `exp_repair_band`, `exp_repair_edge`,
`exp_repair_policy`, `exp_rescue`, `exp_rho_window`, `exp_shadow_price`, `feed_limit`, `feed_probe`, `fhn_front`,
`fhn_refine`, `field_*` (5), `front_gradient`, `front_with_price`, `m_probe`, `measure_rotation`,
`perception_signal`, `probe_alternating`, `probe_boundary`, `probe_budget_exp10`, `probe_budget_exp11_12`, `peek`,
`rho_surplus`, `shape_fill`, `shape_interval`, `structure_arithmetic`, `synthesis_visibility`.

Крупнейшие в `checks/`: `exp_rescue` 1 079, `exp_repair_band` 1 078, `exp_competition_edge` 989,
`exp_repair_edge` 960, `exp99_protocol_capacity` 855 (ch5), `exp_capacity_edge` 777, `exp_repair_policy` 767,
`exp_rho_window` 717 (ch3), `exp_memory_sampling` 670, `exp_memory_cost` 450, `exp_exit_rule` 432, `exp05_frozen` 408 (ch7).

`tools/` — **85 файлов, 11 977 строк**: `adder_noise`, `adjudication_bench`, `birth_death_median`,
`cell_denominator_audit`, `chao_threshold`, `check_c6`, `check_osmotic`, `claim_inventory`, `closure_condition`,
`collapse`, `contradiction_graph`, `contour_time`, `core_*` (6), `cost_table`, `cuticle_cost`, `dcap_bounds`,
`dcritical`, `dcritical2`, `decision_digest`, `deepen_boundary`, `dimensionless*` (2), `dissolution`,
`dq5/*` (3), `dq6/*` (6), `duality_invariants`, `eigen_threshold`, `exponent_order`, `fit_check`, `fit_wozny`,
`fold_delay`, `fold_width`, `formula_audit`, `formula_records`, `gompertz_check`, `grain_bet_hedging`,
`hazard_life`, `identifiability`, `insights`, `insurance_limit`, `iti_decomposition`, `kappa_*` (4),
`kernel_viab`, `link_scan`, `maintenance_cost`, `math_core`, `noise_threshold`, `openness_metrics`,
`orphan_reach`, `predict_two_axes`, `price_check`, `price_table`, `rd_model_check`, `reznik_dataset`,
`rng_battery`, `shapes`, `stitch_*` (6), `support_worklist`, `survival_kernel`, `threshold_table`, `units_check`,
`units_rate`, `v3_*` (2), `verify_rd_numbers`.

Крупнейшие в `tools/`: `dq6_analyze` 1 715 (ch3), `dq5_analyze` 501, `dq6_make_finding` 366 (ch4),
`stitch_maps` 358 (ch9), `rng_battery` 307, `dq6_run_leased` 273, `dcritical2` 254 (ch6), `kernel_viab` 237.
Свидетельства с churn ≥ 5: `stitch_maps` 9, `exp05_frozen` 7, `stitch_audit` 7, `dcritical2` 6,
`exp99_protocol_capacity` 5.

### ЛИНТ/ГЕНЕРАТОР — 43 файла, 6 168 строк (решение: код → данные)

| файл | строк | вызывает | re.compile | пишет | churn |
|---|---:|---|---:|---:|---:|
| `checks/log_check.py` | 765 | run.sh:620 preflight | 9 | 4 | 15 |
| `checks/doc_numbers.py` | 470 | run.sh:621 preflight | 4 | 9 | 8 |
| `checks/protocol_checks.py` | 200 | run.sh:622 preflight | 2 | 1 | 4 |
| `checks/doc_links.py` | 68 | run.sh:623 preflight | 1 | 0 | 1 |
| `checks/doc_absences.py` | 114 | никто | 2 | 0 | 2 |
| `checks/paper_numbers.py` | 158 | run.sh:219 | 0 | 0 | 1 |
| `checks/paper_claims.py` | 77 | run.sh:221 | 0 | 0 | 3 |
| `checks/paper_format.py` | 101 | run.sh:223 | 0 | 0 | 1 |
| `checks/paper_prose.py` | 88 | run.sh:225 | 1 | 0 | 1 |
| `checks/paper_long_sentences.py` | 44 | никто | 0 | 0 | 1 |
| `checks/paper_unqualified_numbers.py` | 84 | никто | 1 | 0 | 1 |
| `checks/readme_features.py` | 77 | run.sh:227 | 0 | 0 | 2 |
| `checks/goal_features.py` | 92 | run.sh:249 | 0 | 0 | 4 |
| `checks/finding_lint.py` | 104 | run.sh:656 + `test_statement_finding_lint.sh` | 0 | 0 | 1 |
| `checks/statement_lint.py` | 132 | run.sh:660 + `test_statement_finding_lint.sh` | 5 | 0 | 1 |
| `checks/finding_elephant_line.py` | 61 | run.sh:251 | 0 | 0 | 1 |
| `checks/units_typed.py` | 188 | run.sh:661 preflight | 0 | 0 | 1 |
| `checks/formula_units_ceiling.py` | 95 | run.sh:231 | 0 | 1 | 3 |
| `checks/stitch_coverage_floor.py` | 77 | run.sh:229 | 0 | 1 | 1 |
| `checks/no_conflict_markers.py` | 98 | run.sh | 1 | 0 | 1 |
| `checks/no_unseeded_random.py` | 42 | run.sh:247 | 0 | 0 | 1 |
| `checks/ci_workflow.py` | 92 | run.sh:638 preflight | 0 | 0 | 4 |
| `checks/make_figures.py` | 408 | никто | 0 | 4 | 4 (генератор рисунков — оставить) |
| `checks/export.py` | 116 | run.sh:485 | 0 | 1 | 3 |
| `tools/units_symbol_audit.py` | 131 | run.sh:233 `--strict` | 2 | 0 | 5 |
| `tools/map_duplicates.py` | 91 | run.sh:235 `--strict` | 1 | 0 | 1 |
| `tools/map_orphans.py` | 89 | run.sh:237 `--strict` | 0 | 1 | 2 |
| `tools/live_numbers.py` | 187 | никто | 1 | **10** | 2 |
| `tools/readme_regen.py` | 239 | run.sh (6 упоминаний) | 1 | 1 | 1 |
| `tools/fix_prose_numbers.py` | 68 | никто | 0 | 1 | 1 |
| `tools/translation_notes_lint.py` | 247 | run.sh:640 preflight | 5 | 0 | 1 |
| `tools/edge_order_audit.py` | 129 | никто | 1 | 0 | 1 |
| `tools/locator_audit.py` | 86 | никто | 1 | 0 | 1 |
| `tools/phase2_locators.py` | 110 | никто | 1 | 1 | 1 |
| `tools/questions_count.py` | 58 | run.sh | 1 | 1 | 1 |
| `tools/checks_coverage.py` | 88 | никто | 1 | 0 | 1 |
| `tools/wiring_audit.py` | 64 | run.sh:239 `--strict` | 0 | 0 | 1 |
| `tools/unanchored_nodes.py` | 106 | run.sh:241 `--strict` | 0 | 0 | 3 |
| `tools/kg_lines_apply.py` | 85 | никто | 0 | 1 | 1 |
| `tools/exp_families.py` | 169 | никто | 1 | 1 | 2 |
| `tools/family_verdicts.py` | 197 | никто | 1 | 1 | 1 |
| `tools/markup_legacy.py` | 91 | никто | 0 | 1 | 4 |
| `tools/migration_prereg.py` | 182 | никто | 1 | 2 | **0** |

Три линта уже читают `lab/lints/{finding_lint,no_conflict_markers,sorry_code}.json` — остальные 40 держат
правила в коде. `checks/lint_runner.py` (untracked, 732 строки) — прототип «один исполнитель + правила-данные».

### ИНФРАСТРУКТУРА — 110 файлов, 24 684 строки (решение: кандидат на Rust)

`checks/` — **54 файла, 10 954 строки**. Формат: `имя` строки; `ch` — churn, помечен только если ≥ 3.

`ingest_integrity` 906, `result` 869 ch17, `runtime_integrity` 580 ch4, `contract` 499 ch14, `literature_contract` 477 ch5,
`gate_recall_exam` 386 ch3, `lean_axioms` 382 ch4, `bridge_integrity` 353, `test_result_design` 353 ch4,
`kg_transaction_integrity` 313, `hash_version` 299 ch3, `planted_defects` 268 ch3, `litsearch_contract` 256,
`audit_append_only` 249, `dispatcher` 239 ch9, `tree_contract` 209, `experiment` 206 ch6, `map_contract` 199 ch6,
`lean_tautology` 194, `results_allowlist` 189 ch5, `candidates_quarantine` 160, `bridge` 156, `lean_quote` 143,
`embeddings_fresh` 139 ch3, `policy_check` 139, `guard_self_test` 138, `gate_wiring` 135, `dip_reports` 134,
`mde` 127, `support_sources` 126, `lean_refs` 125, `gate_files_exist` 119, `sorry_code` 116, `budget_ledger` 114,
`reach` 114, `coord_cutover` 111, `insights_contract` 109, `verus_copies_match` 99, `gate_kg_fail_closed` 98 ch3,
`access_levels` 94, `gate_pin_clean` 94, `test_kg_reach` 93 ch5, `map_coverage_fresh` 90, `lean_ffi_feature` 85 ch3,
`kg_edges` 82, `bridge_price_derivative` 81, `accepted_tools_wired` 80, `bypass_flags` 71, `stub_covers_bridge` 67,
`system_state_fresh` 63, `result_commit_test` 62, `eval_verdict` 58, `cli_refuses` 53, `test_kg_edges` 53.

`tools/` — **56 файлов, 13 730 строк**:
`kg_mining` 1 220, `kg_inbox` 1 115, `map_ingest` 963 ch10, `lab_metrics` 795 ch5, `prereg_check` 472,
`ingest_safe` 439 ch5, `litsearch` 382 ch4, `mde_power` 333 ch4, `main_inbox` 314 ch3, `lean_context` 288,
`lean_frontier` 287 ch3, `novelty_check` 276, `upstream_candidates` 276, `prereg_new` 268, `lit_ingest` 267,
`map` 265, `design_reprioritize` 263, `repo_map` 255, `prereg_check_method` 244, `lit_migrate` 238,
`doi_cache_update` 234, `strict_front` 231, `memory_guard` 205, `change_eval` 201, `policy_closure` 198,
`empirical_scan` 197, `coder_sync` 184, `kg_reach` 183 ch6, `easter_egg` 181, `disk_guard` 170,
`trusted_reproducibility` 169, `lean_batch` 166, `inbox_sync` 164, `maw_profile` 162, `lit_new` 156,
`executor_idle` 148, `kg_check_verify` 137, `submission_drift` 128, `trust_check` 121, `lit_coverage` 114,
`map_correct` 106, `check_derived` 103, `epmc` 103, `executor_ready` 97, `strict_support` 94, `front_quota` 93,
`stale_leases` 88, `inbox` 83, `new_finding` 81, `system_state` 80, `rng_result_audit` 74, `guard_lit` 72,
`policy_render` 70, `gen_status` 69, `inbox_gate` 64, `test_mde_power` 44.

### КЛЕЙ/ОРКЕСТРАЦИЯ — 3 файла, 3 509 строк (решение: кандидат на Rust)

| файл | строк | вызывает | churn | комментарий |
|---|---:|---|---:|---|
| `tools/coord.py` | 1 210 | никто (тест `checks/coord_cutover.py`) | **11** | координация агентов в общем каталоге; переносить первым |
| `tools/probe_bridge.py` | 718 | никто (ручной запуск, `docs/PROBE-BRIDGE.md`) | 9 | мост для агента probe |
| `tools/win_bridge.py` | 1 581 | никто (ручной Windows-агент, `docs/AGENT-WINDOWS-BRIDGE.md`) | 6 | мост для агента без WSL |

`inbox`-семейство (`tools/inbox.py`, `inbox_sync.py`, `inbox_gate.py`, `main_inbox.py`) отнесено к ИНФРА:
это файловая почта с контрактами, а не оркестрация процессов.

### ГОРЯЧЕЕ ВЫЧИСЛЕНИЕ — 6 файлов, 903 строки (Rust только по профилю)

| файл | строк | признак | вызывает | churn |
|---|---:|---|---|---:|
| `tools/build_embeddings.py` | 96 | numpy | никто (проверяется `checks/embeddings_fresh.py`) | 3 |
| `tools/semantic_search.py` | 161 | numpy | никто | 2 |
| `tools/budget.py` | 120 | OpenAlex API | никто | 1 |
| `tools/dip.py` | 145 | очередь research | никто | 1 |
| `tools/ask_owner.py` | 226 | HTML-анкета | никто | 1 |
| `tools/doctor.py` | 155 | проверка окружения | никто | 1 |

Профиля прогона нет — «тяжесть» этих 6 файлов **не измерена** (§7.1).
