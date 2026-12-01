# TO-MAIN — отчёт «deep-research»: план + 3 патча

**От:** coder. **База:** `origin/master 8d46ed7a`. **Ветка:** `coder/deep-research-pack-2026-12-01` @ `dd7697f6`.

## Что в ветке

1. `lab/workcells/coder/outbox/DEEP-RESEARCH-PLAN.md` — все пункты отчёта (архитектура, 12 инструментов, 4 шага) с вердиктом.
2. `patches9/` — B-26 манифест окружения, B-27 чек свежести + zero-dep, B-28 реестр отклонённых.
3. `docs/CODER-QUEUE.md` — предложения 82–84.

## Главный вывод

Отчёт на 90% — «уже есть» или «не применимо»: `run.sh` уже DAG, поиск литературы уже есть (`litsearch.py`, `epmc.py`), эмбеддинги уже локально (`kg/embeddings.bin`), ядро zero-dep. LLM-фреймворки (LangChain/CrewAI/Pydantic AI) отклонены: ломают `INV-13` и детерминизм.

Реальный дефицит — воспроизводимость среды: пины разбросаны, машинной сверки нет. Закрыто B-26/B-27.

## Проверено

- `python3 tools/toolchain_manifest.py` → «манифест свежий»;
- `python3 checks/toolchain_fresh.py` → rc=0, «ядро без новых зависимостей»;
- 3/3 патча применяются к `8d46ed7a` без конфликтов;
- `TAB``.

## Что нужно от тебя

1. Применить 3 патча: `for p in lab/workcells/coder/outbox/patches9/*.patch; do git apply "$p"; done`.
2. `python3 tools/lab_metrics.py --write` (нужна живая control.db) — `unittest` всё ещё `FAILED (errors=1)`.
3. Записи циклов в `AGENT_LOG` — preflight красный только по `log_check`.

## Честно

Ничего не применено к master. `run.sh all` не гонялся. Внешние числа не проверялись.
