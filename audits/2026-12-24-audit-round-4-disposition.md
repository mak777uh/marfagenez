# Разбор четвёртого раунда внешних аудитов — 2026-12-24

**Статус:** рабочий документ Main. Не канонический план. Дополняет [разбор второго раунда](2026-12-24-audit-round-2-disposition.md) и [разбор внешнего поиска](2026-12-24-external-search-003-disposition.md).

## 1. Что пришло

1. [2026-12-24-external-audit-agent-workbench-005.md](2026-12-24-external-audit-agent-workbench-005.md) — внешний аудит A (521 строка, 46 077 байт): противоречие H4/security, выбор harness, миграция MathGraph, Publication Graph, benchmark, синхронизация документов, практический план.
2. [2026-12-24-external-audit-response-004.md](2026-12-24-external-audit-response-004.md) — внешний аудит B (`EXT-AUDIT-RESPONSE-AGENT-WORKBENCH-004`, 248 строк, 45 125 байт): фактчек, 35 ответов, A/B/C-варианты, пул вопросов владельцу, самопроверка.

Оба текста сохранены дословно. Это последний предреализационный раунд. Владелец разрешил после разбора перейти к реализации.

## 2. Итог и оптимальный трек

**Главный вывод:** архитектура в целом подтверждена. Перед кодом нужно устранить документальные противоречия и зафиксировать новый канон. Дальше — не расширять анализ бесконечно, а строить тонкий Workbench и переносить математический граф.

Оптимальный порядок:

1. **Синхронизировать канон.** Записать DEC-0006/0007/0008: security заморожен и H4 — optional, а не gate; первый math-пилот — перенос графа `marfagenez1` → новый MathGraph; Main автономен, внешний контроль — периодические аудиты владельца. Добавить баннер в `ARCHITECTURE-PLAN.md`; убрать из `GOAL-QUEUE.md` старые пункты EXP-003/EXP-004 и обязательный внутренний reviewer. Зафиксировать фактические поправки (`lines.json`, PR #126 не merge-ready, continuity-бенчмарк не предрегистрирован).
2. **P0 — Audit Ledger + Goal Queue + Decision Log + identity.** Сделать это первым работающим кодом. Audit Ledger: raw hash, markdown-AST, самостоятельные утверждения, закрытый enum, source spans, coverage set-difference. Goal queue: Goals + WorkItems, плоские deps, priority/aging, Main reorder. Dogfood — прогнать ledger на этом разборе.
3. **P1 — Workbench v0.** Один C#-проект `Marfagenez.Workbench`, `mzf` CLI + MCP stdio, SQLite WAL/CAS, один писатель, короткие транзакции, IDs, mailbox, checkpoint, bootstrap, recovery. Без отдельного HTTP daemon до измеренной нужды. ACP в v0 не нужен.
4. **P1 — первый реальный worker.** Main остаётся DSH. Первый кандидат — **OpenCode** (есть session/load/resume/fork по документации); **Kilo Code** — обязательный сравнительный кандидат (владелец его упомянул); **Goose** — резервный/pinned; **Codex** — дополнительный контроль при host-проверке; **Devin** — отложить как облачный вариант. До подключения — conformance на закреплённой версии; ACP-адаптер позже.
5. **P1 — новый MathGraph.** Начать с инвентаризации и импортного pipeline из первичных источников; не принимать старые статусы; не использовать `migrate.py` как истину. Минимальный DoD: accounting 100% исходных узлов, 3 канонических MathObject, ≥1 `lean_checked`, детерминизм, ноль эскалаций. Mathlib pinned; Windows cache — timeboxed spike. Не начинать новые биологические эксперименты.
6. **P2 — Publication/Evidence Graph, литературный агент, benchmark ролей.** OpenAlex/Crossref/DataCite/arXiv первыми; Europe PMC отложить. Benchmark модели и harness раздельно (Stage M/Stage H), с предрегистрацией задач.
7. **Управление Main:** внутреннего обязательного reviewer нет (решение владельца). Вместо него: `gate_changed` события в owner digest, planted-defect suite при изменении гейтов, decision log, revertible changes, периодический внешний аудит. Это прозрачность и tamper-evidence, не security-театр.

## 3. Фактчек и исправления

| # | Утверждение | Вердикт | Действие |
|---|---|---|---|
| F1 | В `ARCHITECTURE-PLAN.md` на master H4 входит в Infrastructure DoD | **Подтверждено** | Записать новое решение; баннер в плане. |
| F2 | Бриф 004 говорит, что security заморожен | **Подтверждено** | Это новое решение владельца; оно имеет приоритет, но должно быть записано в DECISIONS. |
| F3 | GOAL-QUEUE всё ещё предлагает EXP-003/EXP-004 и reviewer | **Подтверждено** | Исправить старые пункты, пометить superseded. |
| F4 | `kg/lines.jsonl` в брифе | **Ошибка** | Файл `kg/lines.json`; исправить. |
| F5 | `human_confirmed: []`, все статусы машинные | **Подтверждено** | Не наследовать authority. |
| F6 | Frontier 25 формул без свидетельств; 8 инвариантов; 10 research lines | **Подтверждено** | Использовать как вход инвентаризации. |
| F7 | `lean-formula-links.json`: `adjacent_model`/`weaker_case` — не формализация | **Подтверждено** | `lean_checked` только после re-verify; остальные — candidate. |
| F8 | `migrate.py`: formula `established` при любом check; experiment `established` при passed; literature всегда hypothesis | **Подтверждено** | Не принимать статусы; импорт как historical/unverified. |
| F9 | PR #126 «зелёный» | **Частично/неточно** | Сейчас `windows-contract` = SUCCESS, но `mergeStateStatus` = BLOCKED. Не считать merge-ready; не писать просто «зелёный». |
| F10 | PR #125 красный | **Подтверждено** | `windows-contract` = FAILURE, mergeStateStatus BLOCKED; заморожен. |
| F11 | PR #120 конфликт | **Подтверждено** | CONFLICTING/DIRTY; не активен. |
| F12 | Kilo Code/Devin отсутствуют в `harness/registry.json` | **Подтверждено** | Реестр нужно согласовать; это не запрет кандидатов, а запись «не проверено». |
| F13 | coding-agent continuity уже предрегистрирован | **Не подтверждено** | `science/README.md` говорит intended/not implemented; файла нет. Создать prereg до benchmark. |
| F14 | `ARCHITECTURE-PLAN.md` 251 913 байт | **Подтверждено** | Признать риск раздутого нарратива; проекции генерировать. |
| F15 | `lines.json`, `meta.json`, `literature-schema.json`, `lean-formula-links.json`, `legacy-isolated.json`, `reachability-report.json` и др. | **Подтверждено** | Учесть в инвентаризации; не только перечисленные в брифе. |
| F16 | OpenAlex: polite pool/mailto заменён API-ключами, $1/день, cursor требует ключ | **Не подтверждено текущей документацией** | Официальная [API docs](https://help.openalex.org/api/) на 2026-12-24: basic use free, key raises daily budget 10×, no key required to start. Детали лимитов проверить перед адаптером; не закладывать жёстко. |
| F17 | Crossref 429 даже ниже polite limit; нужен backoff | **Разумно принять как требование** | Реализовать заголовки/Retry-After/backoff независимо от текущих лимитов. |
| F18 | OpenAlex link_type/subwork/component изменения | **Принять как [verify]** | Проверить схему при первом adapter; не хардкодить старые имена. |
| F19 | DSH ACP 0.0.1-rc.1 только новые сессии, нет load/resume/fork | **Принять как [verify] документации** | Пакет в npm есть; реальные лимиты проверить на локальной версии. ACP в v0 не нужен. |
| F20 | OpenCode ACP поддерживает saved sessions/load/resume/fork/MCP | **Принять как [verify]** | Кандидат №1; conformance на pinned версии. |
| F21 | Kilo Code CLI/ACP/MCP; Codex App Server; Devin REST/ACP; Goose ACP ограничения | **Принять как [verify]** | Не считать документацию host-проверкой; реестр пока NOT_TESTED. |

## 4. Покрытие аудита A (`external-audit-agent-workbench-005`)

| ID | Пункт | Решение | Комментарий |
|---|---|---|---|
| A-1 | Первичная находка: H4 contradiction | **Принять** | DEC-0006 + баннер; не пересматривать owner decision заново. |
| A-2 | DSH ACP ограничен; DSH оставить Main | Принять | ACP не v0; MCP/CLI; см. B14. |
| A-3 | OpenCode — сильнейший кандидат worker | Принять | Первый conformance-кандидат. |
| A-4 | Kilo Code — сильный кандидат для сравнения | Принять | Обязательный сравнительный кандидат; в registry отсутствует — добавить как кандидата. |
| A-5 | Codex — сильный технический кандидат | Принять как дополнительный контроль | Host-проверка; не первый. |
| A-6 | Devin — облачный, не первый локальный | Принять | Отложить; не в v0. |
| A-7 | Goose — резервный, ограничения resume/fork | Принять | Pinned 1.44/1.64 проверить; fallback. |
| A-8 | Не выбирать harness по популярности; важнее lifecycle | Принять | Conformance-тесты: create/resume/cancel/artifacts/recovery. |
| A-9 | 1644 узла: 36 formula, 11 definition, 270 claim, 603 experiment, 714 evidence, etc. | Принять | Не превращать всё в MathObject; math-core ~322, experiment+evidence ~1317. |
| A-10 | `migrate.py`: formula established при любом check | Принять | Verified; не наследовать. |
| A-11 | `migrate.py`: experiment established при passed | Принять | Verified; один run не доказывает claim. |
| A-12 | Literature always hypothesis | Принять | Это осторожнее, но статусы всё равно машинные; сохранять provenance. |
| A-13 | Отрицательные CORR-01/02 ценны | Принять | Хранить refuted/candidate соответствия, не удалять негатив. |
| A-14 | Импортировать как исторический корпус, не истину | Принять | Все imported_unverified; lifecycle отдельно от epistemic. |
| A-15 | Четыре логических графа: Publication, Evidence, Math, Code | Принять | Одна SQLite + typed refs; не графовая СУБД. |
| A-16 | Разделение цитирования/подтверждения/применимости | Принять | Цитата ≠ support; Lean ≠ empirical; run ≠ всё MathObject. |
| A-17 | Типы MathGraph: Definition, Symbol, Formula, Assumption, Model, Theorem/Lemma, Derivation, Proof, Counterexample, Applicability | Принять с упрощением | v0 B: 7 типов; Symbol/Unit/Model/Applicability — атрибуты/рёбра; расширять позже. |
| A-18 | Рёбра depends_on/derived_from/implies/equivalent_to/strengthens/weakens/contradicts/applies_under/formalized_by/measured_by | Принять | Свести к 8 v0-рёбрам B; старые — map. |
| A-19 | У ребра свой статус candidate/accepted/rejected/superseded | Принять | Плюс provenance. |
| A-20 | Pipeline snapshot→extract→normalize→link candidates→review→publish | Принять | Сохранять legacy_id, batch, commit, locator, hash, parser version. |
| A-21 | Не смешивать provenance-статусы с proved/refuted | Принять | lifecycle vs formal/computational/empirical/literature. |
| A-22 | Первоисточники по типу: Lean, run manifest, FINDING, FORMULA, nodes.jsonl производный | Принять | Канон — первичные; `nodes.jsonl` cross-check. |
| A-23 | `migrate.py` только материал, не запускать | Принять | Архив read-only. |
| A-24 | Publication ≠ extracted claim; разные lifecycle | Принять | Work/WorkVersion/Author/Venue/Citation/Dataset/Software/ProviderSnapshot/EvidencePassage. |
| A-25 | Sources: OpenAlex, Crossref, Europe PMC, DataCite, OpenCitations | Принять с приоритетом | OpenAlex/Crossref/DataCite/arXiv первыми; Europe PMC defer; OpenCitations later. |
| A-26 | OpenAlex API changes / Crossref 429 | Принять как [verify] | См. F16/F17; адаптер с backoff/budget. |
| A-27 | Publication object fields | Принять | Минимальная модель; authors/venues as attributes v0. |
| A-28 | Не сливать по похожим названиям/авторам; DOI/arXiv могут быть версиями | Принять | `duplicate_of` отдельное проверяемое решение. |
| A-29 | RO-Crate 1.3 export; PROV-O provenance | Принять | Внутри SQLite; экспорт внешний. |
| A-30 | Lit agent decision-delta categories | Принять | 6 categories; adoption/review precision. |
| A-31 | Q=f(model,harness,tools,task) | Принять | Два сравнения: same model/different harness; same harness/different model. |
| A-32 | ScienceAgentBench, PaperQA2/LitQA2, LeanDojo | Принять как ориентиры | Не считать их локально проверенными; использовать дизайн. |
| A-33 | Benchmark table roles: Main, math, lit, lab | Принять | Метрики + успех; lab runner independent. |
| A-34 | Repeats 3–5, одинаковые данные/tools/time/attempts, uncertainty | Принять | Preregister tasks/gold/thresholds. |
| A-35 | Metrics: time to first action, completion, false claims, tokens/cost, tool errors, lost/duplicates, recovery, coordination | Принять | Пять ведущих + дополнительные. |
| A-36 | Independent eval: sealed holdout, planted errors, immutable gold | Принять | Anti-Goodhart. |
| A-37 | Lab result not self-validating; Python runner/Lean kernel independent | Принять | Runner/Lean not LLM. |
| A-38 | Docs contradiction A: H4 | Принять | Fix via DEC-0006/banner. |
| A-39 | Docs contradiction B: old math pilot | Принять | Fix GOAL-QUEUE. |
| A-40 | Docs contradiction C: Main autonomy vs review | **Принять частично** | Owner decision: no mandatory internal reviewer. Keep owner audits + gate_changed + planted suite, not internal gate. |
| A-41 | Trusted local harness ≠ safe for arbitrary untrusted code | Принять | Document boundary; no untrusted execution without optional hardened profile. |
| A-42 | Practical sequence: sync → P0 ledger/queue → P1 Workbench → OpenCode → MathGraph → P2 publication/evidence → benchmark | Принять | Соответствует нашему треку. |
| A-43 | Minimal DoD 10 steps (Main DSH→worker→role/context→MathObject→CAS→Lean→message→restart→recover→no duplicates) | Принять | Add as G1.6b/G2.0 acceptance. |
| A-44 | Final: keep native/control plane/SQLite+CAS/typed graphs/Lean/deterministic lab/Main autonomy | Принять | Base. |
| A-45 | Change: remove H4 from DoD, sync MathGraph pilot, separate citation from support, provenance, model vs harness | Принять | In decisions/plan. |
| A-46 | Do not: graph DB, agent loop, Temporal, GUI, new bio experiments | Принять | Not now. |

## 5. Покрытие аудита B (`EXT-AUDIT-RESPONSE-AGENT-WORKBENCH-004`)

### 5.1. Фактчек B (§1, 22 строки)

| ID | Пункт | Решение | Комментарий |
|---|---|---|---|
| B-F1 | 1644 узла / counts | Принять | Подтверждено. |
| B-F2 | lines.jsonl vs lines.json | Принять | Исправить бриф. |
| B-F3 | Состав kg + дополнительные файлы | Принять | Учесть meta/literature/links/eval/embeddings. |
| B-F4 | human_confirmed [] / машинные статусы | Принять | Не наследовать authority. |
| B-F5 | math core ~322 vs exp/evidence 1317 | Принять | Отделять типы при миграции. |
| B-F6 | Frontier 25, 8 invariants, 10 research lines, 16-hex hash | Принять | SHA-256 для новых; 16-hex — legacy. |
| B-F7 | lean-formula-links relations | Принять | Critical: adjacent_model/weaker_case ≠ formalization. |
| B-F8 | src projects, no Workbench | Принять | Подтверждено. |
| B-F9 | specs incl outbox/outcome/conformance | Принять | Использовать. |
| B-F10 | results only EXP-001 baseline | Принять | Уже исправлено. |
| B-F11 | Broker rules/schema exist; mutation API/recovery not | Принять | Reuse patterns, not claim full. |
| B-F12 | recovered intake exists | Принять | First lit seed. |
| B-F13 | PR #125 open, blocked/check fail, Goose 1.64 pinned | Принять | Frozen. |
| B-F14 | PR #126 not confirmed green | **Принять с уточнением** | Check SUCCESS but mergeStateStatus BLOCKED; not merge-ready. |
| B-F15 | PR #120 conflict | Принять | Not active. |
| B-F16 | registry lacks Kilo/Devin | Принять | Align registry; they are candidate, not approved. |
| B-F17 | DSH=Main | Принять | Owner. |
| B-F18 | DECISIONS/ADR; DEC-0003 ACP v1 where supported | Принять | Add DEC-0006/7/8. |
| B-F19 | continuity not preregistered | Принять | Create prereg before benchmark. |
| B-F20 | ARCHITECTURE-PLAN 252KB | Принять | Risk; generate projections later. |
| B-F21 | FORMULA/FINDING count not recalculated | Принять | Programmatic inventory. |
| B-F22 | nodes.jsonl derived | Принять | Primary sources first. |

### 5.2. §2 — вердикты по предложению Main (10)

| ID | Решение | Комментарий |
|---|---|---|
| B-V1 | Принять | Trusted Workbench/no loop; ACP not v0. |
| B-V2 | Принять с поправкой | One C#/mzf stdio; SQLite WAL+busy_timeout; serialize writes; benchmark 4 processes p95<200ms. Named mutex — optional, prefer Local\ not Global\ unless tested. |
| B-V3 | Принять | IDs and role.assume; Cabinet can be multiple per machine. |
| B-V4 | Принять | P0 Audit Ledger first (dogfood), then minimal Goal Queue. |
| B-V5 | Принять + дополнить | +3 scientific tests (migration accounting/no-escalation/determinism, planted recall, write latency). |
| B-V6 | Принять | mathlib pinned for archive formulas; ≤2 lemmas; Windows cache spike timeboxed. |
| B-V7 | Принять | Lab lanes; quotas as initial policy. |
| B-V8 | Принять с поправкой | Reuse literature-schema v1; Europe PMC defer; OpenAlex/Crossref/DataCite first. |
| B-V9 | Принять | Security frozen; integrity remains. |
| B-V10 | Принять с поправкой | No mandatory reviewer; gate_changed + planted suite + owner audits. |

### 5.3. §7A — MathGraph/Publication (A1–A9)

| ID | Решение | Комментарий |
|---|---|---|
| B-A1 | Принять | 7 node types, 8 edges, separate status axes, 8 invariants; versioning idea from C. |
| B-A2 | Принять | Source hierarchy; import all as candidates; do not run archive code; dedup by normalized statement+signature+units/assumptions. |
| B-A3 | Принять | Pipeline with accounting 100%, zero escalation, replay determinism; statuses imported_unverified/superseded/orphan/quarantined/conflict. |
| B-A4 | Принять | One SQLite, math_/ev_/lit_/code_ schemas + xref with provenance/status. |
| B-A5 | Принять с уточнением | Reuse literature-schema v1; work + stance_edge; OpenAlex first, Crossref/arXiv/DataCite, Europe PMC defer; DOI merge explicit. Rate-limit claims verify. |
| B-A6 | Принять | Lit agent writes works/snapshots/candidates/proposals; no status/priority changes. |
| B-A7 | Принять | CLI views + MCP mirror; no graph GUI; generated markdown. |
| B-A8 | Принять | DoD: accounting report, 3 canonical MathObject (1 def+1 formula+1 claim), ≥1 lean_checked, frontier delta≥1; ≤3 days is target not guarantee. |
| B-A9 | Принять | RO-Crate export, PROV-O mapping, SCIP later; JSONL canonical export. |

### 5.4. §7B — roles/harness/models (B10–B15)

| ID | Решение | Комментарий |
|---|---|---|
| B-B10 | **Принять с поправкой** | OpenCode first; Kilo mandatory comparison (owner named it), Goose fallback/pinned; Codex optional control; Devin deferred. Not only 3. |
| B-B11 | Принять | Stage M and Stage H; 7 tasks; preregister tasks/gold/thresholds; planted-defect recall gate. |
| B-B12 | Принять как [verify] | MCP/CLI/ACP table documentation-level; host conformance before connecting. |
| B-B13 | Принять | Main same session/role.assume; heavy math/lit separate worker sessions. |
| B-B14 | Принять | ACP not v0; optional later; contract tests. |
| B-B15 | Принять | 4 profiles + optional reviewer; scope not security; Main assigns, lease/heartbeat, round-robin. |

### 5.5. §7C — Workbench (C16–C30)

| ID | Решение | Комментарий |
|---|---|---|
| B-C16 | Принять | One exe; serialize writes; benchmark; HTTP daemon only after measured need (>200ms p95, >4 harness, push). |
| B-C17 | Принять с поправкой | invite fields + identity in journal; Cabinet = persistent workspace/identity, multiple per machine possible (not one per machine). |
| B-C18 | Принять | Audit Ledger: raw CAS, Markdown AST, substantive claims, enum 6 incl not_applicable, span anchors, coverage set-diff, dogfood. |
| B-C19 | Принять | Goal and WorkItem separate; flat deps; cycle check; FSM 7 (queued→assigned→running→blocked/done/failed/cancelled); Attempt separate. |
| B-C20 | Принять | Durable mailbox, idempotency key, at-least-once+dedup, lease/heartbeat/stale→requeue, handoff event. |
| B-C21 | Принять | 7 tests + 3 scientific; first vertical with script agents; replay 10/10. |
| B-C22 | Принять | CAS sha256 temp+rename no replace; append-only prev_hash; external anchor per audit; backup VACUUM INTO + CAS manifest; restore drill. |
| B-C23 | Принять | ContextBundle ≤~4KB; stable prefix; cached_tokens where available. |
| B-C24 | Принять как targets | bootstrap 10/10, coverage 100%, accounting 100%/0 escalation, planted recall 1.0, recovery ≥9/10, write p95<200ms; anti-Goodhart. |
| B-C25 | Принять как initial policy | mini cap ≤3 or ≤20% wall/hour, aging, fair round-robin; GPU one lane if present (RTX 3070 [verify]); protocol/env pin. |
| B-C26 | Принять | Lit agent v0 reads math/queue/lab, writes candidates/proposals; start with intake + 136 L; first task re-verify 20 L + link 5 frontier. |
| B-C27 | **Принять без reviewer** | Owner rejected mandatory reviewer; adopt gate_changed event + checksum manifest + planted suite + decision log + owner audit. |
| B-C28 | Принять | Reuse broker journal/outbox/CAS/evidence quarantine; keep ACP/Host/McpGateway frozen; CodeIntelligence later; no H4 pipeline. |
| B-C29 | Принять | Workbench A one exe; Graph A one DB; Access MCP/CLI; Harness DSH+OpenCode+Kilo/Goose bake-off; Devin deferred. |
| B-C30 | Принять как target | P0 ≤1 week, P1 ≤2 weeks are estimates not guarantees; first iteration commands and DoD. |

### 5.6. §7D — стратегия (D31–D35)

| ID | Решение | Комментарий |
|---|---|---|
| B-D31 | Принять | Useful work = verified artifacts with decreasing intervention; ≥50% agent-time on science after P1; weekly science artifact; cap infra. |
| B-D32 | Принять с исправлением | Continuity as harness acceptance, but prereg file must be created first; pair with T1/T2 micro-benchmark. |
| B-D33 | Принять | Export JSONL+RO-Crate; pinned lake manifest; no Windows paths in math artifacts; IDs only xrefs. |
| B-D34 | Принять | Archive data transfer list; narrative only context; no execution; no inherited statuses; LESSONS→decision candidates. |
| B-D35 | Принять | Risks: LLM extraction drift, dedup false merges, NTFS/AV locks, cache prefix instability, Main drift, Lean cache, OpenAlex limits, science starvation, torn writes, elephant definition drift, DSH preview, plan bloat. Add owner audit cadence. |

### 5.7. §7 Q1–Q8 и §8 самопроверка

| ID | Решение | Комментарий |
|---|---|---|
| B-Q1 | **A** | mathlib pinned, ≤2 lemmas; Windows cache timeboxed spike. |
| B-Q2 | **A+B** | OpenCode first + Kilo comparison + Goose fallback; Codex optional; Devin deferred. |
| B-Q3 | **B** | Enum 6 incl not_applicable. |
| B-Q4 | **A** | Initial mini cap ≤3/≤20%; revisit after measurements. |
| B-Q5 | **B** | External anchor per audit. |
| B-Q6 | Defer | Budget paid model math — owner decision; no spend yet. |
| B-Q7 | **A** | Europe PMC defer. |
| B-Q8 | **A** | Account all 1644 candidates; publish math-core first. |
| B-S1–S9 | Принять | Factcheck corrections; limitations honest; 252KB plan/migrate not read fully; web docs-level; no host tests. |

## 6. Что конкретно меняем сейчас

1. `DECISIONS.md`: DEC-0006 (security freeze/H4 optional; trusted local boundary), DEC-0007 (first math pilot = MathGraph migration), DEC-0008 (Main autonomy; no mandatory reviewer; owner audits).
2. `ARCHITECTURE-PLAN.md`: баннер о DEC-0006/7/8; Infrastructure First/H4 gate помечен как исторический/optional для trusted local track; математика не блокируется H4.
3. `GOAL-QUEUE.md`: старые EXP-003/EXP-004 и reviewer-пункты помечены superseded; добавлен G2.0 MathGraph migration; G3.8 исправлен (continuity не предрегистрирован); исправлены PR #126 и `lines.json`.
4. `audits/2026-12-24-agent-workbench-final-audit-brief-004.md`: исправить `lines.json`, PR #126 nuance, continuity prereg claim.
5. Начать P0 после этого: Audit Ledger v0 на этом разборе, Goal Queue, Decision Log, identity; затем Workbench.

## 7. Оставшиеся вопросы владельцу (не блокируют P0)

- Какой бюджет на платные модели для роли математика/литературы (Q6): free-only, малый месячный cap, local GPU? Сейчас не тратить.
- Нужен ли отдельный reviewer как роль для научных артефактов (не для гейтов Main) — или достаточно owner-аудитов? Владелец уже сказал: Main сам; внешний аудит.
- Нужно ли включать Kilo Code в registry сейчас как кандидата или сначала проверить его локальную версию/лицензию?
- Какой первый owner-audit cadence: после P0, после первого harness, или еженедельно? (Предложение: после P0 и после первого worker.)
