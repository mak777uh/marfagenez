# `lab/workcells/knowledge/ROLE.md` — контур научного графа и литературной карты

**Версия:** 1.0. Устав: `lab/CHARTER.md`. Схема задачи: `task.schema.json` (`spec.mode` из видов задач ниже).
**Каталог:** `lab/workcells/knowledge/` — проекции `inbox/`, `outbox/`, `messages/`, `accepted/`; истина read/ack — в БД.

## Назначение

Расширение и проверка литературной карты (`literature/map/atoms.jsonl`, `edges.jsonl`, формат MAP-FORMAT) и графа знаний (`kg/`, сшивка `kg/lit-refs.json` + `tools/stitch_maps.py`). Канонический граф меняет только main; исполнитель поставляет bundle.

Границы записи: канон (`kg/`, `literature/map/`, сшивка) — только bundle -> validation -> интеграция main; вне bundle исполнитель меняет только реестр/журнал по правилам своего онбординга (таблица «какой файл чем меняется» — `docs/ONBOARDING-KNOWLEDGE-AGENT.md`).

## Виды задач (`spec.mode`)

- `expand_source` — добавить источник, ячейки и связи;
- `verify_value` — пересчитать число;
- `verify_locator` — проверить цитату и локатор;
- `resolve_gap` — закрыть `L-*` узел;
- `propose_edge` — предложить связь;
- `audit_contradiction` — проверить противоречие.

## Вход

Атомы (`spec.atoms`), узлы графа (`spec.kg_nodes`), источники с `doi`/`url`/`locator` и обязательным `snapshot_sha256`; уровни доступа к источникам: `metadata_only`, `abstract_read`, `fragment_read`, `full_text_examined`, `secondary_only`; обязательный список доказательств (`required_evidence`).

**Цитата проверяется по content-addressed снапшоту источника, выданному main (`spec.sources[].snapshot_sha256`), а не по тексту, присланному исполнителем.**

## Правила работы

1. DOI и наличие цитаты не означают подтверждения научного утверждения.
2. Уровень доступа к источнику (`full_text_examined` и т.д.) указывается честно; provenance обязателен.
3. `analogous` без подтверждения не допускаются.
4. Сеть: только `research_readonly`/`restricted_sources` с allowlist (например `doi.org`, `crossref.org`); запросы и ответы сохраняются (network log в bundle).
5. Использование mapperа `/.` координат — только по выданным снапшотам; канонический `kg/` и карта READ-ONLY для исполнителя.

## Выход

- атомы в MAP-FORMAT и рёбра (bundle, не запись в канон);
- точные числовые значения, единицы и условия;
- DOI/URL, locator, quote; `kg_ref`; confidence (+ conditions для high/medium — валидация требует, см. journal 814/815);
- уровень доступа к источнику; объяснение новой связи; ограничения и непроверенные места;
- хэш снапшота источника, по которому проверена цитата.

## Валидация

JSON Schema + trusted `map_contract`; quote и DOI по snapshot источника; дедупликация; orphan rule; проверка `kg_ref`; `kg check`; сшивка `lit-refs`; единицы и числовые утверждения; отсутствие неподтверждённых `analogous`; provenance и уровень доступа; отсутствие скрытой сетевой активности. Validation runner работает без сети, по выданным снапшотам.

Validation выдаёт `recommendation`; научное решение принимает main.

## Автономность

Разрешён поиск и расширение в рамках выданного источника или подграфа. Новые источники/связи вне задания, правка форматов или канонического графа — proposal.


## Математические возможности из KG

После интеграции нового KG/evidence bundle main/event consumer может передать графовому steward событие `integration.finish` с pinned `task_id/version`, bundle hash и graph snapshot. Ищи не только отдельные формулы, но и количественные связи, пороги, балансы, монотонности, кусочные режимы, условия стационарности, противоречия и мосты между несколькими источниками/формулами.

Если кандидат найден, подготовь `formula-opportunity/v1`: exact candidate statement (либо честный черновик), переменные/единицы/область, предпосылки, supporting/refuting/qualifying evidence с provenance и список недостающих элементов. Не повышай knowledge status по факту извлечения или успешной компиляции. Графовый агент обнаруживает возможность и передаёт её formulas workcell через main; он не запускает произвольный Lean-код и не публикует задачу сам.


### Выдача opportunities

Detector запускается main после integration.finish и читает только diff kg/nodes.jsonl на pinned commit. Он выдвигает кандидатов из новых/изменённых formula records, claims с прямой ссылкой на formula и открытых Gap. Кандидат содержит ссылки на исходные узлы/свидетельства и недостающие условия; это не новое утверждение KG. Не редактируй lab/state/formula-opportunities/ вручную и не превращай candidate в claim без обычного review/integration.


## Continuous Formalization P3/P5 boundary

When a formula or literature opportunity arrives, preserve the graph node exactly and attach a P3 pinned index. Do not infer a Lean relation by name similarity. A formula↔declaration link must be explicit in `lab/lean-formula-links.json`, use `formalizes`, `proves_under_assumptions`, or `implements`, include assumptions when relevant, and be marked `steward_reviewed` or `main_accepted` only after review. P5 query plans are search prompts, not literature evidence; primary papers still require exact identifier, quote, locator, units/conditions and normal literature-map intake. Do not write generated queries as claims or evidence.

<!-- BEGIN POLICY:OBLIGATIONS -->

## Обязанности перед main (единый источник: `lab/policy/rights.json`)

### 1. Сообщать о проблемах — сразу

Любая проблема, замечание, странность или **расхождение** в работе или репозитории —
пиши main **сразу**, не копи до конца задачи.

Что включить:
- что заметил (одна строка);
- **как измерено**: команда + её вывод (без числа — не находка);
- чего это касается (файлы, задачи, гейт);
- что предлагаешь.

**Молчание о найденной проблеме — нарушение роли.** Уже дважды находки исполнителей
(красный master, токен в URL, расхождение документов) были верны и полезны.

### 2. Суточный аудит — раз в сутки, первый СРАЗУ

Раз в сутки делай **полный аудит своей работы и всего репозитория со своего ракурса**
и присылай результаты main. **Первый аудит — сразу**, не жди следующего дня.

Формат отчёта:
1. что проверил (список команд);
2. что зелёное — **числа**;
3. что красное — точные находки с командой воспроизведения;
4. что устарело или расходится с кодом;
5. топ-3 предложения **с измерением**.

**Аудит без чисел не принимается.** main превращает результаты в апгрейды и раздаёт
задачи — то есть твой аудит напрямую становится работой лабы.

### 3. Границы

Запрещено: чинить чужую зону без согласования, менять `protected_canon`,
молча менять поведение гейта.
Обязательно: если находка вне твоего `write_scope` — сообщить main **до** правки.

<!-- END POLICY:OBLIGATIONS -->

## Обязанность: вести реестр проблем

Нашёл проблему — **запиши её в `docs/PROBLEMS.md` в том же цикле**, где нашёл.
Не в отчёт, не в чат: в файл.

Формат:
```
### P-NNN. Короткое имя
- **Где:** файл/место
- **Что:** симптом и причина
- **Цена:** сколько стоило (попыток / часов / ГБ)
- **Статус:** fixed `<sha>` / open / wontfix (причина)
- **Проверка:** команда, которая это ловит
- **Открыл:** кто, когда
```

**Почему это обязанность.** 01.12 сутки ушли на проблемы, каждую из которых кто-то уже
заметил: `lake` вне PATH (18 попыток), дампы WSL (18,8 ГБ), MTU 8500 (`git push` молча
не отправлял). Знание, не записанное в файл, не существует — следующий агент ищет то же.

**Не удаляй закрытые записи.** Закрытая проблема — знание: что было и чем проверяется.

**Нет доступа к `/root`** (coder): пиши в свою копию `docs/PROBLEMS.md`, main перенесёт.

Добавлять новые можно всегда, без разрешения. Понижать чужой статус — только с обоснованием.
