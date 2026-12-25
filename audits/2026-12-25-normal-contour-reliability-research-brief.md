# Внешний research brief: надёжность Normal Contour (G1/G2/G3 и следующие gates)

**Назначение этого файла.** Его можно целиком передать внешним агентам/исследователям. Задача — не переписать проект и не начинать научное наполнение, а найти и сопоставить существующие подходы для закрытия оставшихся разрывов надёжности. Нужны конкретные рекомендации, минимальные PoC и компромиссы, совместимые с нынешней архитектурой Marfagenez.

**Снимок проекта:** репозиторий [`mak777uh/marfagenez`](https://github.com/mak777uh/marfagenez), ветка `master` / `plan/agent-first-20261224`, commit **`00faccc9b1e1abcefa4cc2f117aa86c9af705e43`**. Дата снимка: 2026-12-25.

**Что уже подтверждено на этом снимке:**

- `./run.ps1 verify` → exit 0; **176 Workbench + 60 role + 85 stress = 321 PASS**; в `verify` входит smoke-тест пилотного импортёра на временной БД.
- cold-start eval — **6/6** (отдельный скрипт, бюджет поднят 1200→4000; в обязательный `verify` пока не входит).
- Основная БД `C:\MarfagenezData\workbench.db`: **0 строк во всех V1 MathGraph/SciGraph-таблицах**, но health показывает `warn`: 1 orphan CAS-файл и отсутствие backup. Backup/очистку основной БД никто не запускал.
- Lean/Mathlib-пилоты существуют как отчёты и исходники, но стандартный `verify`/Windows CI не собирает Lean и не выполняет checker.

**Главный вывод для внешних агентов:** инфраструктурный baseline уже приемлем; **научный acceptance и восстановление графа из событий — открытые, принципиальные gates**. Не предлагать считать `math accept assertion` достаточным доказательством до G1 и не называть `event replay --check` восстановлением БД до G2.

---

## 1. Контекст системы в одном экране

Marfagenez — локальный Windows-контур для агентов и Main с ролями/capabilities, работающий поверх:

- **SQLite** — `workbench.db` и временные БД для тестов; `foreign_keys=ON`, append-only event ledger, версии схемы (сейчас v14), проекции/таблицы;
- **CAS** — файлы артефактов с SHA-256;
- **CLI / MCP** — команды `mzf ...`, bind-cabinet MCP tools;
- **MathGraph V1** — ревизуемые `math_assertion_v1/revision`, `math_proof_v1`, `math_acceptance_v1`, `math_definition_v1`, concepts; Lean ProofRecord-метаданные;
- **Scientific Graph V1** — Work/WorkVersion, provider snapshots, evidence passages, citations, stances, freshness;
- **производные представления** — `GOAL-QUEUE.md`, `SYSTEM-BRIEF.md`, `context-bundle`, registry/cache;
- **CAS + SQLite + event ledger** — логическая система; backup одного файла БД без CAS недостаточен.

Зафиксированные архитектурные предпочтения (не менять их без сильного основания):

- Windows 11, .NET 10/C#, SQLite, без перехода на graph DB/распределённую платформу;
- один Main, роли через cabinets/capabilities, без обязательного внешнего IAM;
- разделять **source data / verified evidence / interpretations / accepted claims / organizational decisions**;
- не смешивать семантические отношения (contradicts, cites, mentions) с operational dependencies для invalidation;
- не принимать научные утверждения автоматически по LLM-выводу или по строке `checked`;
- не переносить весь legacy KG; основная научная БД пуста до прохождения gates;
- сохранять честные `deferred / partial / unknown`, не выдавать metadata gate за actual verification.

Полезные документы:

- [актуальный ответ на аудит и открытые остатки](../audits/2026-12-25-normal-contour-audit-response.md)
- [архитектурный план Normal Contour](../spec/NORMAL-CONTOUR-PLAN.md)
- [MathGraph V1](../spec/MATHGRAPH-V1.md)
- [Scientific Graph V1](../spec/PUBLICATION-EVIDENCE-GRAPH-V1.md)
- [решения DEC-0019–0022](../DECISIONS.md)
- [closeout](../reports/2026-12-25-normal-contour-closeout.md)
- [Graph V1 cycle](../reports/2026-12-25-graph-v1-cycle.md)

### Текущие ключевые файлы (pinned)

| Область | Файл |
|---|---|
| Proof/acceptance/revision/definitions/passages | [`src/Marfagenez.Workbench/GraphV1.cs`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/src/Marfagenez.Workbench/GraphV1.cs) |
| Event replay/projection consistency | [`src/Marfagenez.Workbench/EventReplay.cs`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/src/Marfagenez.Workbench/EventReplay.cs) |
| Providers | [`src/Marfagenez.Workbench/ProviderAdapters.cs`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/src/Marfagenez.Workbench/ProviderAdapters.cs) |
| Schema/migrations/import/actors/CLI | [`src/Marfagenez.Workbench/Program.cs`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/src/Marfagenez.Workbench/Program.cs) |
| Backup/restore | [`src/Marfagenez.Workbench/BackupRestore.cs`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/src/Marfagenez.Workbench/BackupRestore.cs) |
| Health/SYSTEM-BRIEF | [`src/Marfagenez.Workbench/SystemBrief.cs`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/src/Marfagenez.Workbench/SystemBrief.cs) |
| Workbench tests | [`tests/Marfagenez.Workbench.Tests/Program.cs`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/tests/Marfagenez.Workbench.Tests/Program.cs) |
| Verify scripts | [`scripts/verify-workbench.ps1`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/scripts/verify-workbench.ps1), [`run.ps1`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/run.ps1) |
| Pilot importer | [`scripts/import-graph-v1-pilot.ps1`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/scripts/import-graph-v1-pilot.ps1) |
| Cold-start eval | [`evals/cold-start-recovery.ps1`](https://github.com/mak777uh/marfagenez/blob/00faccc9b1e1abcefa4cc2f117aa86c9af705e43/evals/cold-start-recovery.ps1) |

---

## 2. G1 — реальная проверка Lean-доказательств (P0, блокер научного acceptance)

### 2.1. Где мы сейчас

`GraphV1.cs` (`MathProofCommand`, `IsStrictCheckedProof`, `MathV1Accept`) уже делает много:

- для `kind=lean && status=checked` требует toolchain, source SHA-256 (64 hex), command, непустые axioms;
- требует `--mathlib-rev` + `--manifest-sha` (64 hex) **или** явный `--core-only`;
- запрещает `sorryAx`, `Lean.ofReduceBool`, `Lean.ofReduceNat`;
- разрешает неизвестные аксиомы только при `axiom_waiver_json` с непустыми `actor`, `rationale`, `scope` и полным списком `axioms`;
- `non_vacuity_json` — только объект с непустым `witness`/`example`;
- proof привязан к `target_revision_no`/`target_content_sha256`; acceptance assertion привязан к `revision_no`/`content_sha256`; `math assertion revise` отзывает активные acceptance; `math accept proof` проходит тот же предикат;
- schema v14; `core_only` персистится.

**Но это всё ещё декларативный metadata gate.** Ни `proof add`, ни `accept` не запускают Lean. `source_sha256` не пересчитывается по реально материализованному исходнику, `command` — произвольная строка, `manifest_sha256` не проверяется по фактическому `lake-manifest.json`, `status=checked` — пользовательская декларация, а `core_only` — пользовательский флаг. Тест использует синтетический manifest SHA и произвольный witness; это нормально для теста metadata gate, но **не является доказательством, что теорема проверена ядром Lean**.

Кроме того, естественноязыковое Assertion и Lean-декларация — разные сущности. Проверка Lean-ядра отвечает «доказана ли формальная теорема», но не «соответствует ли формальная теорема исходной формулировке». Сейчас отдельного FormalizationRecord/привязки нет.

### 2.2. Что искать внешним агентам

Нужны подходы, как в **локальном Windows-контуре .NET 10 + SQLite + CAS** построить независимый, воспроизводимый и проверяемый proof verification pipeline. Ищите:

1. **Паттерны proof-checking workers / artifact provenance.**
   - Как организовать отдельный исполняемый checker worker, который не контролируется агентом-заявителем.
   - Как отделить `ProofSubmission` (что предоставил агент) от `VerificationArtifact` (что реально выполнил checker) и от `Acceptance` (решение Main).
   - Какие поля/контракты делают артефакт проверки самодостаточным: source hashes, toolchain pin, manifest hash, declaration name, command, exit code, stdout/stderr digest, `#print axioms`, timestamps, executor, environment, artifact SHA.
   - Подходы к подписи/immutability/append-only audit (без преждевременной PKI/распределённой системы).
2. **Lean 4 на Windows-native.**
   - `elan`/`lake`/`lean` для Windows x64 Tier 1; как закрепить toolchain и Mathlib revision/manifest; как оформить минимальный core-only Lean проект и Mathlib проект.
   - Как получить `#print axioms` воспроизводимо для конкретной declaration; как парсить вывод и отличать allowed axioms / forbidden axioms / unknown axioms.
   - `lean4checker`, `lean4lean`, `Nanoda`, независимая перепроверка `.olean`; какие из них реально доступны/поддерживаются на Windows и какова стоимость/зрелость. Не считать их заменой первичному Lean pipeline без анализа.
   - Как проверить `core_only` по фактическому составу проекта, а не по флагу.
3. **Воспроизводимость.**
   - Как материализовать source из CAS по SHA и гарантировать, что checker собрал именно его (пересчёт hash, запрет обхода по symlink/внешним путям, isolated temp directory).
   - Как обрабатывать Mathlib `lake exe cache get`: детерминизм cache, offline/air-gapped повторы, digest manifest/Lake lock, Windows quirks.
   - Как встроить checker в CI (Windows GitHub Actions) отдельным job, не превращая каждый обычный build в многогигабайтную Mathlib-сборку.
4. **Semantic non-vacuity.**
   - Как отделить структурную запись witness от проверенного Lean `example`/negative control.
   - Какие практики существуют для non-vacuity witnesses, consistency/independence проверок, assumptions satisfiability и привязки witness к Assertion revision.
   - Как проектировать `not_applicable` с обоснованием, а не просто пустое поле.
5. **Formalization binding.**
   - Подходы к FormalizationRecord: несколько формализаций одного естественноязыкового Assertion, different domains/assumptions, `proves` vs `proves_under_assumptions` vs `weaker_case` vs `adjacent_model`.
   - Как хранить и ревьюить mapping natural-language → formal statement → Lean declaration, чтобы не выдавать kernel proof за доказательство исходной формулировки.
6. **Waivers / authority.**
   - Как отделить стандартные axioms от неизвестных; какие ещё опасные Lean axioms/trusted mechanisms бывают (`Lean.trustCompiler`, native evaluation, custom axioms, transitive dependencies).
   - Как сделать waiver отдельным авторизованным решением (actor/approver/scope/expiry/axioms), а не JSON, который заявитель пишет себе сам.
   - Как в локальном single-operator контуре не строить полноценный IAM, но не дать агенту самостоятельно назначить waiver/checked.
7. **Acceptance gate.**
   - Как технически запретить `math accept assertion` без реального `VerificationArtifact` (а не только предупреждать).
   - Как привязать acceptance к artifact SHA/declaration/revision/manifest/toolchain; что делать со старым accepted proof после изменения source/revision/toolchain/dependency (stale vs revoked vs historical).
   - Какие минимальные negative controls/planted tests должны ломать pipeline (неверный SHA, чужой manifest, `sorryAx`, несоответствующая declaration, проваленный exit code, отсутствующий CAS-артефакт).

### 2.3. Конкретные вопросы для исследования

- **RQ-G1-1:** Какой самый простой надёжный Windows-native worker для Lean 4 + Mathlib даёт проверяемый артефакт с минимальной новой инфраструктурой?
- **RQ-G1-2:** Достаточно ли `lean`/`lake build` + `#print axioms` или нужен второй checker (`lean4checker`/`lean4lean`/Nanoda) уже на MVP? Где граница разумной сложности?
- **RQ-G1-3:** Как в SQLite/CLI-контуре формализовать переход `declared_checked → verification_pending → kernel_verified / failed / stale` так, чтобы старые артефакты не терялись?
- **RQ-G1-4:** Как проверить, что `--core-only` не врёт, и как проверять Mathlib manifest/toolchain без скачивания всего Mathlib на каждом CI-запуске?
- **RQ-G1-5:** Какие открытые инструменты/библиотеки/спецификации (Lean CI, Lake lock, artifact attestation, SLSA/provenance, in-toto, JSON Schema) стоит переиспользовать, а не изобретать?
- **RQ-G1-6:** Как избежать ошибки «Lean доказал Formalization, но не Natural-language Assertion»? Какая минимальная FormalizationRecord-схема и review workflow достаточно для следующего этапа?

---

## 3. G2 — воспроизводимость графа, replay и миграции (P1, блокер recovery-ready)

### 3.1. Где мы сейчас

`EventReplay.cs`:

- проверяет `object_link` и `graph.v1.row` события;
- последняя запись по ключу собирается в памяти и сравнивается с текущими таблицами;
- row-events содержат `table`, `key`, `columns`, `row`, `schema_version`;
- `math_definition_v1` использует composite key с `Uri.EscapeDataString` и `|`;
- для отсутствующих в старом событии колонок берётся `dflt_value` из `pragma_table_info` (попытка не дать ложный drift при `NOT NULL DEFAULT`);
- старые события без `columns` маппятся позиционно;
- `CanonicalReplayRow` сравнивает текущие колонки; чистую БД не создаёт.

**Чего нет:**

- настоящего `rebuild` в новую SQLite-БД с применением миграций и последующей проверкой FK/integrity;
- migration fixtures для реальных старых схем (v8/v10/v13 → v14, `NOT NULL DEFAULT`, reordered/dropped columns, legacy events без `columns`, две definitions, tombstone/delete, acceptance revocation);
- канонического формата событий с типизированным ключом (сейчас key — строка с escape; `row` — позиционный массив с отдельным `columns`, а не JSON-объект);
- формального upcaster/деградационного поведения для неизвестных/старых форматов;
- доказательства, что projection можно восстановить из событий **без** доступа к исходной БД;
- DB line identity для защиты от копий/aliases/junction-путей (сейчас guard сравнивает путь/env, но не идентичность БД).

Команда `event replay --check` — **projection consistency check**, а не event-sourced recovery. Это должно оставаться явно названо в CLI/документации.

### 3.2. Что искать внешним агентам

1. **Event sourcing / rebuild patterns для SQLite.**
   - Как организовать append-only ledger + rebuild projections в отдельную БД; какие гарантии дают event versioning/upcasters, deterministic projection, idempotent apply, tombstones.
   - Как хранить состояние строк: snapshot row-upsert vs domain events vs both; где граница event-sourced vs derived cache (registry, search, Markdown/ContextBundle).
   - Как проверять FK/integrity во время replay и строить canonical digest.
   - Как обрабатывать старые события без `columns`; стоит ли их отвергать (`UNRECOVERABLE`) вместо позиционного проигрывания по текущему порядку колонок.
2. **Schema migrations / testing.**
   - Golden DB fixtures для миграций (SQL dumps, backup snapshots в CAS), property-based тесты эволюции схемы, migration checksums/passports.
   - Как тестировать `ALTER TABLE ADD COLUMN ... DEFAULT`, `NOT NULL`, переименование/удаление/перестановку колонок, миграции с данными и без.
   - Инструменты для SQLite: `PRAGMA integrity_check`, `foreign_key_check`, `VACUUM INTO`, Online Backup API, `user_version`/migration table; как встроить в CI.
3. **Canonical event schema.**
   - JSON Schema/Protobuf/Avro/CBOR? Нужна ли бинарная сериализация или достаточно канонического JSON + SHA.
   - Типизированный ключ-объект для composite keys, upsert/delete event, schema_version и upcaster chain; как не переписать историю задним числом.
   - Как обеспечить воспроизводимость hash-chain и при этом не заявлять защиту от подмены всей БД без внешнего trust anchor.
4. **Rebuild checks.**
   - Какой минимальный набор сравнений достаточен: schema version, row counts, canonical table digest, keys, FK, event head, CAS closure.
   - Как отдельно проверять projection consistency и full recovery; как назвать команды, чтобы аудитор не путал.
5. **Line identity/main DB guards.**
   - Практичные способы защиты основной БД от импорта через `MARFAGENEZ_HOME`/`MZF_HOME`, junction/symlink/8.3/SUBST: сравнение canonical path, `GetFinalPathNameByHandle`, либо `meta.line_identity` (GUID, наследуемый при копировании). Что проще и надёжнее для локального Windows-контура.

### 3.3. Конкретные вопросы

- **RQ-G2-1:** Что разумнее для этого проекта: продолжать row-image events (`graph.v1.row`) или перейти к типизированным domain events + upcasters? Какова цена перехода и миграции существующей истории (сейчас V1 main пуст, но тесты/фикстуры будут)?
- **RQ-G2-2:** Какой минимальный migration fixture corpus и tooling даст реальную уверенность до первого production-наполнения?
- **RQ-G2-3:** Как лучше хранить/сравнивать canonical graph digest и CAS closure, чтобы rebuild можно было проверить независимо?
- **RQ-G2-4:** Какие Open Source библиотеки/подходы для .NET+SQLite (Migrations, event store, snapshot testing, property-based tests) стоит рассмотреть, не притаскивая тяжёлую инфраструктуру?
- **RQ-G2-5:** Как спроектировать line identity для основной БД без ломки текущих CLI и тестовых temp DB?

---

## 4. G3 — научные провайдеры, provenance и права (P2)

### 4.1. Где мы сейчас

`ProviderAdapters.cs` поддерживает Crossref, OpenAlex, arXiv Atom, DataCite:

- 4 MiB limit для `--file` и HTTP;
- malformed/HTML/parse_error/title missing → ошибка до CAS/snapshot;
- по умолчанию raw response **не** хранится в CAS: только SHA-256 + extracted metadata в payload;
- `--store-raw` требует `--rights-basis TEXT`; payload содержит `raw_stored_in_cas`, `access_level`, `rights_basis`, `source_mode`, `fixture_sha256`;
- fixture `--file`: `http_status=null`, `source_mode=fixture`, `fixture_sha256=rawSha`; live: `source_mode=live`, реальный статус;
- `sci passage add` требует `--snapshot` и проверяет существование; `sci passage verify` проверяет хэш/структуру/locator, но **не** сверяет текст с первоисточником;
- L-042 — metadata/WorkVersion/snapshot, не passage с source-text verification.

**Чего нет:**

- положительных offline fixtures для OpenAlex/arXiv/DataCite (сейчас только Crossref JSON fixture + malformed HTML + invalid provider);
- live smoke всех четырёх;
- правовой модели, отличной от свободной строки `--rights-basis`; нет `RightsRecord`, scope, license URI, approver, expiry, content-type policy;
- разделения строгого pipeline Request → Response Capture → Validation → Parser → Normalized Metadata → Identity Resolution → Snapshot → Work/WorkVersion (сейчас значительная часть в одном методе);
- проверки identity/дедупликации DOI/arXiv/OpenAlex/DataCite identifiers;
- source-text passage verification и L-042 полноценного passage.

### 4.2. Что искать

1. **Offline provider fixtures/VCR.**
   - Как записывать реальные ответы API в fixtures с фиксированными hash/датой/endpoint и воспроизводимо тестировать парсеры без сети.
   - Как классифицировать ошибки (rate limit, HTML challenge, malformed JSON/XML, missing title, partial records, multi-entry Atom/OpenAlex results).
2. **Provider contracts/нормализация.**
   - JSON Schema/contract testing для четырёх API; identity resolution DOI/arXiv/OpenAlex/DataCite; версии Work/WorkVersion; retractions/corrections metadata.
   - Как не смешивать OpenAlex ID, DOI, arXiv ID в один PK (сейчас Work/WorkVersion уже разделяет — сохранить).
3. **Rights/provenance.**
   - Модели прав на хранение научных метаданных/абстрактов/цитат: DEC-0021, лицензии Crossref/OpenAlex/arXiv/DataCite, `RightsRecord`/ODRL/JSON Schema; что должно быть обязательным до `--store-raw`.
   - Как отделить metadata-only, abstract, excerpt, full-text/PDF; где хранить только hash/ссылку, где допустим CAS-объект; как трактовать лицензии и срок действия.
4. **Passage verification.**
   - Как связать `EvidencePassage` с WorkVersion и provider snapshot, locator schema (page/offset/quote hash/selector), source-text verification без массового хранения full text.
   - Какие форматы locator/citation (W3C Web Annotation, Open Annotation, Citation Style Language, JATS, IIIF?) дают проверяемую привязку цитаты.
5. **Live smoke policy.**
   - Как отделить deterministic CI от live-lane (ручной/плановый), как хранить provider/endpoint/date/http status/adapter version/response hash.

### 4.3. Вопросы

- **RQ-G3-1:** Какие offline fixtures и contract tests минимально нужны, чтобы доверять четырём адаптерам?
- **RQ-G3-2:** Что должно быть в `RightsRecord`, чтобы `--store-raw` был не «строкой разрешения», а проверяемым правовым основанием, и какие источники/лицензии это допускают?
- **RQ-G3-3:** Как проверять identity/дедупликацию Work/WorkVersion для DOI/arXiv/OpenAlex/DataCite, не теряя версии и provider-specific метаданные?
- **RQ-G3-4:** Какие open formats/библиотеки для locator/citation/source-text verification стоит переиспользовать без хранения полного текста?

---

## 5. F-07 / F-23 — freshness, зависимости и invalidation

### 5.1. Где мы сейчас

Freshness остаётся ручным контрактом (`freshness set/check/list`); автоматического распространения stale нет. Graph relations (cites/mentions/contradicts/depends_on и т.д.) не все означают invalidation. Acceptance исторически сохраняет факт принятия ревизии, но downstream-зависимые объекты и proofs не пересчитываются автоматически. F-07/F-23 — deferred.

### 5.2. Что искать

- lightweight dependency/invalidation contract для SQLite: `dependency_registry` (source/target kind/id, dependency kind, source/target revision, created_by), direct vs transitive propagation, idempotent queue/recheck.
- семантика отношений: какие edges propagate stale (`depends_on`, `derived_from`), какие нет (`cites`, `mentions`, `contradicts`); historical acceptance vs current freshness; состояния `current/stale/unknown/blocked/not_applicable`.
- изменения условий: revision/content hash, proof source/toolchain/manifest, provider snapshot, WorkVersion, dataset/environment.
- существующие подходы: truth maintenance systems, incremental computation, provenance graphs, dependency-based build systems (Bazel/Nix-like invalidation), changelog/outbox patterns; что из этого соразмерно локальному SQLite-контуру.
- как тестировать false-positive/false-negative stale и идемпотентность повторной обработки.

### 5.3. Вопросы

- **RQ-F07-1:** Какой минимальный dependency_registry и набор правил достаточен, чтобы не делать BFS по всем рёбрам?
- **RQ-F07-2:** Как моделировать historical acceptance + current validity (stale ≠ false)?
- **RQ-F07-3:** Какие готовые .NET/SQLite-паттерны (outbox, change log, temporal tables, incremental view maintenance) применимы без микросервисов?

---

## 6. F-15 / F-21 / F-22 — структурные гарантии БД

### 6.1. Где мы сейчас

- часть lifecycle/review_status колонок не имеет CHECK; V1 таблицы содержат строковые lifecycle;
- polymorphic `target_kind + target_id` (stance) и свободные ссылки `snapshot_id`/`citation` не всегда проверяются FK;
- `result_ref` у work — строка, не резолвится в artifact/CAS/content hash;
- в schema v14 есть много FK/CHECK, но неполные; typed registry/links — следующий слой.

### 6.2. Что искать

- SQLite CHECK/STRICT/JSON validation patterns для extension-friendly enums (не всё жёстко freeze);
- typed reference registry vs per-type FK vs JSON Schema; как мигрировать polymorphic refs без потери истории;
- result_ref resolution (object kind/id/content_sha256/artifact_kind) и проверка при `work accept`;
- практики schema versioning + migration checksums + contract tests.

### 6.3. Вопросы

- **RQ-SCHEMA-1:** Какую минимальную v15 schema hardening стоит сделать вместе с G2 fixtures?
- **RQ-SCHEMA-2:** Typed registry vs per-type FK — что оптимально для локального SQLite с несколькими доменами?
- **RQ-SCHEMA-3:** Как валидировать result_ref и не превратить work accept в хрупкий string-interface?

---

## 7. Backup/restore, CAS closure и operations

### 7.1. Где мы сейчас

Есть `mzf backup`/`restore` и round-trip тесты на временных БД; `health` показывает `warn` (1 orphan CAS, no backup). Основная БД не забэкаплена; backup/очистка без разрешения владельца не запускались. `BackupRestore.cs` — точка для анализа. Требование: backup — логический пакет SQLite + CAS + manifests/event head/verification artifacts, а не только файл БД.

### 7.2. Что искать

- SQLite Online Backup API / `VACUUM INTO` и согласованный snapshot; incremental CAS backup/reuse; manifest формата (DB SHA, schema version, event head, CAS closure, missing objects, created_at, actor);
- restore в чистый каталог + integrity_check + foreign_key_check + event chain + artifact/CAS hash verification + digest match;
- как поступать с orphan CAS: audit/reconcile/report vs delete; retention/GC; безопасное восстановление после прерывания;
- backup V1 (minimum) vs V2 (incremental, multiple copies, periodic restore test); что делать сейчас без распределённой системы.

### 7.3. Вопросы

- **RQ-BACKUP-1:** Какая минимальная структура backup package и manifest даст доказуемую CAS closure?
- **RQ-BACKUP-2:** Как тестировать restore из pure state и прерывание backup/restore?
- **RQ-BACKUP-3:** Как встроить backup health в CI/local verify без использования production DB?

---

## 8. Actor / authority / invocation context

### 8.1. Где мы сейчас

`--cabinet`/`--from`/`--system` дают атрибуцию, но не аутентификацию. Mismatch `msg send --from` vs `--cabinet` fail-closed; многие mutation-команды проверяют существование cabinet; `cabinet create` bootstrap через system. Waiver actor — свободная строка; агент не должен сам себе назначать waiver. Local single-operator IAM пока не вводится. `RequireExplicitActor`/MCP BoundCabinet — текущая граница.

### 8.2. Что искать

- pragmatic invocation context для Windows-local multi-agent: actor_id/cabinet_id/role/session_id/capabilities/task_id/invocation_id/started_at, выдаваемый trusted supervisor/broker; как не строить PKI/IAM раньше времени;
- separation of `declared_sender` vs `executing_actor` vs `authenticated_subject`; source-of-attribution в events;
- как запретить self-waiver/self-acceptance, кто authority для waiver (owner/Main/system), expiry/scope/audit;
- готовые patterns: capability tokens, signed local IPC, Windows integrated auth, process boundary vs CLI argument; что минимально для следующего этапа.

### 8.3. Вопросы

- **RQ-ACTOR-1:** Какой минимальный trusted invocation context нужен, чтобы waiver и proof verification нельзя было подделать агентом, но не переусложнить local setup?
- **RQ-ACTOR-2:** Как совместить MCP bound-cabinet и CLI direct invocation без двух несовместимых моделей authority?
- **RQ-ACTOR-3:** Какие поля authority обязательны в VerificationArtifact/WaiverRecord/event metadata?

---

## 9. CI, evals и verification strategy

### 9.1. Где мы сейчас

- Windows GitHub Actions workflow запускает `run.ps1 verify`: 321 PASS + pilot importer smoke; code intelligence/harness/science checks; Lean/Mathlib не собираются.
- cold-start eval 6/6 запускается отдельно, в verify не входит; бюджет поднят с 1200 до 4000 после того, как при 1200 `project_goal` честно omitted и eval дал 5/6. Нужны два предрегистрированных режима (tight 1200 expected omission; normal 4000 6/6) или budget-relative oracle.
- scored coding-agent benchmark только preregistered; Playwright/UI не входит в контур.
- daily/local verify зависит от основной БД для GOAL-QUEUE/SYSTEM-BRIEF drift; в CI эти проверки skip (нет `C:\MarfagenezData`).

### 9.2. Что искать

- как организовать отдельные CI jobs: `contract` (fast, offline), `lean-proof-checker` (pinned toolchain; cache strategy), `recovery-fixtures` (temp DB), `provider-fixtures` (offline), live-smoke (manual/scheduled);
- как не делать Mathlib cache обязательным для каждого PR, но сделать обязательным gate перед scientific acceptance;
- cold-start eval: strict/normal modes, budget-relative oracle; как включить в verify без flakiness;
- как тестировать backup/restore на disposable DB в CI.

### 9.3. Вопросы

- **RQ-CI-1:** Какая минимальная CI topology и caching для Lean на Windows GitHub Actions?
- **RQ-CI-2:** Как встроить strict/normal cold-start eval и pilot smoke так, чтобы skip был явным провалом gate?
- **RQ-CI-3:** Какие planted-defect/negative tests обязательны перед научным acceptance и production backup?

---

## 10. Что мы просим вернуть от внешнего агента

Для **каждого** из G1/G2/G3 и, по возможности, F-07/SCHEMA/BACKUP/ACTOR:

1. **Краткий вывод:** 2–3 подхода, что реально существует и что применимо к Marfagenez.
2. **Таблица сравнения:** подход / что даёт / стоимость внедрения / сложность / риски / совместимость с Windows+.NET+SQLite+CAS / минимальный PoC.
3. **Рекомендация:** один основной и один fallback; что сделать сейчас, что отложить.
4. **Ссылки:** официальная документация, open-source проекты/спецификации, примеры использования (с датой/версией).
5. **Конкретные изменения для этого репозитория:** schema/event/CLI/worker/tests; не общий архитектурный лозунг.
6. **Проверяемые критерии приёмки и negative controls** (какие planted-ошибки должны ломать систему).
7. **Явные неизвестные/риски** и что нужно проверить локальным PoC на Windows.

Шаблон ответа:

```
Topic: G1 | G2 | G3 | F07 | SCHEMA | BACKUP | ACTOR | CI
Approach: ...
Evidence / prior art: [links]
Fit for current repo: ...
Minimal PoC: ...
Estimated effort: ...
Risks / unknowns: ...
Recommendation: adopt now | pilot | defer | reject
Acceptance tests (positive/negative): ...
```

### Чего мы не просим

- не переписывать всё на PostgreSQL/Neo4j/микросервисы;
- не предлагать «просто доверять агенту» или автоматически принимать LLM-вывод;
- не смешивать Lean kernel proof с доказательством естественноязыковой корректности;
- не предлагать хранение неразрешённого full text только потому, что API вернул его;
- не считать число PASS метрикой научной готовности;
- не менять DEC-0019–0022 без явного противоречия.

## 11. Приоритет исследования

1. **G1** — независимый Lean checker worker + artifact provenance + привязка acceptance; без этого нельзя разрешать научный acceptance.
2. **G2** — migration fixtures + clean-DB rebuild + canonical event/upcaster design; без этого нельзя заявлять recovery-ready.
3. **G3** — fixture/live/provenance/rights contract; без этого нельзя доверять Scientific Graph intake.
4. **F-07/F-23 + SCHEMA + BACKUP + ACTOR** — следующий reliability слой после G1/G2.

Если внешний агент может дать только один практический результат, пусть это будет **минимальный G1-MVP на core-only Lean-пилоте и проверяемый план G2-fixtures**, а не ещё один обзор общих принципов.
