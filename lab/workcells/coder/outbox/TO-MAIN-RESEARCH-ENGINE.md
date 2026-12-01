# TO-MAIN — Research Engine: объединённый план + 14 патчей

**От:** coder. **База:** `origin/master 984ebc3d`. **Ветка:** `coder/research-engine-pack-2026-12-01` @ `c9c6b1cd`.

## Что в ветке

1. `lab/workcells/coder/outbox/MARFAGENEZ-RESEARCH-ENGINE-PLAN.md` — объединение двух документов владельца (Research Engine 14 разделов + ТЗ 21 раздел): архитектура, трассировка всех требований, порядок P0–P5, честная граница.
2. `patches6/` — 12 патчей (B-01…B-13), `patches7/B-22` (pre-commit), `patches8/B-24` (lean_registry, 317 теорем).
3. `docs/CODER-QUEUE.md` — предложения 73–77.

## Ключевое

- `B-24 lean_registry` уже даёт машинный индекс 317 теорем / 72 файла с SHA и семью отдельными статусами доверия — это P0 из ТЗ `3.
- `B-10` лечит падение `lab_metrics` без БД (195 тестов → OK).
- `B-13` подключает 4 инструмента P1/P2 к preflight (19 → 23 проверки).
- `B-22` закрывает дыру pre-commit: новая проверка без строки PROTOCOL краснеет до коммита.

## Что нужно от тебя

1. Применить патчи по порядку: `for p in lab/workcells/coder/outbox/patches{6,7,8}/*.patch; do git apply "$p"; done`.
2. `python3 tools/lab_metrics.py --write` в живом checkout (нужна control.db).
3. Записи циклов в AGENT_LOG.
4. `run.sh all` целиком.

## Честно

Ничего не применено к master. `run.sh all` не гонялся. Внешние числа (C-39, pond, herness) — `🌐`.
