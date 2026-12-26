# PUBLICATION-EVIDENCE-GRAPH-V1 — научный / публикационный граф доказательств (design baseline / freeze-candidate; partially implemented)

**Статус:** **Design baseline / freeze-candidate, partially implemented.** Binding launch subset для Cycle 1 — [GRAPH-V1-MINIMAL-DOD.md](GRAPH-V1-MINIMAL-DOD.md) и [DEC-0023](../DECISIONS.md). Live providers, page/PDF/OCR locators и расширенные views отложены; этот документ не является legacy import format.
**Связи:** [MATHGRAPH-V1.md](MATHGRAPH-V1.md), [DECISIONS.md](../DECISIONS.md), [2026-12-25-graph-v1-coherence-external-audit.md](../audits/2026-12-25-graph-v1-coherence-external-audit.md), [GRAPH-DESIGN-OPEN-QUESTIONS.md](GRAPH-DESIGN-OPEN-QUESTIONS.md).

## 1. Назначение и границы

Scientific / Publication–Evidence Graph хранит **публикации, их версии, провайдерские снапшоты, доказательные пассажи, stance-связи и библиографические цитаты**, а также типизированные ссылки на математические утверждения и экспериментальные Run. Он отвечает на вопросы:

- какая версия работы/источника сообщает факт;
- где именно в источнике находится цитата (locator/page/char/quote selector);
- какое свидетельство поддерживает/опровергает/упоминает какое утверждение;
- какая версия/notice/retraction меняет актуальность;
- что является citation, а что — stance; citation никогда не равна support.

**Не входит в V1:** полный citation mirror всех провайдеров, RDF/OWL/JSON-LD store, graph DB, auto truth ranking, GUI, автоматический scraping всех источников, полное хранение PDF без прав (DEC-0021).

## 2. Объекты V1 (D5-C)

### 2.1. `Work` и `WorkVersion`

- **Work** — интеллектуальная работа; внутренний `work_id` стабилен; поля: `work_id`, `title`, `type`, `year`, `canonical_locator`, `duplicate_of`, `lifecycle`, `created_at`.
- **WorkVersion** — конкретное состояние/версия: `version_id`, `work_id`, `doi`, `arxiv`, `arxiv_version`, `pmid`, `pmcid`, `openalex_work_id?`, `date`, `version_label`/`version`, `license`, `url`, `content_sha256?`, `snapshot_refs[]`.
- **OpenAlex `work_id`** — alias/locator для Work; OpenAlex может сливать preprint/published в один work, поэтому `openalex_work_id` **никогда не PK WorkVersion**. Версии идентифицируются через явные provider relations/DOI/arXiv/DataCite + review.
- Один Work может иметь несколько WorkVersion; preprint, published, corrected, retracted — версии/события, не молчаливая замена. `retraction/withdrawal/removal/correction` — WorkUpdate/notice, сохраняемые в provenance и snapshot; не удаляют историю.
- External identifiers не перезаписывают внутренний ID; provider conflict — quarantine/review candidate.

### 2.2. `ProviderSnapshot`

- `snapshot_id`, `provider` (openalex/crossref/arxiv/datacite/…), `endpoint`, `query`, `request_id`, `retrieved_at`, `cursor`, `http_status`, `raw_sha256`, `artifact_ref` (CAS), `license`, `cost`/`budget_headers`, `adapter_version`, `retry_count`.
- Сырой разрешённый ответ/страница сохраняется в CAS; сырой полный текст — только по DEC-0021.
- `budget_headers`/cost фиксируются; адаптер не хардкодит лимиты (OpenAlex/Crossref/DataCite/arXiv меняют условия).
- API-ключи/секреты вне графа и вне repo; ключи только в окружении. Источник/лицензия определяют допустимость хранения/показа.

### 2.3. `EvidencePassage`

- Привязан к `work_version_id` (обязательно) и `snapshot_ref`/source hash.
- `passage_id`, `work_id`, `work_version_id`, `locator`, `quote_original`, `quote_norm`, `quote_sha256`, `source_sha256`, `quote_kind` (`verbatim|ocr|translation`), `access_level`, `extractor_version`, `created_by`, `review_status`.
- `locator` (W3C Web Annotation-подобный минимум): `TextQuoteSelector {exact,prefix,suffix}` + при доступности `TextPositionSelector {start,end}`; для PDF — page + quote selector + extractor version; для таблиц/рисунков — явный locator. Сырой verbatim хранится отдельно от нормализованного/перевода.
- `quote_norm` — NFC/явно документированная нормализация; hash считается от конкретного поля (verbatim отдельно); изменения snapshot/цитаты создают новый passage/ревизию.
- `access_level`: `metadata_only`, `abstract_read`, `fragment_read`, `full_text_examined`, `secondary_only` — допустимые значения; полный текст не хранится без прав.

### 2.4. `StanceEdge`

- `stance_id`, `evidence_passage_id`, `target_kind`/`target_id` (только научное/эмпирическое Assertion или явный Claim; math target — read-only xref без статуса), `rel`: `supports | refutes | uses | defines | mentions | tested_by | replicates?` (минимально `supports/refutes/uses/defines/mentions`; remainder — extension with review).
- `decision_delta`: обязателен для `supports/refutes`; структура `{kind: assumption|prediction|counterexample|queue|none, explanation, before_ref?, after_ref?}`; `none` допустим с явным объяснением для меншенов/определений.
- `status`: `candidate | verified | rejected | stale | superseded`; `provenance_json`; `created_by`; `reviewed_by`; `rationale`.
- Два противоположных stance сохраняются одновременно; конфликт — view, не усреднение.
- `citation` — отдельная таблица; `supports` не создаётся из citation/сходства/LLM summary.

### 2.5. `Citation` и внешние идентификаторы

- `Citation` (`citation_id`, `src_work_id`, `dst_work_id`, `provider`, `provider_snapshot_id`, `intent?`): bibliographic citation, не stance.
- CiTO — только optional citation intent между Works; не claim-level evidence.
- `Author`, `Venue`, `Dataset`, `Software` в V1 — JSON-атрибуты Work/WorkVersion; повышаются до отдельных сущностей после появления запросов/данных (не раздувать V1).

### 2.6. Experiments/Run evidence

Run/Experiment живут в Workbench Lab/Experiment tables; `EvidencePassage`/StanceEdge ссылаются на `run_manifest`/artifact через typed xref. Run — первичное evidence для empirical claim, если зафиксированы команда, окружение, seed/input hash и output CAS. `tested` ≠ `supported`; failed replication — first-class evidence; `refutes` не равен доказанной ложности без явного proof/decision.

## 3. Providers и снапшоты

Порядок V1 (после аудита): **OpenAlex → Crossref → arXiv → DataCite**; Europe PMC и OpenCitations — позже/опционально. Провайдеры independent; один может быть offline/partial.

- OpenAlex: discovery/works/links; `formalization` link — discovery hint, **не** ProofRecord/lean_checked; concepts deprecated→topics; current auth/budget читать из ответа/документации, не хардкодить; raw JSON + budget/cost.
- Crossref: DOI metadata, `update-to`/`updated-by`, retraction/correction, license metadata; Retraction Watch — возможный notice source; metadata licenses vs abstract.
- arXiv: metadata/versions/DOI; e-print content отдельные права/лимиты; соблюдать throttle.
- DataCite: dataset/software DOI, versions/relations, rate limits.
- Adapter обязан: idempotency key, cursor, retry/backoff, rate limit/Retry-After, offline fallback, adapter_version, partial/error provenance; provider error не становится отрицательным научным результатом.
- Search provenance (`query/filters/rank/time/not_found/error`) хранить для coverage; `not_found` ≠ `not_searched`; public metadata/usage budgets учитывать.

## 4. Проверка evidence и stance (D6-C)

Две ступени:

1. **`locator_verified` (машинная):** точная цитата найдена в указанном снимке/версии по locator; hash совпадает (quote_norm/source); OCR/translation/offset mismatch — fail/flag, не тихий verified.
2. **`stance_verified` (семантическая):** reviewer ≠ proposer; Main в другом кабинете; owner spot-audit (метрика v0). Если независимого кабинета нет — stance остаётся `candidate`. Универсальный второй reviewer для каждого WorkItem/Assertion не вводится (DEC-0008).

`verified` stance требует обе ступени; `verified` passage = локатор проверен; citation never raises status. `acceptance` — отдельное acceptance-событие/decision, не truth. Reviewer/rationale/timestamp фиксируются; `verified` можно отозвать/перевести в stale.

Retraction/correction/update notice: новая версия/WorkUpdate/ProviderSnapshot; зависящие stance получают `stale`/needs_review, не auto-refute; история сохраняется.

## 5. Права, лицензии, language

- **DEC-0021:** в CAS постоянно — собственные и явно разрешённые permissive/public-domain материалы; для остальных — metadata + ссылка/ID + короткие цитаты с locator/hash; полный текст/PDF без разрешения не хранить. Ключи/секреты вне графа.
- `access_level` и `license` у каждой версии/passage; проверить перед сохранением; конфликт правил → более строгий режим; это не юридическая консультация.
- Оригинал и перевод раздельно; canonical — язык оригинала; `quote_kind=translation` не становится verbatim; OCR-ошибки видны, не маскируются.
- `secondary_only` (reviews/encyclopedias) допустимы как secondary, но не заменяют первичную проверку; блоги/LLM-ответы — не evidence без отдельного решения/политики.
- Peer-review status — metadata, не истина; preprint может быть verified как источник, статья не auto-true.

## 6. Views и CLI

- `mzf lit works|work|versions|passages|stance|evidence|proposals|delta`; поиск/чтение + candidate write; mutating — через actor/cabinet rules.
- `mzf lit work add`, `lit stance add` etc. остаются prototype-входом; новые V1 views добавляются без смешения с MathGraph.
- MCP read/propose parity — P3; write только bound cabinet/service layer; no direct SQL.
- `delta`/cursor по event seq/revision; не silent full mirror.
- `impact`/conflict view: stance supports/refutes/contested, stale/retracted, unresolved review.

## 7. Инварианты и negative tests

1. `WorkVersion` не keyed by OpenAlex work_id; provider merge versions сохраняет разные внутренние версии.
2. `StanceEdge` target math — только read-only xref; status/axes MathGraph не меняется от SciGraph.
3. Citation никогда не создаёт support/verified; citation table отдельно.
4. `EvidencePassage` всегда имеет version/snapshot/quote hash/locator; `verified` требует locator_verified + stance_verified.
5. `supports/refutes` без `decision_delta`/explanation — quarantine/reject; `none` только с объяснением.
6. Retraction/update → affected stance stale/needs_review; not silent deletion.
7. Unlicensed full text never enters CAS; secret never in graph; provider snapshot invalid/partial never unseen.
8. Conflict view displays both sides; no composite truth; no auto merge from similarity/title.
9. Replay/determinism проверяются на Graph V1 projections; provider snapshot immutable hash.

## 8. Pilot L-042 и freeze

Пилот M2/M3:
- DOI `10.1007/s11538-006-9130-8` подтверждён Crossref; Work/WorkVersion metadata; `full_text_examined` legacy flag не наследуется;
- EvidencePassage — только metadata/locator/короткая разрешённая цитата; PDF/полный текст в CAS не переносить до подтверждения прав;
- stance candidate (например, `defines`) с provenance; `verified` только после locator_verified + semantic review;
- `L-042` — legacy literature record, не Work; mapping в Work/WorkVersion/Passage — отдельный manifest.

До freeze закрыть GV1-01/GV1-02, pilot L-042, negative tests §7, replay Graph V1 projections, и явно записать все UNKNOWN/BLOCKED (provider/лицензии). После freeze — schema_version + DEC/migration.
