# Аудит нормального научного контура: подробный бриф для независимой проверки

**Версия брифа:** 2026-12-25, расширенная после closeout.
**Ветка:** [`plan/agent-first-20261224`](https://github.com/mak777uh/marfagenez/tree/plan/agent-first-20261224); она синхронизирована с `master` на момент публикации.
**Ссылка для передачи нейросети:** <https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/audits/2026-12-25-normal-contour-closeout-audit-brief.md>

> Этот файл — вход в аудит, а не доказательство. Все числа и утверждения ниже нужно проверять по коду, тестам и фактическому выполнению команд. Исторические аудиты и отчёты могут описывать старый snapshot; не считать их актуальным статусом.

## 1. Задача аудита

Проверить, действительно ли нормальный научный контур (Neo-Marfagenez Workbench + Graph V1 contracts) находится в заявленном состоянии closeout, не осталось ли скрытых разрывов, ложных статусов, небезопасных/неоптимальных решений и недописанных контрактов.

Нужно оценить **не красоту документации**, а:

- соответствуют ли документы фактическому коду и тестам;
- можно ли воспроизвести заявленные проверки;
- являются ли границы (что не сделано) честными и явными;
- есть ли дефекты, которые могут испортить будущее наполнение графа или ввести в заблуждение следующую модель.

**Важно:** сейчас мы **не наполняем науку**. Научные/литературные данные в основном DB отсутствуют; данные в тестах временные и не должны попадать в рабочий DB. Настоящий аудит — про контур, инфраструктуру и контракты, а не про математическую истинность исследовательского корпуса.

## 2. Первый контакт: что прочитать

Начните с этих файлов (в таком порядке):

1. [`README.md`](../README.md) — назначение репозитория и быстрый вход.
2. [`AGENTS.md`](../AGENTS.md) — правила работы и границы ролей.
3. [`KERNEL.md`](../KERNEL.md) — ядро и инварианты.
4. [`DECISIONS.md`](../DECISIONS.md) — решения владельца, включая DEC-0019/0020/0021/0022.
5. [`spec/NORMAL-CONTOUR-PLAN.md`](../spec/NORMAL-CONTOUR-PLAN.md) — план P0–P4, gates и актуальные границы.
6. [`spec/MATHGRAPH-V1.md`](../spec/MATHGRAPH-V1.md) и [`spec/PUBLICATION-EVIDENCE-GRAPH-V1.md`](../spec/PUBLICATION-EVIDENCE-GRAPH-V1.md) — замороженный семантический контракт V1.
7. [`reports/2026-12-25-normal-contour-closeout.md`](../reports/2026-12-25-normal-contour-closeout.md) — итог closeout и список отложенного.
8. [`GOAL-QUEUE.md`](../GOAL-QUEUE.md), [`SYSTEM-BRIEF.md`](../SYSTEM-BRIEF.md), [`environment-manifest.json`](../environment-manifest.json) — генерируемые проекции/окружение.

Дополнительно: [`AUDIT-POLICY.md`](../AUDIT-POLICY.md), [`ARCHITECTURE-PLAN.md`](../ARCHITECTURE-PLAN.md), [`BASELINE.md`](../BASELINE.md), [`RISK-REGISTER.md`](../RISK-REGISTER.md), [`NOTICE-ACCESS-RESTRICTIONS.md`](../NOTICE-ACCESS-RESTRICTIONS.md).

## 3. Карта репозитория

### 3.1. Документы и контракты

- **Планы/решения:** [`spec/NORMAL-CONTOUR-PLAN.md`](../spec/NORMAL-CONTOUR-PLAN.md), [`DECISIONS.md`](../DECISIONS.md), [`BASELINE.md`](../BASELINE.md), [`RISK-REGISTER.md`](../RISK-REGISTER.md).
- **Graph V1:** [`spec/MATHGRAPH-V1.md`](../spec/MATHGRAPH-V1.md), [`spec/PUBLICATION-EVIDENCE-GRAPH-V1.md`](../spec/PUBLICATION-EVIDENCE-GRAPH-V1.md).
- **Исторические V0-контракты:** [`spec/MATHGRAPH-V0.md`](../spec/MATHGRAPH-V0.md), [`spec/PUBLICATION-EVIDENCE-GRAPH-V0.md`](../spec/PUBLICATION-EVIDENCE-GRAPH-V0.md), [`spec/WORKBENCH-V0-CONTRACT.md`](../spec/WORKBENCH-V0-CONTRACT.md).
- **Workbench/роли/аудит:** [`spec/WORKBENCH-V0-CONTRACT.md`](../spec/WORKBENCH-V0-CONTRACT.md), [`spec/TASK-CONTRACT.md`](../spec/TASK-CONTRACT.md), [`spec/OUTCOME-TAXONOMY.md`](../spec/OUTCOME-TAXONOMY.md), [`spec/BOUNDARIES.md`](../spec/BOUNDARIES.md), [`spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md`](../spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md), [`spec/GATE-P1-SCIENCE-STATUS.md`](../spec/GATE-P1-SCIENCE-STATUS.md).
- **Harness/Broker/Code Intelligence (в основном вне текущего научного gate):** [`spec/HARNESS-CONTRACT.md`](../spec/HARNESS-CONTRACT.md), [`spec/TASK-SCOPED-HARNESS-BROKER.md`](../spec/TASK-SCOPED-HARNESS-BROKER.md), [`spec/CODE-INTELLIGENCE-CONTRACT.md`](../spec/CODE-INTELLIGENCE-CONTRACT.md), [`spec/OWNED-CODE-INTELLIGENCE.md`](../spec/OWNED-CODE-INTELLIGENCE.md), [`spec/ACP-ADAPTER-CONTRACT.md`](../spec/ACP-ADAPTER-CONTRACT.md), [`spec/WINDOWS-HARNESS-ISOLATION-DESIGN.md`](../spec/WINDOWS-HARNESS-ISOLATION-DESIGN.md).
- **Открытые вопросы Graph V1 (исторический вопросник):** [`spec/GRAPH-DESIGN-OPEN-QUESTIONS.md`](../spec/GRAPH-DESIGN-OPEN-QUESTIONS.md), [`spec/GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md`](../spec/GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md).
- **ADR:** [`ADR/0001-platform.md`](../ADR/0001-platform.md), [`ADR/0002-native-agent-harnesses.md`](../ADR/0002-native-agent-harnesses.md), [`ADR/0003-code-intelligence-providers.md`](../ADR/0003-code-intelligence-providers.md), [`ADR/0004-owned-code-intelligence.md`](../ADR/0004-owned-code-intelligence.md).

### 3.2. Workbench: код

Основной исполняемый слой — [`src/Marfagenez.Workbench/`](../src/Marfagenez.Workbench/):

- [`Program.cs`](../src/Marfagenez.Workbench/Program.cs) — CLI, schema migrations, команды goals/work/audit/events/etc.
- [`ObjectRegistry.cs`](../src/Marfagenez.Workbench/ObjectRegistry.cs) — `object_registry`, `object_link`, relation allowlist и `link` команды.
- [`GraphV1.cs`](../src/Marfagenez.Workbench/GraphV1.cs) — MathGraph/SciGraph V1 таблицы, `math ...`, `sci ...`, acceptance/stance/citation/passage, row-event payloads.
- [`GraphQueries.cs`](../src/Marfagenez.Workbench/GraphQueries.cs) — lineage/impact/conflicts/`graph digest`.
- [`EventReplay.cs`](../src/Marfagenez.Workbench/EventReplay.cs) — versioned hash-chain verification, V1 event projection rebuild, `graph.v1.row`.
- [`ContextBundle.cs`](../src/Marfagenez.Workbench/ContextBundle.cs) — tiers/token budget/omitted sections/conflicts/freshness/audit sections.
- [`SystemBrief.cs`](../src/Marfagenez.Workbench/SystemBrief.cs) — health/system brief и backup/orphan/stale metrics.
- [`ProviderAdapters.cs`](../src/Marfagenez.Workbench/ProviderAdapters.cs) — OpenAlex/Crossref/arXiv/DataCite metadata adapters, hashed snapshot.
- [`LabRunner.cs`](../src/Marfagenez.Workbench/LabRunner.cs) — experiment run, timeout, engine/env/seeds/input-hash metadata.
- [`BackupRestore.cs`](../src/Marfagenez.Workbench/BackupRestore.cs) — backup/restore, manifest, backup_state.
- [`McpServer.cs`](../src/Marfagenez.Workbench/McpServer.cs) — MCP stdio tools и parity.
- [`Freshness.cs`](../src/Marfagenez.Workbench/Freshness.cs), [`GoalExport.cs`](../src/Marfagenez.Workbench/GoalExport.cs), [`AuditParser.cs`](../src/Marfagenez.Workbench/AuditParser.cs), [`MapDigest.cs`](../src/Marfagenez.Workbench/MapDigest.cs).

### 3.3. Другие части исходников

- [`src/Marfagenez.Science.Core/`](../src/Marfagenez.Science.Core/) — детерминированные научные модели/прототипы.
- [`src/Marfagenez.CodeIntelligence/`](../src/Marfagenez.CodeIntelligence/) — Roslyn code intelligence и read-only MCP.
- [`src/Marfagenez.Harness.Acp/`](../src/Marfagenez.Harness.Acp/), [`src/Marfagenez.Harness.Broker/`](../src/Marfagenez.Harness.Broker/), [`src/Marfagenez.Harness.Host/`](../src/Marfagenez.Harness.Host/), [`src/Marfagenez.Harness.McpGateway/`](../src/Marfagenez.Harness.McpGateway/), [`src/Marfagenez.WindowsIsolation.Probe/`](../src/Marfagenez.WindowsIsolation.Probe/) — harness/broker/security-слой; он не является текущим gate нормального научного контура, но может содержать полезные контракты и риски.

### 3.4. Тесты и проверки

- [`tests/Marfagenez.Workbench.Tests/Program.cs`](../tests/Marfagenez.Workbench.Tests/Program.cs) — основной Workbench/V1 набор.
- [`tests/Marfagenez.RoleScenarios/Program.cs`](../tests/Marfagenez.RoleScenarios/Program.cs) — роли/сценарии.
- [`tests/Marfagenez.Stress/Program.cs`](../tests/Marfagenez.Stress/Program.cs) — stress, kill/lease/concurrency, MCP/CLI parity.
- [`tests/Marfagenez.Science.Core.Tests/Program.cs`](../tests/Marfagenez.Science.Core.Tests/Program.cs), [`tests/Marfagenez.CodeIntelligence.Tests/Program.cs`](../tests/Marfagenez.CodeIntelligence.Tests/Program.cs), `tests/Marfagenez.Harness.*` — отдельные подсистемы.
- [`run.ps1`](../run.ps1) — общий verify.
- [`scripts/verify-workbench.ps1`](../scripts/verify-workbench.ps1) — Workbench/role/stress + generated-doc drift checks.
- [`scripts/verify-science-core.ps1`](../scripts/verify-science-core.ps1), [`scripts/verify-code-intelligence-engine.ps1`](../scripts/verify-code-intelligence-engine.ps1), [`scripts/verify-harness-broker.ps1`](../scripts/verify-harness-broker.ps1), [`scripts/verify-harness-acp.ps1`](../scripts/verify-harness-acp.ps1), [`scripts/verify-harness-mcp-gateway.ps1`](../scripts/verify-harness-mcp-gateway.ps1).
- [`scripts/verify-hardened.ps1`](../scripts/verify-hardened.ps1) — optional hardened profile, не текущий gate.

### 3.5. Пилоты, данные и отчёты

- [`pilots/README.md`](../pilots/README.md) — пилотные fixtures, границы прав, C-007/F-018/F-013.
- [`pilots/def11-organization/`](../pilots/def11-organization/) — DEF-11 Lean core proof (`Organization.lean`, `CheckAxioms.lean`, `PROVENANCE.md`).
- [`pilots/f018-f013-lean/`](../pilots/f018-f013-lean/) — F-018/F-013 Mathlib proofs и provenance.
- [`reports/2026-12-25-def11-lean-pilot.md`](../reports/2026-12-25-def11-lean-pilot.md), [`reports/2026-12-25-f018-f013-lean-pilot.md`](../reports/2026-12-25-f018-f013-lean-pilot.md), [`reports/2026-12-25-lean-pin-cache.md`](../reports/2026-12-25-lean-pin-cache.md).
- [`reports/2026-12-25-graph-v1-cycle.md`](../reports/2026-12-25-graph-v1-cycle.md), [`reports/2026-12-25-normal-contour-closeout.md`](../reports/2026-12-25-normal-contour-closeout.md), [`reports/2026-12-25-provider-adapters.md`](../reports/2026-12-25-provider-adapters.md), [`reports/2026-12-25-wave0-validation.md`](../reports/2026-12-25-wave0-validation.md).
- [`scripts/import-graph-v1-pilot.ps1`](../scripts/import-graph-v1-pilot.ps1) — selective pilot import; по умолчанию может писать в `C:\MarfagenezData\workbench.db` (см. вопросы ниже).
- [`scripts/import-normal-contour-queue.ps1`](../scripts/import-normal-contour-queue.ps1) — seed очереди в SQLite.
- [`evals/cold-start-recovery.ps1`](../evals/cold-start-recovery.ps1), [`evals/coding-agent-continuity-prereg.md`](../evals/coding-agent-continuity-prereg.md), [`evals/README.md`](../evals/README.md).
- [`science/README.md`](../science/README.md), [`science/experiments/`](../science/experiments/), [`science/results/`](../science/results/) — старые научные модели/прототипы, не Graph V1.

### 3.6. Архивы и исторические intake

- [`marfagenez1/`](../marfagenez1/) — read-only исторический архив (459 МБ tree). **Не исполнять скрипты из архива.** В нём старые KG-узлы, формулы, литература, Lean-эксперименты и документы; legacy-статусы не наследуются автоматически.
- [`recovered-historical-intake/`](../recovered-historical-intake/) — восстановленные исторические материалы; read-only источник.
- [`audits/ARCHIVE.md`](../audits/ARCHIVE.md) — индекс старых аудитов.
- [`audits/2026-12-25-graph-v1-coherence-external-audit.md`](../audits/2026-12-25-graph-v1-coherence-external-audit.md), [`audits/2026-12-25-graph-v1-coherence-audit-intake.md`](../audits/2026-12-25-graph-v1-coherence-audit-intake.md), [`audits/2026-12-25-graph-v1-coherence-audit-brief.md`](../audits/2026-12-25-graph-v1-coherence-audit-brief.md) — аудит Graph V1 и intake; статусы уже обновлены после closeout.
- Остальные `audits/2026-12-23-*`, `audits/2026-12-24-*`, `audits/2026-12-25-external-audit-normal-contour-006-intake.md` — **исторические снимки**. В них могут встречаться старые `239 PASS`, старый snapshot `5d8b306e4` и старые open-статусы. Не принимать их за текущее состояние.
- [`harness/README.md`](../harness/README.md), [`harness/registry.json`](../harness/registry.json), [`providers/codebase-memory-mcp.v0.13.0.profile.json`](../providers/codebase-memory-mcp.v0.13.0.profile.json), [`third_party/`](../third_party/) — реестры/сторонние компоненты (вне фокуса научного графа).

## 4. Что сейчас заявлено как сделанное

Проверьте эти утверждения по коду/тестам:

- **P0:** `object_registry`/`object_link`/relation allowlist; versioned event hash v1 legacy/v2 new; audit follow-through; work acceptance gate; freshness contract; health/system brief; generated `GOAL-QUEUE.md`.
- **P1:** MathGraph/SciGraph V1 specs заморожены; Lean 4.35.0, Mathlib v4.35.0 cache; DEF-11/F-018/F-013 proofs; C-007 corrected; L-042 rights-limited notes.
- **P2:** MathGraph/SciGraph V1 tables/commands; `Work` vs `WorkVersion`; acceptance requires checked proof/Main; passage locator/hash verification; provider metadata adapters; canonical test cycle; V1 replay and graph digest/backup round-trip.
- **P3:** ContextBundle v1 tiers/token budget/explicit omissions/conflicts/freshness/audit; cold-start eval 6/6; SYSTEM-BRIEF drift; MCP parity.
- **P4:** engine/env/seeds/input-hash metadata for runs; coding-agent benchmark preregistered; deferred providers/harness boundaries.

**Фактическая проверка на 2026-12-25:** `./run.ps1 verify` exit 0; **158 Workbench + 60 role + 85 stress = 303 PASS**; `GOAL-QUEUE.md` and `SYSTEM-BRIEF.md` match DB projections. Default `C:\MarfagenezData\workbench.db` has **zero rows** in all V1 MathGraph/SciGraph tables; test data lives in temp DBs only. Lean proof reports and commands are separate from `run.ps1 verify` (see question Q1).

## 5. Вопросы и потенциальные слабые места (аудит-повестка)

### 5.1. Event/replay: насколько это действительно replay

1. `event replay --check` сейчас восстанавливает V1-таблицы из `graph.v1.row` (полная строка после мутации) и `object.link.added` в памяти и сравнивает с текущей БД. Это **не полный rebuild в новую БД** и не проверка ограничений/foreign keys при восстановлении. Является ли это достаточным контрактом, или нужно строить новую SQLite БД из событий и применять миграции/ограничения? (Это признанная граница, но нужно оценить риск.)
2. `graph.v1.row` — это row-snapshot, а не доменные события; допустима ли такая схема для replay/audit, или она приведёт к маскировке ошибок (событие пишется после SQL-мутации, значит код может записать событие, которое не соответствует намерению)? Проверить порядок записи row-event относительно мутации и транзакции.
3. `LogV1Row` для `math_definition_v1` использует ключ `assertion_id` (не composite PK `(assertion_id, concept_id)`). Может ли будущая команда сделать несколько definitions для одного assertion, и перезапишет ли последний row-event предыдущий в replay? Проверить.
4. Replay/схема не покрывают `object_registry` (реестр не имеет row-events) и legacy v0 (`math_node`, `publication_work`, `stance_edge` и т.д.); считать ли это допустимым? Не выдаются ли где-то заявления «весь граф event-sourced»?
5. Backup/restore: `BackupCommand` делает VACUUM-копию, потом пишет `backup.created` и `backup_state` уже после снимка. Восстановленная БД не содержит события/состояния, отметившего сам этот backup. Корректно ли это для age/health/restore? Есть ли более чистый порядок?
6. Event hash v2: actor/aggregate/correlation fields; текущий actor берётся из `CurrentActor*`/`MZF_ACTOR`; проверить, что все mutation paths имеют явного actor, а background/legacy commands не пишут `anonymous` незаметно. Correlation/causation/idempotency пока null — достаточно ли?

### 5.2. Права, провайдеры, источники

7. `ProviderAdapters.cs` сохраняет **сырой ответ провайдера целиком** в CAS (`raw_sha256` + artifact) и `payload_json` с extracted metadata. Для Crossref/OpenAlex raw JSON может содержать abstract и иные поля, права на которые не равны метаданным. Нужно ли ограничивать/редактировать raw snapshot или доказывать, что endpoint возвращает только разрешённые metadata? Сверить с DEC-0021 и `spec/PUBLICATION-EVIDENCE-GRAPH-V1.md`.
8. `sci provider fetch` поддерживает OpenAlex/Crossref/arXiv/DataCite, но live-smoked только Crossref для L-042 DOI. Проверить реальные endpoint-форматы/URL encoding и корректность extract для остальных провайдеров; проверить, не обещаем ли слишком много.
9. `sci passage verify` проверяет только `quote_sha256` и наличие/форму locator, **не сверяет цитату с первоисточником**; L-042 `EvidencePassage` в основном импорте отсутствует. Достаточно ли явно названо это ограничением?
10. `scripts/import-graph-v1-pilot.ps1` по умолчанию пишет в основной `C:\MarfagenezData\workbench.db`. Сейчас main DB пуст по V1, но случайный запуск заполнит его пилотами. Нужен ли guard (`--force`, обязательный `--db`, dry-run, separate pilot DB)?
11. `marfagenez1/` read-only архив не должен исполняться. Проверить, нет ли новых команд, которые случайно читают/исполняют legacy-скрипты, наследуют статусы или массово импортируют 1644 узла.

### 5.3. Достоверность, acceptance, stale

12. `MathProofCommand`: для `kind=lean`, `status=checked` проверяются toolchain/source-sha/command/axioms, но `mathlib_rev` не обязателен; для других evidence kinds acceptance policy слабее. Достаточно ли? Нельзя ли принять `checked` proof без полного version-aware контекста?
13. `MathV1Accept` разрешает `definition`/`axiom`/`assumption` без proof; для theorem/lemma/etc требует `checked` proof. Соответствует ли это `MATHGRAPH-V1.md` и D3? Не может ли accepted definition обходить ожидаемые проверки?
14. `freshness_state` — ручной generic contract; автоматическая инвалидация при смене toolchain/mathlib/commit/provider snapshot/retraction не реализована. Где проходит граница между «freshness contract» и будущей обязательной propagation? Есть ли молчаливое `CURRENT` после изменения зависимости?
15. `sci stance` всегда создаётся как `candidate`; нет команды `verified`; `decision_delta` проверяется слабо (JSON + kind=none/explanation для supports/refutes). Достаточно ли этого, или acceptance/stance policy неполна?
16. Проверить `README.md`, `DECISIONS.md`, план и closeout: не осталось ли в актуальных документах старых `239 PASS`, старых open-статусов и противоречий с 303 PASS; отличить исторические audits от текущих.

### 5.4. Benchmark, CI и воспроизводимость

17. `./run.ps1 verify` проходит 303 локальных теста, но **Lean pilots не собираются автоматически в verify/CI**; для их воспроизведения нужны Lean 4.35.0/Mathlib cache/toolchain, которые не коммитятся. Проверить claim о Lean results: команды/`#print axioms`/отчёты; достаточно ли этого для внешней проверки? Нужен ли CI job для Lean?
18. `evals/cold-start-recovery.ps1` — 6/6 contract checks; `coding-agent-continuity-prereg.md` — только preregistration, scored multi-seed прогонов нет. Не выдают ли документы prereg за benchmark result?
19. P4.2/P4.4 помечены в плане `[x]` с текстом «deferred by gate». Корректна ли такая семантика? Не лучше ли отдельный статус `deferred` и не путает ли `[x]` внешнего читателя/автоматику?
20. `run.ps1 verify` включает ли проверки `graph digest`/backup round-trip/event replay/Lean? Проверить, какие ключевые свойства проверяются только в in-process тестах и не проверяются в CI.

### 5.5. Схема, legacy и эксплуатация

21. V1 таблицы содержат поля `lifecycle`/`status` без CHECK в некоторых таблицах (`math_assertion_v1.lifecycle`, `sci_work_v1.lifecycle`, etc.); можно ли записать произвольный статус? Стоит ли ужесточить constraints или оставить для миграций?
22. v0 и v1 таблицы coexist: `math_node`/`publication_work` остаются read-only legacy, но старые CLI `mzf math add/import-kg` и `lit ...` всё ещё доступны. Нет ли риска смешения legacy-графа и V1? Как читатель отличает? Нужен ли explicit guard/`--legacy`/deprecation banner?
23. Default DB / `SYSTEM-BRIEF.md`: health может быть `warn` (no backup/orphan CAS) даже при `ok=true`; проверить, что это не скрывается и что генерация `SYSTEM-BRIEF.md` drift-check не ломается после любых операций (backup, goal status).
24. Большие исторические документы (`audits/`, `marfagenez1/`) содержат много старых утверждений/чисел. Проверить, что новые аудиторы/модели не принимают их за current state; оценить, нужен ли машиночитаемый `CURRENT-STATE` индекс/статус.

### 5.6. Security/scope questions (не блокируют научный closeout, но нельзя смешивать)

25. `Harness`/Broker/ACP/AppContainer/H4 код и исторические security audits остаются в репозитории; они не являются текущим gate научного контура. Проверить, что актуальные документы не делают из них обязательное условие и не переоценивают их статус.
26. Внешние harnesses/ACP, Europe PMC/OpenCitations и scored agent benchmark — явно отложенные следующими gate. Проверить, что closeout не заявляет их выполненными.

## 6. Что сделать аудитору

1. Прочитать §2–§4; зафиксировать дату/commit/branch.
2. Проверить ключевые утверждения командами в temp DB: `./run.ps1 verify`, `./scripts/verify-workbench.ps1`, `./evals/cold-start-recovery.ps1`; при возможности — Lean pilots из `pilots/` с Lean 4.35.0/Mathlib v4.35.0.
3. Прочитать `EventReplay.cs`, `GraphV1.cs`, `ProviderAdapters.cs`, `BackupRestore.cs`, `ContextBundle.cs` и соответствующие тесты; искать не только баги, но и расхождение «что заявлено» vs «что проверяется».
4. Для каждого ответа различать: **подтверждено фактом**, **дефект**, **риск/предположение**, **открытый вопрос**, **рекомендация**.
5. Не изменять основной DB, не исполнять `marfagenez1/`/`recovered-historical-intake/` скрипты, не загружать внешние PDF/full text без прав. Для экспериментов — temp DB/директория.
6. Не считать исторические open-пункты текущими без проверки: текущая сводка — [closeout](../reports/2026-12-25-normal-contour-closeout.md), [план](../spec/NORMAL-CONTOUR-PLAN.md), [GOAL-QUEUE](../GOAL-QUEUE.md).

## 7. Желаемый формат ответа

```
## Verdict
- Общий вывод (2–5 предложений), что реально закрыто, что нет.

## Confirmed facts
- `path:line` / команда → результат.

## Findings
| severity | area | claim | evidence | recommendation |
|---|---|---|---|---|
| blocker/high/medium/low/question | ... | ... | file:line/command | ... |

## Questions / ambiguities
- ...

## Suggested next audit/tests
- 1–5 конкретных проверок.
```

Особенно интересны ответы на вопросы §5.1–§5.4 и на вопрос, какие из заявленных «done» статусов нужно переименовать в `deferred`, `partial` или `unverified`.
