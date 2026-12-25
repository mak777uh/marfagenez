# GOAL-QUEUE — очищенная очередь Main (2026-12-24)

**Статус:** очищено после single-agent валидации; **пересмотрено после внешнего аудита EXT-AUDIT-NORMAL-CONTOUR-006 (2026-12-25)**. Это проекция очереди; каноническое состояние — Workbench `goal`/`decision`/event log. Старые дубли, superseded-пункты и уже выполненные задачи удалены из активной очереди.
**Правило владельца:** нам не нужен минимальный контур — строим **нормальный научный контур**; никуда не спешим. **Но перед C1–C9 обязателен Wave 0 целостности** (см. ниже и [audit intake](audits/2026-12-25-external-audit-normal-contour-006-intake.md)).

## 1. Кратко о решениях

- Универсальное подключение любого harness через CLI/MCP/ACP/API + profile; DSH — первый reference; внешние harnesses позже (DEC-0010, DEC-0015, DEC-0016).
- Main автономен; обязательного внутреннего reviewer нет; внешние аудиты владельца (DEC-0008).
- Security/H4/AppContainer — optional hardened, не gate; код сохранён (DEC-0006).
- Хранилище состояния — `%USERPROFILE%\.marfagenez`, вне Git (DEC-0009).
- Первый math-пилот — перенос старого MathGraph из `marfagenez1`; EXP-003/004 не первый пилот (DEC-0007). Но сначала — нормальный контур.
- Любой аудит — полный независимый обзор всего контура + пул вопросов Main (DEC-0011, `AUDIT-POLICY.md`).

## 2. Что уже сделано (не входит в активную очередь)

- [x] Workbench v0: SQLite WAL/CAS, Audit Ledger, Goal Queue, Decision Log, Project Goal, cabinets, WorkItems/Attempts, mailbox, artifacts, checkpoints, events, impact.
- [x] Graph tables: MathGraph (7 node/8 edge), Publication/Evidence (work/version/evidence passage/stance edge), `math import-kg`, `math validate`, `lit validate`, `experiment validate`.
- [x] Resource/experiment planning: resource profiles, plan, optimization attempt, big-run guard, run manifest.
- [x] Universal adapter profiles/capabilities; local profiles DSH/Kilo/Devin/OpenCode.
- [x] Single-agent validation: после Wave 0 WIP — **86 Workbench + 57 role scenario + 61 stress = 204 PASS**; `run.ps1 verify` exit 0 (до Wave 0 — 199); hardened security tests optional. Остаточные Wave 0/аудит-находки — в разделе Wave 0.
- [x] Отчёт: `audits/2026-12-24-scientific-contour-validation-report.md`; Gate P1-science закрыт для single-agent фазы; `run.ps1 verify` активен.

## Wave 0 — фундамент целостности (блокирующий, до C1–C9)

**Статус 2026-12-25 (после среза + текущие правки):** W0.1 event integrity — выполнено; W0.3 CAS/SQLite + artifact audit — выполнено; W0.4 migrations + backup/restore — выполнено; W0.5 honest validation + kill tests + markdown-block Audit Ledger — выполнено (**100 Workbench + 60 role + 79 stress = 239 PASS**); W0.2 actor/ownership/FSM — почти выполнено (explicit actor для main/role/audit/admin-мутаций; acceptance/result через `work add --acceptance`, `work done --result-ref`); W0.6 docs sync — **частично** (`run.ps1` всё ещё содержит старый обязательный security-список; `mzf` entrypoint добавлен). Начаты C1 (`mzf code` alias), C4 (`context-bundle` v0), C2.1a read-only MCP stdio и C10.1 (11 goals в `C:\MarfagenezData`); map-digest/freshness/token budget и mutating MCP — открыты.

- [ ] **W0.1 Event integrity.** Все значимые мутации пишут событие в той же SQLite-транзакции; `BEGIN IMMEDIATE`/serialized append; `event verify`; tamper-negative; actor в payload. Покрыть goal/audit/decision/project-goal/msg ack/work heartbeat и остальные мутации.
- [ ] **W0.2 Actor/ownership/FSM.** Явный actor или явный system; owner-проверки `heartbeat/done/fail/cancel/release/handoff`; `queued != done`; очистка lease/owner при завершении; acceptance/result; Attempt-сегменты при handoff; `decision`/`impact`/роль-проверки.
- [ ] **W0.3 CAS/SQLite safety.** `Cache=Private`, `busy_timeout`, `synchronous=FULL`; SHA-256 format validation; fsync+atomic CAS put; orphan sweep; local NTFS/OneDrive guard; `artifact get` не перезаписывает БД/out-of-CAS.
- [ ] **W0.4 Schema migrations + backup.** Последовательные транзакционные миграции с `schema_version`/compatibility; `VACUUM INTO` + CAS manifest + event head; restore drill; WAL checkpoint; `capabilities` не создаёт БД.
- [ ] **W0.5 Honest validation and tests.** Исправить `lit validate` accepted/verified; enum-проверки math/lit/experiment; goal deps/cycle; реально параллельный stress; kill-mid-transaction; update report/errata/metrics.
- [ ] **W0.6 Doc sync.** `README.md`, `KERNEL.md`, `BASELINE.md`, `RISK-REGISTER.md`, `ARCHITECTURE-PLAN.md` §0.3, `environment-manifest.json` — согласовать с DEC-0006..0016 и активным `mzf`; `run.ps1` получает `mzf` и перестаёт жёстко требовать замороженный security-код.

## 3. Активная очередь — Normal Contour

### C1 — Code map integration (сейчас, не P2)

- [ ] **C1.1** Встроить существующий `Marfagenez.CodeIntelligence` в `mzf`: `mzf code index/status/files/symbols/calls/references/coverage`; общий read-only доступ через Workbench/CLI/MCP.
- [ ] **C1.2** Freshness: commit SHA + dirty-tree digest + stale/UNKNOWN; переиндексация по запросу; явная область покрытия.
- [ ] **C1.3** `map-digest` для `bootstrap`: manifest файлов/модулей → symbols/deps → semantic links → task-specific compact map в token budget; ссылки на exact source.
- [ ] **C1.4** Языки: C#/Roslyn сейчас; затем PowerShell/Python/Lean; SCIP/Tree-sitter/Aider-подход — как доноры, не runtime-зависимости.
- [ ] **C1.5** Тесты freshness/UNKNOWN, missing index, dirty tree, map-digest replay, большие репозитории.

### C2 — MCP stdio + universal adapter

- [ ] **C2.1** Реализовать `mzf mcp` stdio server (JSON-RPC/MCP): tools для `capabilities`, `bootstrap`, `work claim/heartbeat/done`, `msg send/inbox/ack`, `artifact put/get`, `checkpoint add`, `goal list`; бизнес-логика общая с CLI.
- [x] **C2.1a Read-only MCP stdio (2026-12-25):** `mzf mcp` с JSON-RPC/initialize/tools/list/tools/call для `mzf_capabilities`, `mzf_bootstrap`, `mzf_context_bundle`, `mzf_goal_list`, `mzf_work_list`, `mzf_msg_inbox`, `mzf_artifact_list`, `mzf_event_verify`; дочерние вызовы идут через канонический CLI.
- [ ] **C2.1b Mutating MCP tools** (work claim/heartbeat/done, msg send/ack, artifact put, checkpoint add) — ещё открыты.
- [x] **C2.2** `mzf capabilities`: transports = cli,mcp_stdio; future = acp/api; schema/help.
- [ ] **C2.3** Adapter contract: harness profile/capabilities, event mapping, lifecycle; conformance-набор для любого harness (не по имени).
- [ ] **C2.4** DSH-first reference через CLI; реальный MCP conformance; внешние harnesses/Kilo/OpenCode/Devin — после single-agent фазы (DEC-0016), не блокируют normal contour.
- [ ] **C2.5** Тесты MCP initialize/tools/list/tools/call, malformed JSON, stdout purity, concurrent clients, ошибки/таймауты.

### C3 — Integrity, backup/restore, crash safety

- [ ] **C3.1** `mzf backup`: SQLite `VACUUM INTO` + CAS manifest + schema/event head hash; `mzf restore`/restore drill; проверить восстановление.
- [ ] **C3.2** Внешний якорь head-хэша event chain (Git-тег/аудит-дайджест); `event verify` уже есть.
- [ ] **C3.3** Crash/fault injection: kill процесса в середине транзакции/записи артефакта; проверить атомарность, отсутствие потерь/дублей; повторный claim/requeue.
- [ ] **C3.4** `artifact get` уже проверяет SHA; добавить `artifact verify` в отчёт/бэкап; повреждённый CAS → ошибка, не тихая выдача.
- [ ] **C3.5** Оценить RPO/RTO и политику хранения WAL/CAS; не смешивать с security.

### C4 — Workbench lifecycle и контекст

- [ ] **C4.1** Полный WorkItem FSM: blocked/review/accepted?; worktree/каталог на claim; reviewer-флаг для артефактов (не обязательный reviewer для Main); file-claims; lease/heartbeat/requeue уже есть.
- [ ] **C4.2** Очереди: priority/aging/fair-share; mini/big lanes для лаборатории; dependencies/cycle check; snapshot версии очереди.
- [ ] **C4.3** Checkpoint/ContextBundle: `workspace.delta`, cursor, role/mission/acceptance, unread inbox, refs, limits; bootstrap replay 10/10; измерять cold-start/tokens/cached_tokens (где harness отдаёт).
- [ ] **C4.4** Роли: один кабинет на агента с role-profile; `role.assume`; proposals от worker к Main как first-class (сейчас сообщения); права/видимость графов; Main может встать в любую роль.
- [ ] **C4.5** Context/observability: manifest/digest, stale cursor, cost/token metrics, prompt prefix стабильность; без собственного proxy.
- [ ] **C4.6** System coherence / continuity: связать роли, WorkItems, code map, MathGraph/SciGraph, audit, experiments и ContextBundle в единую живую систему; отдельный внешний аудит и 30-дневный план — [audits/2026-12-25-graph-v1-coherence-audit-brief.md](audits/2026-12-25-graph-v1-coherence-audit-brief.md) (раздел 5).

### C5 — Audit Ledger полностью

- [ ] **C5.1** Решить и реализовать перенос исторических релевантных аудитов в ledger (или явно оставить как архив с ссылкой); новые аудиты — только через ledger.
- [ ] **C5.2** Extraction: markdown-AST/span anchors, самостоятельные утверждения; LLM-assisted только с проверкой; coverage set-difference; enum; rationale.
- [ ] **C5.3** Связь disposition → Goal/WorkItem/Decision/change; дедуп; owner-audit cadence; dogfood на новом аудите.
- [ ] **C5.4** Автоматический отчёт покрытия/непокрытых пунктов; регрессия «ни один пункт не потерян».

### C6 — MathGraph: сначала новый формат с первых принципов

**DEC-0019:** старый граф и его формат не переносим и не считаем каноническими. `marfagenez1` — справочный источник; перенос данных начинается только после проектирования и фиксации нового формата.

- [ ] **C6.0 Design MathGraph v1 from first principles:** узлы/рёбра/оси статусов/views/provenance; не наследовать старую схему; сравнить старые форматы только как справочные; заморозить спецификацию до заполнения. Вопросы для решения владельца: [spec/GRAPH-DESIGN-OPEN-QUESTIONS.md](spec/GRAPH-DESIGN-OPEN-QUESTIONS.md).
- [ ] **C6.1 Селективное отображение источников** после фиксации v1: определения/claims/FORMULA-доки/Lean-указатели/evidence — только выбранные источники, с provenance; `nodes.jsonl`/`graph.json` — cross-check, не истина; `migrate.py` не запускать.
- [ ] **C6.2 Views/CLI:** `math list|show|depends|impact|evidence|gaps|delta`; раздельные оси; candidate→accepted; import never raises status; duplicate/conflict.
- [ ] **C6.3 Lean-пилот:** стабильная Lean 4 + mathlib (сейчас Lean 4.33.1/elan 4.5.0/Lake 5.0.0; зафиксировать совместимую версию); `#print axioms`, non-vacuity, replay; `lean_checked` только после re-verify.
- [ ] **C6.4 Accounting только перенесённых источников:** для каждого реально использованного legacy-источника — imported/merged/quarantined/orphan/superseded + provenance; **не требовать 100% старого дерева** как условие Gate.
- [ ] **C6.5 Первый канонический цикл:** MathObject → Lean proof → ExperimentSpec → Run → Evidence → Updated MathObject (после нормального контура).

### C7 — Scientific/Publication Evidence Graph: новый формат с первых принципов

**DEC-0019:** научный граф тоже создаём с нуля; `recovered-historical-intake`/`literature-schema.json` — справочный материал, не обязательный формат.

- [ ] **C7.0 Design Scientific/Publication Evidence Graph v1 from first principles:** сущности/связи/оси/views/provenance; заморозить до наполнения; решить, что именно нужно для научных результатов. Вопросы: [spec/GRAPH-DESIGN-OPEN-QUESTIONS.md](spec/GRAPH-DESIGN-OPEN-QUESTIONS.md).
- [ ] **C7.1 Provider adapters:** OpenAlex, Crossref, arXiv, DataCite (сначала); Europe PMC/OpenCitations позже; rate-limit/backoff/Retry-After; raw snapshots в CAS; лицензии/бюджет.
- [ ] **C7.2 Импорт в новый формат:** Work/WorkVersion/Author/Venue/Citation/Dataset/Software/ProviderSnapshot/EvidencePassage; старую схему не считать каноном.
- [ ] **C7.3** Stance edges: supports/refutes/uses/defines/mentions + quote/locator/hash/decision_delta; citation ≠ support; accepted only with provenance; orphan/quarantine.
- [ ] **C7.4** Views/CLI: `mzf lit works|show|search|evidence|stance|proposals|delta`; MCP mirror; no graph GUI.
- [ ] **C7.5** Литературный агент: читает math/queue/lab, пишет candidates/proposals, не меняет MathObject/очередь; первое наполнение — только после C7.0 и выборочно; adoption/review precision.

### C8 — Laboratory runner и ресурсы

- [ ] **C8.1** Реальный детерминированный runner: ExperimentSpec → Runner → RunManifest → Artifacts → Result; Python/uv workers; seeds/tool versions/env; no LLM as executor.
- [x] **C8.1a Runner v0 (2026-12-25):** `mzf experiment run` — ad-hoc command+args, timeout, stdout/stderr в CAS + artifact rows, exit/duration/hash в `run_manifest`, plan→running→success/failed, event logs; engine-specific pinning/seed/protocol ещё открыты (v0 не заменяет C8.1).
- [ ] **C8.2** Resource selection: CPU/GPU/движок/бюджет по данным; availability; protocol/env manifest; pinned re-run; неизвестное → UNKNOWN/VOID.
- [ ] **C8.3** Optimization history: перед big-run обязательная попытка сокращения; expected/actual saving; история; метрики.
- [ ] **C8.4** Планировщик: mini/big lanes, priority/aging/fair-share, daily caps, big non-preemptible; GPU/CPU resource profiles.
- [ ] **C8.5** Failure modes: GPU busy/unavailable, OOM, timeout, crash, incompatible protocol, duplicate result; тесты и запись решений.

### C9 — Impact, practical utility, метрики

- [ ] **C9.1** Impact-контур ролей: математик ↔ лаборатория/научный граф; литература → математика/лаборатория/Main; Main → очередь/решения; evidence/artifact links.
- [ ] **C9.2** Практическая ось главной цели: первый benchmark — coding-agent continuity/recovery (DEC-0019); измерять, насколько задача со временем выполняется лучше; L1–L4 + практика.
- [ ] **C9.3** Метрики: verified artifacts, adoption/decision-delta, optimization savings, reproducibility, cold-start, lost/duplicate, coordination overhead; anti-Goodhart.
- [ ] **C9.4** Work-benchmark: **coding-agent continuity/recovery** — первый практический benchmark (выбор владельца); prereg в `evals/` до запуска; парно с science micro-benchmark.

### C10 — Queue as data и эксплуатация

- [ ] **C10.1** Импортировать эту очищенную очередь в Workbench `goal` table; генерировать Markdown-проекцию из БД; не хранить две правды.
- [ ] **C10.2** `run.ps1 verify` + `scripts/verify-workbench.ps1` + stress; optional `verify-hardened`; отчёт/метрики после каждого среза.
- [ ] **C10.3** Документация/ADR/решения обновляются вместе с кодом; устаревшие пункты удаляются, а не копятся.

## 4. Gate Normal Contour (пересмотрен после аудита)

**Правило:** **Wave 0 обязателен** до любых C-фич и до математики. После Wave 0: **C10.1 (очередь в БД/проекция) → C3 (backup/restore) → C1/C4 → C5 → C6.0/C7.0 (дизайн новых графов с первых принципов) → Lean/миграция математики → C8 → C7 → C9**; C2a (контракт/CLI) можно параллельно, C2b (MCP stdio) — перед внешней фазой. После Wave 0 + Phase 1 допускается ранний вертикальный математический цикл.  
**Критерии:** Wave 0 закрыт; реальный параллельный stress и kill/restore drill зелёные; форматы MathGraph v1 и Scientific Graph v1 заморожены до наполнения; accounting только реально перенесённых источников (не 100% старого дерева); `run.ps1 verify` exit 0; stress/role/audit/import/experiment сценарии зелёные; отчёт/метрики/errata актуальны; очередь без stale-дублей.

## 5. Неактуальное / anti-scope

Замороженные security/H4/ACP/per-agent gateway, внешние harnesses до single-agent фазы, MAF/Temporal/vector DB/GUI/graph DB/A2A, self-improvement/Quint/Dafny и production MathGraph/реальные эксперименты **не входят в активную очередь**; история и обоснования — в `DECISIONS.md`/`audits/`. В очередь они не возвращаются без нового решения владельца.
