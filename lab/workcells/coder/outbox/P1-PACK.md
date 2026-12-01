
# P1-ПАКЕТ — добавление к P0: предложения 24–35, готовые патчи

**База:** `origin/master 2215b0ba` (проверено; если master ушёл — `git fetch` и перебазировать).
**Состав:** 12 патчей (`patches2/10…21`) + предложения 24–35 в `docs/CODER-QUEUE.md`.
**Статус:** все патчи применены по порядку в чистом worktree, один коммит, проверки и `unittest` прогнаны.
**Ничего не применено к master и не запушено.**

## 1. Как применить

```bash
git fetch origin
git checkout -b p1-pack origin/master
for p in lab/workcells/coder/outbox/patches2/*.patch; do
  git apply --check "$p" && git apply "$p" || break
done
git add -A
git commit -m "P1: реестр производных, trust_level, resolve-review, счётчики, ROLE graph, артефакты"
python3 tools/check_derived.py
python3 tools/questions_count.py
python3 tools/silent_except.py
python3 tools/predictions_score.py
python3 -m unittest discover -s lab/tests -t .
```

## 2. Что внутри

| патч | предложение | файлы | что меняет |
|---|---|---|---|
| `10-derived-registry-meta-check` | 24 | `tools/derived_registry.json`, `tools/check_derived.py` | реестр производных v2 (coverage + METRICS) и мета-чек с `--selftest` |
| `11-validation-trust-level` | 25 | `lab/schemas/v1/validation.schema.json` | `trust_level`, `runner_identity`, `gate_sha`, `evidence_ref`, поле обязательно |
| `12-resolve-manual-review` | 26 | `lab/cli/main.py`, `lab/service/v2_ops.py` | `resolve-review`: `manual_review` закрывается только явным решением main |
| `13-questions-counter` | 27 | `tools/questions_count.py`, `docs/QUESTIONS.md` | счёт открытых вопросов из данных: 14 → 26 |
| `14-graph-steward-role` | 28 | `lab/workcells/knowledge/ROLE-graph-steward.md` | профиль `graph steward` внутри knowledge, без нового департамента |
| `15-artifacts-out-of-git` | 29 | `.gitignore`, `docs/ARTIFACTS-EXTERNAL.md` | PDF/CSV/scratch — во внешний store; `git rm --cached` делает main |
| `16-silent-except-guard` | 30 | `tools/silent_except.py`, `tools/silent_except_baseline.json` | сторож `except: pass`: 62 базовых, новый — FAIL |
| `17-checks-coverage-triage` | 31 | `docs/CHECKS-COVERAGE.md` | 260 проверок, 78 в гейте, 182 вне: три класса, а не «подключить всё» |
| `18-network-tools-inventory` | 32 | `tools/network_inventory.py`, `docs/NETWORK-TOOLS.md` | 5 сетевых инструментов, 4 не проверяют `network_profile` |
| `19-review-json-schema` | 33 | `lab/schemas/v1/review.schema.json` | `review/v1`: `reviewer_id != author_id`, `counterexamples_tried`, `trust_level` |
| `20-knowledge-onboarding-graph-profile` | 28 | `docs/ONBOARDING-KNOWLEDGE-AGENT.md` | ссылка на профиль graph steward |
| `21-predictions-scoreboard` | 34 | `docs/agent/PREDICTIONS.md`, `tools/predictions_score.py` | scoreboard предрегистраций; постдикция не считается |

## 3. Проверено (прогнано, не заявлено)

Чистый worktree от `2215b0ba`, все 12 патчей по порядку, один коммит:

- `python3 tools/check_derived.py` → реестр полон; `--selftest` → OK (подложенный missing generator краснеет, чистая запись молчит, отсутствие `recall_class` ловится).
- `python3 tools/questions_count.py` → счёт совпадает: 26 (шапка заявляла 14).
- `python3 tools/silent_except.py` → 62 базовых, новых нет; `--selftest` → OK на четырёх случаях (`except: pass` и `except: ...` краснеют, `except ... as e: pass` и `raise` молчат).
- `python3 tools/predictions_score.py` → 0 предрегистраций, постдикции нет.
- `python3 tools/network_inventory.py` → 5 сетевых, 4 без проверки профиля (это и есть измерение).
- `python3 tools/policy_check.py` → rc=0.
- `python3 -m unittest discover -s lab/tests -t .` → `OK (skipped=1)`.
- `resolve-review` на временной БД: `accepted` → `waiting_main`; `rejected` → `rejected`; повторный вызов → `Conflict`; несуществующая задача → `NotFound`; `needs_work` отсутствует в enum статусов, поэтому решение `accepted` возвращает в очередь, а `rejected` закрывает.

## 4. Чего в пакете нет

- P2 и дальше: trusted runner, sandbox, `Compartment`, D-Q4…D-Q9, майнинг KG, Lean mutation-аудит, литература. Это `MARFAGENEZ-OPTIMIZATION-PLAN.md`.
- Полного `run.sh all`: дорого; здесь `preflight`-класс проверок и `unittest`.
- `git rm --cached` для 60 PDF и 34 CSV: патч 15 только меняет `.gitignore` и пишет инструкцию; сам индекс чистит main (одна команда).
- `autonomy.json`: решение владельца D-04, не патч.
- Переписывания `lab/CHARTER.md` `9: там граница реализации, её меняет main по факту.

## 5. Риски и ограничения

- **`trust_level` обязателен в схеме.** Новые validation-записи без поля не пройдут; исторические `manual/unknown` не повышаются. Это сознательно (INV-16).
- **`resolve-review` не меняет `scientific_outcome`.** `accepted` возвращает задачу в `waiting_main`, `rejected` закрывает; `needs_work` не входит в enum статусов и не принимается — иначе `CHECK constraint` БД падает.
- **`except: pass` — 62 базовых.** Сторож не требует `0`: он запрещает **новые** молчаливые отказы. Обнуление базового списка — отдельное решение, не в этом патче.
- **`.gitignore` не удаляет файлы из индекса.** `git status` чистый, но `.git` остаётся 197 МБ; чистка истории — отдельное решение владельца.
- **`graph steward` — режим, не департамент.** Новый `agent_id` не появляется; права берутся из `rights.json`.
- **Scoreboard пуст.** Это честно: `0` предрегистраций лучше, чем выдуманная строка. Заполнение — работа main/exper, не кодера.
