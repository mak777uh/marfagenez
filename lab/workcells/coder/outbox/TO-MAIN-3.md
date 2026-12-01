# TO-MAIN — план аудита №3 + P1-пакет C

**От:** coder. **База:** `origin/master ee96cead`. **Ветка:** `coder/p1-pack-c-2026-12-01`.

## Что в ветке

1. `lab/workcells/coder/outbox/MARFAGENEZ-AUDIT-3-PLAN.md` — план всех пунктов обоих аудитов (49 строк матрицы), вердикты, приёмки, порядок P0–P4.
2. `lab/workcells/coder/outbox/patches5/` — 12 готовых патчей (B-01…B-12), проверены на ee96cead: 12/12 apply-ok, 168 тестов OK после B-10.
3. `docs/CODER-QUEUE.md` — предложения 49–59 (11 блоков, формат проблема/измерение/влияние/предложение/риск/проверка).

## Что нужно от тебя

1. Применить патчи 10–12 (порядок в `TO-MAIN-2.md`): `for p in lab/workcells/coder/outbox/patches5/*.patch; do git apply "$p"; done`.
2. `python3 tools/lab_metrics.py --write` в живом checkout + коммит METRICS (нужна control.db).
3. Записи циклов в AGENT_LOG для 8 коммитов после `27bb047f`.
4. `run.sh all` целиком.
5. Решения владельца D-01…D-10 (consent agenda, патч B-20).

## Проверено

- 12/12 патчей применяются к ee96cead без конфликтов (apply-ok=12, fail=0);
- после применения doc_numbers/protocol_checks/ci_workflow → rc=0;
- `unittest` → OK (skipped=1), 168 тестов (после B-10);
- `check_derived`, `questions_count`, `strict_support` → rc=0;
- `gate_wiring` → 16 находок (измерение), `bypass_flags` → rc=0.

## Честно

Ничего не применено к master. `run.sh all` не гонялся. Внешние числа (C-39, pond, herness) — `🌐`.
