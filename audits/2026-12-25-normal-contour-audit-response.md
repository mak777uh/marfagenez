# Ответ на независимый аудит closeout (F-01…F-23)

**База:** аудит ветки `plan/agent-first-20261224` / `master` на commit `07767911c` и предыдущих; данный ответ — commit с post-audit hardening. **Проверка после исправлений:** см. `run.ps1 verify` в текущем HEAD; ожидаемо 161 Workbench + 60 role + 85 stress = 306 PASS. Основной DB остаётся без V1-научных строк; Lean-пилоты не пересобирались в этом раунде.

## Исправлено в коде/скриптах

| finding | статус | что изменено |
|---|---|---|
| F-01 acceptance/ProofRecord | fixed (strict) | `math proof add --status checked --kind lean` требует toolchain/source-sha/command/axioms; Mathlib требует `--mathlib-rev` и `--manifest-sha` (core — явный `--core-only`); требуется `--non-vacuity`. `math accept assertion` принимает только `evidence_kind=lean`, `status=checked`, `proves/proves_under_assumptions`, полный metadata, непустые axioms; `sorryAx` запрещён; неизвестные аксиомы только при явном `axiom_waiver`. Не-lean checked proof больше не проводит theorem acceptance. |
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
| F-13 acceptance revision binding | deferred | `math_acceptance_v1` пока не хранит revision_id; нужна миграция и invalidation policy. |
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

- **Q1 strict proof:** source SHA и manifest SHA валидируются как 64-hex; `--core-only` персистится в `math_proof_v1.core_only` и проверяется в acceptance; `non_vacuity_json` требует непустой semantic witness, а не просто non-null; `axiom_waiver_json` требует объект с `actor`, `rationale`, `scope`, а неизвестные axioms покрываются явным списком `axioms`; `Lean.ofReduceBool`/`Lean.ofReduceNat` заблокированы как `sorryAx`. `math accept proof` теперь проходит тот же strict Lean predicate. Revision target хранится в proof (`target_revision_no`, `target_content_sha256`).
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
