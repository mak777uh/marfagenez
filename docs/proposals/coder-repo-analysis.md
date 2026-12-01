# Предложения coder main (repo-analysis, read-only) — постоянный режим

agent_id=coder, instance_id=worker-wsl-1. **Это ПРЕДЛОЖЕНИЯ, не применённые изменения.**
Собрано read-only; canon/PROTECTED не тронут; существующие checks не правлены; claim by main.
Формальный `lab-cli proposal-create` пишет в `control.db` (нет доступа) — отдаём markdown + ветка.

## P-1. `claims` секция гейта не укладывается в 300 с (honest TIMEOUT)
Свидетельство (CODE-2026-0004, gate_fast, чистый worktree): `claims | TIMEOUT(300 s) | 300s`, внутри `verify_all.js`.
**Предложение:** разобрать, что в `claims`/`verify_all.js` долго; либо поднять `GATE_FAST_TIMEOUT` для `claims`, либо вынести тяжёлую часть. **НЕ** делать `claims` молча зелёной.
Как проверить: `bash tools/gate_fast.sh`, `GATE_LOG_DIR=…`, `tail …/claims.log`, `time bash run.sh claims` (nohup, не блокировать очередь).

## P-2. `test` секция в быстром гейте требует сборку Rust
Свидетельство: `test | FAIL(rc=1) | 0s`, первый шаг `cargo test --release --tests`. На дереве без собранного Rust `test` красный.
**Предложение:** для `gate_fast` явно документировать предусловие (собранные артефакты / кэш) или отделить «cargo test» от python-части. **НЕ** тащить `cargo build` (запрещено CODE-2026-0004).

## P-3. Покрытие checks: 182/255 не в гейте
Свидетельство (`tools/checks_coverage.py`, read-only):
== numbers ==
total checks/*.py:      256
connected (in run.sh):  73
unconnected:            183
unconnected + __main__ (standalone-capable): 138
candidates for delete-or-connect:           138

**Предложение:** triage 137 standalone-кандидатов: подключить полезные / удалить мёртвые / пометить; синхронизировать число в `docs/CODER-QUEUE.md` (main говорит 82, мой лексер считает 73 уник. `checks/X.py` в `run.sh`; числа честные). Не подключать молча.

## P-4. Включить `tools/policy_check.py` в гейт (X-01/X-02/X-03)
Свидетельство (CODE-2026-0007): `policy_check` rc=0 после приведения; ловит дрейф + tamper; `lab/policy/rights.json` единый источник.
**Предложение:** добавить секцию/хук `policy_check` (как `git diff --check`), запускать в preflight; **я НЕ правлю run.sh**. Решение main. X-01 в `lab/MAIN.md` (protected) — только main.

## P-5. Включить `checks/map_coverage_fresh.py` в гейт
Свидетельство (CODE-2026-0006): `coverage.json` == пересчёт (2072/1490/54/0) rc=0; тамп +1 → rc=1 + числа. Задача лишь добавляет проверку; **не включаю в run.sh сам**; read-only `literature/map`.

## Что уже даёт мой инструментарий (не дублировать)
`checks/sorry_code.py`, `tools/tests/run_tool_smoke.sh`, `tools/gate_fast.sh`, `tools/checks_coverage.py`,
`checks/map_coverage_fresh.py`, `tools/policy_check.py`/`policy_render.py`, `lab/policy/rights.json`.
## Базовые линии
`python3 -m unittest discover -s lab/tests -t .` → `Ran 124 tests, OK (skipped=1)` на origin/master @ b137ef97 (+my read-only checks); `git diff --check` rc=0.
