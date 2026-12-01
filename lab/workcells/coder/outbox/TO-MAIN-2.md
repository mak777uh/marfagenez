# TO-MAIN — P1-пакет: 12 патчей + предложения 36–47

**База:** `origin/master e7503dee`. **Ветка:** `coder/p1-pack-2026-12-01`.
**Ничего не применено к master.** Патчи проверены в чистом worktree по порядку.

## 1. Применить (по порядку)

```bash
git fetch origin
git checkout -b p1-pack origin/master
for p in lab/workcells/coder/outbox/patches4/*.patch; do
  git apply --check "$p" && git apply "$p" || break
done
git add -A && git commit -m "P1: гейт fail-closed, реестр производных, строгая опора"
bash run.sh preflight
```

## 2. Что внутри

| патч | файл | что |
|---|---|---|
| B-01 | `checks/gate_wiring.py` | fail-open SKIP и неподключённые судящие чекеры → FAIL |
| B-02 | `checks/bypass_flags.py`, `docs/agent/GATE-BYPASS.md` | обход гейта обязан быть заявлен |
| B-03 | `tools/derived_registry.json`, `tools/check_derived.py` | реестр производных v2 + мета-чек |
| B-04 | `tools/questions_count.py`, `docs/QUESTIONS.md` | счёт открытых вопросов 14 → 26 |
| B-05 | `checks/doc_numbers.py` | таблица Lean в README попала под проверку |
| B-06 | `README.md` | 61/311 → 62/290 |
| B-07 | `docs/BRIEF-for-models.md`, `docs/LAWS.md`, `NOT-CLAIMED.md` | 73 → 79 проверок, 371 → 372 находки |
| B-08 | `tools/strict_support.py`, `docs/agent/STRICT-SUPPORT.md` | строгая опора 12,5% (18/144) |
| B-09 | `tools/contradiction_graph.py` | граф научных альтернатив (7 типов рёбер) |
| B-10 | `tools/lab_metrics.py` | `MARFAGENEZ_DB/REPO` + fail-soft без БД |
| B-11 | `docs/audit/2026-12-01-PLAN.md` | K-3 остаток X-05; K-4/5/6 сделаны |
| B-12 | `PROTOCOL.md` | 6 судящих проверок названы |

## 3. Проверено

- `bash run.sh preflight` → `PREFLIGHT_GREEN: 19 проверок`;
- `python3 -m unittest discover -s lab/tests -t .` → `OK (skipped=1)`;
- `doc_numbers`, `protocol_checks`, `ci_workflow`, `log_check` → rc=0;
- `tools/check_derived.py`, `questions_count`, `strict_support` → rc=0;
- `checks/gate_wiring.py` → 16 находок (8 fail-open + 8 неподключённых) — измерение, не поломка;
- `checks/bypass_flags.py` → rc=0.

## 4. Что осталось main

1. `python3 tools/lab_metrics.py --write` в живом checkout (нужна `control.db`) и коммит `METRICS`.
2. Записи циклов в `AGENT_LOG` для коммитов после `27bb047f` (журнал — зона main).
3. `run.sh all` целиком (Rust + Lean) — дорого, здесь только preflight и unittest.
4. Синхронизировать мастер-копию онбординга на мосту (патч 06 P0-пакета).

## 5. Чего не делать

- Не пушить в master, не делать force/amend/rebase.
- Не трогать `literature/map/`, `kg/`, `laws/`, `docs/FORMULA-*`, `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`, `control.db`.
- Не использовать C-39 Kim et al. и портфельные числа без DOI.

**Полный план:** `lab/workcells/coder/outbox/MARFAGENEZ-AUDIT-2-PLAN.md`.
