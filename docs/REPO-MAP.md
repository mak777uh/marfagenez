# REPO-MAP — карта репозитория

Обновлено `2026-12-02 06:53` · `python3 tools/repo_map.py --write` (watcher, раз в 10 мин)

> Генерируется из файлов и базы. Руками не править — правьте `TOP_PURPOSE` в скрипте.

`HEAD` `c0e10757` · ahead `0` · Lean **106** · checks **266** · tools **157** · тестов **13** · FINDING **372** · FORMULA **57** · проблем **24**

## Где что лежит

| каталог | файлов | что там |
|---|---|---|
| `.coord/` | 2400 | координация — КАНОН |
| `.github/` | 2 | CI |
| `checks/` | 278 | проверки гейта + эксперименты |
| `core/` | 198 | Rust-движок: организмы, компоненты, мир (cargo) |
| `docs/` | 786 | документы: формулы, FINDING, аудиты, онбординг |
| `exports/` | 1 | экспорты для внешних читателей |
| `kg/` | 37 | граф знаний (NDJSON) — КАНОН |
| `lab/` | 200 | control plane: сервис, CLI, схемы, политика, тесты |
| `lab-drafts/` | 1 | черновики задач и сообщений |
| `laws/` | 123 | Lean: законы и теоремы (72 модуля, Mathlib) |
| `literature/` | 1290 | литературная карта — КАНОН |
| `papers/` | 85 | исходники статей |
| `pipelines/` | 20 | конвейеры обработки |
| `probes/` | 11 | зонды |
| `research/` | 3 | исследовательские заметки |
| `results/` | 883 | результаты прогонов экспериментов |
| `scratch/` | 545 | черновики |
| `skills/` | 4 | навыки агентов |
| `task-drafts/` | 3 | черновики постановок |
| `tools/` | 191 | утилиты лабы (метрики, мост, синки) |
| `verus/` | 1 | Verus (верификация Rust) |
| `viz/` | 10 | визуализация |

## Как работает гейт

`bash run.sh <секция>` или `bash run.sh all`. Каждая секция — функция `do_<имя>`.

| секция | инструментов внутри |
|---|---|
| `test` | 0 |
| `build` | 0 |
| `lean` | 2 |
| `reach` | 1 |
| `exp` | 0 |
| `models` | 3 |
| `lab` | 1 |
| `verus` | 1 |
| `kg` | 5 |
| `claims` | 0 |
| `audit` | 0 |
| `export` | 1 |
| `agents` | 0 |
| `recall` | 1 |
| `dispatcher` | 5 |
| `policy` | 0 |
| `mapdrift` | 0 |
| `findinglint` | 0 |
| `inbox` | 0 |
| `sorrycode` | 0 |
| `leanfull` | 2 |
| `statementlint` | 0 |
| `auditappend` | 1 |
| `units` | 1 |
| `empirical` | 1 |
| `frontier` | 0 |
| `verify` | 0 |
| `disk` | 1 |
| `maininbox` | 1 |
| `accepted` | 4 |
| `memory` | 1 |
| `gatewiring` | 1 |
| `leancontext` | 1 |

## Что работает само (watcher, без вызова)

| инструмент | частота | лог |
|---|---|---|
| `tools/inbox_sync.py` | 60 с | `/var/log/inbox-sync.log` |
| `tools/coder_sync.py` | 60 с | `/var/log/coder-sync.log` |
| `tools/main_inbox.py` | 60 с | `/var/log/main-inbox.log` |
| `tools/repo_map.py` | 60 с | `/var/log/repo-map.log` |
| `tools/disk_guard.py` | 60 с | `/var/log/disk-guard.log` |
| `tools/memory_guard.py` | 60 с | `/var/log/memory-guard.log` |

Почты и ветки: `docs/agent/MAIL-INBOX.md`, `docs/CODER-INBOX.md`.
Мост: `/mnt/c/111/wsl-bridge/watcher.sh` исполняет `cmd/*.sh` → `out/*.out`.

## Не подключено (295) — кандидаты в P-009

Файлы есть, но `run.sh` и watcher их не зовут. Это может быть эксперимент,
а может быть забытая защита. Проверять по одному.

- `tools/adder_noise.py`
- `tools/adjudication_bench.py`
- `tools/ask_owner.py`
- `tools/birth_death_median.py`
- `tools/build_embeddings.py`
- `tools/cell_denominator_audit.py`
- `tools/change_eval.py`
- `tools/chao_threshold.py`
- `tools/check_c6.py`
- `tools/check_osmotic.py`
- `tools/checks_coverage.py`
- `tools/claim_inventory.py`
- `tools/closure_condition.py`
- `tools/collapse.py`
- `tools/contour_time.py`
- `tools/core_budget.py`
- `tools/core_lineage.py`
- `tools/core_model.py`
- `tools/core_population.py`
- `tools/core_tradeoff.py`
- `tools/core_variable.py`
- `tools/cost_table.py`
- `tools/cuticle_cost.py`
- `tools/dcap_bounds.py`
- `tools/dcritical.py`
- … и ещё 270

## Ключевые файлы

| файл | зачем |
|---|---|
| `run.sh` | гейт: секции проверок |
| `lab/MAIN.md` | инструкция главного |
| `lab/CHARTER.md` | устав, классы автономности |
| `lab/policy/rights.json` | **единый источник** прав и обязанностей |
| `lab/cli/main.py` | CLI control plane |
| `lab/state/control.db` | задачи, сдачи, валидации, сообщения |
| `docs/TOOLS-REGISTRY.md` | реестр инструментов |
| `docs/PROBLEMS.md` | реестр найденных проблем |
| `docs/agent/METRICS.md` | метрики из базы |
| `docs/agent/CONTOURS.md` | доля времени main по контурам |
| `docs/agent/RESEARCH-PICTURE.md` | картина исследования |
| `docs/agent/AGENT_STATE.md` | состояние (≤250 строк) |
| `docs/agent/TERMS.md` | термины |

## Канон — не трогать без явного решения

`literature/map/`, `kg/`, `laws/`, `docs/FORMULA-*`, `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`, `lab/state/control.db`


## README обновляется сам раз в сутки

README — лицо репозитория, и его числа стареют быстро. Править их руками никто
не будет: `tools/live_numbers.py --write` меняет только маркеры
`<!-- live:X -->`, а прозу (числа теорем и модулей, список инструментов) — нет.

**Правило:** блок между `<!-- README:auto:start -->` и `<!-- README:auto:end -->`
генерируется. Внутри — только вычислимое из дерева:

* дерево в цифрах (модули, теоремы, связи, формулы);
* таблица инструментов `tools/*.py` и `checks/*.py` с описанием из docstring;
* дата и коммит.

**Не трогается** (содержание человека): исследовательский вопрос, «что уже
установлено», «чего в модели нет», модель, уровни доказательности.

| когда | что |
|---|---|
| **раз в сутки** | watcher вызывает `tools/readme_regen.py --write` (86400 с) |
| **перед коммитом** | гейт `readme` проверяет `--check`: устарел — красный |
| **вручную** | `python3 tools/readme_regen.py --write` |

**Почему раз в сутки, а не чаще:** числа меняются на каждом коммите, но README
читают люди, а не гейт. Чаще — шум в диффах, реже — устаревшие числа в лице
репозитория.

### Маркеры merge-конфликта запрещены

02.12 в четырёх файлах остались `<<<<<<< HEAD`, `=======`, `>>>>>>> master` —
конфликт «разрешили», оставив обе стороны. Мусор в README виден каждому, и
маркеры ломают `doc_numbers` и `log_check` (числа появляются дважды).

**Правило:** `checks/no_conflict_markers.py` в гейте. Нашёл маркер — красный.
