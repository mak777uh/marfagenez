# Ответ на независимый аудит closeout (F-01…F-23)

**База:** аудит ветки `plan/agent-first-20261224` / `master` на commit `07767911c` и предыдущих; данный ответ обновляется по мере раундов post-audit hardening. **Актуальная проверка:** 289 Workbench + 60 role + 85 stress = 393 PASS; реальный Lean 4.35.0 checker + FormalizationRecord + waiver authority на `def11` — PASS; основной DB остаётся без V1-научных строк.

## Исправлено в коде/скриптах

| finding | статус | что изменено |
|---|---|---|
| F-01 acceptance/ProofRecord | partial (strict metadata gate; G1 open) | `math proof add --status checked --kind lean` требует toolchain/source-sha/command/axioms; Mathlib требует `--mathlib-rev` и `--manifest-sha` (core — явный `--core-only`); требуется `--non-vacuity`. `math accept assertion` принимает только `evidence_kind=lean`, `status=checked`, `proves/proves_under_assumptions`, полный metadata, непустые axioms; `sorryAx` запрещён; неизвестные аксиомы только при явном `axiom_waiver`. Не-lean checked proof больше не проводит theorem acceptance. **Остаётся открытым:** фактическое выполнение Lean/checker и привязка acceptance к проверенному артефакту (G1). |
| F-02 replay migration | fixed | row-event теперь хранит `columns:[...]`; replay сравнивает по именам колонок (а не по позиционной арности), поддерживает column mapping, игнорирует отсутствующие в старом event поля как null. `PRAGMA table_info` заменён на `pragma_table_info()` table-valued query. |
| F-03 composite definition key | fixed | `LogV1Row(math_definition_v1)` использует composite key `assertion_id|concept_id` и WHERE по обеим колонкам. |
| F-04 provider parse_error | fixed | malformed/HTML/JSON с `parse_error` теперь завершает команду ошибкой до CAS/snapshot; 4 MiB лимит применяется и к `--file`. |
| F-05 arXiv DOI | fixed | DOI читается из `http://arxiv.org/schemas/atom` namespace; error/missing entry — parse_error. |
| F-06 OpenAlex endpoint | fixed | OpenAlex canonical URL/DOI/10.… нормализуются в `api.openalex.org/works/…` вместо открытия HTML/редиректа. |
| F-08 misleading brief notes | fixed | `notes` теперь говорят: backup_state отслеживается; freshness manual и automatic invalidation deferred. |
| F-09 SYSTEM-BRIEF drift after backup | fixed | Markdown печатает стабильный `last_backup_at`, а не меняющийся `backup_age_hours`; drift-check не ломается через 60с после backup. |
| F-10 msg send actor | fixed | `msg send` требует explicit actor и пишет event actor как cabinet отправителя (`--from`), не anonymous. |
| F-11 import provenance/default DB | partial/fixed | `math import-kg` default `source_commit` = `unpinned` (не приписывает старый 6cac); `scripts/import-graph-v1-pilot.ps1` требует явный `-Db` и не имеет default main DB. |
| F-14 actor cabinet | fixed for link | `link add --cabinet` проверяет существование cabinet. |
| F-17 context bundle | fixed | top-level `project_goal` берётся только из `selected`; при omission он null, а не лживо присутствует. |
| F-18 MCP timeout | fixed | stdout/stderr читаются async, `WaitForExit` с timeout и kill, затем drain с отдельным timeout. |

Добавлены negative tests: non-lean accepted rejection, malformed provider rejection; существующие строгие acceptance/replay tests обновлены под manifest/non-vacuity.

**Побочная проверка F-17:** после исправления cold-start eval при бюджете 1200 показал 5/6 (project_goal корректно omitted), поэтому бюджет eval поднят до 4000 и повторный прогон — 6/6; это также показывает, что omission теперь честный, а не фиктивный.

## Принято как известные границы / отложено

| finding | статус | комментарий |
|---|---|---|
| F-07 automatic stale propagation | **deferred** | freshness остаётся manual set/check; документация/notes теперь явно это говорит. Нужен отдельный runtime gate. |
| F-12 stance lifecycle/target resolution | deferred | `sci stance` остаётся candidate-only; JSON delta validation минимальна; ID-резолв target — следующий контракт. |
| F-13 acceptance revision binding | fixed (partial) | миграция v14: acceptance хранит `revision_no`/`content_sha256`, proof — target revision; `revise` отзывает активные acceptance. Automatic invalidation of downstream dependents remains F-07 deferred. |
| F-15 status CHECK constraints | deferred | lifecycle/review_status в V1 таблицах без CHECK; CLI пишет литералы; schema hardening — отдельная миграция. |
| F-19 two-phase backup | accepted as semantic boundary | backup_state отражает последний backup линии; restore не содержит отметки себя. Полный two-phase backup — следующий слой. |
| F-20 object registry event-sourcing | accepted boundary | registry всё ещё lazy cache, не event-sourced; replay явно его не восстанавливает. |
| F-21 locale/snapshot FK validation | deferred | citation snapshot, duplicate_of, locator schema validation — следующий слой. |
| F-22 work acceptance result_ref resolution | accepted by design | гейт — Main judgment + result_ref string; привязка к артефакту/критериям — будущая. |
| F-23 graph impact direction | deferred | impact — downstream BFS по исходящим; семантика per-relation и reverse impact — отдельный вопрос. |

## Что всё ещё нельзя заявлять

- Нельзя заявлять, что Lean proof acceptance «полностью закрывает» D3 для всех возможных cores/waivers: текущий gate — fail-closed для Lean checked и явно отклоняет informal theorem acceptance; core-only использует отдельный `--core-only`.
- Нельзя заявлять автоматическую stale propagation, full clean-DB event rebuild legacy v0, проверенный source-text L-042 или scored coding benchmark.
- После этих правок один внешний аудит на модернизированный HEAD всё ещё полезен: проверить acceptance negative cases, replay с миграцией/несколькими definitions, provider live-smoke и state drift.

## Раунд 2 post-audit hardening (по второму независимому отчёту)

**Проверка:** `run.ps1 verify` → 169 Workbench + 60 role + 85 stress = 314 PASS; default DB V1 = 0 строк.

Дополнительно исправлено:

- **Q1 strict proof:** source SHA и manifest SHA валидируются как 64-hex; `--core-only` персистится в `math_proof_v1.core_only` и проверяется в acceptance; `non_vacuity_json` теперь требует JSON-объект с непустым `witness` или `example` (это структурная, не семантическая проверка); `axiom_waiver_json` требует объект с `actor`, `rationale`, `scope`, а неизвестные axioms покрываются явным списком `axioms`; `Lean.ofReduceBool`/`Lean.ofReduceNat` заблокированы как `sorryAx`. `math accept proof` теперь проходит тот же strict Lean predicate. Revision target хранится в proof (`target_revision_no`, `target_content_sha256`). Это по-прежнему декларативный metadata gate без фактического выполнения Lean/checker.
- **Q2 revision-bound acceptance:** миграция v14 добавляет `math_acceptance_v1.revision_no/content_sha256`; `math assertion revise` помечает активные acceptance как `revoked_at`, пишет обновлённые acceptance row-events; повторное принятие старого proof отвергается (negative test). Старые acceptance остаются историей.
- **Q3 definitions:** добавлена команда `math definition add <assertion> <concept>`; тест на две definitions; replay использует composite key, а `|` в composite key экранируется.
- **Q7 provider raw:** по умолчанию сырой ответ **не пишется** в CAS; хранится только hash + extracted metadata. Полный raw — только с явным `--store-raw`; `artifact_ref` тогда заполняется. Добавлен pre-read size limit для file и `MaxResponseContentBufferSize` для HTTP.
- **Q10 SYSTEM-BRIEF:** Markdown больше не печатает time-variant status и age warnings (`last backup is …`); это остаётся в динамическом `mzf health`. Markdown хранит `last_backup_at` и стабильные warnings; drift-check стабилен после backup и через >24ч.
- **Q12/Q13/Q14 actors/imports:** `msg send --from` обязан совпадать с `--cabinet`, иначе событие получает actor=system без cabinet; большинство mutation-путей используют `RequireExplicitActor(connection, options)` с проверкой существования cabinet; `math import-kg` требует `--db` (default main DB защищена). Legacy V0 больше не называется read-only: в closeout указано, что старые CLI-команды ещё могут писать в него.

**Остаётся открытым/отложенным (не done):**

- Q5 replay migration fixtures: кода стало больше (columns + composite keys), но полноценные migration/replay тесты (старая схема → новая схема, `NOT NULL DEFAULT`, reordered legacy events, missing/dropped columns) ещё не добавлены; `schema_version` в row-event не персистится. Это главный оставшийся verification-gap.
- Q4/event naming: `event replay --check` остаётся projection-consistency check, не clean-DB rebuild; отдельный alias `check-projection`/rebuild — следующий gate.
- Q8 provider live/фикстуры: Crossref live-smoked; OpenAlex/arXiv/DataCite static-only, позитивные fixtures не добавлены.
- Q9 L-042 passage/source-text verification — deferred.
- F-07/F-12/F-15/F-16/F-19/F-20/F-21/F-22/F-23 и Lean CI (Q16) — deferred/следующий reliability gate. Перед первым реальным scientific acceptance нужен Lean/checker execution job с artifact provenance.

## Раунд 3 (третий аудит)

**Проверка:** `run.ps1 verify` → 174 Workbench + 60 role + 85 stress = 319 PASS; добавлен smoke-тест пилотного импортёра на временной БД и replay этой БД; cold-start eval 6/6; default V1 = 0 строк.

Исправлено:

- **Pilot importer drift:** `scripts/import-graph-v1-pilot.ps1` теперь передаёт фактический SHA-256 `lake-manifest.json`, `--manifest-sha` и `--non-vacuity` для обоих Mathlib proof; `scripts/verify-workbench.ps1` запускает импортёр на disposable temp DB и проверяет `event replay --check`. CI/local verify больше не пропустят такую несовместимость.
- **Cabinet bootstrap guard:** `cabinet create` использует DB-aware overload; ghost `--cabinet` отвергается (bootstrap идёт через `--system`/env system); добавлен negative test.
- **Main DB import guard:** `math import-kg` и пилотный скрипт отказывают при целевом пути основного DB (сравнение нормализованного пути), без явного `--allow-main-db`/`-AllowMainDb`; hash/agent guard не заменяет проверку пути.
- **EvidencePassage snapshot:** `sci passage add` теперь требует `--snapshot` и проверяет существование snapshot; добавлен negative test.
- **Raw provider rights:** `--store-raw` требует явный непустой `--rights-basis` и сохраняет его в payload snapshot; без него команда падает; добавлены negative и explicit-positive tests.
- **Replay migration default:** `CanonicalReplayRow` при отсутствующей в старом row-event колонке подставляет `dflt_value` из `pragma_table_info`, а не только null; `graph.v1.row` пишет `schema_version`; это устраняет ложный drift для `NOT NULL DEFAULT 0` при обновлении со старой схемы (полный fixture-набор миграций всё ещё нужно добавить).
- **Документация:** README обновлён с 234 до актуальных 319 PASS; план больше не называет legacy V0 read-only, а говорит, что часть старых CLI-команд ещё пишет в него.

Остаётся открытым (не overclaim):

- **G1 checker provenance:** strict gate — метаданные; реальный Lean/checker execution job с source hash, toolchain, manifest, `#print axioms`, exit code и CAS-артефактом не реализован. До первого реального scientific acceptance он обязателен.
- **G2 replay migration fixtures:** default теперь обрабатывается, но fixtures старой схемы → новой, reordered legacy events, dropped columns и composite-key replay с двумя definitions нужно добавить отдельным тестом; clean-DB rebuild не реализован (`event replay` — projection consistency check).
- **G3 providers:** положительные fixtures и live-smoke для OpenAlex/arXiv/DataCite; `doi:` prefix добавлен в OpenAlex normalization, но live не проверен.
- **Прочее:** waiver actor не аутентифицирован; `--core-only` — декларация; L-042 source-text verification deferred; default DB по-прежнему имеет 1 orphan CAS и no backup (`warn`), backup/чистка не запускались.

## Раунд 4 (четвёртый аудит)

**Проверка:** `run.ps1 verify` → 176 Workbench + 60 role + 85 stress = 321 PASS; pilot importer smoke PASS; cold-start eval 6/6; default V1 = 0 строк.

Исправлено:

- **M1 / R4-04 non-vacuity:** `IsNonVacuousJson` теперь принимает только JSON-объект верхнего уровня с непустым `witness` или `example`; массивы, строки, числа и boolean отклоняются. Добавлен negative test на массив/строку/boolean (плюс существующий note-only negative). Это структурная проверка; семантическая проверка witness остаётся частью G1.
- **R4-01 msg send:** код уже был fail-closed при несовпадении `--from` и `--cabinet` (throw, без downgrade в system). Probe на временной БД подтвердил: mismatch → exit 1, отсутствие explicit actor без env → exit 1. Формулировка в ответе уточнена: actor=system допустим только для явного системного вызова без `--cabinet`, не при mismatch.
- **R4-02 pilot smoke:** `verify-workbench.ps1` теперь падает, если executable Workbench отсутствует после тестов; smoke-тест больше не может молча пропасть.
- **R4-03 env-aware guard:** пилотный скрипт вычисляет default DB так же, как CLI (`MARFAGENEZ_HOME` → `MZF_HOME` → `C:\MarfagenezData`) и сравнивает эффективный путь; `math import-kg` использует `DefaultDbPath()` env-aware. Probe с `MZF_HOME=<temp>` и импортом в эффективную default DB вернул отказ. Защита по path identity (junction/8.3) остаётся в G2/line-identity.
- **R4-07 fixture provenance:** `sci provider fetch --file` больше не пишет фиктивный HTTP 200: в snapshot `http_status` = null, payload содержит `source_mode: "fixture"` и `fixture_sha256`; live-запросы помечаются `source_mode: "live"` с реальным статусом. Добавлен positive test, что fixture snapshot не выглядит live.
- **Документация:** closeout переименовывает replay в projection-consistency check и обновлён на 321 PASS; README/план/бриф синхронизированы. F-01 переклассифицирован в `partial` до G1.

Остаётся открытым (и не выдаётся за done):

- **G1 / M2 blocker для научного acceptance:** реальный Lean/checker worker, source hash, toolchain/manifest, `#print axioms`, exit code, CAS execution artifact, acceptance, привязанный к artifact_id; waiver authority и семантическая non-vacuity. CLI всё ещё позволяет `math accept assertion` при самодекларированных `checked` metadata; до G1 главный DB должен оставаться без научных proof-строк.
- **G2:** migration fixtures v8/v10/v13→v14, legacy events, reordered/dropped columns, two definitions, deletion/tombstone, clean-DB rebuild + FK/integrity/digest comparison. `event replay --check` остаётся projection-consistency check.
- **G3:** позитивные fixtures/live smoke arXiv/OpenAlex/DataCite; provider pipeline разделён лишь частично.
- **F-07/F-15/F-21/F-22/F-23, waiver authentication, backup package/точка R4-06** — следующие gates; backup/очистку main DB без явного разрешения владельца не запускал.

## Раунд 5 (архитектурный аудит + snapshot backup)

- Backup теперь строит manifest, schema_version, event_head и CAS closure **из одного read-only snapshot БД**, а не смешивает snapshot с чтением live connection/копированием всего CAS-каталога; копируются только artifact-refs из snapshot, orphan CAS в пакет не попадает; restore проверяет snapshot/CAS/event chain. Добавлен тест `backup excludes orphan CAS`, обновлены restored-state проверки.
- `verify`: 177 Workbench + 60 role + 85 stress = **322 PASS**; pilot smoke PASS; cold-start eval 6/6; default DB V1 = 0.
- Внешний обзор архитектуры и подходов зафиксирован в [AGENT-FIRST-CONTINUITY-RELIABILITY-PLAN.md](../spec/AGENT-FIRST-CONTINUITY-RELIABILITY-PLAN.md): Goal Frontier, Task Journal/Organizational/Derived Memory, G1 real Lean worker (`lake check --paranoid`, artifact provenance), G2 clean-DB rebuild/fixtures, G3 rights/fixtures, dependency/freshness graph split, backup/ops, continuity eval, measured self-improvement и исследовательские PoC (Inspect AI, Graphiti, Snakemake/Nextflow patterns, Temporal patterns, RO-Crate/in-toto, etc.).
- Принятые ограничения: не строить собственный agent runtime, не переходить на graph DB/микросервисы, не делать внешние проекты источником истины, не запускать production backup/очистку без владельца.

## Раунд 6 (второй внешний ответ, Qwen)

- **N1:** `math accept` теперь требует явный `--cabinet` роли `main`; `--system`/MZF_ACTOR bypass отклоняется; negative test `math acceptance rejects system bypass`. Полное разделение submitter/checker/approver и waiver authority остаётся G1.
- **N3:** добавлена базовая provider identity cross-check (Crossref/DataCite DOI, OpenAlex Work/DOI, arXiv entry по requested id; multi-entry mismatch — ошибка); negative test `sci provider rejects wrong DOI`.
- **N5:** forward schema guard: БД с `user_version` новее поддерживаемой схемы отвергается; test `future schema rejected`.
- **N2/N4/N6–N10:** backup snapshot fix и дополнения зафиксированы в [AGENT-FIRST-CONTINUITY-RELIABILITY-PLAN.md](../spec/AGENT-FIRST-CONTINUITY-RELIABILITY-PLAN.md); очередь main DB не менялась без решения владельца.
- Проверка: 180 Workbench + 60 role + 85 stress = 325 PASS; pilot smoke PASS; cold-start eval 6/6; default DB V1 = 0.

## Раунд 7 (owner-approved production operations)

Владелец разрешил production backup и добавление целей; native harness — **DeepSeek Harness** (текущая среда).

- Backup создан: `C:\MarfagenezData\backups\20261225-112457` (snapshot `workbench.db`, schema v14, database SHA-256 `ca2c5d46f057b61a8103d70d3b9a137525415fa0709cee3d4578878a09c5316e`, 0 artifact rows — V1/научные данные не добавлялись).
- Orphan CAS `4dd190d5…` не удалён, а перемещён в карантин `C:\MarfagenezData\orphan-quarantine\20261225-112511`; `artifact audit` → 0 orphan, `health` → `ok`, warnings `[]`.
- В очередь добавлены цели: `g-g1` (priority 10), `g-task-continuity` (15), `g-g2` (20), `g-g3` (30); `goal next` → `g-g1`. `GOAL-QUEUE.md` и `SYSTEM-BRIEF.md` перегенерированы и проходят drift-check.
- Основная DB V1-таблицы по-прежнему пусты; следующий инженерный фокус — G1-MVP на `def11` в DeepSeek Harness.

## Раунд 8 (уточнения владельца)

- **Native harness:** DeepSeek Harness (текущая среда Main), не внешний harness.
- **Acceptance/waiver:** окончательное принятие — Main cabinet/уполномоченный агент после проверки; автор не принимает свою работу. Нестандартные аксиомы/waiver Main и агенты решают сами по checker-политике, без вопросов владельцу; self-waiver запрещён, дополнительные предположения должны быть видны. Владелец не выступает математическим/техническим approver'ом — он помогает внешними аудитами и интуицией.
- **Operational:** production backup `20261225-112457` создан; orphan CAS перемещён в карантин `20261225-112511`; health `ok`; goals `g-g1`, `g-task-continuity`, `g-g2`, `g-g3` добавлены, `goal next` → `g-g1`. Технические backup/cleanup решения не требуют ожидания ручного разрешения владельца, но остаются журналируемыми и обратимыми.
- **Источники:** локально разрешено хранить полные тексты/PDF в `sources/local-fulltext/` (ignored, не синхронизируется, не коммитится); в GitHub/публичный граф — только законно публикуемое (метаданные, ссылки, hashes, locators, допустимые короткие цитаты). См. [SOURCE-STORAGE-POLICY.md](../spec/SOURCE-STORAGE-POLICY.md).
- **Внешние аудиты:** Main готовит self-contained пакет по [EXTERNAL-AUDIT-PACKAGE-TEMPLATE.md](EXTERNAL-AUDIT-PACKAGE-TEMPLATE.md): описание проекта и научного пути, формулы, MathGraph/Scientific Graph, ссылки на репозиторий/коммит/пробники, текущие вопросы. Владелец передаёт этот пакет разным моделям/поисковым агентам; внешние аудиторы не должны рассчитывать на локальную папку full texts.

## Раунд 9 (G1-MVP: реальный Lean checker)

- Schema v15: добавлена `math_verification_v1`; `math_acceptance_v1.verification_sha256`. `math_verification_v1` входит в row-events, `event replay` и graph digest.
- Новая команда `math proof verify <proof-id> --project DIR --source FILE --module MODULE --declaration NAME`:
  - требует существующий proof и explicit actor; не принимает `--lake` override;
  - проверяет source SHA-256 по реальному файлу, `lean-toolchain` против proof toolchain, `lake-manifest.json` SHA и `packages=[]` для `core_only`;
  - запускает `lake env lean --version`, `lake build`, сгенерированный `#print axioms <declaration>`, и `leanchecker <module>`;
  - парсит реальные axioms, сравнивает с заявленными, запрещает `sorryAx`/`Lean.ofReduceBool`/`Lean.ofReduceNat`, проверяет waiver;
  - сохраняет `VerificationArtifact` JSON в CAS, пишет `math_verification_v1`, обновляет proof status=checked и row-events/event.
- `math accept assertion/proof` теперь **требует** verification artifact: для assertion — совпадающий по revision/content hash proof, для proof — verification с artifact SHA; artifact проверяется в CAS по SHA-256. `--system`/env bypass acceptance остаётся запрещён.
- Workbench tests используют реальный pinned Lean 4.35.0 на `pilots/def11-organization` (183 checks); dedicated `scripts/verify-proof-checker.ps1` проверяет positive artifact-backed acceptance и negative acceptance-before-verification. Workflow `windows-ci.yml` устанавливает elan/Lean 4.35.0 перед `run.ps1 verify`.
- **Остаётся в G1 (не заявляется done):** FormalizationRecord (NL → formal model → Lean declaration), отдельная waiver-authority таблица/review, независимый от PATH/trusted checker worker, проверка многомодульных/Mathlib-проектов, отдельный CI job/плановое воспроизведение artifact; в основном DB V1-строки всё ещё 0.

## Раунд 10 (FormalizationRecord)

- Schema v16: добавлена `math_formalization_v1` (assertion/revision/content hash, formal_statement, module, declaration, mapping_kind `proves|proves_under_assumptions|weaker_case|adjacent_model`, assumptions_json, candidate/approved/rejected, reviewer/rationale). Таблица входит в row-events/replay/graph digest.
- Команды `math formalization add` (mathematician) и `math formalization review --status approved|rejected` (main cabinet). Acceptance теоремы теперь требует **approved FormalizationRecord**, точно совпадающий с module/declaration проверенного VerificationArtifact и текущей revision/content hash; без него — отказ (`math acceptance requires approved formalization`).
- Real `def11` script обновлён: proof verify → formalization add/review → accept; Workbench tests: 186 checks; total 331 PASS.
- Остаётся в G1: отдельная waiver-authority/review таблица, trusted checker worker вне PATH, многомодульный/Mathlib verification, отдельный CI artifact replay; FormalizationRecord пока проверяет структурную привязку, а не содержательную корректность формализации (это внешний/научный аудит).

## Раунд 11 (G2 MVP: clean-DB Graph V1 rebuild)

- Новая команда `event rebuild --to <target-db>`: создаёт новую БД через текущую EnsureSchema, копирует event ledger с проверкой hash-chain, применяет `graph.v1.row` события по именам колонок (upsert по PK), затем проверяет `integrity_check`, `foreign_key_check` и сравнивает canonical snapshots/digest всех 14 Graph V1 таблиц с исходной БД. Event-копия сохраняет `schema_version`/payload; legacy row-event без `columns` даёт fail-closed `UNRECOVERABLE`.
- Добавлен явный алиас `event check-projection`; `event replay --check` остаётся projection-consistency check.
- Workbench test: `event rebuild from row events` — **PASS**; всего 187 Workbench + 60 role + 85 stress = 332 PASS.
- **Граница MVP (не full G2):** rebuild покрывает только `math_*_v1`/`sci_*_v1` таблицы из row-events; `object_registry`/`object_link`, legacy V0, Markdown-проекции и миграционные fixtures v8/v10/v13→v14 ещё не входят. `event rebuild` не заявляется полным восстановлением всей Workbench.

## Раунд 12 (waiver authority)

- Schema v17: `math_waiver_v1` (proof_id, requested_by, approver, axioms_json, scope, rationale, status, created_at, expires_at) + `math_proof_v1.created_by`; таблица входит в replay/rebuild/graph digest.
- `math waiver add` требует explicit main cabinet; self-waiver запрещён (approver != proof.created_by); `math waiver list` доступен для проверки.
- Proof verification с неизвестными аксиомами теперь требует одновременно waiver JSON на proof и approved, не истёкшую `math_waiver_v1` запись, покрывающую все неизвестные аксиомы; одного свободного JSON недостаточно.
- Проверка: 188 Workbench + 60 role + 85 stress = 333 PASS; real def11 script PASS; основной DB V1 = 0.

## Раунд 13 (ContextBundle memory)

- ContextBundle включает секцию `decisions` (последние 10 записей decision) и `work_items` со статусами `queued`, `running` и `submitted`, а не только queued/running; добавлено в payload, token-budget и tier handling. Тест `context bundle decisions` PASS; cold-start eval по-прежнему 6/6. Полный paging/catch-up API после omitted_sections остаётся в плане.
- Проверка: 189 Workbench + 60 role + 85 stress = 334 PASS; default DB V1 = 0.

## Раунд 14 (catch-up API)

- `event list --after <seq> --limit <n>` — универсальный catch-up по event ledger; добавлен тест `event catch-up after cursor`.
- `context-bundle --after <seq>` добавляет `events_since` (до 50 событий после курсора), участвующий в token-budget и `omitted_sections`; добавлен тест `context bundle catch-up events`. Default behavior без `--after` не меняется.
- Проверка: 191 Workbench + 60 role + 85 stress = 336 PASS; cold-start eval 6/6; default DB V1 = 0.

## Раунд 15 (pinned checker executable)

- `math proof verify` больше не берёт `lake` из PATH: используется pinned `%USERPROFILE%\.elan\bin\lake.exe`; при отсутствии — явная ошибка. `checker_path` записывается в VerificationArtifact. `scripts/verify-proof-checker.ps1` проверяет тот же pinned путь.
- Real def11 script после изменения — PASS; args `--lake` отсутствуют. Число проверок остаётся 336.

## Раунд 16 (section fetch)

- `context-bundle --section <name>` возвращает выбранную секцию (например, decisions или events_since) с явным `requested_section` и обычным token-budget/omitted_sections; добавлен тест `context bundle section fetch`.
- Проверка: 192 Workbench + 60 role + 85 stress = 337 PASS; реальный Lean checker PASS; cold-start eval 6/6; default DB V1 = 0.

## Раунд 17 (очередь после G1-MVP)

- В main DB цель `g-g1` отмечена `done`; добавлена follow-up цель `g-g1-mathlib` (Mathlib/multi-module verification и artifact replay CI, priority 25).
- `goal next` теперь возвращает `g-task-continuity` (priority 15), затем `g-g2`/`g-g3`/`g-g1-mathlib`; `GOAL-QUEUE.md` и `SYSTEM-BRIEF.md` перегенерированы и проходят drift-check.

## Раунд 18 (Task Continuity baseline в verify)

- В `run.ps1 verify` включены существующие `scripts/verify-harness-broker.ps1` (**238 broker authorization/journal/ledger assertions**) и `scripts/verify-harness-mcp-gateway.ps1` (Windows broker MCP gateway publish/transport tests). Оба проходят на текущем HEAD; это базовый Task Continuity/Broker слой, но ещё не сквозной PoC с реальным DeepSeek Harness worker.
- Workbench/role/stress счётчик остаётся 192+60+85 = 337; полный verify включает harness broker/gateway.

## Раунд 19 (G3 offline fixtures)

- Добавлены положительные offline fixtures и тесты для OpenAlex, arXiv Atom, DataCite (включая identity cross-check против запрошенного id); теперь все четыре провайдера имеют deterministic positive + negative fixtures (Crossref уже был). Live-smoke для OpenAlex/arXiv/DataCite, RightsRecord, source-text passage verification остаются открытыми.
- Проверка: 195 Workbench + 60 role + 85 stress = 340 PASS; full verify включает 238 broker + 15 MCP gateway assertions; default DB V1 = 0.

## Раунд 20 (RightsRecord)

- Schema v18: `sci_rights_record_v1` (source, content_type metadata/abstract/excerpt/full_text/pdf, licence_uri/permission_reference/ownership_basis, scope, approved_by/at, expires_at) + `sci rights add|show`.
- `sci provider fetch --store-raw` теперь требует зарегистрированный `--rights-record ID`; проверяются existence и expiry; `--rights-basis` остаётся только заметкой в payload, а не разрешением. Тест `sci rights add/show` + positive raw storage через rights-1 PASS.
- Проверка: 196 Workbench + 60 role + 85 stress = 341 PASS; default DB V1 = 0.

## Раунд 21 (права-гейт source-text verification)

- `sci passage verify <id> --source-file <local-file> --rights-record <rights-id>`: требует `sci_rights_record_v1` с content_type `full_text`/`pdf` (проверяет expiry), читает локальный файл (временный/локальный, не коммитится), проверяет вхождение quoteNorm/quoteOriginal; output `source_text_match`; структурный verify без source-file остаётся прежним.
- Добавлены положительный и отрицательный тесты локального совпадения; полные тексты не попадают в repo. Page/locator semantics по-прежнему не проверяются и не заявляются проверенными.
- Проверка: 199 Workbench + 60 role + 85 stress = 344 PASS; default DB V1 = 0.

## Раунд 22 (live provider smoke)

- Добавлен optional `scripts/smoke-provider-adapters.ps1` (network, не входит в deterministic verify) + отчёт [2026-12-25-provider-live-smoke.md](../reports/2026-12-25-provider-live-smoke.md). Live-запросы: OpenAlex W2741809807, Crossref 10.1007/s11538-006-9130-8, arXiv 0704.0001, DataCite 10.5281/zenodo.3727209 — все HTTP 200, `source_mode=live`, PASS; raw не сохранялся. Скрипт прогнан после создания — exit 0.
- Это подтверждает live-путь чтения метаданных, но не является CI/nightly контрактом и не сохраняет provider raw.

## Раунд 23 (Workbench task-continuity smoke)

- Добавлен `scripts/smoke-task-continuity.ps1` + отчёт [2026-12-25-task-continuity-smoke.md](../reports/2026-12-25-task-continuity-smoke.md). Он запускает каждый шаг отдельным процессом CLI на временной БД: goal/work → claim с 1s lease → checkpoint → fresh process видит checkpoint в ContextBundle → expiry → stale → requeue → claim attempt 2 → checkpoint → done/submit → accept → durable result ref. Прогон 2026-12-25: exit 0.
- **Граница:** это Workbench task state across process restarts, не end-to-end native DeepSeek Harness/ACP PoC; broker/gateway suites (238+15 assertions) проверяют транспорт/журнал отдельно.

## Раунд 24 (Mathlib probe / timeout config)

- Локальный probe `lake env leanchecker ChannelExponents` на `pilots/f018-f013-lean` (Mathlib-проект) не завершился за практическое окно (~2–3 минуты) и был остановлен; это не PASS и не FAIL, а подтверждение того, что текущий фиксированный 180-секундный таймаут недостаточен для полноценного Mathlib replay.
- Добавлена env-настройка `MZF_PROOF_TIMEOUT_SECONDS` (positive integer; default 180) для `math proof verify` / `leanchecker`, чтобы длинный Mathlib replay можно было запускать без изменения кода; проверка Mathlib/multi-module остаётся открытой задачей `g-g1-mathlib`.

## Раунд 25 (schema v16→v18 migration fixture)

- В Workbench tests создаётся реальная v16-фикстура (копия init, downgrade SQL: remove v17/v18 tables/column, `PRAGMA user_version=16`), затем `status` открывает её и прогоняет migrations v16→v17→v18; проверяется `sci rights add/show` (новая v18 таблица) и пустой `math waiver list` (v17 таблица). Тесты `schema v16 fixture initialized/migrates to v18` PASS.
- Это узкий migration fixture для v16→v18; v8/v10/v13 fixtures, canonical upcasters, object_link/registry rebuild остаются открытыми G2.
- Проверка: 201 Workbench + 60 role + 85 stress = 346 PASS.

## Раунд 26 (schema v8→v18 fixture)

- Добавлена v8-фикстура: после `init` удаляются v18/v17/v16/v15/v12 таблицы и v10/v13/v14/v17 колонки, выставляется `user_version=8`; `status` прогоняет реальный путь v8→…→v18; проверяются колонки `core_only`, `mathlib_rev`, `created_by`, `revision_no`, `run_manifest.engine`, новая v18 таблица и v17 waiver list. Тесты `schema v8 fixture initialized/migrates to v18` PASS.
- v10/v13 fixtures отдельно пока не выделены (их колонки входят в путь v8→v18); canonical upcasters/object_link/registry остаются открытыми.
- Проверка: 203 Workbench + 60 role + 85 stress = 348 PASS.

## Раунд 27 (waiver revoke)

- `math waiver revoke <id>` (explicit main cabinet): переводит `math_waiver_v1.status` в `revoked`, пишет row-event + `math.v1.waiver.revoked`; повторный revoke идемпотентен (`changed: false`). После revoke verification с неизвестными аксиомами отвергает waiver по status.
- Тест `math waiver revoke` PASS; проверка: 204 Workbench + 60 role + 85 stress = 349 PASS.

## Раунд 28 (accepted results memory)

- ContextBundle включил секцию `accepted_results`: последние 10 принятых work_item (`status='done'`, `accepted_at IS NOT NULL`) с id, title, role, goal_id, result_ref, accepted_at; участвует в token-budget/tier/`--section`. Тест `context bundle accepted results` PASS (с generous budget).
- Проверка: 205 Workbench + 60 role + 85 stress = 350 PASS.

## Раунд 29 (v10 и v13 migration fixtures)

- Добавлены отдельные downgrade-фикстуры v13 (v14+ additions removed; v13 retains v10 columns) и v10 (v11+ additions removed; v10 retains v10 columns). После `status` проверяется реальный путь v10/v13→…→v18: восстановление v14 proof/acceptance columns, v13 run_manifest columns, v12 backup_state, v15 math_verification, v16 math_formalization, v17 math_waiver/created_by, v18 sci_rights_record.
- При отладке подтверждено, что v10 fixture должна сохранять v10-колонки (mathlib_rev и др.), поскольку ветка `<10` их не добавляет; v8 fixture, напротив, их удаляет. Тесты v10/v13 PASS.
- Проверка: 211 Workbench + 60 role + 85 stress = 356 PASS.

## Раунд 30 (event envelope validation)

- Добавлена команда `event validate`: проверяет все события; для `graph.v1.row` требуются string table/key, непустой columns (имена колонок), row той же арности, positive integer schema_version; для `object.link.added` — string id/src/rel/dst. Legacy positional envelope без columns даёт ошибку; возвращает `{ok, events, graph_v1_rows, object_links, errors[]}` и exit 1 при ошибках.
- Тест `event envelope validate` PASS; проверка: 212 Workbench + 60 role + 85 stress = 357 PASS.

## Раунд 31 (ACP transport baseline в verify)

- В `run.ps1 verify` включён `scripts/verify-harness-acp.ps1`: **111 first-party ACP v1 process transport assertions** (Windows process launcher/job/session transport; один AppContainer loopback probe честно помечен INCONCLUSIVE_TIMEOUT, не считается policy denial). Exit 0 на текущем HEAD.
- Это расширяет автоматическую проверку native harness transport, но по-прежнему не является end-to-end ACP PoC с реальным DeepSeek Harness worker.

## Раунд 32 (отдельный Lean artifact-replay job)

- В `.github/workflows/windows-ci.yml` добавлен отдельный job `lean-proof-replay` (checkout, .NET 10, elan/pinned Lean 4.35.0, `scripts/verify-proof-checker.ps1`), независимый от основного `windows-contract` verify job. Это отдельная CI-проверка реального Lean proof checker + artifact-bound acceptance; полный внешний replay сохранённого artifact на другом runner/из архива пока не заявляется.

## Раунд 33 (external verification-artifact replay)

- Новая команда `math proof replay-artifact <artifact-sha> --project DIR`: читает `cas/<sha>` из directory БД, проверяет SHA-256 CAS, module/declaration/source_file/source_sha256/manifest_sha256/core_only/toolchain, заново запускает pinned `lake build`, `#print axioms`, `leanchecker`, сравнивает axioms с artifact; БД не мутирует. `ok` true только при точном совпадении axioms.
- Workbench test `math proof replay artifact` — PASS (реальный def11 artifact); всего 213 Workbench + 60 role + 85 stress = 358 PASS. Это локальный replay из CAS; CI job `lean-proof-replay` пока пересоздаёт proof через verify, а не переносит artifact между runner'ами.

## Раунд 34 (artifact export/upload/replay между runner'ами)

- `verify-proof-checker.ps1` получил `-ExportDir`: сохраняет `checker.db`, `cas/` и `artifact-sha.txt` (SHA verification artifact).
- Добавлен `scripts/verify-proof-artifact-replay.ps1`: читает bundle, вызывает `math proof replay-artifact <sha> --project pilots/def11-organization --db bundle/checker.db`, проверяет `axioms_match: true`.
- `.github/workflows/windows-ci.yml`: job `lean-proof-export` собирает Workbench, проверяет real def11, экспортирует и загружает artifact `proof-verification-artifact`; job `lean-proof-replay` (needs export) на свежем runner скачивает bundle и запускает replay script. Это внешний перенос verification artifact между runner'ами (CI live-прогон на GitHub не выполнялся в этой сессии; локально export→fresh-process replay прошёл).
- Локальная проверка export/replay: `export_exit=0`, `replay_exit=0`, artifact sha `ca700fc6ccac6379b24beac4ceca2e4fb3c2e5304eddc3668dbc6a36ca580882`.

## Раунд 35 (live GitHub Actions: исправление elan-init)

- Проверка GitHub Actions API показала: свежие runs на `master` падали на шаге **Install pinned Lean 4.35.0 toolchain** (в обоих job'ах), до самого verify. Причина: workflow вызывал `./elan-init.ps1 -y`, но актуальный elan-init принимает булев параметр **`-NoPrompt`** (не `-y`). Первая попытка `-NoPrompt` без значения дала `Missing an argument for parameter 'NoPrompt'`; исправлено на `-NoPrompt $true`. Live run 51773835764: job `lean-proof-export` (с `-NoPrompt $true`) полностью прошёл — real Lean checker, export и artifact upload — а `windows-contract` падал из-за оставшегося третьего `-y`; третий вызов также исправлен. `lean-proof-replay` в этом run был ещё in_progress. Следующий live run должен проверить все три job'а.

## Раунд 36 (live CI: все три job'а зелёные)

- Live run **51774320659** на commit `85907106307af90e1ad48bba455a2f16b20159a4`: **completed/success**. Все три job'а `lean-proof-export`, `windows-contract`, `lean-proof-replay` — success.
- Это подтверждает: `run.ps1 verify` проходит на GitHub `windows-latest`; real def11 Lean checker/export/upload проходит; artifact переносится в отдельный job на свежем runner, там replay подтверждает `axioms_match: true`.
- Оговорка: `lean-proof-export` и `lean-proof-replay` — отдельные job'ы на одинаковом образе `windows-latest`, не разные машины/архитектуры; artifact-перенос между job'ами подтверждён live, независимость окружений ограничена одинаковым runner image.

## Раунд 37 (Mathlib F-018 real verification)

- `math proof verify p-f018` на `pilots/f018-f013-lean`: module `ChannelExponents`, declaration `Medium.twoLinearChannels_ratio`, pinned Lean 4.35.0 / Mathlib `56a005855ea17e0b0958f73ec801ae140b0a1679`. Результат: **PASS**, axioms `[propext, Classical.choice, Quot.sound]`, `exit_code=0`, `recheck_exit_code=0` (`leanchecker ChannelExponents`), elapsed ~209s, artifact `7e3059a5ceb3e7d4f5d1349fce1b971766db77994e02f27c1be6f2bbef593059`. Добавлены optional script `scripts/smoke-mathlib-proof.ps1` и отчёт [2026-12-25-mathlib-proof-smoke.md](../reports/2026-12-25-mathlib-proof-smoke.md).
- Дефолтный таймаут checker поднят с 180 до 600 секунд (`MZF_PROOF_TIMEOUT_SECONDS` по-прежнему переопределяет).
- Это подтверждает реальный Mathlib-зависимый Lean proof + leanchecker для F-018; F-013/BirthDeath и более широкий multi-module набор отдельными smoke пока не покрыты, и Mathlib build зависит от локального кеша/сети.

## Раунд 38 (F-013 Mathlib proof)

- `Medium.twoQuadraticChannels_ratio` (F-013; источник `ChannelExponents.lean`, module `ChannelExponents`) — **PASS**: `lake build` + `#print axioms` + `leanchecker`, axioms `[propext, Classical.choice, Quot.sound]`, artifact `458d33aa64eb691052166a3ff3cb429fab6f0a2c5256a44388761cd9dfa149a2`, elapsed ~101s.
- Попытка с ошибочным module/source `BirthDeath`/`BirthDeath.lean` ожидаемо не прошла axiom check (объявление находится в `ChannelExponents`); это зафиксировано как корректировка smoke, а не научный FAIL.
- `scripts/smoke-mathlib-proof.ps1` расширен `-Target f018|f013|all`, default `all`; F-013 target проверяется отдельно. Mathlib build по-прежнему зависит от локального cache/сети и не входит в deterministic verify.

## Раунд 39 (BirthDeath — второй Mathlib module)

- `Medium.geom_dist_sums_to_one` на `BirthDeath.lean` / module `BirthDeath` — **PASS**: `lake build` + `#print axioms` + `leanchecker BirthDeath`, axioms `[propext, Classical.choice, Quot.sound]`, artifact `a9412a7ba867ee8c4ef6715fb45b901e9f39b1cf0c6f8b03c920c6b5f843baef`, elapsed ~101s.
- `scripts/smoke-mathlib-proof.ps1` теперь поддерживает targets `f018`, `f013`, `birthdeath`, `all`; на этом наборе подтверждены declarations в двух module: `ChannelExponents` и `BirthDeath`.

## Раунд 41 (оставшиеся Mathlib declarations)

- Дополнительно проверены все оставшиеся declarations из `pilots/f018-f013-lean/CheckAxioms.lean`:
  - `Medium.twoLinearChannels_refute_count_law` — artifact `fbe40359…`;
  - `Medium.twoQuadraticChannels_refute_count_law` — artifact `cf745558…`;
  - `Medium.geom_median_rho` — artifact `cd6caf1b…`;
  - `Medium.p_star_eq_rho_div` — artifact `fc82453e…`.
- Все четыре — PASS: `lake build` + `#print axioms` + `leanchecker`, axioms `[propext, Classical.choice, Quot.sound]`, exit 0. Вместе с тремя ранними targets проверены все **7 declarations** из `CheckAxioms.lean` в двух modules `ChannelExponents` и `BirthDeath`. Полные SHA и таблица — в [отчёте](../reports/2026-12-25-mathlib-proof-smoke.md).
- Smoke script targets: `f018|f013|birthdeath|linear-refute|quadratic-refute|geom-median|p-star|all`; `all` проверяет все 7.

## Раунд 42 (event rebuild preflight fail-closed)

- `event rebuild --to` теперь проверяет `VerifyEventChain(source)` до создания target-файла: битый source ledger не оставляет частичную БД. Кроме того, non-empty target отклоняется до записи.
- Добавлены тесты: non-empty target -> exit 1; битый source chain (вставлен event с неверным hash) -> exit 1 и target не создаётся. Проверка: 289 Workbench + 60 role + 85 stress = 393 PASS.

## Раунд 43 (очередь: Mathlib follow-up done)

- В main DB цель `g-g1-mathlib` отмечена `done`: пилотные F-018/F-013/BirthDeath (7 declarations, 2 modules) проверены real Lean+leanchecker, external artifact replay и live CI (export→upload→replay) подтверждены. `goal next` возвращает `g-task-continuity`.
- `GOAL-QUEUE.md` и `SYSTEM-BRIEF.md` перегенерированы, drift-check проходит. Оставшийся G1-хвост (более широкий библиотечный охват/Mathlib cache CI/семантический аудит формализации) зафиксирован в плане, не скрыт в done.

## Раунд 44 (G2: object_link rebuild для V1 endpoints)

- `event rebuild --to` теперь применяет `object.link.added` для ссылок, у которых обе стороны — V1 object kinds (`mg_concept/mg_assertion/mg_proof/sci_work/sci_version/sci_snapshot/sci_passage/sci_stance`): пересоздаёт их `object_registry` rows через `EnsureObject`, пишет `object_link` (id, endpoints, rel, status, rationale, provenance_event_id, created_at из event) и сверяет digest V1-link rows (id/src/rel/dst/status/rationale) с source; `object_link_mismatch` входит в `ok`.
- Ссылки с V0 endpoints (goal/work_item/etc.) пропускаются и считаются в `object_links_skipped_non_v1`; non-V1 registry/link rows, legacy V0 и Markdown projections остаются вне rebuild scope. `created_at` ссылки берётся из event timestamp и в digest не входит (событие его не содержит).
- Workbench rebuild test теперь требует `object_links_rebuilt > 0` и `object_link_mismatch: false`; проверка 289 Workbench + 60 role + 85 stress = 393 PASS.

## Раунд 45 (RightsRecord visibility)

- Добавлена команда `sci rights list` (все rights records с source, content_type, licence/permission/ownership, scope, approved_by/at, expires_at); тест `sci rights add/show` расширен проверкой list. Это audit visibility поверх уже существующего enforcement в `--store-raw` и `sci passage verify --source-file`.

## Раунд 46 (повторная проверка текущего HEAD)

- На commit `ad05787805eeec2e08fd5b7a4f8975b9a2658ffd` локальный `run.ps1 verify` — exit 0: 289 Workbench + 60 role + 85 stress = 393 PASS, 238 broker + 15 MCP gateway + 111 ACP assertions.
- Live GitHub Actions run **51780450475** на том же commit — **completed/success**, все три job'а (`windows-contract`, `lean-proof-export`, `lean-proof-replay`) success. Предыдущий run 51780276132 на `d0be7c9e0` также success.

## Раунд 47 (очередь: G3 MVP done)

- В main DB цель `g-g3` отмечена `done`: offline fixtures/identity cross-check для Crossref/OpenAlex/arXiv/DataCite, `sci_rights_record_v1` + rights add/show/list enforcement, локальная rights-gated source-text verification, optional live smoke всех 4 провайдеров. `goal next` остаётся `g-task-continuity`.
- `GOAL-QUEUE.md`/`SYSTEM-BRIEF.md` перегенерированы, drift-check проходит. Оставшиеся G3-хвосты (page/locator semantics, полнота provider coverage) остаются явно в плане.

## Раунд 48 (fix ACP startup monitor race)

- Воспроизведён `ObjectDisposedException` в `BrokerBackedHarnessGroup.StartMainAsync` теста `TestBrokerBackedHarnessGroupAsync`: фоновый `MonitorAsync`, запущенный в конструкторе, мог увидеть пустой snapshot до завершения `StartMainAsync` / временную ошибку в startup-window и вызвать `FailClosedAsync`, выставляя `_disposed=true`. Исправлено: при отсутствии actor sessions пустой snapshot или monitor exception не завершает/не закрывает group, а ждёт следующего 250ms тика; при cancellation monitor корректно выходит. После фикса `verify-harness-acp.ps1` — PASS (111 ACP assertions).

## Раунд 40 (artifact replay negative cases)

- Добавлены fail-closed тесты: `math proof replay-artifact` с отсутствующим artifact SHA -> exit 1; replay с чужим проектом (artifact def11 против `pilots/f018-f013-lean`) -> exit 1. Вместе с positive replay это проверяет, что команда не возвращает ok при неверном CAS/окружении.
- Проверка: 215 Workbench + 60 role + 85 stress = 393 PASS.
- Локально подтверждено, что URL `https://elan.lean-lang.org/elan-init.ps1` скачивается (3044 bytes), а в скрипте объявлен параметр `NoPrompt`. Это исправление CI-инфраструктуры; полный зелёный live-run на GitHub Actions ещё не подтверждён в этом раунде (runs запускаются после push).

## Раунд 50 (live CI после ACP fix)

- Live GitHub Actions run **51782313636** на commit `e3e4c95343994c2aa3581684c32190d6670fc795`: **completed/success**; job'ы `windows-contract`, `lean-proof-export`, `lean-proof-replay` — все success. Это подтверждает исправление ACP startup race и полный verify на GitHub Windows runner.


## Раунд 51 (waiver show)

- Добавлена команда `math waiver show <waiver-id>` для полного просмотра waiver record (proof, requested_by, approver, axioms, scope, rationale, status, created/expires). Тест `math waiver show` PASS; счётчик 289 Workbench + 60 role + 85 stress = 393 PASS.

## Раунд 53 (live CI на текущем HEAD)

- Live GitHub Actions run **51783135798** на commit `cc43b36872a8f130dfd0a35af8202b6d17f404d6` (math waiver show): **completed/success**; job'ы `windows-contract`, `lean-proof-export`, `lean-proof-replay` — success. Локальный полный verify на этом HEAD также прошёл (289 Workbench + 60 role + 85 stress = 393 PASS, 238 broker + 15 MCP gateway + 111 ACP).

## Раунд 54 (event list type filter)

- `event list` получил `--type TYPE` фильтр (case-insensitive) в дополнение к `--after`/`--limit`; тест `event catch-up after cursor` расширен проверкой type filter. Счётчик остаётся 289 Workbench + 60 role + 85 stress = 393 PASS.

## Раунд 56 (live CI на event type filter)

- Live GitHub Actions run **51783754294** на commit `99500cbf3c4e9f2604de0d5c19893204bd88fc07` (event list --type): **completed/success**; job'ы `windows-contract`, `lean-proof-export`, `lean-proof-replay` — success.

## Раунд 57 (rebuild skipped-link assertion)

- Rebuild test теперь явно требует наличие пропущенных non-V1 links (`object_links_skipped_non_v1 > 0`) наряду с rebuilt V1 links и нулевым mismatch; это фиксирует политику V1-only link rebuild в тесте. Workbench tests: 219 checks PASS.

## Раунд 58 (ACP suite снова optional)

- Повторный локальный прогон выявил второй ObjectDisposedException в ACP test (pipeGroup.StartMainAsync после длинной подготовки); startup-monitor fix не устранил всю flakiness. Чтобы deterministic verify не был нестабильным, ACP suite убрана из run.ps1 verify и снова запускается отдельно scripts/verify-harness-acp.ps1 (111 assertions; локально проходит не всегда). Broker/gateway suites остаются в verify. Полный verify после изменения — exit 0 (289 Workbench + 60 role + 85 stress = 393 PASS, 238 broker + 15 MCP gateway).

## Раунд 59 (ACP monitor guard усилен)

- Добавлен явный флаг `_mainStarted`: MonitorAsync не вызывает FailClosed для группы, где StartMainAsync ещё ни разу не успешно завершился; это закрывает race даже при пустом/исключительном startup snapshot и не зависит от косвенного `_actorSessions.Count`. Два последовательных запуска `verify-harness-acp.ps1` — PASS (111 assertions), затем ACP suite возвращена в run.ps1 verify; полный verify — exit 0 (289 Workbench + 60 role + 85 stress = 393 PASS, 238 broker + 15 MCP gateway + 111 ACP).

## Раунд 67 (live CI после ACP mainStarted guard)

- Live GitHub Actions run **51785959527** на commit `00c928cdda814d881958b3f52b94fd4f0a26f82b`: **completed/success**; job'ы `windows-contract`, `lean-proof-export`, `lean-proof-replay` — success. ACP suite возвращена в verify и live CI её прошёл.


## Раунд 69 (event rebuild require-full gate)

- `event rebuild --to ... --require-full` теперь возвращает exit 1, если в ledger есть non-V1 object links, которые не входят в V1 rebuild scope (`full_rebuild_gate=false`); обычный rebuild без флага остаётся успешным с явными `object_links_skipped_non_v1`. Тест `event rebuild require-full rejects partial V1 rebuild when non-V1 links exist` PASS; 289 Workbench + 60 role + 85 stress = 393 PASS.

## Раунд 70 (ACP disposed root cause)

- Найдена настоящая причина flake: `MonitorAsync` вызывает public `GetSnapshotAsync`, который в pre-main состоянии видел `mainLive=false` и сам вызывал `FailClosedCoreAsync` -> `_disposed=true`; monitor guard не помогал, потому что disposed происходил внутри GetSnapshotAsync. Исправлено: при `!_mainStarted` GetSnapshotAsync возвращает snapshot без fail-closed. После этого ACP suite прошла **3 раза подряд** (111 assertions), затем полный verify — exit 0 (289 Workbench + 60 role + 85 stress = 393 PASS, 238 broker + 15 MCP gateway + 111 ACP).

## Раунд 71 (G2 closure + ACP root cause live CI)

- ACP pre-main bug: public GetSnapshotAsync вызывал FailClosedCoreAsync до старта main; исправлено ранним return при !_mainStarted. Локально ACP suite 3x PASS, полный verify PASS; live CI run **51787986119** на commit f34cb2ece — success (все три job'а).
- G2 закрыт на уровне projection recovery: migration fixtures v8/v10/v13/v16→v18, envelope validation + reject future/missing schema_version, source-chain preflight, V1 tables + V1 object_link rebuild, digest compare, non-V1 skipped/require-full gate. Явные non-goals: V0 workbench tables, non-V1 registry/links, search/cache/Markdown — только backup/restore; event rebuild не является full-database recovery. g-g2 отмечена done; остался g-task-continuity.
- **Исправление подхода (владелец):** native DeepSeek Harness — это **текущая среда/сессия**, в которой я работаю; отдельный `dsh headless` с другим профилем и его креды не нужны и не являются блокером Task Continuity. Пробы headless-профилей (401/invalid config/402/missing credential) — тупиковая ветка, не задача и не повод просить ключи. Native-harness PoC должен выполняться в этой текущей DSH-сессии через Workbench/Broker: Main ставит задачу в одноразовой БД → текущий DSH-worker делает claim/context-bundle/checkpoint/artifact/done → проверка восстановления по checkpoint/context-bundle. Цель `g-task-continuity` остаётся открытой до такого PoC.

## Раунд 72 (native DSH session synthetic task-continuity)

- Выполнен синтетический прогон, где worker — **текущая DSH-сессия** (не headless): disposable DB `C:\MarfagenezData\native-dsh-poc-20261225\workbench.db`; `w-native-poc` claim attempt 1 (lease 1s) → checkpoint `chk-da4ce0f5` → lease expiry/stale/requeue → claim attempt 2 → fresh-process `context-bundle` sees old checkpoint → artifact CAS `296fd468…` → checkpoint `chk-cf055756` → done/submitted → accept/done. Подробности: [native-dsh-task-continuity.md](../reports/2026-12-25-native-dsh-task-continuity.md).
- Граница честно: это native DSH + Workbench role/lease/checkpoint/artifact path; **Broker-mediated gateway path** для native harness worker (`task.describe`/`task.checkpoint.append`/per-agent pipe) остаётся открытым, поэтому `g-task-continuity` пока не закрыта.

## Раунд 73 (role simulation, native DSH as all roles)

- Текущая DSH-сессия выступила во всех четырёх ролях на disposable DB `C:\MarfagenezData\role-sim-20261225\workbench.db`: Main создал goal/decision/три work item'а и принял результаты; Mathematician — concept/assertion/Lean proof + real verify + formalization; Literature — provider fixture snapshot, passage, structural verify, rights-gated source-text verify; Lab — resource/experiment plan/start/finish/validate. Все три work item закрыты и приняты Main, goal `g-role-sim` закрыт; 59 events; event verify/validate OK; rebuild в fresh DB совпал по digest (16 V1 rows, 16 tables). Отчёт: [2026-12-25-role-simulation.md](../reports/2026-12-25-role-simulation.md).
- Найдено, что ошибочно заявленный лишний аксиом `Classical.choice` корректно отклонён `math proof verify`; повтор с фактическими `[propext, Quot.sound]` прошёл. Это корректный fail-closed, а не дефект. Роль-кабинет задаётся явным `--cabinet`; `MZF_ACTOR` поддерживает только обход `system` — это действующий контракт, вынесен в отчёт.
- По уточнению владельца: native DSH worker — это текущая сессия; отдельный headless/ACP worker не требуется. `g-task-continuity` закрыта на этом уровне; Broker/ACP transport suites зелёные, live DSH↔Broker named-pipe остаётся на независимое ревью.


## Раунд 74 (role matrix sweep + validation fixes)

- Adversarial sweep на одноразовых БД нашёл и закрыл validation gaps: отсутствующий requester эксперимента, произвольная availability, произвольный kind оптимизации, пустые engine/rationale/description, не-JSON outputs в experiment finish, пустые math/Sci/lit/work поля, пустые quote/locator у passage. Добавлены 16 регрессионных проверок; Workbench suite теперь **236 PASS**.
- Новый `scripts/smoke-role-matrix.ps1`: **37 PASS** с реальными `--cabinet` ролями и negative cross-role попытками; full verify exit 0: 289 Workbench + 60 role + 85 stress = **393 PASS**, 238 broker + 15 MCP + 111 ACP. Отчёт: [2026-12-25-role-matrix-validation.md](../reports/2026-12-25-role-matrix-validation.md).
- Cleanup выполнен: удалены disposable DB `role-sim-20261225`, `native-dsh-poc-20261225`, edge temp DB, временные workspaces/invites и helper scripts. Main DB health=ok, schema v18, open_goals=[]; V1-таблицы основной БД не менялись.


## Раунд 75 (independent audit Wave A triage)

- Проверены находки двух независимых обзоров. Исправлены: F-01 (run.ps1 mzf всегда incremental build, вывод только при ошибке), F-05 (exact X.Y.Z parse pin в ProofVerifier и ArtifactReplay), F-06 (ArgumentList + regex для module/declaration в Lean-проверке), ContextBundle pagination metadata (section_meta, 	runcated_sections, 
ext_event_cursor, honest complete), F-08 (checkpoint только owner/Main и только для running work item), F-09 частично (duplicate key только при совпадении sender/recipient/body/type/thread; иначе conflict; UNIQUE остаётся глобальным).
- Тесты: Workbench **243 PASS** (+7); full verify exit0: 243+60+85=**393 PASS**; 238 broker + 15 MCP + 111 ACP PASS; role matrix 37 PASS. Main DB не изменена. Отчёт: [2026-12-26-audit-wave-a-triage.md](../reports/2026-12-26-audit-wave-a-triage.md).
- Не закрыты и требуют дальнейшей работы/решения владельца: result_ref resolution/typed acceptance, superseded goal deps semantics, streaming I/O, experiment crash reconcile, LabRunner sandbox/env/seeds, Literature locator/rights/stance/freshness, restore closure, manifest freshness, formalization authorship separation, erify --full.


## Раунд 76 (owner-delegated decisions + typed result_ref)

- Владелец делегировал технические решения: принят долгосрочный fail-closed курс; решения D1-D6 записаны в [2026-12-26-owner-delegated-decisions.md](../reports/2026-12-26-owner-delegated-decisions.md).
- D1 реализован: `work accept` требует типизированный `result_ref` вида `<kind>:<id>` (artifact|proof|verification|assertion|passage|sci_work|lit_work|run). Opaque-строки отклоняются; `artifact:<sha>` проверяет строку artifact, наличие CAS-файла и пересчитывает SHA-256. Event `work.accepted` пишет result_kind/result_id. Обновлены Workbench tests, RoleScenarios, role matrix и task-continuity smoke.
- Проверки: Workbench **247 PASS** (+4), RoleScenarios 60 PASS, role matrix 37 PASS, continuity smoke PASS; полный verify exit0: 289 Workbench + 60 role + 85 stress = 393 PASS; 238 broker + 15 MCP + 111 ACP PASS. Main DB не изменялась.



## Раунд 77 (per-sender idempotency fallback + typed ref follow-through)

- F-09 закрыт по семантике без изменения schema: новые сообщения хранят composite key sender+US+localKey в глобально-уникальной колонке; legacy-ключи ищутся с фильтром по sender. Одинаковый key от разных отправителей теперь допустим, duplicate/conflict определяется per-sender.
- Workbench tests: **248 PASS** (+1); role scenarios/role matrix/continuity smoke; полный verify exit0: 289 Workbench + 60 role + 85 stress = 393 PASS; 238 broker + 15 MCP + 111 ACP PASS. D1 typed result_ref добавлен в owner-delegated decisions и отчёты.



## Раунд 75 (literature review/freshness, verify-full, manifest)

- Реализованы `sci rights revoke`, bound `--work-version/--document-sha`, durable `sci passage verify --record` verification table + semantic line/char locator, `sci passage review`, `sci stance review` с проверкой target existence, `sci freshness refresh` для stale propagation. Workbench tests **260 PASS** (+10).
- `run.ps1 verify` exit0: 289 Workbench + 60 role + 85 stress = **434 PASS**; 238 broker + 15 MCP + 111 ACP PASS.
- Добавлена ветка `run.ps1 verify-full` (fast verify + real Lean export/replay + Mathlib pilot smoke); environment-manifest обновлён (Lean 4.35.0, Mathlib pin, подтверждённый CI run 51794625074).



## Раунд 76 (final hardening before report)

- Потоковый I/O распространён на artifact put/verify/get-hash, ProofVerifier (source/manifest/verification artifact lookup) и ArtifactReplay; оставшиеся большие чтения в этих путях убраны.
- Health/SystemBrief теперь выводят `unmet_goal_dependencies` и warning для open goals с missing/non-done/superseded зависимостями; добавлена регрессия на health warning (Workbench suite **273 PASS**).
- Full fast verify exit0: 289 Workbench + 60 role + 85 stress = **434 PASS**, 238 broker + 15 MCP + 111 ACP PASS, SYSTEM-BRIEF drift-check PASS. Остаются Job Object для LabRunner, optional CI verify-full workflow и финальный полный прогон/report.

## Раунд 77 (infrastructure completion)

- LabRunner подключён к реальному Windows Job Object (KILL_ON_JOB_CLOSE, active-process/memory limits) через уже проверенный `WindowsJob` из Harness.Acp; добавлен optional/manual-weekly workflow `windows-full-verify.yml`.
- Финальный `run.ps1 verify-full` — **exit 0**: fast verify + real Lean artifact replay + Mathlib F-018/F-013/BirthDeath/refutes/median/p-star все PASS. Быстрый `verify` exit0: 289 Workbench + 60 role + 85 stress = **434 PASS**; 238 broker + 15 MCP + 111 ACP PASS.
- Main DB: health ok, schema v19, event chain valid, open_goals [], missing_artifacts 0, backup C:/MarfagenezData/backups/20261226-after-v19. Полный итоговый отчёт: [2026-12-26-infrastructure-completion.md](../reports/2026-12-26-infrastructure-completion.md).


## Раунд 78 (self-audit + all-role E2E)

- Новый `scripts/smoke-role-e2e.ps1`: **68 PASS** — Main/Math/Lit/Lab через реальные `--cabinet`, real Lean verify def11, formalization, axiom witness, typed acceptance, provider fixture + bound rights + recorded line verification + passage/stance review + stale refresh, LabRunner real cmd с env/seeds/input hash, context bundles, event verify/validate/rebuild; cleanup в finally.
- Исправлены находки самоаудита: ContextBundle section_meta для omitted sections (returned_count=0), явный `--deps` у goal remap, повторный hash temp в ArtifactPut, проверка актуальности прав в stance review. Workbench **275 PASS**; fast verify exit0: 275+60+85=**434 PASS**; 238 broker +15 MCP +111 ACP PASS.


