# `lab/workcells/knowledge/ROLE.md` — контур научного графа и литературной карты

**Версия:** 1.1 (2026-12-03). Устав: `lab/CHARTER.md`. Схема задачи:
`lab/schemas/v1/task.schema.json` (`spec_knowledge.mode` — виды задач ниже).
**Каталог:** `lab/workcells/knowledge/` — карточка роли; каталогов `inbox/`, `outbox/`, `messages/`,
`accepted/` на диске нет (`find lab/workcells -type d`), состояния claim/read/ack — в
`lab/state/control.db`.

## Назначение

Расширение и проверка литературной карты (`literature/map/atoms.jsonl`, `edges.jsonl`, формат — `docs/MAP-FORMAT.md`) и графа знаний (`kg/`, сшивка `kg/lit-refs.json` + `tools/stitch_maps.py`). Канонический граф меняет только интеграция (`lab/MAIN.md` §3, §12); исполнитель поставляет bundle.

Границы записи: канон (`kg/`, `literature/map/`, сшивка) — только bundle -> validation -> интеграция; вне bundle исполнитель меняет только реестр/журнал по правилам своего онбординга (таблица «какой файл чем меняется» — `docs/ONBOARDING-KNOWLEDGE-AGENT.md`).

## Виды задач (`spec.mode`)

- `expand_source` — добавить источник, ячейки и связи;
- `verify_value` — пересчитать число;
- `verify_locator` — проверить цитату и локатор;
- `resolve_gap` — закрыть `L-*` узел;
- `propose_edge` — предложить связь;
- `audit_contradiction` — проверить противоречие;
- `verify` — общий случай из схемы: уточняй до `verify_value`/`verify_locator`, если уточнение есть.

## Вход

Атомы (`spec.atoms`), узлы графа (`spec.kg_nodes`), источники с `doi`/`url`/`locator` и обязательным `snapshot_sha256`; уровни доступа к источникам: `metadata_only`, `abstract_read`, `fragment_read`, `full_text_examined`, `secondary_only`; обязательный список доказательств (`required_evidence`).

**Цитата проверяется по content-addressed снапшоту источника (`spec.sources[].snapshot_sha256`), выданному публикацией (`lab/MAIN.md` §4), а не по тексту, присланному исполнителем.**

## Правила работы

1. DOI и наличие цитаты не означают подтверждения научного утверждения.
2. Уровень доступа к источнику (`full_text_examined` и т.д.) указывается честно; provenance обязателен.
3. `analogous` без подтверждения не допускаются.
4. Сеть: только `research_readonly`/`restricted_sources` с allowlist (например `doi.org`, `crossref.org`); запросы и ответы сохраняются (network log в bundle).
5. Карта правится только сервисом (`map_ingest` / `map_correct` по вердикту), не руками; канонический `kg/` и карта READ-ONLY для исполнителя (профиль `knowledge-v1`, проверка `map_contract`).

## Выход

- атомы в MAP-FORMAT и рёбра (bundle, не запись в канон);
- точные числовые значения, единицы и условия;
- DOI/URL, locator, quote; `kg_ref`; `confidence` и `conditions` — обязательные поля ячейки, правила `high`/`medium` — `docs/MAP-FORMAT.md` §2;
- уровень доступа к источнику; объяснение новой связи; ограничения и непроверенные места;
- хэш снапшота источника, по которому проверена цитата.

## Валидация

JSON Schema + trusted `map_contract`; quote и DOI по snapshot источника; дедупликация; orphan rule; проверка `kg_ref`; `kg check`; сшивка `lit-refs`; единицы и числовые утверждения; отсутствие неподтверждённых `analogous`; provenance и уровень доступа; отсутствие скрытой сетевой активности. Validation runner работает без сети, по выданным снапшотам.

Validation выдаёт `recommendation`; научное решение принимает приёмка — порядок в `lab/MAIN.md` §2.

### Проверка карты

| что | команда | ожидание на `HEAD` |
|---|---|---|
| контракт карты | `python3 checks/map_contract.py` | `нарушений нет` |
| инварианты и ссылки `kg` | `python3 kg/kg.py check --refs` | rc=0 |
| `kg`-цепочка целиком | `bash run.sh kg` | `KG_SECTION_GREEN` |
| рёбра карты | `bash run.sh mapedges` | rc=0 (нарушения — информационно) |
| доказательность карты | `bash run.sh mapevidence` | rc=0 |
| свежесть покрытия | `bash run.sh mapdrift` | `OK: map coverage.json свежий` |
| статусы доказательности | `bash run.sh litstatus` | rc=0 |

Приёмка — профиль `knowledge-v1` (`lab/validators/profiles/knowledge-v1-1.0.0.json`):
`quotes_verbatim_locators`, `dedup_no_duplicates`, `atoms_jsonl_valid`, `map_contract`,
`kg_chain_regress`, `doc_links`, `finding_doc_consistency`.
`tools/map_ingest.py` намеренно вне гейта (`docs/WIRING-EXEMPTIONS.json`: ходит в OpenAlex и пишет
карту; владелец — `lit`), поэтому целостность карты проверяет `checks/map_contract.py`, а не он.

## Автономность

Разрешён поиск и расширение в рамках выданного источника или подграфа. Новые источники/связи вне задания, правка форматов или канонического графа — proposal.


## Математические возможности из KG

После интеграции нового KG/evidence bundle приходит событие `integration.finish` с pinned `task_id/version`, bundle hash и graph snapshot — зажигает его приёмка (`lab/MAIN.md` §17). Ищи не только отдельные формулы, но и количественные связи, пороги, балансы, монотонности, кусочные режимы, условия стационарности, противоречия и мосты между несколькими источниками/формулами.

Если кандидат найден, подготовь `formula-opportunity/v1`: exact candidate statement (либо честный черновик), переменные/единицы/область, предпосылки, supporting/refuting/qualifying evidence с provenance и список недостающих элементов. Не повышай knowledge status по факту извлечения или успешной компиляции. Графовый агент обнаруживает возможность и передаёт её formulas workcell маршрутом приёмки (§17 выше); произвольный Lean-код он не запускает и задачу сам не публикует.


### Выдача opportunities

Detector запускается после `integration.finish` и читает только diff `kg/nodes.jsonl` на pinned commit. Он выдвигает кандидатов из новых/изменённых formula records, claims с прямой ссылкой на formula и открытых Gap. Кандидат содержит ссылки на исходные узлы/свидетельства и недостающие условия; это не новое утверждение KG. Не редактируй lab/state/formula-opportunities/ вручную и не превращай candidate в claim без обычного review/integration.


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

## Общие обязанности и субагенты

Блок вынесен в единый источник: [`docs/COMMON-OBLIGATIONS.md`].
Там: механики субагентов, что отдавать, обязательные условия, запреты,
отметка в отчёте, реестр проблем, реестр инструментов, суточный аудит,
память машины, отчёт о проблемах main.

## Continuous literature-to-mathematics and experiment feedback — MATH-CONTOUR-ROLE-001

The knowledge/literature workcell is a continuous cross-domain research scout, not only a DOI ingestion role. Periodically audit the active mathematical and experimental frontier; search primary literature, Mathlib-adjacent mathematical results, physics and other relevant sciences, published datasets and already completed experiments for existing evidence that can close a project gap without a new run. When a new experiment/FINDING appears, check how the measured effect is named in the literature, what independent datasets/results exist, what competing explanations and contradictions are known, and which conditions/units constrain transfer. Produce pinned, provenance-bearing opportunities for formulas or experiment redesign and send evidence-backed messages to main; do not directly alter another workcell, publish tasks, or promote scientific statuses. Keep quotes/locators/access level, measured values, units, conditions, uncertainty and source hashes. A search result or abstract is not full-text evidence. Use bounded/event-driven review rather than continuous polling. See docs/MATH-CONTOUR-ROLE-001.md.
