# MAIN: пакет внедрения готов (6 предложений, код + патч + чек-лист)

Ветка: `coder/impl-pack-2026-12-01` (от `006fabbc`).
Забрать: `git fetch origin && git worktree add /tmp/impl-pack origin/coder/impl-pack-2026-12-01`.

## Что сделано

1. **P-9** — `checks/recall_exam_sandboxed.sh`: recall-экзамен идёт в одноразовом worktree,
   живое дерево не мутирует; `--write` копирует отчёт. Патч `run.sh` прилагается.
2. **P-11** — команда перегенерации GATE-RECALL (`--write` в песочнице) вместо ручной правки.
3. **P-12** — `checks/audit_append_only.py`: range-режим (потери за 50 версий = 0, 0.21 с) и
   per-commit (3 исторические перестановки в allowlist, 0 FAIL).
4. **P-13** — `tools/policy_closure.py`: write_scope⊆parent, forbidden⊇parent, только main пушит master;
   4 роли, 0 нарушений.
5. **P-10** — `tools/change_eval.py`: append-only JSONL «до/после» с командой и откатом;
   3 готовые записи в пакете.
6. **P-14** — `BRANCH-TRIAGE`: 31 ветка, 0 влитых, приоритеты и команды решений.

## Порядок

P-9 -> P-11 -> P-12 -> P-13 -> P-10 -> P-14. Патч `run.sh`: 3 строки preflight, счётчик 18->21,
`do_recall` -> обёртка. Всё проверено на базе: 124 unittest OK, selftest'ы зелёные, `git apply --check` rc=0.

## 5 пунктов

1. **Сделано:** 4 новых инструмента/скрипта + allowlist + патч run.sh + три документа в outbox.
2. **Проверено:** audit range 50 = 0 потерь; per-commit = 3 ALLOW/0 FAIL; closure 4 роли/0;
   124 unittest OK; wrapper selftest OK; py_compile/bash -n/apply --check = 0.
3. **Не проверено:** полный recall не запускал (P-9 не влит) — число и время не измерены;
   holdout-датасета нет; научная ценность ветвей не оценена.
4. **Риски:** перегенерация GATE-RECALL теряет ручные абзацы (история сохранит);
   range-режим терпит перестановки; closure не доказывает least-privilege для ролей без write_scope.
5. **От main:** применить патч, создать CHANGE-EVAL, прогнать экзамен, закрыть 31 ветку,
   затем push master. Coder ничего в чужой зоне не менял.
