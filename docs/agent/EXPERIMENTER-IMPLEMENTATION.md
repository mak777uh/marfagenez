# Реализация переустройства контура экспериментов

**Дата:** 2026-12-02. **HEAD:** см. `git rev-parse HEAD` (живое значение отдаёт `tools/experiment_metrics.py`)
(ветка `insurance/F-016`). **Ничего не запускалось**, **ни одна гипотеза не менялась**.
Изменения аддитивны: ни один существующий гейт не снят.

## 1. Что добавлено

### Схемы

| файл | назначение |
|---|---|
| `lab/schemas/v2/experiment-spec.schema.json` | контракт `experiment-spec/v2` |
| `lab/schemas/v2/experiment-passport.schema.json` | контракт `experiment-passport/v1` |
| `lab/schemas/v2/experiment-campaigns.schema.json` | контракт `experiment-campaigns/v1` |
| `lab/policy/experiment-campaigns.example.json` | шаблон кампании (`suspended`, не активна) |

### Исполняемые инструменты

| файл | назначение | self-test |
|---|---|---|
| `lab/validators/experiment_spec_check.py` | JSON-Schema + 16 семантических правил R001–R016; исходы PASS/FAIL/BLOCKED/NOT_APPLICABLE | `--selftest` OK, 13 мутаций поймано |
| `tools/experiment_prerun.py` | Pre-run Gate G001–G010, fail-closed | `--selftest` OK (pass/blocked/fail) |
| `tools/experiment_passport.py` | строит паспорт из бандла; вычисляет trust level из хэшей | `--selftest` OK |
| `tools/evidence_integrate.py` | жёсткий гейт доверия; пишет предложение в `lab/state/evidence-inbox/`, не трогает `kg/` | `--selftest` OK |
| `tools/experiment_opportunity.py` | Opportunity Engine, прозрачный scoring | `--selftest` OK |
| `tools/experiment_metrics.py` | метрики научной полноты + `--check` свежести по HEAD | `--selftest` OK |

### Документы

| файл | назначение |
|---|---|
| `docs/agent/EXPERIMENTER-AUDIT.md` | что проверено, числа, 5 противоречий, что не является проблемой |
| `docs/agent/EXPERIMENTER-REDESIGN.md` | целевая архитектура и что не меняется |
| `docs/agent/EXPERIMENTER-REQUIREMENTS.md` | таблица требований implemented/partial/missing/not_applicable |
| `docs/agent/EXPERIMENTER-METRICS.md` + `.json` | генерируемые метрики |
| `docs/agent/experiment-opportunities.md` + `.json` | генерируемое ранжирование |
| `docs/DECISION-exper-experiment-autonomy.md` | **P0**: файл, на который ссылался `rights.json`, теперь существует |
| `docs/agent/COORD-LEGACY.md` | `.coord/` помечен legacy, не канон |
| `docs/designs/*` | 3 приоритетных дизайна v2 + formula-context + README |

### Правки инструкций (не protected canon)

- `lab/workcells/experiments/ROLE.md` — 4 контроля; суточный аудит **своего контура**, а не
  всего репо; указатель на кампанию; `.coord/` legacy.
- `lab/workcells/experiments/DESIGNER.md` — **устранён P0**: правило «прогон только по
  приказу» заменено на «внутри кампании»; дизайнер не запускает вне кампании; v2-контракт;
  оба поля (`discriminating_prediction`, `decision_delta`) теперь в схеме; prior-work ловит
  Pre-run Gate; `.coord/` legacy; указатель на гейт.
- `lab/workcells/experiments/ANALYST.md` — прогон внутри кампании; лестница из 4 уровней
  доверия; `review.json` + `reviewed_object_sha` + паспорт; `.coord/` legacy.
- `lab/MAIN.md` §23.3 — правило 2 «внутри кампании», было две противоречивые строки.
- `lab/policy/rights.json` (роль `exper`, **только её**): суточный аудит сужен до своего
  контура; `authority` → кампания + файл решения; scope + кампания. Права не расширены.
- `docs/DESIGN-QUEUE.md` — источник истины репо, legacy-зеркало; поправка «0 исполнено»;
  прогон разрешает кампания.

## 2. Pre-run Gate: что проверяется

```bash
python3 lab/validators/experiment_spec_check.py design.json
python3 tools/experiment_prerun.py design.json --review review.json
```

G001 схема+R001–R016; G002 кампания; G003 независимое ревью; G004 prereg; G005 дубликат;
G006 цель+decision_delta; G007 драйвер+хэш; G008 численная сходимость; G009 trusted runner;
G010 reviewer != author. Без `PASS` прогон не начинается.

## 3. Честный результат на реальных данных

Три дизайна в `docs/designs/`: **schema: 0 errors**, все правила PASS, итог **`BLOCKED`**
(не `FAIL`). Блокировки: нет замороженного prereg (R007/G004), нет драйвера
(R013/G007), нет кампании (G002), нет независимого ревью (G003/G010), trusted runner
отсутствует (G009 `NOT_APPLICABLE`). Это правильное состояние черновика.

`EXPERIMENTER-METRICS.md`: **verdict FAIL** по гейтам M1/M3/M4/M6 и т.д., потому что
9 бандлов DQ7I…Q **без review**, **без controls.json**, часть **без raw**, серия без
stopping rule. Не «ноль», а «не измерено» / «не выполнено». `--check` свежести по HEAD —
rc=0 после `--write`.

## 4. Самотесты (точный вывод)

```
lab/validators/experiment_spec_check.py --selftest   -> selftest: OK (16 semantic rules, 13 mutations caught)
tools/experiment_prerun.py --selftest        -> selftest: OK (3 gate cases: pass, blocked, fail)
tools/experiment_passport.py --selftest      -> selftest: OK (trust ladder + schema + self-review)
tools/experiment_opportunity.py --selftest   -> selftest: OK (discovery, answered exclusion, ranking, report)
tools/experiment_metrics.py --selftest       -> selftest: OK (bundle coverage, series stop, KG coverage, gates)
tools/evidence_integrate.py --selftest       -> selftest: OK (trust gate, controls, limitations, protected-write guard)
python3 tools/prereg_check_method.py --all   -> всего файлов: 6, невалидных: 0, rc=0
python3 checks/policy_check.py               -> pre-existing drift (см. ниже)
```

## 5. Регрессии и защищённое

- **Protected canon не тронуто мной:** `core/`, `laws/`, `kg/`, `checks/`, `run.sh`, `lab/state/`, `control.db`.
  В этом дереве есть **предсуществующие** модификации (не мои): `kg/nodes.jsonl`,
  `kg/graph.json`, `run.sh`, `checks/ingest_integrity.py`, `checks/verify_all.js`,
  `lab/workcells/experiments/results/*`. Я их не трогал и не откатывал.
- `checks/policy_check.py` репортит drift в **coder-документах**. Я запустил предложенный
  инструментом `python3 tools/policy_render.py`; `git diff` по тем трём файлам пуст;
  мои правки ограничены `roles.exper`, а `policy_check` читает `role=coder`. Судя по
  всему, drift **предсуществующий** в грязном дереве; это не научный гейт.
- `python3 tools/lab_metrics.py` (старый) не тронут; он по-прежнему считает своё и
  сообщает устаревание. Новый `experiment_metrics.py` — отдельный слой.

## 6. Что осталось partial / missing

См. `docs/agent/EXPERIMENTER-REQUIREMENTS.md`. Кратко: активной кампании нет; trusted
runner нет; `trusted_reproduced` недостижим; evidence применяет main; stopping rule
утверждает main; три дизайна — черновики без драйверов; validator profile
`experiments-v1` остаётся заявкой.

## 7. Следующие шаги для main

1. Выдать кампанию `lab/policy/experiment-campaigns.json` (из example, `status=active`,
   `authorized_by`, `design_ids`, бюджет).
2. Одобрить дизайн независимым ревьюером (`review.json`).
3. Дать драйверы `lab/workcells/experiments/drivers/EXP-*.rs` и заморозить prereg.
4. Утвердить stopping rule серий и применить evidence из `lab/state/evidence-inbox/`.
