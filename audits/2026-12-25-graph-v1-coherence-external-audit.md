# Внешний аудит: Graph V1 и целостность Marfagenez

**ID:** `EXT-AUDIT-GRAPH-V1-COHERENCE-001`  
**Дата проверки:** 2026-12-25  
**Репозиторий:** [mak777uh/marfagenez](https://github.com/mak777uh/marfagenez)  
**Проверяемый кодовый снимок:** [`86b0e9bf076ac229ec7c51bc686aa9127a3b4ced`](https://github.com/mak777uh/marfagenez/commit/86b0e9bf076ac229ec7c51bc686aa9127a3b4ced)  
**Ветка/HEAD на момент проверки:** `plan/agent-first-20261224` / `27c5fc7f156d4b2469f4f1ee64445c2988d42c54` (тот же HEAD наблюдался у `master`).  
**Исходный бриф:** [`audits/2026-12-25-graph-v1-coherence-audit-brief.md`](https://github.com/mak777uh/marfagenez/blob/master/audits/2026-12-25-graph-v1-coherence-audit-brief.md)

> Это независимая статическая проверка Git-снимка, контрактов, SQL-схемы и исходников, а также внешних спецификаций на 25.12.2026. Я не запускал `run.ps1 verify`, Lean, старые runtime/скрипты и recovered-материалы. Число `234 PASS` взято из опубликованного Wave 0 отчёта, а не из нового запуска в этой среде. Локальная `C:\MarfagenezData\workbench.db` не была доступна; выводы о runtime-данных относятся к описанному в репозитории состоянию и требуют локального подтверждения.

---

## 1. Краткий вердикт

### Решение

**D1–D8 можно сохранить как основу Graph V1.** В изученных материалах я не нашёл доказанного противоречия, которое требовало бы пересматривать принятые владельцем решения DEC-0020/0021. Особенно правильны четыре границы:

1. математическое утверждение, его формальное доказательство, эмпирическое свидетельство и библиографическая ссылка — разные объекты;
2. `accepted` — запись о принятии/курации, а не поле «истина»;
3. Citation не доказывает `supports`; связь источника с утверждением должна проходить через passage/locator и отдельную stance-проверку;
4. старые epistemic/review статусы не наследуются при миграции.

**Можно замораживать семантический каркас, но пока нельзя объявлять замороженными ни полную SQL-схему, ни сквозную реализацию.** Основной технический блокер не в выборе онтологии, а в том, что нынешняя инфраструктура ещё не гарантирует ссылки, принятие результата и воспроизводимость связей через все подсистемы.

### Блокирующие замечания

| ID | Severity | Замечание | Минимальное действие |
|---|---|---|---|
| `COH-MF-01` | **must-fix** | `work done` не требует результата и не проверяет acceptance criteria; `accepted_at` добавлен в схему, но из исследованного обработчика не выставляется. | Разделить `done/submitted` и `accepted`; требовать typed result/evidence, acceptance check или явный waiver с актором и rationale. |
| `COH-MF-02` | **must-fix** | Общие ссылки между доменами — в основном непрозрачные строки/JSON (`result_ref`, `evidence_ref`, `target_id`, `snapshot_ref`, `outputs_json`). | Ввести минимальный реестр типизированных объектов и таблицу typed cross-reference, не заменяя доменные словари рёбер. |
| `COH-MF-03` | **must-fix** | Hash-chained `event` существует, но текущая реализация не является доказанным event-sourced хранилищем: restore проверяет цепь, но не воспроизводит графовые проекции. | Уточнить границу: сначала обеспечить replay/rebuild хотя бы для новых Graph V1 projections и тестировать его на чистой БД. До этого называть event журналом, а не источником истины для всех таблиц. |
| `COH-MF-04` | **must-fix** | `audit close` означает лишь «каждый блок получил disposition», а не «каждое принятое замечание превращено в работу/решение или мотивированно отложено». | Добавить link disposition → goal/work/decision/waiver и отдельный follow-through coverage. |
| `GRAPH-PILOT-01` | **must-fix для пилота C-007** | В пояснении к старому C-007 есть арифметическая ошибка: `1/(m+1)` при `m=2` равно `1/3`, а не `2`. | Перепроверить исходное statement и контрпример по первичным определениям; сохранить ошибочную legacy-строку только в provenance/quarantine. |

После этих изменений и успешного D8 vertical slice **V1 можно заморозить**. Не следует откладывать весь граф до построения универсального event sourcing или глобальной онтологии: достаточно сделать доказуемыми критические сквозные контракты.

---

## 2. Что в системе уже реально связано

### 2.1 Реальные механизмы

По опубликованному Wave 0 отчёту и исходникам уже реализованы:

- одна SQLite Workbench с `goal`, `cabinet`, `work_item`, `attempt`, `message`, `artifact`, `checkpoint`, `event`, audit и экспериментальными таблицами;
- транзакционная запись ключевых событий вместе с изменением состояния, hash chain и `event verify`;
- явный actor для части мутаций, WorkItem ownership/FSM guards, lease/heartbeat/handoff, idempotency для сообщений;
- CAS на SHA-256, проверка missing/mismatch/orphan artifact, backup/restore;
- Audit Ledger с разбиением audit на блоки, disposition и append-only `disposition_history`;
- `ContextBundle` с ролью, общей целью, открытыми goal, активными WorkItem, unread inbox, последними checkpoints и event cursor;
- Code Intelligence / MapDigest с привязкой к code inventory snapshot и базовым Git freshness signal;
- LabRunner, создающий RunManifest и записывающий stdout/stderr в CAS;
- goal export в Markdown, MCP stdio для части read и cabinet-bound mutation tools;
- базовые графовые таблицы и CLI-заготовки для math/publication/evidence.

Это уже не просто набор документов. Есть полезное операционное ядро, которое может сохранять задачи, распределять работу, фиксировать результаты и переживать перезапуск процесса.

### 2.2 Где связность пока только частичная

| Подсистема | Что есть | Чего пока не хватает |
|---|---|---|
| Workbench / roles | Кабинеты, роли, задачи, попытки, сообщения, checkpoints | Общей типизированной линии от задачи до любых доменных объектов и принятого результата |
| ContextBundle | Роль, goal, running/queued work, inbox, checkpoints, event cursor | Графового окружения, конфликтов, audit findings, stale dependencies, token budget и измеренного cold-start |
| Code Intelligence | Индекс/инвентаризация/coverage и snapshot id | Полной связи code snapshot → WorkItem → Commit → ProofRecord/Run → Assertion; freshness сейчас проще семантической свежести |
| Audit Ledger | Блоки, disposition, история, coverage и закрытие | Обязательного follow-up до goal/work/decision/change/test |
| Experiment | План, ресурс, run manifest, stdout/stderr CAS | Полного engine/environment pinning, input/seeds hash и воспроизводимого protocol-specific replay |
| MathGraph / Publication-Evidence | Таблицы/команды-заготовки | Graph V1 сущностей/ревизий/валидаторов и реального наполнения |
| Documentation | `goal export-md`, Git docs | Автоматического drift-check между БД и `GOAL-QUEUE.md`; однозначного канона для decision projection |
| Global health | `mzf status`, проверки отдельных подсистем | Единого набора stale/orphan/lag/aging/conflict показателей и одного owner brief |

### 2.3 Диаграмма фактической и целевой связности

```text
                         OWNER / PROJECT GOAL
                                  |
                           Goal Queue (SQLite)
                                  |
                          WorkItem + Acceptance
                                  |
                 Cabinet / Role -> Attempt / Session
                                  |
                  Event + Checkpoint + Message
                                  |
             +--------------------+--------------------+
             |                    |                    |
          CodeGraph            MathGraph             Experiment
       Snapshot / Symbol      Assertion / Proof      Plan / Run
             |                    |                    |
             +--------------------+--------------------+
                                  |
                         Typed Cross-References
                                  |
          +-----------------------+-----------------------+
          |                       |                       |
       Publication              Evidence                  CAS
   Work / Version / DOI     Passage / Stance          Immutable bytes
          |                       |                       |
          +-----------------------+-----------------------+
                                  |
                       Decision / Audit Finding
                                  |
                       Follow-up Goal / WorkItem
                                  |
                    Tests / Revalidation / Report
                                  |
                      New context + next session
```

**Сплошной смысловой контур сейчас подтверждён только частями:** Goal → WorkItem → Cabinet/Attempt/Event; Experiment Plan → RunManifest → CAS stdout/stderr; Audit → Block → Disposition; CodeIntelligence → snapshot/inventory; ContextBundle → часть перечисленных сущностей. Стрелки WorkItem → Proof/Assertion/Evidence/Commit/Run/Audit follow-up и обратные пути пока не являются единым проверяемым контрактом.

---

## 3. Проверенные факты и внешние стандарты

Проверка внешних источников выполнена 25.12.2026. В таблице различаю факты провайдера и архитектурное заключение.

| Тема / утверждение | Статус | Проверенный источник | Уверенность / следствие |
|---|---|---|---|
| OpenAlex: данные бесплатны и опубликованы под CC0; бесплатный аккаунт даёт `$1/day` API usage; ключ полезен для реального сбора и нужен для cursor paging после первой страницы. | confirmed | [Pricing](https://help.openalex.org/access/pricing/), [Authentication](https://help.openalex.org/api/authentication/) | высокая. API-ключ в конфиге провайдера, но не в графе/commit; сохранять request budget/response metadata. |
| OpenAlex Concepts уже deprecated в пользу Topics; старое дерево не поддерживается. «Polite pool» и повышение лимитов через `mailto` прекращены в феврале 2026. | confirmed | [Deprecations](https://help.openalex.org/api/deprecations/), [Concepts](https://help.openalex.org/data/concepts/) | высокая. Не делать `Concepts` канонической тематической таксономией. Если тема понадобится, брать Topics как provider-specific hint. |
| OpenAlex Link types содержит 11 связей. `formalization` означает, что одна работа формально описывает часть содержания другой; отношение не удостоверяет объём покрытия, успешную проверку или правильность. | confirmed | [Link types](https://help.openalex.org/data/link-types/) | высокая. Только discovery hint; не ProofRecord и не статус `lean_checked`. |
| Crossref REST открытый, без регистрации; metadata включают update relationships и сведения о лицензиях/идентификаторах. Большинство библиографических metadata — свободно переиспользуемые факты/CC0, но abstracts могут оставаться под авторским/издательским copyright. | confirmed | [REST API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/), [Metadata licensing](https://www.crossref.org/documentation/retrieve-metadata/rest-api/rest-api-metadata-license-information/) | высокая. Work metadata можно хранить; abstract — отдельная проверка условий. |
| Crossref отображает Retraction Watch через `update-to` в notice и `updated-by` у исходной работы; source distinguishes `publisher` и `retraction-watch`. | confirmed | [Retraction Watch](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) | высокая. Нужен `WorkUpdate`/`ProviderSnapshot` и stale/recheck trigger, а не автоматическое удаление assertion. |
| DataCite различает связи версий `IsNewVersionOf`/`IsPreviousVersionOf` и `HasVersion`/`IsVersionOf`; API limits зависят от идентификации запроса (500/1000/3000 на 5 минут). | confirmed | [Versioning](https://support.datacite.org/docs/versioning), [Connecting to Works](https://support.datacite.org/docs/connecting-to-works), [Rate limits](https://support.datacite.org/docs/rate-limit) | высокая. Версии/связи provider-neutral нормализовать во внутренний registry; limit/retry оставлять в адаптере. |
| arXiv разрешает получать/сохранять/трансформировать descriptive metadata; legacy API/OAI/RSS ограничен одним запросом за 3 секунды и одним соединением. Контент e-print имеет отдельные ограничения и не равен свободному для повторной публикации. | confirmed | [arXiv API Terms](https://github.com/arXiv/arxiv-docs/blob/develop/source/help/api/tou.md) | высокая. Metadata first; PDF/CAS только после per-version license/rights check. |
| Europe PMC поддерживает metadata, citations/references, OA full-text и биомедицинские cross-links; доступ к full text зависит от OA/лицензии. | confirmed | [Europe PMC REST API](https://europepmc.org/RestfulWebService), [OA policy/API material](https://europepmc.org/downloads/openaccess) | средне-высокая. Полезный provider второго этапа для biology, не обязательная зависимость Graph V1. |
| OpenCitations COCI — отдельный DOI→DOI citation index поверх Crossref references; очень большой, но функционально частично дублирует Crossref. | confirmed | [COCI](https://github.com/opencitations/coci), [API](https://api.opencitations.net/index/v2/) | высокая. Добавлять только при измеренной потребности в покрытии/цитатном поиске. |
| Kùzu upstream GitHub repository archived 10 Oct 2025, read-only. | confirmed | [Kùzu repository](https://github.com/kuzudb/kuzu) | высокая. Не вводить как инфраструктурную зависимость; тем более Graph DB сейчас не нужна. |
| SQLite recursive CTE умеет обходить деревья и графы; FTS5 — встроенный полнотекстовый поиск, с unicode61/ascii/porter/trigram tokenizer options. | confirmed | [Recursive CTE](https://www.sqlite.org/lang_with.html), [FTS5](https://www.sqlite.org/fts5.html) | высокая. Для текущих 1.6k legacy nodes/1.6k edges и начального Graph V1 этого достаточно до benchmark-доказательства обратного. |
| PROV-O разделяет Entity, Activity, Agent и отношения происхождения/ответственности. | confirmed | [PROV-O](https://www.w3.org/TR/prov-o/) | высокая. Заимствовать vocabulary/поля, не вводить RDF runtime. |
| Nanopublications структурно отделяют assertion, provenance, publication info и head; Trusty URI проверяет содержимое через hash. | confirmed | [Nanopublication guidelines](https://nanopub.net/docs/guidelines/) | высокая. Хороший шаблон для JSON/CAS package; не причина внедрять RDF. |
| CiTO 2.9.2 — OWL2 DL онтология для типа/интенции citation между публикациями. | confirmed | [CiTO 2.9.2](https://sparontologies.github.io/cito/current/cito) | высокая. Не заменяет evidence-passage → assertion stance, что уже верно закреплено в DEC-0020. |
| W3C Web Annotation описывает `TextQuoteSelector` (exact/prefix/suffix) и `TextPositionSelector` (start inclusive, end exclusive, 0-based); позиция хрупка при изменении документа. | confirmed | [Web Annotation Data Model](https://www.w3.org/TR/annotation-model/) | высокая. Сохранять normalized quote/position, version hash и метод нормализации вместе. |
| RO-Crate 1.2 — стабильная Recommendation, JSON-LD metadata package для обмена, публикации и повторного использования research objects. На сайте уже обозначена 1.3 как более новая текущая версия. | confirmed | [RO-Crate 1.2](https://www.researchobject.org/ro-crate/specification/1.2/), [versions](https://www.researchobject.org/ro-crate/specification) | высокая. Для v1 экспортировать пакет позже; не делать внутренней моделью. При реализации exporter выбрать актуальный профиль/версию. |
| OpenMath 2.0 Revision 2 — действующий нормативный стандарт семантического представления математических объектов; MathML 4.0 опубликован 22.12.2026 как Working Draft, не Recommendation. | confirmed | [OpenMath](https://openmath.org/standard/), [MathML 4.0 WD](https://www.w3.org/TR/mathml4/) | высокая. Хранить LaTeX/original + AST/Content MathML/OpenMath там, где parser подтверждает смысл; WD MathML не объявлять каноном. |
| Lean `leanchecker` встроен в toolchain начиная с v4.28; `#print axioms` обнаруживает `sorryAx`, `_native` и custom axioms; стандартные `propext`, `Classical.choice`, `Quot.sound` — обычный набор Lean. | confirmed | [lean4checker deprecation / built-in](https://github.com/leanprover/lean4checker), [Lean proof validation](https://lean-lang.org/doc/reference/latest/ValidatingProofs/), [Axioms](https://lean-lang.org/doc/reference/latest/Axioms) | высокая. Использовать текущие встроенные инструменты и явно хранить axiom report. `native_decide` требует отдельного waiver/обоснования. |
| `5d8b306e…` отсутствует в удалённой истории репозитория. | **refuted** | GitHub compare: [`6cacb8f… → 5d8b306…`](https://github.com/mak777uh/marfagenez/compare/6cacb8f7d13f7c2675c3c529e033e4782a521ccb...5d8b306e4a270069129009051b80b32e2fd48327), [`5d8b306… → 86b0e…`](https://github.com/mak777uh/marfagenez/compare/5d8b306e4a270069129009051b80b32e2fd48327...86b0e9bf076ac229ec7c51bc686aa9127a3b4ced) | высокая для GitHub remote: SHA существует и является предком снимка. Может быть верно лишь для конкретной локальной копии/неполной истории; локально проверить нельзя. |
| Blob `kg/claims.jsonl` у архива `6cacb8…` и копии `marfagenez1/kg/claims.jsonl` совпадает. | confirmed | GitHub Contents API: SHA обоих blob `7a959af018decb46c4374c9116e50c6fec6a4741`; snapshot copy checked at `86b0e…` | высокая для указанного файла. Это не доказывает идентичность всего дерева; tree SHA из README следует проверять отдельно. |

---

## 4. Adversarial review D1–D8

| Decision | Verdict | Замечание / минимальная защита |
|---|---|---|
| **D1-C — Concept / Assertion / ProofRecord / EvidenceRef** | **accept** | Хорошая минимальная онтология. `Assertion.kind` должен быть контролируемым enum, не произвольной строкой. Definition как Assertion + `defines` к Concept — корректно. Различать Assertion (содержание) и Revision (неизменяемая редакция текста). |
| **D2-C — отдельные словари рёбер** | **accept** | Оставить три отдельные relation registries: logical math edges, proof mapping, scientific stance; Citation — собственная таблица/отношение между Works. Добавить relation schema: domain/range, inverse, symmetry, acyclic?, whether needs evidence/decision_delta, allowed lifecycle. Не делать один универсальный `edge_type`. |
| **D3-C — accepted ≠ truth** | **accept** | Не добавлять `truth`/общий score. Независимые измерения: review/admission, proof verification, computational run, evidence passage inspection, stance review, publication status. Derived views обязаны быть `as_of_event_cursor` и выдавать `UNKNOWN`/`STALE`, а не сохранять вычисленную «истину». |
| **D4-C — legacy quarantine** | **accept** | Обязательное разделение импортированных текстов/provenance и новых статусов. Для каждого migrated object: `legacy_source_id`, `source_commit/tree`, `source_file_hash`, `mapping_rule_version`, `review_state=candidate/deferred`. Старые поля только внутри `legacy_payload`, не копировать в текущие enum. |
| **D5-C — bounded contexts и одна БД** | **accept with implementation constraint** | Не позволять общей Assertion таблице стирать domain distinction. Практичный вариант: общий `object_registry`/Assertion header с `domain`, плюс отдельные `math_assertion_detail` и `empirical_assertion_detail` (1:1) с CHECK/trigger/validator. Имеющиеся domain-specific таблицы остаются хозяевами своих полей. |
| **D6-C — locator/stance verification** | **accept with clarification** | `locator_verified` — проверяемая точность фрагмента на конкретной версии; `stance_verified` — семантическое суждение о связи passage→assertion. Review должен иметь автора, reviewer, rationale, decision_delta, source revision и timestamp. Я бы не превращал это в универсальный второй reviewer gate для каждого утверждения: DEC-0008 оставляет Main автономным. Независимая проверка применяется к семантическому stance, где это установлено D6; владелец делает spot-audit. |
| **D7-C — SQLite + CAS, events, projections** | **accept as target; implementation blocker** | Текущая реализация ещё не выполняет D7 полностью. `event` hash chain записывает тип/JSON/timestamp, но не полноценный versioned aggregate event; restore проверяет hash chain и целостность, но не восстанавливает graph projections replay-ем. Нужны event schema version, aggregate identity/revision, actor, correlation/causation, idempotency key, CAS payload ref и deterministic projector test. |
| **D8-C — пять пилотных объектов** | **accept with order** | Представительные: `DEF-11` проверяет definitions/Lean; `F-013` — условную формулу/приближение и assumption; `F-018`+`C-007` — counterexample/refutation; `L-042` — Work/WorkVersion/locator/rights. Но перед пилотом нужно перепроверить арифметику C-007 и снять legacy статусы. |

### Дополнительные правила отношений

- `supersedes`: направленное отношение с проверкой на цикл; не использовать для простого уточнения без смыслового изменения.
- `depends_on`: направленный relation; для графа формальных предпосылок/доказательств требовать DAG. Если две формулировки взаимно эквивалентны, применять `equivalent_to`, а не циклическую пару `depends_on`.
- `equivalent_to`: симметричное, но не автоматическое relation; фиксировать scope, assumptions и reviewer. Не выводить equivalence из одинакового display text.
- `contradicts`: не удаляет и не разрешает ни одну сторону. Оба Assertion остаются; решение о том, что устарело/опровергнуто, — отдельное review/decision event.
- `defines`: направление должно быть закреплено единым контрактом (Concept defined by Assertion или Assertion defines Concept) и тестироваться inverse view. Не допускать двух параллельных смыслов `defines` в math и science.
- `formalizes` / `weaker_case` / `adjacent_model`: relation о соответствии формализации, а не доказательство equivalence или истины.

---

## 5. Lean ProofRecord: минимальный контракт

### 5.1 Обязательные поля ProofRecord revision

| Поле | Что фиксировать | Почему |
|---|---|---|
| `lean_version` | Полное значение из `lean-toolchain` | Версия ядра/компилятора меняет воспроизводимость. |
| `lakefile_sha256` + `lake_manifest_sha256` | Сырые хэши файлов и сохранённые содержимые версии | Lock-файл фиксирует реальные зависимости, а не только `mathlib` как имя. |
| `package_revisions[]` | URL, package name, точный git revision, package manifest hash | Mathlib и транзитивные пакеты. |
| `source_ref` | CAS SHA256 файла / Git commit+path и blob/content hash | Код мог измениться между проверками. |
| `declaration` | fully qualified name, type/signature text, normalized type hash | Один source file может содержать много независимых деклараций. |
| `dependency_closure` | imports и, по возможности, theorem/declaration dependencies | Версия зависимостей участвует в результате. |
| `axiom_report` | Полный `#print axioms <decl>` для каждой заявленной декларации | Выявляет `sorryAx`, `_native`, custom axiom. |
| `verification_commands` | точная команда, рабочий каталог, args, exit code | Нужен replay, а не только badge. |
| `checker` | Lean kernel / `leanchecker` / `lake check`, tool version, mode | Отделяет обычную компиляцию от повторной kernel-проверки. |
| `result` | `kernel_checked`, `failed`, `incomplete`, `blocked`, `stale` + stdout/stderr CAS refs | Результат должен быть machine-readable. |
| `assumptions[]` | ссылки на Assumption revisions, включая domain/quantifier | Условия — часть смысла теоремы. |
| `executor` | cabinet/actor, OS, .NET/Lake/elan environment, timestamp | Воспроизводимость выполнения. |
| `non_vacuity` | witness/inhabited premise/negative control refs; что именно проверяется | Lean доказывает statement, но не соответствие intended meaning или содержательность постановки. |

### 5.2 Допустимые axioms и waiver

По умолчанию допустимы только стандартные Lean axioms `propext`, `Classical.choice`, `Quot.sound`. `sorryAx` — безусловный fail. `_native`/`Lean.trustCompiler` и пользовательские axioms — не молча допустимы: ProofRecord уходит в `checked_extra_axioms`/`waiver_required`, а waiver содержит владельца/ответственного, точное имя axiom, аргумент, область, срок/условие пересмотра. `native_decide` не считать эквивалентом маленького kernel-only proof: Lean docs прямо описывают compiler trust implication.

Использовать `lake env leanchecker` (доступен в toolchain начиная с Lean 4.28), а не устаревший внешний `lean4checker` репозиторий. Для особо важного модуля — kernel replay через `leanchecker --fresh` или соответствующий режим, но `leanchecker` не заменяет проверку корректности математической формулировки.

### 5.3 DEF-11: что подтверждено и что нет

Статически прочитанный `marfagenez1/laws/Medium/Organization.lean`:

- не содержит `import` строк;
- не содержит литералов `sorry`/`admit`;
- содержит определения `Enabled`, `Closed`, `UsedUp`, `Produced`, `SelfMaintaining`, `Organization` и theorem declarations;
- описывает COT-предикат как формальное определение и свойства, а не экспериментальный закон о мире.

Но есть три ограничения:

1. **Это не сборка.** Файл не запускался, `lake build`, `#print axioms` и `leanchecker` не выполнялись.
2. **Архивный toolchain не совпадает с текущей записью DEC-0019.** `marfagenez1/laws/lean-toolchain` содержит `leanprover/lean4:v4.36.0-rc2`; `lake-manifest.json` фиксирует mathlib `2ddf59c8f14245864e6c0ed227a2dab76b9efea2`. Отдельный `cslib-probe` — `v4.36.0` и другая версия mathlib. DEC-0019 при этом пишет о локально установленном Lean 4.33.1 и решении закрепить стабильную версию после проверки. Это archive evidence, не текущий активный pin.
3. В `docs/FORMULA-COT-ORGANIZATION.md` указано 43 theorem, а простой статический подсчёт theorem-подобных деклараций файла дал 47 совпадений; перед выпуском proof manifest следует генерировать список деклараций, а не полагаться на вручную написанный count.

**Рекомендация:** DEF-11 — правильный первый пилот именно потому, что `Organization.lean` не импортирует Mathlib. Создать новый крошечный pinned core-Lean project (toolchain из активного стабильного решения владельца, без `mathlib` зависимости), добавить manifest с file/declaration hash, `#print axioms`, kernel build и negative controls. Не переносить архивный `established` или `verified_agent` — начать с candidate, затем создать новые ProofRecord revisions по фактической проверке.

---

## 6. Пилот D8 и legacy mapping

| Объект | Что реально найдено в legacy | Риск / решение для новой модели |
|---|---|---|
| `DEF-11` | Definition COT-organization; теоремы Lean; `lean_sha256`; связь `analogous_to L-042`; формальный scope | Хороший первый объект. Новый Assertion kind=`definition`, Concept=`cot-organization`, ProofRecord на каждый проверенный declaration bundle, typed `defines` to Concept. Старый epistemic status — не импортировать. |
| `F-013` | Formula birth-death chain/median; `checked.kind=none`; evidence empty; `derived_from L-049,L-013`; приближения и численные примеры | Кандидат, не доказанный закон. Вынести точные assumptions (±1 birth-death, reflecting/absorbing boundary, constant p/q, normalization, asymptotic/approximation conditions), отделить равенство от `≈`, дать независимый расчёт и ProofRecord. |
| `F-018` | Formula exponent = inverse order of leading nonlinear term; two linear channels → exponent 1; two quadratic → 1/2; checked none | Хороший маленький формальный объект. Но не трактовать formula `ε=(a+b)x` как empirical law; формализовать условия `a,b` и возможную компенсацию/знак/ненулевость. |
| `C-007` | Claim `1/(m+1)`; legacy status `refuted`; cites F-018 and L-081; note says at `m=2` formula requires `2` | Пилот на `contradicts/refutes` только после исправления arithmetic contradiction. Новое Assertion формулировать строго и связывать с CounterexampleRecord (witness `m=2`, two linear channels, exponent result). Не наследовать `refuted`. |
| `L-042` | Legacy `kind=claim`; DOI `10.1007/s11538-006-9130-8`, title/year 2007; full-text examination declared; `papers/cot07-df.pdf` SHA `c011aa…`, rights label only “see source” | В новой модели — `Work`/`WorkVersion`, не Claim и не Math Assertion. Work metadata + DOI + URL + provider snapshot. EvidencePassage only for allowed short quotes with locator/hash; do not move full PDF into active CAS without explicit license/permission. `DEF-11` maps via `formalizes`/`defines` semantics with scope explicitly checked, not blind equivalence. |

### 6.1 Legacy import: переносить / не переносить

**Можно извлекать после revalidation:** текст, старый ID как alias, original source path, source commit, blob hash, source locator, declared assumptions, old relations as mapping candidates, quote/metadata where rights allow.

**Оставить только в `legacy_payload`:** `epistemic`, `provenance`, `evidence.strength`, `human_confirmed`, `verified_agent`, `legacy` booleans. Их нельзя использовать для текущих review/proof/evidence views.

**Только candidate/deferred:** old `supports/refutes/evidenced_by/analogous_to` relation candidates, `bridges`, `candidates`, `evidence_paths`, reachability reports, contradiction graphs, formula links. Преобразование названия старого ребра в новый enum не доказывает смысл.

**Quarantine:** всё содержимое `recovered-historical-intake/`; не исполнять и не считать источником действующих приоритетов.

### 6.2 Provenance commit/tree note

На удалённом GitHub `5d8b306e4a270069129009051b80b32e2fd48327` существует. GitHub compare показывает `6cacb8f7d13f7c2675c3c529e033e4782a521ccb` как предка `5d8b...`, а `5d8...` — предка `86b0e...`. Следовательно, фраза «отсутствует в локальной истории» не должна читаться как «этого commit нет в repo history». Если речь о локальной копии владельца, это может быть верно для shallow/missing local refs, но требует локальной команды `git cat-file -e 5d8...^{commit}` / `git merge-base --is-ancestor ...`; удалённая проверка этого не устанавливает.

Для `kg/claims.jsonl` подтверждено совпадение blob SHA источника `6cacb...` и архива `marfagenez1/` на проверенном снимке. Это подтверждает файл, не весь архивный tree. Для утверждения о полной неизменности архива продолжать проверять tree SHA целиком против объявленного `9b873e3...`.

---

## 7. System Coherence: ответы COH-01…COH-21

| ID | Рекомендованный ответ | Статус сегодня |
|---|---|---|
| **COH-01 — System of record** | Разделить канон по типам: Git — исходный код, ADR и owner decisions; SQLite — оперативные goals/work/roles/audit dispositions/attempts/events; CAS — неизменяемые bytes; CodeGraph — rebuildable index generation; Graph domain rows — projection от graph events/revisions; RunManifest — каноническая запись запуска, его входы/выходы — CAS. Не хранить две независимые writable правды. `GOAL-QUEUE.md` генерировать из SQLite; `DECISIONS.md` считать Git-каноном, а запись `decision` в SQLite — импортированной проекцией со ссылкой на commit/blob hash. | **частично**: разные источники уже существуют, но часть их authority не закреплена контрактом; markdown drift не проверяется. |
| **COH-02 — Spine links** | Общие: typed Object ID + object kind, Revision ID/hash, Event/actor/cabinet, Artifact/CAS ref, Provenance/Source locator, CrossReference. Domain-specific types/edges остаются отдельными. | **отсутствует как единый contract**: идентификаторы разрознены; много string refs. |
| **COH-03 — Role → work → result** | WorkItem создаётся Main с goal, scope, acceptance criteria, expected result types. Role claims → Attempt. Role submits artifact/result + evidence links; Main/defined reviewer accepts/rejects; `done` ≠ accepted. Все link targets доступны через единый `work show --lineage`. | **частично**: work lifecycle есть, но закрытие не требует result/acceptance. |
| **COH-04 — Change signals** | Event cursor + projection generation; изменения создают invalidation entries по dependency keys. Context bundles и health views получают delta; периодические scans дополняют событийные сигналы для внешних провайдеров и Git. Event bus не нужен. | **частично**: event chain и cursor есть, но consumer/projection invalidation нет. |
| **COH-05 — ContextBundle** | Один read transaction/snapshot cursor. Обязательное: role, project goal, owned active work + acceptance + attempt, pending/unacked message counts, latest relevant checkpoint, audit follow-up, linked object summary, unresolved conflict, stale/blocked dependency, next action. Ограничения — soft/hard token budget, section priority, `complete=false`, counts+ids omitted; не обрезать молча. | **частично**: есть role/goals/work/inbox/checkpoints/cursor; code map только по `--workspace`; нет graph/audit/stale/conflict/token policy. |
| **COH-06 — Cold-start** | Отдельный eval: стереть модельный контекст, дать только bundle + tools, попросить восстановить active goal, task owner, acceptance, blockers, conflicts, next action. Сравнить structured JSON с ground truth DB на одном snapshot. Критические поля — 100% точно; omissions должны быть явными. | **отсутствует как измерение**. |
| **COH-07 — Write authority** | Main — goal/queue/decisions/acceptance. Role cabinet — только свои task attempts/checkpoints/messages и candidate domain proposals. Graph domain mutations — proposal/revision event с actor; accept/reject по установленной authority. System — projection/rebuild/index/migration admin. | **частично**: explicit actor и часть role guards есть; graph proposal/review lifecycle ещё не определён исполняемыми тестами. |
| **COH-08 — Global map** | Один `mzf system brief`/`mzf health --json`: goals, active work, role/cabinet occupancy, pending audits, stale index/proof/evidence, runs, orphan artifacts/refs, unresolved conflicts, last backup and event head. Краткая карта выводится из DB queries, не ручной сводки LLM. | **отсутствует** как интегрированная карта. |
| **COH-09 — Observability** | Считать event integrity/head lag, backup age, CAS missing/mismatch/orphan, dangling typed refs, running lease age, queued age, inbox unacked, disposition follow-up gap, code snapshot age/coverage, proof replay age, evidence/provider freshness, failed runs, doc drift. Owner brief — один экран/JSON. | **частично**: отдельные checks и `status`/`artifact audit` есть, общий набор отсутствует. |
| **COH-10 — Staleness/decay** | Каждый derived object хранит `derived_from_revision_hashes[]`, tool/provider versions и `validated_at`. Изменение dependency создаёт `stale` state до revalidation; внешние источники требуют scheduled/on-demand re-fetch; missing data = UNKNOWN, не CURRENT. | **частично**: MapDigest git cleanliness heuristic; полноценная semantic dependency invalidation и proof/evidence stale нет. |
| **COH-11 — Audit → improvement** | Каждый audit block disposition `accept/modify` обязан иметь follow-up Goal/WorkItem/Decision link; `defer` обязан содержать rationale, owner, revisit condition/date; `reject`/`N/A` rationale. После work acceptance сохраняется change commit + test/report refs; audit close проверяет и disposition coverage, и follow-through coverage. | **частично**: disposition/history/close есть, link до исправления отсутствует. |
| **COH-12 — Self-improvement** | Разрешить learning через ретроспективы, lessons, workflow heuristics, generated tests, measured changes, предложения ADR. Запретить самовольное изменение policy/owner decisions/archive, снижение gate, автоматический accept и unbounded autonomous self-modification. | **частично**: DEC-0019/0020/0021 задают границы, но feedback loop в Workbench не структурирован. |
| **COH-13 — Docs vs DB** | `GOAL-QUEUE.md` — generated projection из SQLite, `--check` в verify. `DECISIONS.md` — Git/owner authority; БД decision table — imported projection, фиксирует commit+blob hash. Не позволять одинаковым объектам свободно редактироваться в двух местах. | **частично**: export есть, drift check нет; decision storage exists. |
| **COH-14 — Git ↔ runtime** | Создать `WorkspaceSnapshot` с repo identity, commit, dirty/untracked manifest hash, CodeGraph generation; связывать с WorkItem attempt, RunManifest, ProofRecord. Commit ID — immutable locator; branch name — mutable label only. | **частично**: MapDigest получает snapshot и HEAD heuristic, но не привязывает к attempt/run/proof. |
| **COH-15 — Cross-domain lineage** | Поддержать lineage через typed `object_link`: Goal → WorkItem → Attempt → Commit/CodeSnapshot/Artifact/Run/Proof/EvidencePassage → Assertion/WorkVersion → Decision/Audit disposition → new Goal. Запросить обе стороны (`incoming/outgoing`) и показывать каждую связь с relation type + provenance. | **в основном отсутствует**; локальные связи внутри domains есть. |
| **COH-16 — Contradictions** | Contradiction = сохранённое отношение двух Assertions/observations с scope, provenance, evidence refs, status/review. Resolution не удаляет сторону; decision указывает предпочтительный scope/снятие/ограничение. В ContextBundle включать conflicts, касающиеся текущего work item. | **отсутствует в новом графе**; legacy reports только candidate hints. |
| **COH-17 — Verify vs health** | `verify` — deterministic integrity/contracts: schema, FKs, typed refs, event/replay, docs sync, migration, CAS, basic freshness consistency. `health` — оперативная динамика: старые очереди, provider snapshot age, proof recheck age, stale index, backups. Stale должно блокировать использование как verified evidence, но не обязано ломать все build tests. | **частично**: verify есть; full freshness gates/health — нет. |
| **COH-18 — Owner visibility** | Owner sees compact first layer: project goal, active/blocked goals, active work by role, must-fix audit backlog, stale objects, unresolved conflicts, last successful backup/verify, next required decisions. Каждая цифра drill-down до records. | **отсутствует как целостный owner view**. |
| **COH-19 — Onboarding/start here** | Generated `SYSTEM-BRIEF.md`/`mzf context-bundle --role main` с links: current goal, commands, relevant docs, active tasks, hazards, unresolved decisions, freshness, next action. Keep `README/AGENTS/KERNEL` stable entrypoints and mark non-current docs explicitly. | **частично**: README and role context exist, но machine-generated state brief не собран. |
| **COH-20 — Scale/navigation** | Current scale: SQLite indexes + recursive CTE bounded by depth/node budget + FTS5 + typed ID search. Add backlinks and relation filters. Benchmark realistic graph before considering graph DB. No vectors as requirement. | **достаточно на старте**, but query indexes/limits still need implementation. |
| **COH-21 — Enforcement** | Автоматизировать FK/ref checks, work acceptance, audit follow-up, event/replay determinism, generated doc sync, freshness state. Оставить людям semantic judgment/decision, interpretation of scope, scientific novelty and waiver. | **частично**: база есть, но топовые safeguards пока не сквозные. |

---

## 8. Минимальный позвоночник (spine): 7 общих контрактов

Не вводить новый сервис. Это таблицы/поля/представления поверх существующих SQLite + CAS + Git.

### S1. Typed Object Registry

```text
object_registry(
  object_id TEXT PRIMARY KEY,
  object_kind TEXT NOT NULL,
  bounded_context TEXT NOT NULL,
  current_revision_id TEXT,
  lifecycle TEXT NOT NULL,
  created_at TEXT NOT NULL
)
```

Регистрация ключевых объектов: Goal, WorkItem, Attempt, Decision, AuditBlock, Concept, Assertion, ProofRecord, Work, WorkVersion, ProviderSnapshot, EvidencePassage, StanceEdge, Experiment, RunManifest, CodeSnapshot, Artifact. Это не один универсальный Node type; registry только обеспечивает identity/routing.

### S2. Immutable revisions + artifact

Каждая содержательная правка — новая revision с `revision_id`, `object_id`, `revision_no`, `content_sha256`, `schema_version`, `created_event_id`, `supersedes_revision_id`. Bytes хранятся в CAS при разрешённом хранении; большие JSON payloads canonicalized before hashing. Provider metadata snapshot rights сохраняются вместе с license/access metadata.

### S3. Versioned event envelope

Минимум:

```text
event_id, seq, event_type, event_schema_version,
aggregate_kind, aggregate_id, aggregate_revision,
actor_kind, actor_id, occurred_at,
correlation_id, causation_id, idempotency_key,
payload_json, payload_sha256, prev_hash, hash
```

Необходимо избегать текущей хеш-формулы с простым разделителем `|` для произвольных полей: использовать canonical JSON (RFC 8785/JCS) либо length-prefixed/domain-separated byte encoding. Сохранять `prev_hash` и детерминированную сериализацию. Запись события и изменение canonical state — одна транзакция.

### S4. Typed CrossReference

```text
object_link(
  link_id TEXT PRIMARY KEY,
  src_object_id TEXT NOT NULL REFERENCES object_registry,
  rel TEXT NOT NULL,
  dst_object_id TEXT NOT NULL REFERENCES object_registry,
  source_revision_id TEXT,
  provenance_event_id TEXT,
  status TEXT NOT NULL,
  rationale TEXT
)
```

`object_link` не заменяет `math_edge`, `proof_link`, `stance_edge`, `citation` и CodeGraph edges. Он обеспечивает кросс-доменные ссылки и типы объектов; relation allowlist определяет разрешённые kind pairs. Для сложных доказательных/научных связей доменная таблица несёт своё rationale, passage, decision_delta и review.

### S5. ArtifactRef / provenance

Один typed artifact pointer: SHA-256, size, media type, rights/access class, producer (actor/cabinet/run), producing event, source/snapshot. Не вся ссылка обязана указывать на локальные bytes: `external_locator` может хранить DOI/URL/provider ID, но это отдельный тип, не artifact hash.

### S6. Work acceptance contract

WorkItem связан с goal и ожидаемыми ссылками/результатами. `submitted` фиксирует итог роли; `accepted` — отдельное решение Main/установленного reviewer. `accepted` только когда result ref валиден и acceptance checks пройдены, либо сохранён explicit waiver с причиной/автором. Для исследования — разрешить UNKNOWN/BLOCKED как результаты, не разрешать их маскировать PASS.

### S7. Freshness/impact view

Каждый derived object хранит fingerprint от входов/версий: source commit/dirty manifest, toolchain, Lake manifest, provider snapshot version, source WorkVersion, parser build. Любое изменение dependency → `stale` until revalidated. `stale` и `unknown` — вычисляемые статусы/view, не ручные truth labels.

---

## 9. Топ-10 рисков фрагментации

| # | Сценарий отказа | Почему сейчас возможен | Контроль |
|---:|---|---|---|
| 1 | Роль отмечает работу done без артефакта/свидетельства; Main считает, что задача завершена | result_ref опционален; acceptance не обязателен | submitted/accepted FSM + result & acceptance gate |
| 2 | Audit finding получил disposition, но никогда не попал в queue | Audit close проверяет покрытие disposition, а не follow-up | disposition→work/goal/decision required |
| 3 | Работа ссылается на доказательство/прогон строкой, но target не существует или другого типа | refs в нескольких таблицах — произвольный text/JSON | object registry + typed link validator |
| 4 | Context reset забывает конфликт/важный audit blocker или обрезает inbox | bundle top 10 messages/top 5 checkpoints; нет omission counts/token policy | priority-aware bundle + explicit truncation manifest |
| 5 | Index помечен current, но code symbols/parser coverage изменились или dirty manifest другой | MapDigest cleanliness heuristic, не dependency-complete freshness | snapshot fingerprint + generation invalidation |
| 6 | Lean proof остаётся `lean_checked`, хотя поменялся toolchain/mathlib/imported theorem | в ProofRecord нет закреплённого replay manifest | pin toolchain, Lake manifest, dependency closure, stale on change |
| 7 | Paper corrected/retracted, но stance-edge продолжает выглядеть актуальным | provider updates не связаны с invalidation event | WorkUpdate event → stale affected passages/stances |
| 8 | Run stdout/stderr есть, но protocol/environment/inputs/seeds не позволяют повторить результат | LabRunner v0 запускает ad-hoc command и фиксирует ограниченные метаданные | typed RunManifest + env/input hashes + pinned engine |
| 9 | DB goal и Markdown queue расходятся; агент читает устаревшую цель | export есть, но automatic --check отсутствует | DB canonical queue + generated MD check |
| 10 | Graph event journal цел, но projection/graph tables не совпадают с событиями | restore integrity проверяет цепь, не rebuilds graph projections | projection replay tests and generation hash |

---

## 10. Механизмы enforcement с наибольшей отдачей

Пять механизмов — без event bus, graph DB, workflow engine или нового сервиса.

1. **`mzf link validate`** — проверяет every typed ref, allowed `(src_kind, relation, dst_kind)`, отсутствующие цели, циклы в DAG relations, alias collisions и dangling CAS refs. Вывод — детерминированный JSON с severity и path.
2. **`mzf work submit/accept`** — роль может submit result; Main принимает только с result ref, acceptance check и evidence/commit/run/proof refs, либо явным waiver. Старый `done` можно оставить compatibility alias только после строгого поведения.
3. **`mzf audit followup` + strengthened `audit close`** — каждое `accept/modify` disposition обязано ссылаться на Goal/WorkItem/Decision; `defer` требует rationale, owner и revisit condition; close выводит `disposition_coverage=100%` и `followup_coverage=100%` по применимым finding blocks.
4. **`mzf graph verify --replay`** — строит graph projections в scratch DB только из immutable graph events, сравнивает schema+projection digest; делает deterministic roundtrip test. Если event replay ещё отсутствует, честно маркировать graph tables as current transactional state, not replayable projection.
5. **`mzf health` / `mzf system brief` + generated-doc check** — один owner-readable health JSON/Markdown; `run.ps1 verify` проверяет deterministic invariants и `goal export-md --check`; dynamic age thresholds могут быть warning/STALE, а не ломать unrelated build tests.

### ContextBundle как durable memory

Рекомендую разделить payload на фиксированные tiers:

- **Tier 0 (всегда):** роль/кабинет, project goal, event cursor, active owned tasks, acceptance criteria, blocked state, next action.
- **Tier 1 (если есть):** unread message count+highest-priority items, latest checkpoint for owned task, linked decisions/audit findings, unresolved contradictions, stale dependencies, current code/graph snapshot ids.
- **Tier 2 (по запросу):** bounded graph neighbourhood, full event delta since cursor, proof/evidence lineage, long documents.

Каждый bundle сообщает `budget`, `used`, `complete`, `omitted_sections[]`, `omitted_counts`, `source_event_cursor`, `generated_at`. Возврат неполного bundle должен быть явным. Нельзя silently truncate важные sections и всё равно выдавать `ok=true` как будто контекст полный.

---

## 11. План внедрения на 30 дней

| Период | Изменение | Проверяемый DoD / метрика |
|---|---|---|
| **Дни 1–7** | Зафиксировать canonical ownership map; добавить ObjectRegistry/revision envelope и typed cross-reference; задать relation registry (domain/range/acyclic/inverse). Не делать массовый legacy import. | `mzf link validate` проходит fixtures; 0 dangling required refs; незаконная relation pair блокируется; relation cycles negative tests. |
| **Дни 8–14** | WorkItem `submit`/`accept`; обязательный typed result; audit follow-up links; queue MD generated/check; ContextBundle Tier 0/omission metadata. | 100% новых accepted work имеют result+acceptance actor+event; 100% применимых audit blocks имеют follow-up или typed defer; goal-doc drift=0. |
| **Дни 15–21** | Вертикальный Graph V1 slice: Concept/Assertion/ProofRecord + Work/WorkVersion/ProviderSnapshot/EvidencePassage/Stance/Citation; DEF-11 core-Learn pilot; L-042 rights-aware Work record; C-007/F-018 counterexample after correction; F-013 assumptions. | Reimport/roundtrip stable IDs; source locator verifies; accepted/proof status does not inherit legacy; Lean proof replay + axiom manifest; C-007 negative control. |
| **Дни 22–30** | Add provider adapters OpenAlex/Crossref/arXiv/DataCite; retraction/version fixture; stale propagation; event replay to scratch DB; health/system brief; cold-start eval. | all provider retries/backoff bounded; version/retraction invalidates affected stance; replay output hash stable; cold-start hard fields 100% exact; no silent omissions. |

### Предлагаемые метрики

- `accepted_work_with_result / all_accepted_work` = 100%; waivers counted separately.
- `audit_followup_coverage` = 100% for accept/modify, explicit defer for deferred findings.
- `dangling_typed_refs` = 0; `orphan_required_artifacts` = 0.
- `projection_replay_digest_match` = 100% for Graph V1 projections.
- `context_cold_start_exactness` = 100% on hard invariants (goal, owner, status, acceptance, blocking conflict, next action); omissions explicit.
- `stale_proof_revalidated_before_use` = 100%; `stale_evidence_reassessed_before_acceptance` = 100%.
- `goal_doc_drift` = 0.
- `run_replay_success_rate` tracked separately by engine; do not compress unlike engines into one score.

---

## 12. Provider order and standards adoption

### Recommended provider order

1. **OpenAlex** — search/discovery and works/link snapshots. Use current Topics, links and notices. Store provider-specific JSON snapshot/hash and budget metadata. Never elevate `formalization` to ProofRecord.
2. **Crossref** — DOI canonical metadata, `update-to` / `updated-by`, correction/retraction events, license metadata. Use its metadata as a reliable second lookup for DOI works.
3. **arXiv** — preprint id/version and metadata; adhere to request throttle and explicit content rights.
4. **DataCite** — data/software/project DOI and version/relation metadata. Particularly relevant when experiments publish datasets/code.
5. **Europe PMC** — add for biology-specific discovery and OA full text once a life-sciences task needs it.
6. **OpenCitations** — postpone until coverage benchmark shows Crossref+OpenAlex citations insufficient.

This sequence is sufficient for a small V1. It is not a universal bibliography or full literature mirror. Keep provider adapters independent, idempotent and allowed to fail; graph object identity must never depend on a provider’s internal ID alone.

### Что заимствовать из стандартов

| Стандарт | Внутреннее использование |
|---|---|
| PROV-O | Field semantics для source/activity/actor/wasDerivedFrom/wasGeneratedBy/wasAssociatedWith; без RDF. |
| Nanopublications | Assertion vs provenance vs publication metadata vs package head; immutable/content-addressed bundle. |
| CiTO | Только citation intent между Works, если нужно; не claim evidence. |
| Web Annotation | Quote+prefix/suffix+position locator; exact normalization algorithm + source hash/version. |
| RO-Crate | Будущий export/import bundle (начать с versioned profile), не внутренний DB. |
| OpenMath | Опциональный semantic AST для выражений, где парсер действительно знает symbol/operator semantics. |
| MathML 4 | Импорт/экспорт/notation; статус Working Draft в проверенной редакции. |
| OMDoc | Идеи structure/relations; не канонический internal schema. |
| SKG-IF / JSON-LD | Позже как interoperability export; сейчас не нуждается в обязательной зависимости. |

**LaTeX не должен быть единственной семантической формой** — он остаётся точной записью для display/provenance. Нельзя автоматически считать распарсенный AST эквивалентным оригинальной формуле без parser version и semantic review. Lean term — ещё одно представление, связанное typed mapping, но не автоматический proof-paper equivalence.

---

## 13. Минимальные вопросы владельцу

Не требуется переоткрывать DEC-0020/0021. Остались только три уточнения:

1. **`DECISIONS.md` canonical?** Рекомендую: да — Git/owner-approved source; SQLite `decision` — импортированная проекция с commit/blob provenance. Очередь Goals, наоборот, canonical в SQLite и Markdown генерируется.
2. **Кто принимает stance links?** Рекомендую применить D6 ровно к семантической проверке `EvidencePassage → Assertion`; не вводить универсальный второй reviewer для каждого WorkItem/Assertion и не менять DEC-0008. Main может быть reviewer из другого cabinet; owner делает spot-audit. Где Main сам был proposer и нет независимого cabinet, stance остаётся candidate до соответствующей проверки.
3. **C-007 arithmetic discrepancy:** новая запись должна опровергать именно `1/(m+1)` или иную исходную формулу? В legacy note для `m=2` написано «требует 2», но `1/(2+1)=1/3`. Рекомендую вернуться к первичному доказательству и исправить формулу/объяснение, не переносить старый текст как факт.

---

## 14. Что не делать

- Не вводить RDF store, OWL reasoner, graph database, vector database или отдельный event bus в Graph V1.
- Не переносить все 1,644 legacy nodes автоматически и не строить полноту импорта как Gate.
- Не копировать старые epistemic/provenance/strength статусы в новые поля.
- Не делать citation, formalization link, keyword match или LLM summary эквивалентом evidence/proof.
- Не принимать `accepted` за truth; не агрегировать proof, literature и empirical evidence в единый reliability score.
- Не делать LaTeX единственным каноническим смысловым representation.
- Не перемещать PDFs из immutable archive в активный CAS до проверки прав; DEC-0021 — обязательная граница.
- Не называть hash-chain event table «event sourcing with replay», пока deterministic projector/rebuild тест не существует.
- Не разрешать completion/closure без evidence/follow-up только потому, что статусная команда вернула exit 0.
- Не запускать архивные и recovered скрипты для верификации данного аудита.

---

## 15. Итоговый freeze checklist

Graph V1 можно объявить frozen после всех пунктов:

- [ ] D1–D8 semantics and relation registry in versioned spec; no unresolved ambiguity in domains/edges.
- [ ] Object identity + revisions + typed cross-references validated in SQLite.
- [ ] Assertion `domain` cannot cross-contaminate MathGraph/Scientific Graph; SQL and contract tests prove invariants.
- [ ] Citation ≠ stance; stance requires passage/version/locator/decision_delta and reviewer provenance.
- [ ] ProofRecord stores exact Lean/Lake/declaration/axiom/command/result manifest.
- [ ] DEF-11 core Lean pilot rebuilt in a clean pinned project and independently kernel-checked.
- [ ] C-007 arithmetic and counterexample corrected and re-proved from explicit assumptions.
- [ ] L-042 represented as Work/WorkVersion; no unlicensed full-text persistence.
- [ ] Event replay rebuilds Graph V1 projections and produces deterministic digest; otherwise replay language is removed from implementation claims.
- [ ] Audit follow-through and WorkItem acceptance are enforced.
- [ ] ContextBundle token/truncation/cold-start contracts pass.
- [ ] Restore + foreign-key + CAS + graph replay checks pass on a disposable DB.

**Финальная рекомендация:** сохранить D1–D8, Graph V1 строить на bounded contexts с общим typed identity/provenance/revision spine. Сделать первый end-to-end vertical slice именно через `DEF-11 → ProofRecord` и `L-042 → Work/WorkVersion/EvidencePassage`, затем `F-018 ↔ C-007` как проверку контрпримера и `F-013` как проверку условной/приближённой формулы. Параллельно закрыть WorkItem acceptance и Audit follow-through: иначе сам граф будет аккуратно описывать результаты, но система всё ещё сможет терять незавершённую работу и решения между ролями.
