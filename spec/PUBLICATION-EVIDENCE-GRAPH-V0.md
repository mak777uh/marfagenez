# PUBLICATION / EVIDENCE GRAPH v0 — схема графа публикаций и свидетельств

**Статус:** проект схемы для Gate P1-science. Источник: аудиты 004/005, `GOAL-QUEUE.md` G2.0g/S6/S7.

## 1. Разделение

- **Publication/Citation Graph:** работы, версии, авторы, площадки, DOI/arXiv/PMID, цитирования, datasets/software, provider snapshots.
- **Evidence Graph:** фрагменты источников, наблюдения, run manifests, измерения, решения, подтверждения/опровержения.
- **MathGraph:** определения, формулы, claims, proofs, counterexamples.
- **CodeGraph:** реализации, Lean-декларации, зависимости.

Цитата статьи статьёй ≠ научное подтверждение. `supports`/`refutes` — отдельные stance-связи с точным locator и provenance. Одна SQLite БД с typed tables/xrefs; отдельная графовая СУБД не нужна.

## 2. Publication v0

| Таблица | Минимальные поля |
|---|---|
| `work` | `work_id`, `title`, `type`, `year`, `canonical_locator`, `duplicate_of`, `legacy` |
| `work_version` | `version_id`, `work_id`, `doi`, `arxiv`, `pmid`, `pmcid`, `version`, `date`, `license`, `url` |
| `author` | `author_id`, `name`, `orcid`, `external_ids` |
| `venue` | `venue_id`, `name`, `type`, `publisher` |
| `citation` | `source_work_id`, `cited_work_id`, `provider`, `snapshot_ref` |
| `dataset_software` | `id`, `kind` (dataset/software), `doi`, `version`, `license`, `description`, `url` |
| `provider_snapshot` | `id`, `provider`, `request_url/query/cursor`, `retrieved_at`, `raw_sha256`, `artifact_ref`, `license`, `cost` |
| `evidence_passage` | `id`, `work_id`, `version_id`, `locator` (page/section/figure/table), `quote`, `quote_sha256`, `access_level`, `snapshot_ref` |
| `stance_edge` | `id`, `work_id`/`evidence_passage_id`, `target_kind` (`MathObject`/claim/experiment), `target_id`, `rel` (`supports|refutes|uses|defines|mentions`), `decision_delta`, `status` (`candidate|verified|rejected`), `provenance` |

`decision_delta`: `assumption | prediction | counterexample | queue | none`, target id, explanation. Новая связь без объяснения — карантин/не граф.

## 3. Источники (приоритет)

1. OpenAlex — обнаружение работ, авторов, цитирований; raw JSON snapshot в CAS.
2. Crossref — проверка DOI/издательских метаданных/версий/лицензий.
3. arXiv — препринты.
4. DataCite — DOI datasets/software.
5. Europe PMC — отложить до отдельного решения (биологический фокус); поле pmid сохранить.
6. OpenCitations — позже как отдельный provider.

Провайдеры — отдельные adapter'ы: rate limits/backoff/Retry-After/бюджет; не хардкодить противоречивые сведения о лимитах; все raw ответы — snapshot с датой/курсором/хэшем/лицензией. `mailto`/API-key детали проверить перед реализацией.

## 4. Дедупликация

- `duplicate_of` — отдельное проверяемое решение; не сливать по похожим названиям/авторам.
- DOI/arXiv/PMID могут быть версиями одной работы или ошибочно сопоставлены.
- Канонический work-id — внутренний; внешние id — alternate locators.
- При конфликте — запись конфликта и карантин, не автоматическое слияние.

## 5. Права литературного агента

Читает MathGraph views, очередь, результаты лаборатории. Пишет: `work`, `work_version`, `provider_snapshot`, `evidence_passage`, candidate `stance_edge`, proposals. **Не может** менять статусы/assumptions MathObject и приоритеты очереди. Math-impacting — математику; queue-impacting — Main; принятие — соответствующей ролью/Main с provenance.

## 6. Views/CLI (целевое)

`mzf lit works|show|search|evidence|stance|proposals|delta --cursor`; MCP mirrors CLI. Отдельный graph GUI не нужен; markdown-проекции генерируются.

## 7. Инварианты

- no dangling xref; каждый stance имеет locator/hash/provenance;
- citation ≠ support; `supports`/`refutes` только candidate→verified;
- provider snapshot обязателен для внешнего утверждения;
- Math status не меняется литературным агентом;
- orphan/без decision-delta → карантин;
- два одинаковых запроса/входа → одинаковый content hash.

## 8. Метрики

adoption (доля связей, изменивших решение/очередь за период), review precision (spot-audit ≥90% точных stance+locator), quarantine ratio, decision-delta/неделю, доля источников с полным snapshot/provenance.
