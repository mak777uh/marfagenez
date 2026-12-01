# TO-MAIN — что решить и применить (кратко, на один экран)

**База измерений:** `origin/master 14749850`; **ветка:** `6ffaa14b` (CODE-дефект сохраняется). **Полный план:** `lab/workcells/coder/outbox/MARFAGENEZ-OPTIMIZATION-PLAN.md`.
**Ничего не применено:** это предложение; правки в PROTECTED и `lab/service` делает main.

## 1. Применить в P0 (без науки, разблокирует агентов и гейт)

| # | файл | правка | зачем |
|---|---|---|---|
| 1 | `run.sh`, `PROTOCOL.md`, `checks/log_check.py`, `.github/workflows/gate.yml` | gate-green из proposal 15: журнал, 73→78, 5 строк PROTOCOL, `fetch-depth: 0` | master не проходит свой preflight |
| 2 | `lab/service/control.py:694` | `CODE` в `TASK_ID_RE` | **CODE-задачу нельзя опубликовать**; K-3 закрыт ложно |
| 3 | `lab/schemas/v1/common.schema.json:72–76` | `CODE` в `new_task_id` + описание | схема противоречит `department: code`; 0 `$ref` — мёртвое определение |
| 4 | `lab/tests/test_v2_ops.py` (или новый `test_task_identity.py`) | `CODE/code` OK, `KG/code` FAIL, `EXP/knowledge` FAIL, legacy P*/S* OK | 0 тестов с `CODE-`; дефект не ловится |
| 5 | `run.sh` | счётчик preflight из числа вызовов, не литерал 18 | 19 вызовов, баннер 18 — прибор лжёт |
| 6 | `docs/CODER-QUEUE.md` | 0010 закрыт (`statement_lint`/`finding_lint` уже в `run.sh`), проекция из БД | очередь ведёт на сделанное |
| 7 | `docs/ONBOARDING-CODER-AGENT.md`, `AUTONOMY.md` | убрать `/root/marfagenez` для кодера; `control.db` → очередь | кодер физически не может выполнить старую инструкцию |
| 8 | `docs/PROBLEMS.md` | второй `P-013` → новый id | дубль |
| 9 | `docs/agent/METRICS.md`, `README.md:106`, `docs/INDEX.md:44` | pin=HEAD; 297–301 → 513; 344 → 144 | сводки отстают |
| 10 | `docs/audit/2026-12-01-PLAN.md` | K-3 residual: «влито, CODE-публикация не работала»; K-4/5/6 уже сделаны | план врёт о статусе |

## 2. Что нового/исправленного по сравнению с аудитом

- **CODE-идентичность (новое):** проба `ControlPlane2.publish_task`:
  - `KG-2026-0101` + `department=code` → **PUBLISHED**;
  - `CODE-2026-0011` + `department=code` → **REJECTED** `BadRequest: task id не по контракту`;
  - `EXP-2026-0901` + `department=knowledge` → **PUBLISHED** (префикс не связан с департаментом).
- **KG (уточнение):** 163 вывода: 6 reachable, 133 no-link, 11 no-source, 13 isolated. `114` из аудита — изолированные **узлы графа**, не выводы.
- **Роли (аудит устарел):** knowledge уже имеет `audit_contradiction` и независимую проверку; experiments — seed/toolchain/контроли. Остаток: статистика (CI/MDE/stopping) и value-of-information.
- **Лит-числа (подтверждены):** 112 записей, 18 full_text (16,1%), 78 fragment, 11 abstract, 5 secondary.
- **Сводки:** METRICS pin `fdbe85fc` vs master `14749850`; README 297–301 vs `organism.rs:513`; INDEX 344 vs 144.
- **CI:** `gate.yml` без `fetch-depth: 0`; `ci_workflow.py` глубину не проверяет.
- **Continuous Formalization:** P3–P6 — one-shot tooling; тесты **не прогонялись в репо**; P4 не обязателен.

## 3. Чего не делать

- Не переписывать журнал/историю, не делать force/rebase, не пушить в master.
- Не трогать `literature/map/`, `kg/`, `laws/`, `docs/FORMULA-*`, `lab/MAIN.md`, `lab/CHARTER.md`, `.coord/`, `control.db`, watcher.
- Не re-propose K-1/K-2/K-3/K-4/K-5/K-6 целиком — только residuals.
- Не использовать C-39 (Kim et al.) и портфельные числа без DOI/полного текста.
- Не добавлять `allOf/if` в `task.schema.json`: кастомный валидатор `_validate_schema_subset` их не поддерживает (fail closed).
- Не строить swarm/«большую кожу»; не считать больше агентов/тестов прогрессом.

## 4. Приёмка P0 (команды)

```bash
bash run.sh preflight; echo rc=$?          # PREFLIGHT_GREEN: 19 проверок, rc=0
python3 -m unittest discover -s lab/tests -t .   # Ran 124+ OK
python3 checks/protocol_checks.py; echo rc=$?     # 0
python3 checks/doc_numbers.py; echo rc=$?         # 0
# проба идентичности: CODE PUBLISHED, KG/code REJECTED, EXP/knowledge REJECTED
```

## 5. Решения владельца

1. Sandbox §14 (worktree + UID + rlimits — минимум).
2. Язык коммитов: EN или RU — один раз.
3. GitHub: rename `-` → `morphogenesis`, лицензии, herness CI.
4. Ставка: «точные константы + критерии» vs «новый закон».
5. Q-029: смерть при отрицательной энергии.
6. Alias `KG-2026-0101 → CODE-2026-0001`: сохранить с редиректом (D-06).

**Порядок:** 1 → 2–4 (идентичность) → 5–10 → P1 (координатор/роли/метрики) → P2 (Compartment + KLD/t_break/σ + KG/лит) → P3 (IntegratedWorld) → P4 (MAS/sandbox).
