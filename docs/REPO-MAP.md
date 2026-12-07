# REPO-MAP — карта репозитория

Обновлено `2026-12-07 02:56` · `python3 tools/repo_map.py --write` (watcher, раз в 10 мин)

> Генерируется из файлов и базы. Руками не править — правьте `TOP_PURPOSE` в скрипте.

`HEAD` `98b06e53` · ahead `1` · Lean **142** · checks **354** · tools **194** · тестов **26** · FINDING **387** · FORMULA **57** · проблем **200**

## Где что лежит

| каталог | файлов | что там |
|---|---|---|
| `.coord/` | 2403 | координация — КАНОН |
| `.github/` | 2 | CI |
| `checks/` | 367 | проверки гейта + эксперименты |
| `core/` | 208 | Rust-движок: организмы, компоненты, мир (cargo) |
| `deploy/` | 6 | — |
| `docs/` | 1047 | документы: формулы, FINDING, аудиты, онбординг |
| `exports/` | 1 | экспорты для внешних читателей |
| `kg/` | 39 | граф знаний (NDJSON) — КАНОН |
| `lab/` | 1505 | control plane: сервис, CLI, схемы, политика, тесты |
| `lab-drafts/` | 1 | черновики задач и сообщений |
| `laws/` | 159 | Lean: законы и теоремы (72 модуля, Mathlib) |
| `literature/` | 1386 | литературная карта — КАНОН |
| `papers/` | 91 | исходники статей |
| `pipelines/` | 20 | конвейеры обработки |
| `probes/` | 25 | зонды |
| `research/` | 7 | исследовательские заметки |
| `results/` | 1197 | результаты прогонов экспериментов |
| `scratch/` | 1597 | черновики |
| `skills/` | 4 | навыки агентов |
| `task-drafts/` | 6 | черновики постановок |
| `tests/` | 2 | — |
| `tools/` | 230 | утилиты лабы (метрики, мост, синки) |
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
| `models` | 6 |
| `lab` | 1 |
| `verus` | 1 |
| `kg` | 6 |
| `claims` | 0 |
| `audit` | 0 |
| `export` | 1 |
| `agents` | 0 |
| `recall` | 1 |
| `honesty` | 2 |
| `gatefault` | 2 |
| `dispatcher` | 5 |
| `policy` | 0 |
| `mapdrift` | 0 |
| `findinglint` | 0 |
| `findingartifacts` | 0 |
| `taskschema` | 0 |
| `inbox` | 2 |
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
| `accepted` | 8 |
| `memory` | 1 |
| `instructionlint` | 1 |
| `commutator` | 1 |
| `gatewiring` | 1 |
| `leancontext` | 1 |
| `readme` | 0 |
| `designqueue` | 1 |
| `migrations` | 0 |
| `fnv` | 1 |
| `oracles` | 0 |
| `mapedges` | 1 |
| `priority` | 2 |
| `mapevidence` | 1 |
| `leangraph` | 1 |
| `proposals` | 1 |
| `litstatus` | 1 |
| `experiments` | 1 |

## Что работает само (watcher, без вызова)

| инструмент | частота | лог |
|---|---|---|
| `tools/inbox_sync.py` | 60 с | `/var/log/inbox-sync.log` |
| `tools/coder_sync.py` | 60 с | `/var/log/coder-sync.log` |
| `tools/main_inbox.py` | 60 с | `/var/log/main-inbox.log` |
| `tools/repo_map.py` | 60 с | `/var/log/repo-map.log` |
| `tools/disk_guard.py` | 60 с | `/var/log/disk-guard.log` |
| `tools/memory_guard.py` | 60 с | `/var/log/memory-guard.log` |
| `tools/readme_regen.py` | 60 с | `/var/log/readme-regen.log` |

Почты и ветки: `docs/agent/MAIL-INBOX.md`, `docs/CODER-INBOX.md`.
Мост: `/mnt/c/111/wsl-bridge/watcher.sh` исполняет `cmd/*.sh` → `out/*.out`.

## Не подключено (298) — кандидаты в P-009

Файлы есть, но `run.sh` и watcher их не зовут. Это может быть эксперимент,
а может быть забытая защита. Проверять по одному.

- `tools/adder_noise.py`
- `tools/adjudication_bench.py`
- `tools/agent_roundup.py`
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
- `tools/contour_time.py`
- `tools/coord_hint.py`
- `tools/core_budget.py`
- `tools/core_lineage.py`
- `tools/core_model.py`
- `tools/core_population.py`
- `tools/core_tradeoff.py`
- `tools/core_variable.py`
- `tools/cost_table.py`
- `tools/cuticle_cost.py`
- `tools/dcap_bounds.py`
- … и ещё 273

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
