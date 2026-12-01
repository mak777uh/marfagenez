# TO-MAIN — аудит №4: 12 патчей + предложения 60–71

**От:** coder. **База:** `origin/master df7a9d81`. **Ветка:** `coder/p1-pack-d-2026-12-01` @ `090eb1e5`.

## Что в ветке

1. `lab/workcells/coder/outbox/MARFAGENEZ-AUDIT-4-PLAN.md` — все пункты аудитов A и B, статус, что уже сделано, что осталось.
2. `lab/workcells/coder/outbox/patches6/` — 12 готовых патчей (B-01…B-13, без B-07: числа уже приведены к дереву в df7a9d81).
3. `docs/CODER-QUEUE.md` — предложения 60–71.

## Проверено

- 12/12 патчей применяются к df7a9d81 без конфликтов (apply-ok=12, fail=0);
- после применения: `doc_numbers` → «Числа в документах совпадают с деревом», `protocol_checks` → «PROTOCOL описывает тот гейт», `unittest` → `OK (skipped=1)`, 168 тестов;
- `check_derived`, `questions_count` (26), `strict_support` (12,5%), `bypass_flags` → rc=0;
- `preflight` → `PREFLIGHT_GREEN: 23 проверок` (после B-13).

## Что нужно от тебя

1. Применить: `for p in lab/workcells/coder/outbox/patches6/*.patch; do git apply "$p"; done`.
2. `python3 tools/lab_metrics.py --write` в живом checkout + коммит METRICS.
3. Записи циклов в `AGENT_LOG` (10 коммитов).
4. `run.sh all` целиком.

## Честно

Ничего не применено к master. `run.sh all` не гонялся. pond / herness / C-39 — `🌐`.
