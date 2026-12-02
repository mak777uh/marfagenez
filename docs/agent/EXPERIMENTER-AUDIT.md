# Аудит контура экспериментов

**Дата:** 2026-12-02. **HEAD:** `c69ea81143ad20c45af661a38bbd5cfbd4c378cf`. **Метод:** проверка кода, схем, БД и фактических
артефактов, а не чтение Markdown как обещания. Каждое число ниже воспроизводится командой.

## 1. Главный вывод

Контур экспериментов **описан лучше, чем исполнен**. Три разрыва определяют всё остальное:

1. **P0, автономия противоречит сама себе.** Один и тот же документ требует «только по
   явному приказу владельца» и одновременно разрешает прогон без приказа. Права
   (`rights.json`) ссылаются на решение `docs/DECISION-exper-experiment-autonomy.md`,
   которого **нет ни в одной ветке**. Агент, читающий контракт, не может вывести, что ему
   разрешено; любой выбор — нарушение одной из двух строк.
2. **Доверие завышено.** Все 13 записей валидации — `trust_level=manual`; 8 принятых
   решений не имеют ни одной записи `review_artifacts` (0 строк); 6 из 13 «sandbox
   digests» — текст-заглушка `local-wsl-vm-root (no sandbox image)`. «Проверено» в
   отчётах означает «main вызвал `record_validation` в своём процессе», а не
   независимое воспроизведение.
3. **Результаты не интегрированы.** 9 бандлов DQ7I…DQ7Q, ~14 часов прогонов, **0 узлов**
   в `kg/nodes.jsonl`; 0 записей review; серия не имеет stopping rule; `DESIGN-QUEUE.md`
   (снапшот 01.12) не знает ни об одном из них; `METRICS.md` устарел на 2 коммита.

## 2. Что действительно проверяется до прогона

Сегодня перед confirmatory-прогоном выполняется **только** `publish_task`:
`lab/service/control.py:700-779` проверяет 4 поля `spec` (`mode`, `hypothesis`,
`controls`, `falsification`), три контроля и форму write_scope. Всё остальное —
текст:

| Проверка | Где заявлена | Чем исполняется | Статус |
|---|---|---|---|
| `controls.sham` обязателен | DESIGNER:51, ANALYST:48, MAIN:300 | схемы нет, `checks/contract.py:57` знает 3 контроля | **missing** |
| `analysis_plan` | DESIGNER:54, MAIN:300 | ни один сервисный чек | **missing** (5/29 задач без него) |
| `discriminating_prediction` | DESIGNER:62, MAIN:278 | только `prereg_check_method.py` для `docs/prereg` | **partial** (0/29 задач) |
| `decision_delta` | DESIGNER:64, MAIN:302 | там же | **missing** (0/29) |
| `formula_context` | ROLE:62, DESIGNER:57 | поле опционально, не в `required` | **partial** (0/29) |
| prior-work поиск | DESIGNER:31-32,82-83 | нет; `publish_task` сразу ставит `ready` | **missing** |
| независимый ревьюер | review.schema, v2_ops.py:1135 | код есть, 0 применений | **implemented, unused** |
| `review.json` рядом с бандлом | DESIGNER:15-16, MAIN:361 | файл не проверяется; `reviewed_object_sha` не сверяется | **missing** |
| frozen prereg до прогона | DESIGNER, MAIN | только DQ6-специфичный `dq6_make_plan.py` | **partial** |
| owner order на каждый прогон | MAIN:346-347 | нигде | **missing, противоречит** |
| self-service без приказа | rights.json:309-316 | нигде не читается | **missing, противоречит** |

## 3. Пять точных противоречий

**П1. Приказ владельца: нужен и не нужен — в одном файле, в одном коммите.**
- `lab/MAIN.md:346-347`: «Прогон запускается только по явному приказу владельца
  „гоняй эксперименты“ (INV-13 v2, C-11) — ни designer, ни analyst его не запускают.»
- `lab/MAIN.md:335-336`: «executant прогоняет 2–3 часа САМ (автономия 01.12, INV-13 v2);
  приказ владельца НЕ требуется на каждый прогон».
- `lab/workcells/experiments/DESIGNER.md:79-81`: «Прогон — только по явному приказу
  владельца … Прогон после публикации делает исполнитель сам».
- Коммит `4b06f361` добавил вторую половину и не тронул первую.

**П2. Публикация: запрещена, разрешена и «только main» одновременно.**
- `lab/policy/rights.json:265`: `"publish_tasks": false`.
- `lab/policy/rights.json:309`: `"self_service": true` в том же объекте роли.
- `lab/CHARTER.md:16`: task version публикует main; ни одна строка таблицы ролей не даёт
  публикацию exper.
- `lab/MAIN.md:87`: «Exper сам пишет дизайн эксперимента и публикует его».

**П3. Валидация: не нужна и обязательна.**
- `lab/policy/rights.json:312`: `"validation_required": false`.
- `lab/service/v2_ops.py:1264,1283-1286`: приёмка требует `validation_id` и
  `validation_actor == "validation-service"`.
- `lab/CHARTER.md:100`: `record_validation` обязан вызываться доверенным runner.
- В БД у каждого из 8 accepted есть `VAL-*`.

**П4. Обязательные поля, которых нет в схеме.**
- `task.schema.json:231-236`: required только `mode`, `hypothesis`, `controls`,
  `falsification`; `:267-273` — три контроля; `:237` `additionalProperties: true`.
- DESIGNER:51-65 и MAIN:299-303 объявляют обязательными `sham`, `analysis_plan`,
  `discriminating_prediction`, `decision_delta`.
- Данные: 0/29 task versions содержат `discriminating_prediction`, `decision_delta`,
  `formula_context`; 5/29 без `analysis_plan`.

**П5. Независимость «видна в файле» и не проверяется.**
- DESIGNER:15-16: «Независимость видна в файле … `review.json` с `reviewer_id != author_id`».
- MAIN:361: «`review.json` существует и его `reviewed_object_sha` совпадает с бандлом».
- `v2_ops.py:1197` пишет `reviewed_object_sha` без сверки; `record_review` проверяет
  только `reviewer_id==actor` и `author_id==agent_id`.
- `review_artifacts` = 0 строк, accepted = 8 (все до появления гейта `3c608cfe`).

## 4. Доверие: измеренные числа

| Метрика | Значение | Команда |
|---|---|---|
| validations всего | 13 | `SELECT COUNT(*) FROM validations` |
| `trust_level=manual` | 13 | `GROUP BY trust_level` |
| `local_build` / `two_independent_builds` | 0 / 0 | там же |
| `review_artifacts` | 0 | `SELECT COUNT(*) FROM review_artifacts` |
| accepted без review | 8 из 8 | `decisions` LEFT JOIN `review_artifacts` |
| sandbox digest — заглушка | 6 из 13 | `json_extract(payload_json,'$.sandbox_image_digest')` |
| trusted runner для experiments | отсутствует | `grep -rn "experiments-v1" --include=*.py` → 0 вне тестов |
| candidate tree executor | только Lean-прототип, не зарегистрирован | `head -8 lab/validators/lean_candidate_runner.py` |

CHARTER §9 сам это признаёт: «этот слой … пока не запускает зарегистрированные validator
profiles, sandbox/candidate tree, `git apply` или trusted final gates» (`CHARTER.md:102`).

## 5. Интеграция: измеренные числа

| Метрика | Значение |
|---|---|
| бандлов результатов | 9 (DQ7I…DQ7Q) |
| с PREREG / FINDING / DEVIATIONS | 9 / 9 / 9 |
| с raw CSV | 6 из 9 (DQ7O, DQ7P, DQ7Q без CSV) |
| с анализатором | 7 из 9 |
| с `review.json` | **0 из 9** |
| с валидным `controls.json` | 0 из 9 (файла нет ни в одном) |
| упомянуты в `kg/nodes.jsonl` | **0 из 9** |
| в task/submission/validation pipeline | **0** |
| stopping rule серии | отсутствует |
| длительность серии | 2026-12-01T21:51 → 2026-12-02T11:51 (~14 ч) |
| METRICS.md HEAD | `829c76b7` ≠ `c69ea81143ad20c45af661a38bbd5cfbd4c378cf`, `--check` rc=1 |
| DESIGN-QUEUE снапшот | 2026-12-01 v3, DQ7I…Q = 0 упоминаний |

## 6. Что НЕ является проблемой (не чинить)

- **Разделение DESIGNER/ANALYST** — верное; его надо усилить, а не переделывать.
- **Пререгистрация и отрицательный результат** — работают; `prereg_check_method --all`
  даёт 6 файлов, 0 невалидных, rc=0.
- **Три контроля fires/silent/specific** — реализованы в схеме и сервисе.
- **`reviewer_id != author_id`** — реализовано в коде; проблема в том, что не вызывается.
- **Отсутствие доверенного runner** — не баг, а честно признанная граница; чинить её
  подделкой `trust_level` нельзя.
- **Старые legacy task/v1** — остаются читаемыми; миграция не требуется.

## 7. Ограничения аудита

- Аудит read-only; ни один прогон не запускался, ни одна гипотеза не менялась.
- Числа сняты на `c69ea81143ad20c45af661a38bbd5cfbd4c378cf` в 2026-12-02; дерево грязное (незакоммиченные Lean-модули),
  поэтому индексы, читающие git-дерево, могут отставать от рабочего.
- `control.db` читался в режиме `mode=ro`.
