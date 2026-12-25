# Agent-First Continuity & Reliability Plan

**Статус:** рабочий план после внешнего архитектурного аудита и обзора подходов (2026-12-25). Он не отменяет `NORMAL-CONTOUR-PLAN.md`, `DECISIONS.md` и семантический freeze MathGraph/Scientific Graph V1.

## 1. Цель и границы

Marfagenez — **внешняя система координации, долговременной памяти и проверки** для нативных harness-агентов, а не замена их внутреннего runtime.

Главная цель ближайшего этапа: сделать сквозной цикл

`Main → задача/роль → worker (native harness) → artifact → независимая проверка → принятое знание → восстановление после сбоя/смены контекста → следующая задача`

воспроизводимым и проверяемым. Основная научная БД остаётся без V1-наполнения до прохождения G1/G2.

Инварианты:

1. **Один факт — один авторитетный владелец.** Workbench хранит исследовательское состояние/принятие; Broker — исполнение, полномочия, попытки и их журнал; CAS — неизменяемое содержимое; Graph — авторитетные знания/ревизии. Markdown, summaries, embeddings, ContextBundle — производные представления.
2. **Память не зависит от жизни агента.** Завершение Main/worker, смена модели или harness не должны терять состояние; после рестарта работа восстанавливается из авторитетных записей, а не из истории чата.
3. **Декларация не равна проверке.** `status=checked`, `--cabinet`, `--rights-basis` — полезная атрибуция/metadata, но не доказательство выполнения Lean, не аутентификация и не юридическое разрешение.
4. **Stale ≠ false.** Исторический acceptance сохраняется; меняется текущая актуальность/применимость.
5. **Не строить инфраструктуру ради инфраструктуры.** Не переносить SQLite на распределённую платформу, не заменять нативный harness своим agent runtime, не добавлять сервис без измеренной пользы.
6. **Каждое существенное изменение оценивается воспроизводимо.** Ошибки превращаются в регрессионные проверки; улучшение должно показывать эффект относительно предыдущей версии.

## 2. Архитектурные разрывы, которые закрывает план

| Область | Сейчас | Что должно появиться | Gate |
|---|---|---|---|
| Goal continuity | `GoalNext()` выбирает первую доступную цель; при отсутствии открытых целей возвращает null; очередь может не содержать следующего шага | Goal Frontier: кандидаты с ожидаемым вкладом, стоимостью, риском, зависимости, критерии проверки; объяснимый выбор следующей задачи | P0/P1 |
| Task continuity | WorkItem/attempt/checkpoint partial; Broker MCP пока узкий; checkpoint не доказывает выполнение | Единый Task Journal для run/attempt (цель, scope, acceptance, результаты, артефакты, тесты, commit/patch, environment, status, recovery); полный набор Broker-операций для worker | P0 |
| Memory | ContextBundle ограничен по числу сообщений/checkpoint; decisions не входят; нет полного API продолжения; event cursor не даёт универсальный catch-up | Task Journal + Organizational Memory + Derived Memory; decisions/negative results/constraints доступны; paging/cursor API; пропуск секции явно продолжается запросом | P0/P1 |
| G1 Proof verification | Strict metadata gate; Lean не запускается; агент может сам объявить `checked` | ProofSubmission vs VerificationArtifact vs Acceptance; независимый Lean worker; source/manifest/toolchain hashes пересчитываются; `#print axioms`; artifact CAS; acceptance привязан к artifact id; FormalizationRecord | P0 |
| G2 Recovery | `event replay --check` — in-memory projection consistency; нет clean-DB rebuild | Canonical typed event schema/upcasters; migration fixtures; восстановление в новую SQLite; integrity/foreign_key/event chain/CAS/digest; явные non-goals | P1 |
| Dependency/Freshness | Ручные freshness; `GraphImpact` обходит все исходящие связи без семантики; один граф смешивает knowledge и dependency | Два логических графа (knowledge relations vs operational dependencies); typed `dependency_registry` с revision/hash; selective invalidation + recheck queue; stale/unknown/blocked/not_applicable | P1/P2 |
| G3 Sources/rights | Crossref live; остальные static; `--rights-basis` — строка; passage verify не сверяет источник | Offline positive/adversarial fixtures; provider contract; Work/WorkVersion identity; RightsRecord; source-text locator verification; live smoke отдельной lane | P2 |
| Schema/API | часть lifecycle/review_status без CHECK; polymorphic refs; string result_ref | v15 schema hardening: CHECK/typed refs/registry; result_ref resolving to artifact/CAS | P2 |
| Backup/ops | Backup копирует CAS и читает manifest из live DB (риск смешения моментов); main DB без backup; 1 orphan CAS | Manifest и CAS closure из одного read-only snapshot; restore drill; backup health; owner-approved backup; отдельный audit orphan | P1/P2 |
| Authority | CLI cabinet/from/system — атрибуция, не auth; waiver actor — строка | Trusted invocation context (supervisor/Broker); provenance of attribution; self-waiver запрещён; role/capability policies | P2 |
| Evaluation | 321 core checks; cold-start eval отдельно; benchmark preregistered | Continuity benchmark (Inspect-style: lost decision, negative memory, stale awareness, crash recovery, duplicate effects, goal continuity); regression datasets | P1 |

## 3. Целевая схема

```
Human ↔ Main (native harness)
            │
            ▼
   Goal Frontier / planner ──► Workbench (authoritative research state)
            │                         │
            ▼                         ├── Task Journal / checkpoints
   Broker (identity, leases,          ├── Math/Sci Graph V1 revisions
   permissions, attempts, journal)    ├── decisions / goals / messages
            │                         └── event ledger
            ▼
   Native worker harnesses
            │
            ├── task artifacts ──► CAS (immutable, hash-addressed)
            ├── proof submission ─► Lean checker worker ──► VerificationArtifact
            └── experiments ──────► Lab Runner ──────────► artifacts/results

   Derivative indexes (FTS/embeddings/Graphiti/summaries/ContextBundle) are rebuildable.
```

### Память: три уровня

- **Task Journal** — текущая задача/попытка: objective, scope, acceptance, completed_items, next_actions, open_questions, decisions, negative_results, tests, evidence_refs, artifact_refs, repository_commit, worktree_patch_digest, toolchain/environment, status/recovery classification.
- **Organizational Memory** — принятые факты/решения/ограничения/гипотезы/отрицательные результаты/противоречия/открытые вопросы; ревизуемо и переживает смену агента.
- **Derived Memory** — поиск, embeddings, резюме, graph views, ContextBundle; пересоздаётся из авторитетных записей и не является источником истины.

## 4. Приоритетный план работ

### Этап 0 — немедленные исправления и защита (сделано/в работе)

- [x] Backup manifest/CAS closure строится из одного read-only snapshot БД; orphan CAS не попадает в пакет; restore проверяет snapshot/CAS/event chain. (см. текущий diff, тест `backup excludes orphan CAS`).
- [x] M1 non-vacuity: только JSON-объект с непустым `witness`/`example`.
- [x] Fixture provenance: `source_mode=fixture`, `http_status=null`, `fixture_sha256`; `--store-raw` требует `--rights-basis`.
- [x] Environment-aware guard основной БД + fail-closed `msg send`.
- [x] **Owner decision:** production DB backed up to `C:\MarfagenezData\backups\20261225-112457`; orphan CAS file moved to `C:\MarfagenezData\orphan-quarantine\20261225-112511` (not deleted); health → `ok`, 0 orphan CAS, 0 V1 rows.
- [x] Цели следующего цикла добавлены в активную очередь: `g-g1` (priority 10), `g-task-continuity` (15), `g-g2` (20), `g-g3` (30); `goal next` returns `g-g1`.

### Этап 1 — G1 Real Lean Verification (P0, блокер scientific acceptance)

- [x] **G1-MVP (раунд 9):** реализованы schema v15 (`math_verification_v1`, acceptance `verification_sha256`), команда `math proof verify` с реальным `lake build` / `#print axioms` / `leanchecker`, CAS-артефакт и обязательный artifact-backed acceptance. Positive test на `def11` проходит через `scripts/verify-proof-checker.ps1`; Workbench tests используют реальный pinned Lean 4.35.0; CI workflow устанавливает elan/Lean.
- [x] **Formalization binding (раунд 10):** schema v16 `math_formalization_v1` + `math formalization add/review`; theorem acceptance требует approved binding, совпадающий с проверенным module/declaration и ревизией.
- [x] **Waiver authority (раунд 12):** schema v17 `math_waiver_v1` + `math waiver add/list`; unknown axioms требуют approved waiver record, self-waiver запрещён, expiry/coverage проверяются.
- [x] **Waiver revoke (раунд 27):** `math waiver revoke` + row-event/idempotent status change; проверяется в Workbench tests.
- [x] **Pinned checker path (раунд 15):** `math proof verify` использует `%USERPROFILE%\.elan\bin\lake.exe` вместо PATH; `checker_path` пишется в артефакт.
- [x] **Mathlib F-018 verification (раунд 37):** `ChannelExponents` / `Medium.twoLinearChannels_ratio` real build + #print axioms + leanchecker PASS (~209s), artifact `7e3059a5…`; optional `scripts/smoke-mathlib-proof.ps1` + report; default timeout 600s.
- [x] **F-013 Mathlib verification (раунд 38):** `Medium.twoQuadraticChannels_ratio` in `ChannelExponents` real build + #print axioms + leanchecker PASS (~101s), artifact `458d33aa…`; smoke supports `-Target f013`.
- [x] **BirthDeath module verification (раунд 39):** `Medium.geom_dist_sums_to_one` real build + axioms + leanchecker PASS (~101s), artifact `a9412a7b…`; smoke targets cover two modules (`ChannelExponents`, `BirthDeath`).
- [x] **All 7 CheckAxioms declarations verified (раунд 41):** `ChannelExponents` + `BirthDeath` targets, real build/#print axioms/leanchecker PASS; smoke `-Target all` covers all 7. Это pilot scope, не вся Mathlib.
- [x] **Goal queue (раунд 43):** `g-g1-mathlib` отмечена done после 7 declarations + external artifact replay + live CI; `goal next` = `g-task-continuity`.
- [ ] Остаётся до полного G1: CI с прогретым Mathlib cache (Mathlib smoke не входит в быстрый verify) и более широкий библиотечный охват; содержательная проверка формализации — внешний аудит.
- [x] **Отдельный Lean CI job (раунд 32):** `lean-proof-replay` job в windows-ci запускает `scripts/verify-proof-checker.ps1` с pinned Lean 4.35.0.
- [x] **Local artifact replay (раунд 33):** `math proof replay-artifact <sha> --project DIR` re-loads CAS artifact, rebuilds pinned Lean project, re-runs #print axioms + leanchecker and compares axioms; no DB mutation.
- [x] **Replay negative cases (раунд 40):** missing CAS artifact and wrong project are rejected fail-closed.
- [x] **Cross-runner artifact export/replay (раунды 34/36):** `verify-proof-checker.ps1 -ExportDir` → CI upload artifact → `verify-proof-artifact-replay.ps1` / `lean-proof-replay` job; локально PASS и **live GitHub Actions run 51774320659 success** (все три job'а). Ограничение: оба job'а на `windows-latest`, не разные machine/architecture environments.

1. Ввести отдельные сущности/записи: `ProofSubmission`, `VerificationArtifact`, `Acceptance`; `kernel_verified` выставляет только checker worker.
2. Windows-native Lean worker: pinned toolchain (Lean 4.35.0 / Mathlib pin), materialize source by CAS SHA, recompute hashes, `lake build`/`lake check` (включая `lake check --paranoid`, если доступно), `#print axioms`, exit code, stdout/stderr digest, environment digest, artifact CAS.
3. Acceptance требует `verification_artifact_ref`; `math accept assertion` не проходит по одной декларации; `proof add --status unknown` допустим, `checked` вправе выставить только worker (fixture-режим явно отделён).
4. Negative/planted controls: неверный source/manifest SHA, отсутствующий файл, чужая declaration, `sorryAx`, запрещённые/неизвестные axioms без waiver, failed exit, неверный toolchain, изменённый source после verification → reject/stale.
5. Waiver: отдельный authority record (actor/approver/scope/axioms/expiry), self-waiver запрещён; approval даёт Main/уполномоченный агент, **не владелец-человек**; нестандартные аксиомы Main/агенты решают сами по правилам checker-политики. `--core-only` определяется профилем проекта/checker, а не желанием агента.
6. FormalizationRecord: natural-language Assertion revision → formal statement/declaration/assumptions/domain mapping → review; несколько формализаций допустимы; `proves` vs `proves_under_assumptions` не смешивать.
7. Lean CI: отдельный job (`proof-verification-contract`) + быстрый core-only MVP; большой Mathlib build — по необходимости/pinned cache.

**Приёмка G1:** реальный корректный core-only пилот проходит; все planted-defect сценарии отклоняются; artifact воспроизводим; acceptance ссылается на artifact; старый proof не принимается для новой revision; без artifact — отказ.

### Этап 2 — G2 Event Recovery (P1, блокер recovery-ready)

- [x] **G2-MVP (раунд 11):** `event rebuild --to <fresh-db>` восстанавливает Graph V1 таблицы из `graph.v1.row` в новую SQLite-БД, проверяет integrity/FK/event chain и сравнивает canonical digest; тест `event rebuild from row events` проходит. Граница: object_registry/object_link, legacy V0 и migration fixtures пока исключены.
- [x] **Rebuild preflight fail-closed (раунд 42):** source hash chain проверяется до создания target; non-empty target отклоняется; negative tests покрывают оба случая.
- [x] **V1 object_link rebuild (раунд 44):** `object.link.added` с обеими V1-сторонами восстанавливается вместе с registry rows; link digest сверяется, V0-ссылки учитываются как skipped. Non-V1 registry/link rows остаются открытыми.
- [x] **Schema v16→v18 migration fixture (раунд 25):** downgrade fixture + real `EnsureSchema` migration path + v18/v17 table checks in Workbench tests.
- [x] **Schema v8→v18 migration fixture (раунд 26):** downgrade fixture removes v10/v13/v14/v15/v16/v17/v18 additions, real `EnsureSchema` path restores them; tests verify restored columns/tables.
- [x] **v10/v13 migration fixtures (раунд 29):** отдельные downgrade fixtures + real migration paths; v10 retains v10 columns, v13 retains v10 but lacks v14+.
- [x] **Envelope validation (раунд 30):** `event validate` checks typed table/key/columns/row/schema_version for graph.v1.row and required id/src/rel/dst for object.link.added; legacy positional envelopes fail-closed.
- [x] **G2 closure (2026-12-25):** migration fixtures v8/v10/v13/v16→v18 restored through real `EnsureSchema`; row-envelope validation rejects legacy positional, missing/future `schema_version`; rebuild maps columns by name (additive schema evolution; no positional upcast reconstruction), fails closed before target creation on bad source chain, restores Graph V1 + V1 `object_registry`/`object_link`, compares digests, reports skipped non-V1 links and `--require-full` fails if any. Non-goals are explicit: V0 workbench tables, non-V1 registry/links, search/cache/Markdown projections are snapshot/backup-restore only and are never claimed as event-rebuilt; `event rebuild` is not full-database recovery. G2 goal is closed at this projection-recovery scope; broader V0 event-sourcing remains a non-goal for this stage.

1. Зафиксировать canonical event schema: typed key object, typed payload, `schema_version`, explicit upsert/delete, deterministic serialization; не переписывать старые события.
2. Ввести upcasters с явным `UNRECOVERABLE/UNKNOWN`, если старый формат не даёт однозначных данных; старые позиционные row-events без `columns` не интерпретировать по текущему порядку колонок.
3. Migration fixtures: v8/v10/v13→v14, `NOT NULL DEFAULT`, reordered/dropped columns, legacy events, две definitions, acceptance revocation, tombstone/delete, unknown event version.
4. Команда восстановления в **новую** БД: fresh schema → migrations → replay events → validate FK/typed refs → verify CAS closure → compare canonical digest/counts/keys/event head.
5. Явные non-goals: legacy V0/registry/search/caches могут быть вне rebuild; они должны быть перечислены и не заявляться восстановленными.
6. `event replay --check` переименовать/алиасить как projection-consistency check; `event rebuild` — отдельная команда.

**Приёмка G2:** новая пустая БД восстанавливается из журнала+схем+необходимых артефактов; digest совпадает; planted corruption (payload/sequence/hash/missing artifact/FK) обнаруживается; неизвестный формат fail-closed.

### Этап 3 — Task Continuity + Broker Gateway (P0/P1)

- [x] **ACP startup monitor race fix (раунд 48):** `BrokerBackedHarnessGroup.MonitorAsync` tolerates empty/exception startup window while no actor sessions exist, preventing false FailClosed/disposed before `StartMainAsync` finishes; ACP suite 111 assertions PASS.
- [x] **Broker baseline в verify (раунд 18):** `verify-harness-broker.ps1` (238 assertions) и `verify-harness-mcp-gateway.ps1` включены в `run.ps1 verify`; это проверенная основа run authority/journal/outbox/MCP transport, но не полный end-to-end PoC с реальным DeepSeek Harness.
- [x] **ACP transport baseline в verify (раунд 31):** `verify-harness-acp.ps1` (111 assertions) включён в `run.ps1 verify`; один AppContainer loopback probe остаётся INCONCLUSIVE_TIMEOUT и не заявляется policy proof.
- [x] **Workbench process-restart smoke (раунд 23):** `scripts/smoke-task-continuity.ps1` — lease expiry/requeue/attempt 2/checkpoint/done/accept через отдельные CLI-процессы; отчёт [2026-12-25-task-continuity-smoke.md](../reports/2026-12-25-task-continuity-smoke.md). Native DeepSeek Harness/ACP end-to-end остаётся открытым.
- [x] **Native DSH worker + role simulation (2026-12-25):** текущая DSH-сессия сама является worker'ом: синтетический lease/checkpoint/context-bundle/Done/Accept прогон на одноразовой БД и полный ролевой прогон Main → Mathematician → Literature → Lab с реальным Lean proof verify, правами/source-text и experiment run; отчёты [native-dsh-task-continuity.md](../reports/2026-12-25-native-dsh-task-continuity.md), [role-simulation.md](../reports/2026-12-25-role-simulation.md). Broker/ACP transport подтверждён отдельными suite'ами; live DSH↔Broker named-pipe не входит в этот прогон и остаётся на независимое ревью.

1. Один реальный end-to-end PoC на Windows 11 с установленным native harness: Main ставит задачу, worker получает её через Broker, пишет checkpoint/journal, публикует artifact, завершает/падает.
2. Расширить Broker MCP API до полного проверяемого набора: task describe/claim/checkpoint, artifact publish/read, result submit, verification request/status, accept/reject; idempotency key для каждой операции; identity и capabilities из bound context, не из аргументов агента.
3. Убедиться, что worker не может читать/менять чужие данные, указывая чужой cabinet; policy/capability проверяются Broker.
4. Единый Task Journal: хранить objective/scope/acceptance/результаты/тесты/артефакты/commit/patch/environment; checkpoint — claim агента, не доказательство результата.
5. Проверить отказ/рестарт: после kill -9 процесса новая сессия восстанавливает состояние, не повторяет уже совершённые побочные эффекты, продолжает с next action.

**Приёмка:** полный цикл Main→worker→artifact→checkpoint→restart→continue; повторная операция идемпотентна; actor/authority не подделывается простым `agent_id`/`cabinet` в JSON; recovery classification корректен.

### Этап 4 — Organizational Memory & Context (P1)

- [x] **ContextBundle memory (раунд 13):** секция `decisions` и submitted work добавлены в ContextBundle.
- [x] **Accepted results memory (раунд 28):** секция `accepted_results` в ContextBundle (последние принятые work_item с result_ref/accepted_at).
- [x] **Catch-up API (раунд 14):** `event list --after/--limit` и `context-bundle --after` (`events_since`) дают продолжение после курсора; paging по arbitrary `omitted_sections` и отдельная Derived/Organizational Memory модель остаются следующими шагами.
- [x] **Section fetch (раунд 16):** `context-bundle --section <name>` позволяет запросить полную выбранную секцию отдельно от общего bundle; полный paging/cursor API для всех авторитетных таблиц остаётся.

1. В ContextBundle добавить decisions (ревизии/причины), submitted/accepted results, отрицательные результаты/ограничения, freshness/stale reasons, а не только открытые цели/задачи/последние checkpoints.
2. Добавить API продолжения после `omitted_sections`: paging/cursor по всем авторитетным таблицам и событиям; `event_cursor` должен уметь выдавать все изменения после указанной позиции.
3. Разделить Task Journal / Organizational Memory / Derived Memory; summaries/embeddings всегда ссылаются на первичные записи.
4. Оценить PoC Graphiti/Mem0 как derived semantic index **только** поверх Workbench записей; не передавать им авторитетное хранение.
5. Continuity benchmark: lost decision, negative memory, evidence recall, crash recovery, no duplicate effects, goal continuity, stale awareness.

**Приёмка:** новый Main с пустой сессией за ограниченный бюджет восстанавливает принятое решение, его доказательства, причину отказа от альтернативы и следующее действие; при нехватке данных отвечает `UNKNOWN`, а не выдумывает.

### Этап 5 — Dependency/Freshness + G3 + Schema (P1/P2)

- [x] **G3 MVP goal done (раунд 47):** provider fixtures/identity, RightsRecord, local source-text verification, live smoke; queue `g-g3` done.
- [x] **G3 offline fixtures (раунд 19):** положительные fixtures для OpenAlex/arXiv/DataCite добавлены к Crossref; identity cross-check проверяется в тестах.
- [x] **RightsRecord + local source text (раунды 20–21):** `sci_rights_record_v1` gating raw provider storage и локального source-text verify.
- [x] **Live provider smoke (раунд 22):** optional `scripts/smoke-provider-adapters.ps1` + отчёт; все четыре провайдера вернули HTTP 200 live. Это ручной/ночной smoke, не часть deterministic verify.

1. Разделить Knowledge Graph (supports/refutes/cites/contradicts/mentions) и Dependency Graph (derived_from/depends_on/verified_against/built_from/generated_by).
2. `dependency_registry`: source/target kind/id/revision/hash, dependency kind, created_by; direct invalidation rules per relation; outbox/queue; idempotent recheck; stale reasons; historical acceptance remains.
3. Freshness states: `current/stale/unknown/blocked/not_applicable`; `stale != false`; downstream dependents не пересчитываются по cites/mentions/contradicts.
4. G3: offline fixtures для Crossref/OpenAlex/arXiv/DataCite (positive/adversarial/error/multi-version), contract tests, identity normalization, live smoke отдельной lane, RightsRecord, source-text passage verification (L-042 после этого).
5. Schema v15: CHECK constraints для lifecycle/review_status, typed references/registry, result_ref resolution; делать вместе с migration fixtures G2.

**Приёмка:** planted change определения/тулчейна/manifest/snapshot помечает только реально зависимые результаты; unrelated не затронут; повторная обработка идемпотентна; права и provenance проходят negative tests.

### Этап 6 — Backup/Ops, Measured Self-Improvement (P2)

1. Backup package: SQLite snapshot + manifest из snapshot + только необходимый CAS closure + event head + restore drill в temp dir; атомарное переключение после проверки; periodic restore tests.
2. Health: разделить DB/CAS/event ledger/backup; orphan CAS не удалять автоматически — сначала карантин/аудит; production backup выполняется Main/оператором с записью в журнал (owner не является техническим approver'ом).
3. Scheduler: Windows Task Scheduler/local process для периодического health, backup drills, dependency recheck, Goal Frontier refresh; не делать внешний кластер.
4. Measured improvement: regression dataset из реальных ошибок, сравнение старой/новой версии (Inspect AI-like evaluator), rollback; метрики verified knowledge gain, uncertainty reduction, hypothesis discrimination, goal impact, evidence coverage, recovery accuracy, context loss, dependency freshness, cost per verified result, regression rate.
5. RO-Crate/in-toto/OpenLineage экспорт как переносимый формат исследовательских результатов/проверок/экспериментов; не заменять ими внутреннюю БД.

## 5. Внешние подходы: что изучить/пилотировать (не тащить целиком)

> Это результаты внешнего обзора, которые нужно проверить локальными PoC; ссылки не считать подтверждёнными без проверки версии/лицензии/совместимости.

| Приоритет | Подход/проект | Что взять | Что не брать |
|---|---|---|---|
| 1 | Lean 4 `lake check --paranoid`, lean4lean/nanoda/con-leche | Проверяемая инфраструктура независимого checker; core-only MVP | Не писать свой proof checker; не требовать несколько checker'ов сразу |
| 1 | Inspect AI | Внешний evaluator, dataset/solver/scorer/eval log, continuity benchmark | Не заменять им Main/agent runtime |
| 2 | Graphiti (1.0) | Temporal graph/memory index, conflict/staleness/time queries — только derived PoC | Не авторитетное хранилище научных утверждений |
| 2 | Mem0 | Извлечение кандидатных воспоминаний/дедупликация для derived index | Не единственная память; учитывать разницу OSS/Platform |
| 2 | Snakemake rerun-triggers / Nextflow cache | Fingerprint входов/params/environment; selective recomputation | Не устанавливать как обязательный runtime сейчас |
| 2 | Temporal patterns | Durable execution, timers, idempotency, replay, external signals | Не поднимать Temporal server/Postgres для локального MVP |
| 3 | RO-Crate + in-toto/SLSA | Переносимый research object; verification provenance statement; custom predicate `MarfagenezProofVerification/v1` | Не заменять внутренний ledger; не подменять математическую проверку подписью |
| 3 | MLflow / OpenTelemetry / Langfuse (patterns) | Trace-to-regression dataset, observability, cost/latency, eval versions | Не тащить тяжёлый стек Langfuse/MLflow в основной runtime |
| 3 | Ax / Optuna | Параметрическая оптимизация экспериментов; Goal Frontier scoring | Не делать их главным научным планировщиком и не сводить всё к одному числу |
| 4 | OpenHands (patterns) | Event stream/action-observation/runtime abstraction для сравнения | Не импортировать внутренний agent runtime |
| 4 | sqlite-vec | Поздний локальный vector index поверх SQLite | Не pre-1.0 зависимость ядра; embeddings не источник истины |

## 6. Метрики и проверяемые свойства

Не измерять успех числом сообщений, токенов, файлов, коммитов или узлов графа. Основные:

- verified knowledge gain (сколько утверждений/ограничений действительно установлено);
- uncertainty reduction и hypothesis discrimination;
- goal impact (связь с L1–L4);
- evidence coverage (доля принятых выводов с проверяемыми основаниями);
- recovery accuracy (новая сессия восстанавливает состояние/решение);
- context loss (повторные задачи, потерянные решения/ограничения);
- dependency freshness (обнаруженные stale и отсутствие ложных);
- cost per verified result;
- regression rate.

## 7. Ближайшие конкретные задачи (следующий спринт)

1. **P0 G1-MVP:** core-only Lean worker на DEF-11: source из CAS → pinned Lean → `#print axioms` → VerificationArtifact → acceptance by artifact id; planted-defect tests; отдельный CI job.
2. **P0/G2-MVP:** fixtures v8/v10/v13→v14 + clean-DB rebuild + canonical digest; неизвестный формат fail-closed.
3. **P0 Task Continuity:** один реальный PoC с native harness **DeepSeek Harness**: Main→Broker→worker→artifact→checkpoint→restart→continue; чтение/запись только через bound identity/capabilities.
4. **P1 Goal Frontier:** включить цели следующего цикла в очередь; реализовать объяснимые кандидаты (impact/cost/risk/dependencies/acceptance) и `goal next` без ручной правки очереди.
5. **P1 Memory:** decisions/negative results/constraints в ContextBundle + paging/cursor API; continuity benchmark 20–30 сценариев.
6. **P1 Backup:** production backup уже выполнен (`20261225-112457`), orphan CAS в карантине; остаётся restore drill на временном каталоге и периодические проверки.
7. **P2:** dependency_registry + разделение graph semantics; G3 fixtures/rights; schema v15.

## 8. Решения владельца и operating model (2026-12-25)

- **Native harness:** DeepSeek Harness (текущая среда Main); отдельный внешний harness для первого PoC не требуется.
- **Acceptance:** окончательное `math accept` делает Main cabinet/уполномоченный агент после проверки; автор/другой агент не принимает свою работу. Владелец-человек не утверждает теоремы и не проверяет их вручную.
- **Waiver / нестандартные аксиомы:** Main/уполномоченные агенты решают сами по checker-политике и фиксируют authority record; спрашивать владельца не нужно. Self-waiver запрещён; waiver не скрывает дополнительные предположения.
- **Production operations:** backup выполнен, orphan CAS в карантине; технические backup/cleanup решения — на стороне Main/оператора с журналом и обратимостью, а не через ожидание ручного разрешения владельца.
- **Источники:** local full text/PDF разрешено хранить на машине в `sources/local-fulltext/` (not synced/never committed); в Git/GitHub и публичный граф попадает только законно публикуемое (metadata, links, hashes, locators, допустимые короткие цитаты). См. [SOURCE-STORAGE-POLICY.md](SOURCE-STORAGE-POLICY.md).
- **Роль владельца:** внешние аудиты разными моделями и человеческая интуиция; владелец не является техническим/математическим approver'ом и не отвечает на вопросы по кодингу, аксиомам или формальной верификации.
- **Что нужно готовить для внешнего аудита:** Main пишет self-contained пакет по шаблону [EXTERNAL-AUDIT-PACKAGE-TEMPLATE.md](../audits/EXTERNAL-AUDIT-PACKAGE-TEMPLATE.md): общее описание проекта и научного пути, формулы/модели, MathGraph и Scientific Graph, ссылки на репозиторий/коммит/пробники/CI, текущие вопросы и непонятные места. Ссылки на локальные full texts не обещать внешнему аудитору; использовать публичные URL/DOI и locators.
- **Функциональные проверки:** выбирает и развивает Main/инженерный контур (G1/G2/G3, Inspect AI/continuity benchmark, restore drill, provider fixtures); владелец не обязан выбирать инструменты.

## 9. Дополнения из второго внешнего ответа (Qwen, snapshot 7d2d3be74)

Этот ответ независимо подтвердил N2 (manifest/backup race — уже исправлен) и добавил следующие конкретные находки; они учтены в плане:

- **N1 — `--system`/env bypass role checks.** `RequireMainActor`/`RequireRoleActor` принимали system без cabinet, включая `math accept`. Сделано минимальное закрытие: `math accept` теперь требует явный `--cabinet` роли `main`; `--system`/`MZF_ACTOR=system` отклоняется (`math acceptance rejects system bypass`). Полное разделение submitter/checker/approver и waiver authority остаётся частью G1.
- **N2 — backup manifest race.** Исправлено: manifest, schema_version, event_head, artifacts и CAS closure строятся из read-only snapshot БД; orphan CAS в пакет не попадает; тест `backup excludes orphan CAS`.
- **N3 — provider identity / arXiv multi-entry.** Добавлена базовая cross-check identity: Crossref/DataCite DOI, OpenAlex Work/DOI, arXiv entry выбирается по запрошенному id (multi-entry без совпадения — ошибка); negative test `sci provider rejects wrong DOI`. Полные offline positive fixtures и rights records — G3.
- **N4 — миграции сейчас append-only; v15 rebuild может изменить порядок колонок.** Поэтому canonical event envelope/upcasters и migration fixtures (G2) должны быть сделаны **до** v15 schema hardening; старые позиционные события без `columns` нельзя безопасно маппить после rebuild.
- **N5 — forward schema guard.** `ApplySchemaMigrations` теперь отказывает, если `PRAGMA user_version` новее поддерживаемой схемы; negative test `future schema rejected` (v999 → отказ).
- **N6 — пустая очередь целей (закрыто владельцем).** После разрешения владельца добавлены `g-g1`, `g-task-continuity`, `g-g2`, `g-g3`; `GOAL-QUEUE.md` перегенерирован, `goal next` возвращает `g-g1`.
- **N7 — `work accept` не резолвит `result_ref`.** Подтверждено как F-22; отложено до первого реального work acceptance, но тогда должно стать блокирующим (artifact/CAS/event resolution).
- **N8 — freshness.** `CHECK` допускает только CURRENT/STALE/UNKNOWN; нужны BLOCKED/NOT_APPLICABLE с rationale; `event_seq` в `UpsertFreshness` нужно привязать к seq собственного события. Отложено в dependency/freshness слой.
- **N9 — def11 уже kernel-checked** (Lean 4.35.0, axioms propext/Quot.sound; `leanchecker --fresh`) — это готовый positive fixture для G1-MVP core-only.
- **N10 — Harness.Broker** уже содержит run authority/journal/outbox/idempotency; использовать как доверенный invocation-context/broker PoC, не строить параллельный IAM.

Порядок из второго ответа: G1 MVP на def11 (core-only) → G2 fixtures/envelope v3/rebuild → G3 fixtures/identity/RightsRecord → dependency/freshness → v15 schema. Конкретные предложения Qwen по G2: envelope v3 с типизированным `key` и `row` JSON-объектом, `graph.row.upserted`/`tombstone`, upcasters с `UNRECOVERABLE` для неоднозначного legacy, `event rebuild --to <fresh.db>`, канонический digest, `schema_migration` checksums и line identity через file/handle identity. Это принято как направление PoC, не как реализованное.
