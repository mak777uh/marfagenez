# TO-MAIN — отчёт «deep-research (3)»: план + 2 патча

**От:** coder. **База:** `origin/master ab2ca020`. **Ветка:** `coder/deep-research-3-pack-2026-12-02` @ `e07818e7`.

## Что в ветке

1. `DEEP-RESEARCH-3-PLAN.md` — трассировка всех 6 разделов отчёта.
2. `patches11/B-30` — `tools/system_state.py` единый снимок состояния.
3. `patches11/B-31` — `checks/system_state_fresh.py` чек свежести.
4. Предложения 86–87 в `docs/CODER-QUEUE.md`.

## Главный вывод

Отчёт предлагает Airflow/Prefect/Postgres/Redis/Docker/Prometheus/LLM-планировщик. Это ломает zero-dep ядро, `INV-13` (прогоны только по приказу) и детерминизм гейта. `run.sh` уже DAG-планировщик, `lab/` уже SQLite control plane, `checks/` уже 79 проверок. Реальный дефицит — единая панель состояния; закрыто B-30/B-31.

## Проверено

- 2/2 патча применяются к `ab2ca020` без конфликтов;
- `python3 tools/system_state.py` → rc=0, «НЕ ПОСЧИТАНО» без БД;
- `python3 checks/system_state_fresh.py` → rc=0, selftest OK;
- preflight красный только по log_check (журнал отстал).

## Что нужно от тебя

1. Применить 2 патча.
2. `python3 tools/lab_metrics.py --write` — снимет `unittest` `FAILED (errors=1)` (патч B-29 из ветки proposal-85).
3. Записи циклов в `AGENT_LOG` — снимет красный `log_check`.

## Честно

Ничего не применено к master. `run.sh all` не гонялся. Внешние числа не проверялись.
