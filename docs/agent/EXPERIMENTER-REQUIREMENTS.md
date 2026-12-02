# Требования контура экспериментов: было / стало

**HEAD аудита:** `c69ea81143ad20c45af661a38bbd5cfbd4c378cf`. **Статус:** `implemented` — есть код и self-test;
`partial` — есть контракт/инструмент, но не подключён к `run.sh` или не покрывает все
случаи; `missing` — по-прежнему только текст; `not_applicable` — не требуется в этом
классе (с причиной).

| # | требование | где было заявлено | до | после | статус |
|---|---|---|---|---|---|
| 1 | автономия без противоречия | MAIN:335-347, DESIGNER:79-81, rights:309-316 | два взаимоисключающих правила | кампания + Decision | **implemented** (политика), **partial** (нет активной кампании — её выдаёт владелец) |
| 2 | публикация: кто и как | rights:265/309, CHARTER:16, MAIN:87 | три версии | `self_service` только для `department=experiments`, с уведомлением | **implemented** в тексте, **partial** (нет runtime-читателя прав) |
| 3 | `controls.sham` обязателен | DESIGNER:51, ANALYST:48 | нет в схеме | обязателен в v2, `not_applicable_reason` разрешён | **implemented** (v2), **missing** (legacy v1 не перепроверяет) |
| 4 | `analysis_plan` | DESIGNER:54 | нигде | обязателен в v2, R014 | **implemented** (v2) |
| 5 | `discriminating_prediction` | DESIGNER:62 | 0/29 задач | обязателен в v2, R002/R003/R012 | **implemented** (v2) |
| 6 | `decision_delta` | DESIGNER:64 | 0/29 | обязателен в v2, R005 | **implemented** (v2) |
| 7 | `formula_context` | ROLE:62, DESIGNER:57 | опционален | обязателен в v2, R010 сверяет sha | **implemented** (v2) |
| 8 | Lean-контекст с предположениями | DESIGNER, LEAN-PROVER | нет поля | `lean_context` обязателен, R008 сверяет имена деклараций | **implemented** |
| 9 | prior-work поиск до дизайна | DESIGNER:31-32 | нет проверки | `context.prior_results` + R009; G005 ловит дубликат | **partial**: не ищет в литературе автоматически |
| 10 | независимое ревью дизайна до прогона | DESIGNER:15-16 | код есть, 0 применений | G003 + G010, `review.json` с sha дизайна | **implemented** (гейт), **missing** (нет ни одного ревью) |
| 11 | prereg заморожен до прогона | DESIGNER, MAIN | DQ6-only | G004 + R007 | **implemented** |
| 12 | бюджет и область прогона | rights:309-316 | нигде | `experiment-campaigns/v1` + G002 | **implemented** (схема+гейт), **missing** (активной кампании нет) |
| 13 | stopping rule серии | нет | 9 прогонов без правила | метрика M6 + `unreviewed_series` | **partial**: детектор есть, правило должен утвердить main |
| 14 | четыре уровня доверия | CHARTER §9, ANALYST:107 | `manual` на всё | паспорт вычисляет `self_reported`/`mechanically_checked`/`independently_reproduced`/`trusted_reproduced` | **implemented** (паспорт), **missing** (trusted runner) |
| 15 | Evidence Integration в KG | CHARTER §6, MAIN | 0/9 бандлов | паспорт → предложение в `lab/state/evidence-inbox/` | **implemented** (предложение), **partial** (слияние — вручную main) |
| 16 | Experiment Passport | нет | нет | `experiment-passport/v1` + билдер | **implemented** |
| 17 | Opportunity Engine | нет | очередь руками | `experiment_opportunity.py` | **implemented** |
| 18 | метрики научной полноты | METRICS.md | устарел, 14 manual | `experiment_metrics.py`, `--check` по HEAD | **implemented** |
| 19 | daily full-repo audit | ROLE:94-107, rights:281-295 | дублирует чужие роли | сужен до своего контура + немедленные сообщения | **implemented** (текст), **not_applicable** (полный аудит всего репо — зона main) |
| 20 | `.coord/` как канон | DESIGNER:87, ANALYST:106 | устаревшая ссылка | помечен legacy, живое состояние — `control.db` | **implemented** (документ) |
| 21 | trusted runner / candidate tree | CHARTER §3, §9 | отсутствует и признан | не подделывается; G009 даёт `NOT_APPLICABLE` | **not_applicable** (честная граница) |
| 22 | validator profile `experiments-v1` | profile JSON, CHARTER §9 | не запускается | не запускается; вместо него v2-гейт | **partial**: профиль остаётся заявкой |
| 23 | `review.json` рядом с бандлом | DESIGNER:15-16, MAIN:361 | не проверяется | паспорт читает и проверяет независимость | **implemented** (чтение), **missing** (файлов 0) |
| 24 | метрики не врут про ноль | METRICS.md | «0» без источника | прочерк вместо нуля, evidence path | **implemented** |
| 25 | legacy task/v1 читаем | CHARTER | да | да, v2 рядом | **implemented** |

## Что осталось заблокированным и почему

1. **Активная кампания.** Создать её может только владелец/main. Инструмент не выдаёт
   себе бюджет; пример лежит в `lab/policy/experiment-campaigns.example.json`.
2. **Доверенный runner.** Его нет; `trusted_reproduced` недостижим. Это записано, а не
   замаскировано.
3. **Слияние evidence в `kg/`.** `kg/` — protected canon; инструмент пишет только
   предложение, применяет main.
4. **Stopping rule для серий.** Детектор есть; порог и форму правила утверждает main.
5. **Три приоритетных дизайна** лежат черновиками в `docs/designs/` и честно получают
   `BLOCKED` от Pre-run Gate: нет драйверов и prereg. Это правильное состояние, а не
   ошибка.
