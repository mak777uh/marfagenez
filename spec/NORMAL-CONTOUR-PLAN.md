# NORMAL-CONTOUR-PLAN — нарративный план Normal Contour (2026-12-25)

**Статус:** нарративный план; переписан после внешних аудитов Graph V1 / coherence и решений **DEC-0020, DEC-0021, DEC-0022**. Каноническая очередь целей и статусов — SQLite; `GOAL-QUEUE.md` генерируется из неё. Этот документ объясняет «почему» и порядок, а не заменяет таблицу статусов.
**Правило:** строим **нормальный научный контур**, никуда не спешим. Внешние harnesses, graph DB, RDF, GUI и security-гейты не являются условиями первого научного цикла. После DEC-0019/0020 **MathGraph и Scientific Graph проектируются с первых принципов**, старый KG не канон.

**Проверено на 2026-12-25 (раунд 42: rebuild fail-closed):** `run.ps1 verify` exit 0; **289 Workbench + 60 role + 85 stress = 393 PASS**; реальный Lean 4.35.0 check на `def11` — PASS (`scripts/verify-proof-checker.ps1`). Основные опоры: [README](../README.md), [DECISIONS.md](../DECISIONS.md), [WORKBENCH-V0-CONTRACT](WORKBENCH-V0-CONTRACT.md), [план Continuity & Reliability](AGENT-FIRST-CONTINUITY-RELIABILITY-PLAN.md), [актуальный аудит](../audits/2026-12-25-graph-v1-coherence-external-audit.md), [рекомендации](GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md), [вопросник](GRAPH-DESIGN-OPEN-QUESTIONS.md), [ответ на независимый аудит](../audits/2026-12-25-normal-contour-audit-response.md), [post-audit вопросы](../audits/2026-12-25-normal-contour-post-audit-brief.md). **Статус готовности:** infrastructure baseline — да; proof-ready (G1) — MVP + formalization + waiver authority + external artifact replay + live CI + all 7 Mathlib pilot declarations PASS; Mathlib cache CI и более широкий библиотечный охват остаются; recovery-ready (G2) — Graph V1 rebuild MVP + schema fixtures + envelope validation + preflight fail-closed есть; canonical upcasters/object_link/registry/legacy не закрыты; evidence-ready — offline fixtures всех провайдеров + RightsRecord + локальный source-text match, live/locator semantics частично; science-ready — нет.

---

## 1. Что уже закрыто и не является активной работой

- **Wave 0:** event integrity в SQLite-транзакциях, hash-chain/`event verify`, explicit actor для основных мутаций, WorkItem owner/lease/FSM, schema migrations до v3, `VACUUM INTO` backup + restore-проверки, artifact audit/CAS, NTFS guard, kill-тесты.
- **Workbench:** кабинеты/роли, WorkItems/Attempts, mailbox/ack/idempotency, checkpoints, goals/decisions/project goal, impact, resources/experiment planning, events, audit ledger с markdown-блоками и `disposition_history`.
- **Acceptance gate (COH-MF-01):** `work done|submit` требует `--result-ref` и переводит в `submitted`; `work accept` (Main/system) переводит в `done` с `accepted_at`. `work show` показывает criteria/result/accepted_at.
- **Context/integrity baseline:** `mzf context-bundle` v0, `mzf map-digest` v0 (inventory + git freshness heuristic), `mzf code` alias, `mzf mcp` read-only + bound-cabinet mutating tools, `mzf backup/restore`, `mzf artifact audit`.
- **Lab:** `mzf experiment run` v0 — реальный процесс, timeout, stdout/stderr в CAS, run_manifest/exit/duration/hashes; не заменяет engine-specific runner.
- **Audit/intake:** markdown-block parser, coverage, `audit history`; off-target dogfood 119/119; рекомендации/аудиты Graph V1 и coherence сохранены в `spec/` и `audits/`.
- **Графы:** решение **DEC-0020 (D1–D8)** принято; **DEC-0021** — политика текстов/прав; **DEC-0022** — Lean pin, canonical authority, stance verification, work acceptance, C-007, L-042, DB-canon очереди. Наполнения MathGraph/SciGraph ещё нет.

---

## 2. Что аудит требует закрыть до freeze V1

Это не «ещё один большой рефакторинг», а минимальные контракты, без которых граф снова станет набором несвязанных таблиц:

1. **COH-MF-02 — typed identity/xref.** Общие строковые ссылки (`result_ref`, `evidence_ref`, `target_id`, `snapshot_ref`) должны получить typed object registry + typed cross-reference; доменные словари при этом остаются раздельными.
2. **COH-MF-03 — честный event/replay contract.** Сейчас есть hash-chain журнал, но не доказано, что графовые проекции восстанавливаются replay’ем. Либо доказать replay на новых Graph V1 projections, либо явно называть `event` журналом, а не event sourcing. До этого не заявлять «event-sourced».
3. **COH-MF-04 — audit follow-through.** `audit close` сейчас проверяет только disposition coverage. Нужно связать `accept/modify/defer` с Goal/WorkItem/Decision/waiver и проверять follow-through coverage.
4. **GV1-01 — version-aware ProofRecord.** Lean-пин после проверки mathlib-cache ≥4.35; хранить toolchain/Lake/import/declaration/axiom/command/replay manifest; `sorryAx` fail, native/custom axioms — waiver; не заявлять Linux-only sandbox на Windows.
5. **GV1-02 — Work vs WorkVersion.** OpenAlex смешивает версии; внутренний Work/WorkVersion не должен зависеть от OpenAlex work_id. Provider IDs — locators, не PK версии.
6. **GRAPH-PILOT-01 — C-007.** Исправить арифметику (`1/(m+1)=1/3` при `m=2`, не `2`) по первичному доказательству; не наследовать legacy-текст как факт.
7. **Документы/канон:** `GOAL-QUEUE.md` должен стать генерируемой проекцией SQLite (verify drift), `DECISIONS.md` — Git-канон; `run.ps1 verify` должен проверять sync.

---

## 3. Активная очередь

<a id="p0"></a>
### P0 — Спина связности и freeze-контракты (блокирует Graph V1)

- [x] **P0.1 Typed objects + cross-reference.** Ввести общий `object_registry` (object_id, kind, bounded_context, revision/lifecycle) и typed `object_link`; relation allowlist (domain/range/inverse/cycles); доменные `math_*`, `stance_edge`, `citation`, `runtime` остаются отдельными. Добавить `mzf link validate` + negative tests: unknown relation, illegal pair, forbidden cycle, self-loop; alias collision/полный backfill — следующий слой.
- [x] **P0.2 Event envelope + replay boundary.** Ввести версионированный envelope (aggregate, revision, actor, correlation/causation, idempotency, payload hash, prev hash) для новых Graph V1 projections; deterministic replay/rebuild проверен для `object_link`-проекции; полный Graph V1 rebuild — в P2/M3. `event` пока остаётся hash-chained journal, не event sourcing. Restore/backup проверяет журнал version-aware.
- [x] **P0.3 Audit follow-through.** `audit dispose` для `accept/modify` требует ссылку на Goal/WorkItem/Decision; `defer` — rationale + owner + условие пересмотра; `audit close` выводит `disposition_coverage` и `followup_coverage`. Content-hash block identity — отдельный остаток, не блокирует базовый follow-through.
- [x] **P0.4 Queue/docs sync.** SQLite goal table — канон (DEC-0022); `GOAL-QUEUE.md` генерируется через `goal export-md`; `--check` в verify; `DECISIONS.md` остаётся Git-каноном. Старые ручные дубли удалены.
- [x] **P0.5 Work acceptance hardening.** Staged submit/accept enforced; negative tests no result_ref / accept без submitted / non-Main accept; accepted_at/event. Связать result_ref с typed xref — расширение P2. MCP mirror accept добавлен.
- [x] **P0.6 Health / system brief v0.** `mzf system brief` (JSON+Markdown) из DB: active goals, owned/submitted work, unacked messages, audit findings/follow-up, freshness, artifact/verify/event head. Backup age пока не хранится.
- [x] **P0.7 Stale/revalidation contract.** Введён generic `freshness_state` + `freshness set/check/list` и negative tests CURRENT→STALE; автоматическая инвалидация proof/provider — вместе с Graph V1.
- [x] **P0.8 Source provenance.** Проверено: локальная история и live GitHub API не содержат `5d8b…`; `6cacb8f7…` содержит совпадающий blob `kg/claims.jsonl`; расхождение с одним из аудитов зафиксировано в intake, provenance не переписан.

<a id="p1"></a>
### P1 — Семантика Graph V1 (заморозить до наполнения)

- [x] **P1.1 MathGraph V1 spec.** `Concept / Assertion(kind) / ProofRecord / EvidenceRef`, определения через `defines`, relation registry (логические рёбра, proof-link, cross-domain xref), versioned revisions, status axes как computed views; `question/gap` → WorkItem; no truth axis. См. [MATHGRAPH-V1.md](MATHGRAPH-V1.md).
- [x] **P1.2 Scientific/Publication–Evidence V1 spec.** `Work`, `WorkVersion`, `ProviderSnapshot`, `EvidencePassage`, `StanceEdge`, `Citation`; Author/Venue/Dataset/Software как JSON до появления запроса; citation ≠ stance; provider order OpenAlex→Crossref→arXiv→DataCite. См. [PUBLICATION-EVIDENCE-GRAPH-V1.md](PUBLICATION-EVIDENCE-GRAPH-V1.md).
- [x] **P1.3 Lean ProofRecord v1.** Lean 4.35.0 pinned; mathlib v4.35.0 cache checked (`lake exe cache get` exit 0); version-aware ProofRecord columns (`toolchain`, `mathlib_rev`, `source_sha256`, checker, axioms, waiver, non-vacuity); DEF-11 core pilot, `#print axioms`, `leanchecker`.
- [x] **P1.4 Pilot fixtures.** DEF-11 kernel-checked; F-018/F-013 Mathlib pilot built (axioms `[propext, Classical.choice, Quot.sound]`); C-007 arithmetic corrected (`m=2 → 1/3`, two linear channels exponent 1); L-042 rights/metadata note (Work/WorkVersion, no PDF copied). No legacy statuses accepted.
- [x] **P1.5 Freeze checklist + negative tests.** D1–D8 semantics, relation registry, citation≠stance, locator/decision_delta, no unlicensed full text, work acceptance/audit follow-up, context bundle truncation, pilot vertical slice are covered by frozen specs and current tests; remaining P2 verification continues below.

<a id="p2"></a>
### P2 — Первый вертикальный научный цикл

- [x] **P2.1 MathGraph V1 минимальная реализация:** V1 tables (`math_concept_v1`, `math_assertion_v1/revision`, `math_proof_v1`, `math_acceptance_v1`) alongside legacy v0 tables; legacy v0 is still writable through some legacy CLI commands and is not reconstructed by V1 replay; selected importer (`scripts/import-graph-v1-pilot.ps1`) only imports DEF-11/F-018/F-013/L-042 metadata into an explicitly named temporary DB (main DB bulk import refused by default); validators for accepted proof/acceptance. v0 not mass-imported.
- [x] **P2.2 SciGraph V1 минимальная реализация:** Work/WorkVersion/ProviderSnapshot/EvidencePassage/Stance/Citation tables/CLI/negative tests; `sci provider fetch` implements OpenAlex/Crossref/arXiv/DataCite metadata-only endpoints with hash/CAS snapshot; Crossref live-smoked for L-042 DOI; L-042 Work/Version/snapshot in selected importer; passage remains rights/locator limited (no PDF).
- [x] **P2.3 Lineage / conflicts / impact:** typed xrefs across Goal→WorkItem→Proof/Assertion→Run/Evidence/Decision; both-direction `graph lineage`, downstream `graph impact`, visible `graph conflicts`, `link validate`; freshness non-current view; automatic stale propagation remains a follow-up.
- [x] **P2.4 First canonical cycle:** MathObject a-f018 → checked Lean ProofRecord (Mathlib v4.35.0 metadata) → ExperimentSpec x-big → Run → EvidencePassage p-c007 → revised MathObject a-f018-r2; exercised on clean temp DB with pinned toolchain artifacts.
- [x] **P2.5 Verification:** proof/Lean negative controls, work/audit negative tests, `graph digest` and backup/restore round-trip digest, structural passage locator/hash verification green; `event replay --check` now reconstructs all V1 graph tables from `graph.v1.row` events plus `object_link` from `object.link.added` and compares ordered canonical rows.

<a id="p3"></a>
### P3 — Context continuity и системная связность

- [x] **P3.1 ContextBundle v1:** Tier t0/t1/full, fixed `--token-budget`, `estimated_tokens`, `complete`, `omitted_sections[]`, `has_more`, graph summary/conflicts/stale/audit-pending sections; explicit truncation tested.
- [x] **P3.2 Cold-start/recovery benchmark:** `evals/cold-start-recovery.ps1` fresh temp DB/process contract benchmark 6/6: project goal, open goal, work submission, event cursor, explicit truncation, cage answer; compare to DB ground truth.
- [x] **P3.3 System coherence views:** `mzf system brief` + `mzf health` include event chain/head, backup age, orphan/missing CAS, freshness/stale, unacked, pending audit/follow-up, aging open goals; one generated owner view, no graph UI.
- [x] **P3.4 MCP/CLI parity:** MCP mirrors health, system brief, ContextBundle tier/budget, graph lineage/impact/conflicts, audit coverage, work accept; same child CLI/service path, no MCP direct SQL writes.
- [x] **P3.5 Documentation drift:** `GOAL-QUEUE.md` and generated `SYSTEM-BRIEF.md` are produced from the default DB; `verify-workbench.ps1` runs both `--check` projections when the local DB is present; historical docs/count references updated in the validation report.

<a id="p4"></a>
### P4 — Лаборатория, impact, расширение (после первых циклов)

- [x] **P4.1 Engine-specific runner:** run_manifest records engine/tool_version/protocol/env/seeds/input hashes, outputs JSON preserves them; timeout cancellation/resource profiles reused from v0; Lean/Python metadata paths covered, Verus-specific worker not wired.
- [x] **P4.2 Providers later — deferred by gate:** Europe PMC/OpenCitations intentionally not enabled until benchmark coverage is measured; current metadata adapters cover OpenAlex/Crossref/arXiv/DataCite with hashed snapshots and no unlicensed full text. Retraction/correction propagation remains an explicit follow-up recorded in the closeout, not claimed as done.
- [x] **P4.3 Coding-agent continuity/recovery benchmark (prereg):** preregistered in [coding-agent-continuity-prereg.md](../evals/coding-agent-continuity-prereg.md) before scored runs; practical recovery separated from mathematical correctness; anti-Goodhart controls fixed. Scored multi-seed runs remain a follow-up, not a completion claim.
- [x] **P4.4 External harnesses — deferred, not a gate:** universal adapter conformance is left for after the single-agent phase (DEC-0016); closeout records the explicit boundary.

---

## 4. Порядок и gates

**Сейчас (closeout 2026-12-25):** P0–P4 отмечены done в [GOAL-QUEUE.md](../GOAL-QUEUE.md); Graph V1 заморожен, Lean 4.35.0/mathlib v4.35.0 проверены, пилоты DEF-11/F-018/F-013 прошли; основной V1-граф данными не наполнялся. Явно отложены/не заявлены завершёнными: реальные L-042 passage и source-text verification, автоматическая stale/retraction propagation, Europe PMC/OpenCitations до benchmark coverage, scored coding-agent benchmark, Verus worker и внешние harnesses. Актуальные границы — [normal-contour-closeout.md](../reports/2026-12-25-normal-contour-closeout.md).
**Freeze V1:** только когда закрыты P0.1–P0.8 и P1.1–P1.5 и пройден D8 vertical slice (DEF-11 core proof + L-042 Work/Passage + F-018/C-007 counterexample + F-013 assumptions). V1 freeze — это семантический контракт + typed spine + пилот, не наполнение всего графа.
**Первый научный цикл:** P2.4; затем P3 continuity; P4 lab/impact/external — позже. Не перескакивать к наполнению/LLM-математике до freeze.
**Verify:** `run.ps1 verify` exit 0; negative tests: dangling typed refs, no result_ref, non-Main accept, citation→support, status escalation on import, unlicensed full text, stale proof silently current, silent bundle truncation, replay digest mismatch.

---

## 5. Анти-scope / что не делаем сейчас

- RDF/OWL reasoner, graph DB/vector DB, event bus, Temporal, GUI, graph UI.
- Автоматический proof search/asset generation, autonomous acceptance, auto-merge, composite truth score.
- Полная миграция 1644 legacy nodes; accounting только реально перенесённых (DEC-0019).
- External harnesses/ACP/API until single-agent phase is stable; security/H4/AppContainer — optional hardened, not gate.
- Хранить полный PDF/текст без прав (DEC-0021); ключи/секреты в графе; запускать `marfagenez1/`/recovered-скрипты.
- Называть `event` event sourcing/replay до доказанного deterministic projection rebuild.

---

## 6. Ссылки для работы

- [DECISIONS.md](../DECISIONS.md) — DEC-0019/0020/0021/0022 и границы.
- [audits/2026-12-25-graph-v1-coherence-external-audit.md](../audits/2026-12-25-graph-v1-coherence-external-audit.md) — must-fix и вопросы.
- [spec/GRAPH-DESIGN-OPEN-QUESTIONS.md](GRAPH-DESIGN-OPEN-QUESTIONS.md) — 163 вопроса, часть закрыта.
- [spec/GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md](GRAPH-DESIGN-RECOMMENDATIONS-2026-12-25.md) — предложения и пилот.
- [spec/WORKBENCH-V0-CONTRACT.md](WORKBENCH-V0-CONTRACT.md) — реализованное состояние.
- [WORKBENCH-BRIEF for external audit](../audits/2026-12-25-graph-v1-coherence-audit-brief.md) — контекст для следующего аудита.











