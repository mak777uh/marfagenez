# AUDIT-2026-12-24 — Agent-first среда marfagenez
## Независимый аудит активного контура, карта альтернатив, план преобразования

**ID:** EXT-AUDIT-AGENT-FIRST-001
**Аудитор:** внешний главный агент (Claude, сессия владельца 2026-12-24)
**Репозиторий:** github.com/mak777uh/marfagenez, ветка master, tree `5d8b306e…` (срез 2026-12-24)
**Тип:** read-only аудит + исследование альтернатив. Ничего не устанавливал, не запускал, не менял.
**Дисциплина:** всё, что не наблюдалось на машине владельца Windows 11 x64, остаётся UNKNOWN.
Тарифы/версии/звёзды — снимок на дату аудита; перед adoption перепроверять и пинить.

---

## 0. Что прочитано и что проверено

Прочитано в репо: `README.md`, `AGENTS.md` (10 296 B), `KERNEL.md`, `DECISIONS.md`,
`ADR/0001…0004`, `ARCHITECTURE-PLAN.md` (251 913 B), `spec/*` (≈250 KB, 22 файла),
`audits/2026-12-23-*` (≈173 KB, 6 файлов), `science/README.md`, листинги
`src/Marfagenez.{CodeIntelligence, Harness.Acp, Harness.Broker, Harness.Host,
Harness.McpGateway, Science.Core, WindowsIsolation.Probe}`, `tests/*`, `scripts/*`,
`harness/registry.json` (описание), контракт брокера §11.1–11.11 (статусы срезов).

Проверено в сети (первичные источники, 2026-12-24): Anthropic/OpenAI prompt caching docs,
MCP C# SDK (official, v1.0 GA март 2026), AGENTS.md / Agentic AI Foundation,
Codex Windows sandbox (mxc/elevated/unelevated) + открытые issues MXC,
leanblueprint / Pantograph / lean4checker / Lean4Lean / grind / Loogle / LeanFinder,
DGM / OpenEvolve / ShinkaEvolve / ADAS / GEPA / Trace / AT-AT,
Stryker.NET / Coyote(+InterleaveX) / Quint / Dafny→C# / jj / ast-grep,
JaCaMo/CArtAgO/Moise, Orleans virtual actors, MAF durable workflows + критика Diagrid,
τ-bench pass^k / Terminal-Bench 4.x, ACE / sleep-time compute / Zep / Collaborative Memory,
prefix/KV-cache reuse (vLLM/SGLang RadixAttention, CacheBlend, PromptCache, Mooncake).

**Не проверено (UNKNOWN):** реальное состояние Win11-хоста, пины из прошлого аудита
(CPython 3.14.11, PyTorch 2.16.0, Roslyn 5.13.0, PS 7.6 LTS) на сегодняшнюю дату,
установлен ли Lean/elan локально, фактический cache-hit у harness-провайдеров,
поведение MXC/AppContainer на конкретной машине владельца.

---

## 1. Резюме владельца (10 тезисов)

1. **Направление верное, и оно уже лучше, чем «свой терминал для агентов».**
   ADR-0002 (harness-first) — правильная инверсия: среда/состояние первичны, агент
   эфемерен. Не строить собственный терминал/agent loop. «Кабинет» = устойчивое
   состояние в ядре; «терминал» = native harness; «окошко» = MCP-поверхность ядра.
2. **Главная болезнь второй итерации переехала на мета-уровень.** В корне ≈0.7 МБ
   нормативной прозы (ARCHITECTURE-PLAN 252 KB + spec ≈250 KB + audits ≈173 KB +
   root md ≈40 KB) ≈ 180k токенов. Ни один агент не удержит это в контексте.
   «Координация кодом» пока выполнена лишь частично: брокер/журнал есть,
   но нормы всё ещё живут в прозе, а не в исполняемых контрактах.
3. **Инверсия приоритетов.** Первый день потрачен на мета-инфраструктуру
   (code-intelligence, isolation probes, registry), а математическая ось —
   центральная по замыслу владельца — в активном дереве отсутствует как
   исполняемый проект: нет `math/`/`lakefile`, Lean есть только в фикстуре
   `evals/.../Threshold.lean` и в архиве. T1–T7 не импортированы.
4. **Коротчайший путь к цели уже зарегистрирован в science/README:**
   «Derive and mechanically verify the sufficient recovery conditions for the
   model» (EXP-003, `CycleRecoveryBound.cs`). Это идеальная первая Lean-вертикаль:
   код ↔ теорема ↔ предрегистрация ↔ non-vacuity witness ↔ контрпримеры necessity.
5. **Брокер сильнее, чем кажется:** срезы v1–v7 (authorization, wire/response codec,
   idempotency, run authority, lifecycle audit, outbox + dispatch journal с
   OutcomeUnknown, evidence catalog, artifact quarantine) реализованы как
   trusted-kernel библиотека. Но публичные транзакционные API журнала и restart
   recovery по контракту §2 ещё не реализованы; live MCP-фасад брокера и привязка
   к реальному harness не подключены. Это и есть «недостающее окошко».
6. **Кэш-экономика контекста не реализована как механизм.** Есть cost-vector в
   контрактах, но нет: стабильного prefix-layout, byte-identical ContextBundle
   replay как гейта, телеметрии cache-hit, тарифного пина. При harness-first
   ядро управляет кэшем лишь косвенно — через стабильность boot/tool-схем.
7. **Code Intelligence: не строить свой call-graph для Python/Lean.** Roslyn-ядро
   для C# оставить; для Python/TS брать SCIP-импортёры, для Lean — doc-gen4/LSP;
   структурный поиск/codemod — ast-grep. Полный impact/trace-engine отложить.
8. **Windows-изоляция: harness-native sandbox ≠ граница.** У Codex MXC документированы
   fallback на AppContainer без workspace ACL (issue #64276), network-allow defaults,
   утечки named-objects. H4 обязан физически тестировать deny, а не верить UI.
9. **Ось E (самоулучшение) — уникальная научная ниша, но проектировать сейчас,
   включать позже.** DGM-архив + эмпирические гейты + Lean-инварианты +
   planted-defect recall=1.0 + owner-push = «proof-carrying self-modification».
   Это ровно стык L1–L4 и формального ядра, которого нет у Sakana/DeepMind.
10. **Ничего не переписывать с нуля.** Платформа (.NET 10 / SQLite+CAS / uv /
    Lean / Windows-only) подтверждается независимыми данными. Менять нужно
    приоритеты, форму норм (проза→контракты) и достроить 4 вертикали:
    boot/context, journal-recovery, Lean, H1/H4 bake-off.

**Общий вердикт:** архитектуру **оставить**; проза-контур **объединить/компилировать**;
математическую вертикаль **поднять в приоритете**; broker/journal **достроить**;
code-intelligence **сузить**; UI/фреймворки/вектор-БД **отложить/отклонить**.

---

## 2. Сверка замысла владельца с реальностью репозитория

| Замысел владельца (голосовое ТЗ) | Что в репо сейчас | Разрыв / что сделать |
|---|---|---|
| «Кабинеты с терминалами для каждой роли» | ADR-0002: агенты в native harnesses; ядро = control plane | Кабинет = role-card + task-journal + grants + mailbox в ядре. Терминал = harness. Не строить свой терминал. |
| «Окошко, где видно всё: как/где работать, как слать сообщения соседям» | `code mcp` read-only реализован; broker MCP-фасад и `task.describe` live — нет; mailbox/handoff в спеке отсутствует | Добавить `kernel.boot` MCP-tool: task+role+map-digest+mailbox за 1 вызов. Handoff = typed outbox, не чат. |
| «Новый агент моментально ориентируется» | AGENTS.md 10 KB + 0.7 МБ прозы; ContextBundle не реализован | Boot ≤ ~1.5 KB + JIT через MCP; детерминированный ContextBundle; cold-start benchmark. |
| «Координация кодом, а не текстовыми файликами» | Брокер/журнал есть; нормы в прозе; FSM-таблицы/схемы частично в коде | Spec→executable: JSON Schema + FSM + gates-as-code + Quint для протокола; проза = генерируемая проекция. |
| «Меняется координация — меняется код, ничего не забывается» | DECISIONS/ADR фиксируют решения, но drift schema↔code не гейтится | Drift-gate в `run.ps1 verify`; append-only delta-playbooks (ACE) вместо перезаписи инструкций. |
| «Экономика контекста: попадание в кэш = почти бесплатно» | Нет prefix-layout закона, нет cache telemetry, нет тарифного пина | Stable prefix + volatile suffix via tools; replay 10/10; cache-hit метрика в bake-off. |
| «Карта кода моментально доступна главному» | Own Code Intelligence: Roslyn C# + SQLite + read-only MCP | Оставить; добавить map-digest (~500 токенов) в boot; Python/Lean через SCIP/doc-gen4, не свой парсер. |
| «Математика — тело слона, переносимое на любые миры» | Lean-проекта в активном корне нет; T1–T7 в архиве | `math/` + leanblueprint + Pantograph + lean4checker; первая теорема = EXP-003 bound. |
| «Система сама двигает к цели кодом» | FSM/leases/outbox есть; авто-планировщика нет | Не нужен «авто-агент»: нужен kernel-scheduler над task-board + gates; эволюция E позже. |

---

## 3. Поэлементный аудит

Формат: **факт → вердикт → альтернативы (A/B существующие + C из первых принципов)
→ цена/риск/MVP/метрика/гейт**. Вердикты: оставить / объединить / изменить /
отложить / отклонить.

### E1. Платформа: Windows 11 x64, .NET 10 LTS, PS7, CPython 3.14, Lean, SQLite+CAS
**Факт:** DEC-0001, ADR-0001; CI windows-2025 (Server, не Win11 — репо это честно flags).
**Вердикт: ОСТАВИТЬ.** Независимые данные подтверждают: .NET даёт лучший Windows
process/security boundary (Job Objects, AppContainer, ACL, handle-relative),
типизированные контракты, LTS до 2028. Python-first orchestration не выигрывает.
**Альтернативы:** A) Rust+tokio — быстрее, но дороже в correctness-итерациях и
Windows-API обвязке; B) Python-first (Prefect/Dagster/Burr) — быстрее старт,
но хуже boundary и typed contracts; C) *из первых принципов*: ядро = единственный
FSM-сериализатор над SQLite, язык вторичен — выбрать тот, где дешевле доказать
инварианты (C# + Dafny-острова, см. E12).
**Цена/риск:** 0 / низкий. **MVP:** перепинить точные patch-версии (PoC-0 прошлого аудита).
**Метрика:** host-manifest полон, UNKNOWN=0 по пинам. **Гейт:** `run.ps1 doctor` + pin-record.

### E2. Проза-контур (ARCHITECTURE-PLAN 252 KB, spec ≈250 KB, audits ≈173 KB, AGENTS.md 10 KB)
**Факт:** ≈0.7 МБ нормативного markdown ≈ 180k токенов. Это воспроизводит болезнь
marfagenez1 («инструкции забивают контекст и забываются») на уровне самой системы.
**Вердикт: ОБЪЕДИНИТЬ / ИЗМЕНИТЬ форму.** Не удалять смысл — скомпилировать.
**Альтернативы:**
A) **Schema-first + FSM-as-data + gates-as-code** (индустриальная практика):
   JSON Schema (уже есть в `harness/broker/*.schema.json`) + таблицы переходов +
   исполняемые гейты; проза генерируется. Цена ~2–3 дня; риск drift; MVP: один
   контракт (task-journal) как single source; метрика spec_drift=0; гейт в verify.
B) **Quint / TLA+** для протокола брокера/журнала/outbox: исполняемая спецификация,
   model checking, симулятор; транслируется в TLA+/Apalache. Цена ~1–2 дня на
   протокол; риск — ещё один язык; MVP: spec `BrokerRunLifecycle` + `OutboxDispatch`
   с инвариантами «no double-commit», «OutcomeUnknown never auto-retry»;
   метрика: 0 counterexamples на frozen bounds; гейт: `quint verify` в CI.
C) *Из первых принципов:* **«компилятор спецификаций»**: единственный машинный
   источник (schemas+FSM+gates) → генерируемые проекции (AGENTS-boot, role-cards,
   docs, code-map). Любое изменение координации = commit в контракт, а не в прозу.
   Prose становится read-only projection. Метрика: boot_tokens ≤ 1500;
   ни один агент не читает >N KB нормативки за задачу.
**Рекомендация:** A+C для норм, B для протокола. AGENTS.md сжать до boot-указателя
(«вызови `kernel.boot(role)`; дальше JIT»), остальное — в MCP resources.
**Это главный рычаг против забывания инструкций.**

### E3. Harness-first + ACP-адаптеры (ADR-0002, DEC-0003)
**Факт:** агенты в Codex/DSH/Antigravity/Goose/OpenCode; ACP v1 транспорт-прототип
(mock-tested), Job Object post-start (окно до assignment), H0 discovery есть,
H1 bake-off и реальные подключения — pending.
**Вердикт: ОСТАВИТЬ.** Это правильнее, чем свой loop или MAF/LangGraph сейчас.
**Альтернативы:** A) Codex SDK/app-server + DSH Cordis plugin (vendor-native, богаче
события); B) Microsoft Agent Framework durable agents/workflows — **отложить до P9**
(GA, .NET, MIT, но вторая модель оркестрации; критика Diagrid 2026 подтверждает,
что «durable» у фреймворков часто не про ваш failure-model); C) *из первых принципов:*
harness = сменный проектор, кабинет = grain (Orleans virtual-actor паттерн как
концептуальный донор, не runtime). Контракт адаптера = 8 шагов (Inspect…Close),
observability-level explicit (full/hooked/partial/final-only) — уже в correction-audit.
**Цена/риск:** H1 ~2–3 дня; риск — vendor drift. **MVP:** один реальный harness на
disposable workspace + frozen W7. **Метрика:** pass^k (τ-bench) ≥ порога, cost,
provenance coverage. **Гейт:** H0–H4 до unattended.

### E4. Брокер + журнал задач (Harness.Broker v1–v7, TaskJournal schema v1)
**Факт:** реализованы authorization/codec/idempotency/run-authority/lifecycle-audit/
outbox+dispatch-journal/evidence-catalog/artifact-quarantine как trusted-kernel
библиотека. По контракту §2: публичные транзакционные mutation API, full verifier,
restart recovery, quota reservation, atomic journal↔audit binding — **не реализованы**.
В листинге есть `BrokerTaskJournalWriter.cs`, `BrokerTaskRecovery.cs` — статус
неясен (UNKNOWN; уточнить у агента: это заготовки или рабочий слой).
**Вердикт: ДОСТРОИТЬ (изменить приоритет).** Это ядро «координации кодом».
**Альтернативы:** A) собственный FSM+SQLite single-writer (текущий путь, правильный);
B) Elsa 3 / Durable Task — только если появятся сложные timer/human-approval workflows
(отложить); C) *из первых принципов:* журнал = event-sourced «химический раствор»
(CHAM): задачи/артефакты = молекулы, гейты = правила реакций, single-writer =
точка сериализации; инварианты (confluence, no-dup, recovery-classification)
доказуемы в Lean/Quint. Mailbox/handoff = typed outbox-сообщения + file-claims
(уже в схеме), **не чат и не hidden prompts**.
**Цена/риск:** ~2–4 дня; риск cross-resource recovery. **MVP:** PoC-1 прошлого аудита
(failpoints на каждом переходе staging→flush→hash→rename→commit→complete; kill/reboot).
**Метрика:** 0 missing blobs, 0 double commits, every interrupted task classified.
**Гейт:** recovery-suite + Hypothesis stateful + Quint spec в `run.ps1 verify`.
**Добавить:** `kernel.boot` read-only MCP (task.describe + role-card + map-digest +
mailbox-summary) — это и есть «окошко» владельца.

### E5. Code Intelligence (own engine, Roslyn 5.13, SQLite, read-only CLI/MCP)
**Факт:** C# declarations/calls/references реализованы; synthetic compilation без
MSBuild/NuGet/source-generators → cross-project edges = UNKNOWN; freshness
NOT_RECHECKED; Python/Lean/PS адаптеров и impact/trace нет; SCIP importer нет.
**Вердикт: ОСТАВИТЬ ядро, СУЗИТЬ амбиции, ОБЪЕДИНИТЬ с донорами.**
**Альтернативы:**
A) **Roslyn MSBuildWorkspace / design-time build** для точных C#-edges (вместо
   synthetic compilation) + **SCIP-импортёры** для Python (`scip-python` на pyright)
   и TS (`scip-typescript`) + **ast-grep** для структурного поиска/codemod.
   Цена ~2–3 дня; риск — MSBuild evaluation на Win11; MVP: один .csproj с точными
   cross-project edges; метрика: UNKNOWN-edge rate ↓, recall на planted mutation=1.0.
B) Serena/CBM как live — **отклонить** (ADR-0004: только disposable comparators).
  aider repo-map (tree-sitter+PageRank) — донор алгоритма map-digest, не runtime.
C) *Из первых принципов:* code-map = CAS-bound проекция с UNKNOWN-edges и
   freshness-гейтом; в boot отдавать **map-digest ~500 токенов** (модули+entrypoints+
   ключевые рёбра), а не полный граф; «open exact source before claim» — гейт.
   Lean-навигация через doc-gen4/LSP, **не через свой парсер**.
**Гейт:** `verify-code-intelligence-*` + fixture mutations (уже есть) + SCIP smoke.
**Не делать:** полный call-graph Python/Lean, impact/trace engine сейчас.

### E6. SQLite + CAS + JSONL (source of truth)
**Факт:** прошлый аудит правильно зафиксировал: SQLite authoritative, CAS immutable
bytes, JSONL = derived export (не dual-write). Протокол публикации staging→rename→
DB-commit описан, recovery PoC-1 зарегистрирован.
**Вердикт: ОСТАВИТЬ, УСИЛИТЬ.**
**Альтернативы/усиления:** A) **STRICT tables** (пины-как-закон на уровне схемы),
WAL, **session extension / changesets** для аудит-дельт, backup API, `sqldiff`;
B) DuckDB — только аналитические проекции (отложить); LiteDB/RocksDB — отклонить;
C) *из первых принципов:* «один писатель = сериализатор всей системы»; любые
кросс-ресурсные эффекты через outbox + dispatch-journal с OutcomeUnknown (уже есть).
**Метрика:** recovery-suite 0 потерь; backup restore byte-identical.
**Гейт:** PoC-1 failpoints + STRICT + session-audit в verify.
**Не делать:** сетевые/облачные authoritative roots, OneDrive, rsync/POSIX.

### E7. Context Compiler + кэш-экономика (главный запрос владельца)
**Факт:** в контрактах есть cost-vector и ContextBundle-идея, но нет реализации
детерминированного компилятора, prefix-layout закона, cache-telemetry, тарифного пина.
**Вердикт: ПОСТРОИТЬ СЕЙЧАС (изменить приоритет).**
**Механика провайдеров (снимок 2026-12-24, перепроверить при пине):**
- Anthropic: cache read ≈0.1× input; write 1.25× (TTL 5m) / 2× (TTL 1h);
  breakpoints ≤4; мин. префикс 1024/2048 токенов; порядок tools/system критичен.
- OpenAI: автоматический prefix-cache, скидка до ~90–95%; `prompt_cache_key`
  повышает hit-consistency; retention ~30 min (Azure extended до 24h).
- DeepSeek: automatic disk cache ≈0.1× — плюс DSH-харнесса.
- Исследования (принципы, не API): vLLM/SGLang RadixAttention, PromptCache,
  CacheBlend, Mooncake — «один изменённый токен в префиксе инвалидирует всё ниже».
**Закон layout (C, из первых принципов):**
`[kernel-law / system][role-card][tool-schemas][code-map-digest][task-contract]`
= **стабильный префикс** (байт-в-байт между ротациями агента);
волатильное состояние (journal, mailbox, evidence) — **только через MCP-tools**,
не инжектится в prompt. Любое изменение префикса = version bump + ADR + гейт.
При harness-first ядро не управляет циклом harness, но управляет стабильностью
boot-файлов, tool-схем и ContextBundle → косвенно держит кэш тёплым.
**Альтернативы:** A) Anthropic/OpenAI native caching + стабильные схемы (рекоменд.);
B) Letta sleep-time / night-consolidation дешёвой моделью в idle (паттерн-донор,
отложить реализацию); C) ContextBundle-компилятор с byte-replay + cache-partition law.
**Цена/риск:** ~1–2 дня; риск — harness сам меняет префикс (измерять, не предполагать).
**MVP:** PoC-3 прошлого аудита (10× cold start → byte-identical) + cache-hit telemetry.
**Метрики:** replay_byte_identical=10/10; cache_hit_rate ≥ 0.8 на role-boot;
cost_per_verified_claim; boot_tokens ≤ 1500.
**Гейт:** prefix-stability test + replay + tariff-pin в `run.ps1 verify`.

### E8. Память / claims / научный граф
**Факт:** опыт marfagenez1 (claims.jsonl → генерируемый nodes.jsonl) переносится как
опыт; в активном корне claims-слоя ещё нет.
**Вердикт: ОБЪЕДИНИТЬ опыт + построить минимально.**
**Альтернативы:** A) **Zep/Graphiti bi-temporal** как донор схемы (valid_at/
invalid_at + ingestion time), runtime Neo4j — **отклонить**; B) Mem0 / Letta
memory-blocks — паттерн-доноры, runtime отложить; C) *из первых принципов:*
claims в SQLite (typed relations + recursive CTE + FTS5), evidence-locators в CAS,
статусы PASS/FAIL/UNKNOWN/VOID/NOT_APPLICABLE не повышаются импортом;
**ACE delta-playbooks**: инструкции роли = append-only дельты + периодический
dedup, **никогда не перезаписывать целиком** (анти context-collapse).
**Метрика:** cold-start reconstruction byte-identical; 0 silent status upgrades.
**Гейт:** theory-void / firewall / import-status в verify.
**Не делать:** vector/graph DB на старте (нет измеренного retrieval bottleneck).

### E9. Математический контур (Lean 4 + mathlib) — **отсутствует в активном дереве**
**Факт:** нет `math/`/`lakefile`; Lean только в фикстуре и архиве; T1–T7 не импортированы;
science/README next-step №2 прямо требует «mechanically verify recovery conditions».
**Вердикт: ПОСТРОИТЬ ПЕРВЫМ (поднять приоритет).** Это «тело слона» владельца.
**Альтернативы:**
A) **leanblueprint** (Patrick Massot; PFR-проект; dependency graph LaTeX↔Lean;
   есть работы 2026 «Automating Blueprint Generation for Humans and AI», KnowTeX)
   + **Pantograph/PyPantograph** (machine-to-machine proof interaction, leanprover
   mirror) + **lean4checker / Lean4Lean / comparator** (независимый kernel replay)
   + **grind** (SMT-inspired automation, CADE 2026) + **Loogle/LeanSearch/LeanFinder**
   (premise retrieval) + **doc-gen4**. LeanDojo — Linux-centric, отклонить для Win11.
B) Rocq/Coq — не миграция; Z3/cvc5/SymPy — complementary, не замена.
C) *Из первых принципов:* «математическое тело = типизированный граф зависимостей
   claim ↔ theorem ↔ experiment с assumptions и non-vacuity witnesses; blueprint =
   code-map математики». Переносимость на «любые миры» = переносимость этого графа
   и инвариантов, а не прозы.
**Первая задача (рекоменд.):** теорема достаточного условия восстановления EXP-003
(`CycleRecoveryBound.cs`) в Lean + non-vacuity witness + поиск контрпримеров
necessity + `#print axioms` / запрет `native_decide` для критических теорем +
lean4checker replay. Это сразу связывает код↔математику↔предрегистрацию.
**Цена/риск:** ~2–5 дней; риск — mathlib cache/compile на Win11 (PoC-2 прошлого аудита).
**Метрика:** time_to_first_checked_theorem; replay repeatable; 0 sorry в критическом.
**Гейт:** pinned Lean replay (не LSP/graph) + axiom audit + non-vacuity в verify.
**Импорт T1–T7:** read-only, без повышения статуса, с provenance.

### E10. Научные workers (CPython 3.14 + uv) и эксперименты
**Факт:** Science.Core: RegenerativeCycleModel, CycleRecoveryBound, MaterialBalanceModel;
EXP-001/003/004 предрегистрированы; EXP-003 = 26 244-case grid; deterministic tests
с config SHA-256. Практический трек («coding agent сохраняет непрерывность при
инjected failures и context loss») зарегистрирован, **не реализован**.
**Вердикт: ОСТАВИТЬ, достроить практический трек.**
**Альтернативы:** A) uv + раздельные lockfiles (core/PDF/GPU), GIL baseline;
B) pixi — если понадобится conda-native (отложить); free-threaded 3.14t — отложить;
C) *из первых принципов:* worker = чистая функция CAS→CAS, seeds+protocol-hash,
никакого скрытого состояния. **Cold-start boot benchmark = и есть зарегистрированный
практический трек** — реализовать его как W7/W10, не как отдельный «UI-тест».
**Метрика:** replay exact; cold_start_recovery_rate; 0 simulation-only success.
**Гейт:** theory-gated, preregistration hash, controls/sham/holdout.

### E11. Eval / planted defects / надёжность
**Факт:** frozen fixtures + mutations есть (evals/code-intelligence); Hypothesis/
property заявлены; sealed holdout зарегистрирован.
**Вердикт: ОСТАВИТЬ, ИНДУСТРИАЛИЗИРОВАТЬ.**
**Альтернативы:** A) **Stryker.NET** (mutation testing для C# = промышленный
planted-defect), **Hypothesis RuleBasedStateMachine** для FSM журнала,
**CsCheck/FsCheck**; B) **Coyote** (systematic concurrency; maintenance замедлился —
есть community fork **InterleaveX**) / **Inspect AI** (Windows smoke сначала) /
promptfoo (red-team injection); C) *из первых принципов:* planted-defect recall=1.0
= «parity-check всей системы»; **pass^k** (τ-bench) для harness bake-off;
**Terminal-Bench 4.x** как внешний ориентир (не инфраструктура — Docker/Linux).
**Метрика:** planted_defect_recall=1.0; denied_write_recall=1.0; pass^k ≥ порога.
**Гейт:** mutation suite + negative controls + benign FP controls в verify.

### E12. Формальная верификация самого ядра (мост к herness/nomos)
**Факт:** инварианты ядра пока в прозе/тестах; Lean используется для науки, не для ядра.
**Вердикт: ДОБАВИТЬ точечно (изменить).**
**Альтернативы:** A) **Quint/TLA+** для протокола (быстро, model checking);
B) **Dafny → C#** (официальная интеграция dafny.org/integration-cs): верифицированные
острова ядра (FSM переходов, outbox no-dup, CAS-publication) компилируются в .NET;
C) *из первых принципов:* Lean-инварианты координации (confluence, recovery-safety)
как «переносимое тело»; **Cedar** (policy language с Lean-формализацией в cedar-spec)
— мост к herness/nomos/Rules-as-Code (проверить актуальность .NET-биндингов).
**Цена/риск:** Dafny-остров ~1–2 дня; риск — два формальных стека.
**MVP:** один верифицированный FSM-переход + outbox no-double-commit.
**Гейт:** `dafny verify` / `quint verify` в CI; Lean replay для научных теорем отдельно.

### E13. Windows-изоляция
**Факт:** Job Object post-start (окно до assignment), AppContainer probes,
WindowsIsolation.Probe, handle-relative design; H4 pending.
**Вердикт: ОСТАВИТЬ направление, УСИЛИТЬ проверку.**
**Альтернативы:** A) **Codex MXC** (Microsoft Execution Containers; recommended на
совместимых Win11) — но документированы fallback→AppContainer без ACL (#64276),
network-allow defaults, named-object leaks → **H4 физически тестировать deny**;
B) **AppContainer/LPAC** для parser + separate worker identity + NTFS ACL + WFP
fallback; Windows Sandbox — тяжело/не автоматизируется, отложить; C) *из первых
принципов:* «capability broker + OS deny + audit» тройка; planted-escape recall=1.0;
**CREATE_SUSPENDED → assign Job → resume** закрыть pre-assignment окно.
**Метрика:** каждый denied-action физически denied + audited; positive control.
**Гейт:** H4 на реальной Win11 edition до unattended.

### E14. Наблюдаемость / UI / рабочие копии
**Факт:** ILogger+ActivitySource рекомендованы прошлым аудитом; UI «не строить сейчас».
**Вердикт: ОСТАВИТЬ минимальное; проекции позже.**
**Альтернативы:** A) **.NET Aspire dashboard** (локальный OTel) / **Datasette**
(read-only проекция SQLite) / Spectre.Console TUI — позже по нужде; B) Serilog/OTel
collector — отложить; C) *из первых принципов:* любой UI = генерируемая проекция
из SQLite/CAS, не authoritative (рамка NEXUS владельца: мир состояний первичен,
экран — проекция). **jj (Jujutsu)** colocated + operation log + working-copy-as-commit
как страховка от «агент поменял файл и ушло вдаль»: каждый edit авто-снапшотится,
`jj undo` любой операции; push-gate владельца сохраняется. ast-grep rules +
ArchUnitNET / import-linter = исполняемые архитектурные нормы.
**Цена/риск:** jj pilot ~0.5 дня; риск — новая VCS-модель. **Гейт:** op-log recovery test.

---

## 4. Agent-first из первых принципов («за пределы человеческих знаний»)

Человеческие знания до агентов дали нам powerful substrate, но почти никто не
формализует **координационный субстрат для сменных, забывающих, ошибающихся агентов**.
Вот что уже есть и что из этого собирается нового:

**Известное (доноры):**
- **JaCaMo / CArtAgO / Moise** (MAOP): среда = артефакты, организация = роли/нормы,
  агенты采纳 роли через organizational artifacts (GroupBoard). Это ближайший
  исторический аналог «кабинетов». Но там агенты — BDI-программы, не LLM-харнессы.
- **Stigmergy** (Grassé) / **Linda tuple spaces** / **CHAM** (Berry–Boudol):
  координация через среду, а не через сообщения-инструкции.
- **Orleans virtual actors**: grain всегда адресуем, активация/деактивация прозрачна
  — паттерн «кабинет персистентен, агент эфемерен».
- **Ashby law of requisite variety**: разнообразие харнесса должно поглощать
  разнообразие агентов (ротация, забывание, ошибки). Отсюда — gates-as-code.
- **SWE-agent ACI**: интерфейс для агента проектируется отдельно от человеческого GUI.
- **DGM / Gödel machine (Schmidhuber)**: самоулучшение через архив + эмпирику vs
  proof-gated rewrite. **GEPA / ACE / Trace / AT-AT**: инструкции/инструменты как
  оптимизируемые артефакты, а не неприкасаемая проза.

**Новое (наша сборка, которой нет в готовом виде):**
1. **Координация как доказуемая реакция.** SQLite = «раствор», задачи/claims/артефакты
   = молекулы, гейты = правила реакций, single-writer = сериализатор. Инварианты
   (no-dup, recovery-safety, confluence) доказываются в Lean/Quint. Это и есть
   «математическое тело», переносимое на любые миры — не проза, а граф инвариантов.
2. **Proof-carrying self-modification (ось E).** DGM-архив + эмпирические гейты
   (planted-defect recall=1.0, held-out transfer, rollback) + **Lean-сохранение
   инвариантов** + owner-push. Никто из Sakana/DeepMind не связывает эмпирическое
   самоулучшение с формальным ядром. Это стык L1–L4 и herness/nomos.
3. **Контекст как кэш с законом разбиения.** Stable prefix + volatile suffix via
   tools; byte-replay как гейт; cache-hit как метрика bake-off. Формализуемо как
   задача оптимального разбиения (минимизация ожидаемой token-cost при exchangeability).
4. **Инструкции как компилируемый артефакт.** ACE delta-playbooks (анти collapse) +
   GEPA-компиляция под метрику + spec-compiler (проза = проекция). Забывание
   инструкций лечится не «лучшей памятью агента», а тем, что инструкция больше
   не живёт в контексте — она живёт в коде/схеме и подгружается JIT.
5. **L1–L4 как инварианты, а не метафоры.** L1 поддержание = maintenance of
   viability-invariants (Ashby homeostat / Aubin viability kernels); L2 воспроизводство
   = cold-start replay из наследуемого описания; L3 эволюция = архив + отбор;
   L4 открытая эволюция = порождение новых гейтов/теорем. Это переводит «слона»
   в проверяемую математику, а не в зелёные гейты ради гейтов.

**Практический вывод:** не строить «ещё один agent framework». Строить
**доказуемый координационный субстрат + сменные harness-проекторы + компилируемые
нормы + математическое тело**. Это и есть agent-first среда из первых принципов.

---

## 5. План преобразования (приоритеты, команды агентам, метрики, гейты)

> Оценка времени — грубая, для одного оператора + команда агентов на Win11/32GB/3070.
> Каждый шаг заканчивается артефактом и гейтом в `pwsh ./run.ps1 verify`.
> Пуш в GitHub — только по явному «отправляй» владельца.

| Шаг | Артефакт | Команда агенту | Метрика приёмки | Гейт | Цена |
|---|---|---|---|---|---|
| **P0'** Re-pin + host | `environment-manifest.json` обновлён, pin-record, tariff-pin | «Снять точные patch .NET/PS/CPython/Lean/SQLite/Roslyn, диск/RAM/VRAM/driver; перепроверить тарифы кэша; UNKNOWN→наблюдение» | 0 UNKNOWN по пинам | `doctor` + pin gate | 2–4 ч |
| **P1'** Boot-окошко | `kernel.boot` MCP read-only; AGENTS.md ≤1.5 KB; ContextBundle v0 | «Достроить broker MCP-фасад: task.describe+role-card+map-digest+mailbox; детерминированный bundle; volatile только через tools» | replay 10/10 byte-identical; boot_tokens≤1500; cache_hit≥0.8 | prefix-stability + replay в verify | 1–2 д |
| **P2'** Journal/recovery | Транзакционные mutation API + restart recovery + failpoints | «Реализовать §2 контракта; failpoint на каждом переходе; kill/reboot; Hypothesis stateful; Quint spec протокола» | 0 missing blobs, 0 double-commit; every interrupted classified | recovery-suite + quint verify | 2–4 д |
| **P3'** Lean-вертикаль | `math/` lakefile + blueprint; теорема EXP-003 bound | «Поднять pinned Lean/mathlib; leanblueprint; Pantograph worker; теорема достаточного условия CycleRecoveryBound + non-vacuity + контрпримеры necessity; lean4checker replay; #print axioms» | time_to_first_checked_theorem; 0 sorry в критическом; replay repeatable | Lean replay + axiom audit + non-vacuity | 2–5 д |
| **P4'** H1/H4 bake-off | Codex vs DSH vs Goose на frozen W7 + cold-start benchmark | «Одинаковые задачи/workspace; pass^k, cost, provenance, cache-hit; H4: MXC/AppContainer physical deny (ACL/network/child/secrets/archive/holdout)» | pass^k≥порог; denied_write_recall=1.0; planted-escape recall=1.0 | H0–H4 до unattended | 2–3 д |
| **P5'** Code-map сузить | map-digest в boot; ast-grep norms; SCIP-python pilot | «Roslyn MSBuildWorkspace для точных C# edges; SCIP importer Python; ast-grep правила как исполняемые нормы; ArchUnitNET/import-linter; impact/trace отложить» | UNKNOWN-edge↓; mutation recall=1.0; spec_drift=0 | code-intel fixtures + arch gates | 1–2 д |
| **P6'** Ось E дизайн + микро-pilot | E-design doc; OpenEvolve/ShinkaEvolve на EXP-003 | «Спроектировать proof-carrying self-modification (DGM archive + Lean invariants + planted-defect + owner gate); микро-pilot: эволюция sufficient-bound / сжатие / OCR с измеримой пользой; GEPA/ACE playbook-compiler дизайн» | measurable delta≥0; held-out transfer; rollback ok | E preregistration + sealed eval | 2–3 д |

**Порядок критичен:** P3' (математика) можно параллелить с P2', но **не откладывать
после P5'**. Первая проверенная теорема важнее полного call-graph.

**Что НЕ делать (отклонить/отложить):** свой терминал/GUI/agent loop; LangGraph/
Temporal/MAF/Ray/Prefect сейчас; vector/graph DB; LiteLLM proxy; Linux/WSL bridges;
полный call-graph Python/Lean; persistent local LLM daemon; CRDT; A2A/ANP сейчас;
Mem0/Zep runtime; обязательный OTel collector; Mesa как общий мир-симулятор.

---

## 6. Пул вопросов владельцу (по 3 варианта: A/B существующие + C из первых принципов)

> Формат: цена / риск / MVP / метрика / интеграция в preflight-gate. Рекомендация ★.

**Q1. Boot-поверхность для нового агента**
- A) AGENTS.md-стандарт + MCP resources (agents.md, 60k+ проектов, Agentic AI Foundation). ~0.5 д; риск — разбухание; MVP boot≤1.5KB; метрика boot_tokens; gate prefix-stability.
- B) Agent Skills / progressive disclosure (agentskills.io). ~1 д; риск — vendor-specific; MVP skill на роль; метрика JIT-вызовов; gate schema.
- C) ★ ContextBundle-компилятор с cache-partition law + byte-replay. ~1–2 д; риск — harness меняет префикс; MVP PoC-3; метрика replay 10/10 + cache_hit; gate в verify.
**Рекомендация: A+C.**

**Q2. Форма норм (проза→код)**
- A) ★ Schema-first + FSM-as-data + gates-as-code. ~2–3 д; риск drift; MVP один контракт single-source; метрика spec_drift=0; gate verify.
- B) ★ Quint/TLA+ для протокола брокера/outbox. ~1–2 д; риск новый язык; MVP no-dup/OutcomeUnknown инварианты; метрика 0 counterexamples; gate quint verify.
- C) Spec-compiler: машинный источник → генерируемая проза. ~2 д; риск — генератор сам станет прозой; MVP task-journal docs; метрика prose=projection; gate drift.
**Рекомендация: A+B+C (C как цель, A+B сейчас).**

**Q3. Первая математическая задача**
- A) ★ Теорема EXP-003 sufficient bound (зарегистрированный next-step). ~2–5 д; риск mathlib cache; MVP theorem+non-vacuity+replay; метрика time_to_first_checked_theorem; gate Lean replay.
- B) Импорт T1–T7 read-only + blueprint. ~1–2 д; риск статус-upgrade; MVP provenance; метрика 0 upgrades; gate import-status.
- C) Математическое тело = typed graph claim↔theorem↔experiment + blueprint-generated. ~3 д; риск over-engineering; MVP один узел; метрика graph integrity; gate non-vacuity.
**Рекомендация: A сейчас, B параллельно, C как форма.**

**Q4. Mailbox / handoff между ролями**
- A) ★ Broker outbox typed messages + file-claims (расширить существующее). ~1–2 д; риск no-dup; MVP child-task+evidence.grant; метрика denied_cross_task=1.0; gate broker conformance.
- B) A2A-style task/artifact handoff. ~2 д; риск protocol sprawl; MVP typed bundle; метрика provenance coverage; gate H5.
- C) ★ Стигмергический task-board (SQLite=среда, гейты=реакции). ~2 д; риск — новая семантика; MVP board+claims; метрика recovery-classification; gate Quint.
**Рекомендация: A реализует C; B отложить.**

**Q5. Объём code-map**
- A) ★ Roslyn C# + ast-grep + SCIP importers (Python/TS) + doc-gen4/LSP для Lean. ~2–3 д; риск MSBuild eval; MVP точные cross-project edges; метрика UNKNOWN↓; gate fixtures.
- B) Serena/CBM live — отклонить (ADR-0004 comparator only).
- C) ★ PageRank map-digest ~500 токенов, CAS-bound, UNKNOWN-edges. ~1 д; риск stale; MVP digest в boot; метрика open-source-before-claim; gate freshness.
**Рекомендация: A+C; impact/trace отложить.**

**Q6. Изоляция**
- A) ★ Codex MXC + H4 physical tests (учесть fallback/network issues). ~1–2 д; риск vendor; MVP deny-suite; метрика planted-escape recall=1.0; gate H4.
- B) ★ AppContainer parser + separate identity ACL/WFP fallback. ~2 д; риск wheels compatibility; MVP parser deny; метрика denied+audited; gate security PoC.
- C) Capability broker + OS deny + audit тройка; CREATE_SUSPENDED→Job→resume. ~1 д; риск окно; MVP process-tree test; метрика 0 escape; gate lifecycle.
**Рекомендация: A для Codex-задач + B для parser + C как гейт.**

**Q7. Ось E (самоулучшение)**
- A) DGM-archive + эмпирические гейты (реализацию отложить). дизайн ~1 д.
- B) ★ OpenEvolve/ShinkaEvolve на измеримой работе сейчас (EXP-003 bound / сжатие / OCR). ~2–3 д; риск Goodhart; MVP micro-pilot; метрика measurable delta≥0 + held-out; gate sealed eval.
- C) ★ Proof-carrying self-modification (Lean invariants + planted-defect + owner push). дизайн ~1–2 д; риск — два стека; MVP один invariant-preserving diff; метрика rollback ok; gate E preregistration.
**Рекомендация: B микро сейчас + C дизайн; A как форма архива.**

**Q8. Страховка рабочих копий**
- A) ★ git worktrees per task (текущий план). ~0.5 д; риск — агент теряет изменения; MVP worktree+diff; метрика uncommitted recovery; gate workspace boundary.
- B) jj colocated + op log + undo. ~0.5 д pilot; риск новая VCS; MVP auto-snapshot; метрика 0 lost edits; gate op-log recovery.
- C) CAS-snapshot каждого agent-edit + auto-quarantine on gate fail. ~1 д; риск overhead; MVP snapshot+quarantine; метрика recovery; gate CAS publication.
**Рекомендация: A сейчас + B pilot; C как расширение CAS.**

---

## 7. Карта альтернатив (сводно, с источником)

| Слой | Оставить/взять | Донор/альтернатива | Отклонить/отложить | Источник |
|---|---|---|---|---|
| Kernel | .NET 10 own FSM | Dafny→C# острова; Quint spec | Python-first, Rust-ядро | dafny.org/integration-cs; quint.sh |
| Workflow | own SQLite FSM | Elsa3/Durable Task (P9) | Temporal/Prefect/Ray/LangGraph | devblogs MAF durable; Diagrid critique |
| Agent runtime | native harnesses + ACP | Codex SDK/app-server; DSH Cordis | MAF/LangGraph/CrewAI сейчас; свой loop | ADR-0002; github microsoft/agent-framework |
| MCP | official C# SDK v1.0 | code-execution-with-MCP (tools-as-code) | свой wire-протокол | github modelcontextprotocol/csharp-sdk; anthropic.com/research/code-execution-with-mcp |
| Boot | AGENTS.md + kernel.boot | Agent Skills | 10KB boot + 0.7MB прозы | agents.md; openai.com Agentic AI Foundation |
| Context/cache | stable prefix + JIT tools | Anthropic/OpenAI/DeepSeek caching; Letta sleep-time | инжект volatile в prompt | platform.claude.com prompt-caching; developers.openai.com prompt-caching; arXiv 2504.13171 |
| Memory/claims | SQLite typed + FTS5 + CAS | Zep bi-temporal схема; ACE deltas; Collaborative Memory | Neo4j/Graphiti runtime; Mem0 runtime; vector DB | arXiv 2501.13956; 2510.04618; 2505.18279 |
| Code map | Roslyn C# + ast-grep + SCIP | aider repo-map PageRank; doc-gen4/LSP | свой Python/Lean callgraph; Serena live | ast-grep.github.io; github leanprover/doc-gen4 |
| Math | Lean+mathlib+leanblueprint+Pantograph+lean4checker+grind | Loogle/LeanSearch/LeanFinder; Lean4Lean/comparator | LeanDojo (Linux); Rocq миграция | github PatrickMassot/leanblueprint; leanprover/Pantograph; leanprover/lean4checker; grind CADE 2026 |
| Eval | Stryker.NET + Hypothesis + fixtures | Coyote/InterleaveX; Inspect AI; promptfoo; τ-bench pass^k | Terminal-Bench infra (Docker) | stryker-mutator.io; microsoft.github.io/coyote; arXiv 2406.12045 |
| Isolation | MXC + AppContainer + ACL + Job | separate identity + WFP | Windows Sandbox heavy; harness UI как boundary | learn.chatgpt.com/docs/windows/windows-sandbox; codex issue #64276; MS Execution Containers |
| Storage | SQLite STRICT/WAL/session + CAS | DuckDB projections | LiteDB/RocksDB; cloud authoritative; dual-write | sqlite.org/sessionintro.html; sqlite.org/stricttables.html |
| VCS safety | git worktrees | jj colocated op-log | — | docs.jj-vcs.dev; github jj-vcs/jj |
| Norms | gates-as-code + ast-grep rules | ArchUnitNET; import-linter/tach | проза-нормы | github TNG/ArchUnitNET; ast-grep |
| UI | generated projections | Aspire dashboard; Datasette; Spectre.Console | свой GUI сейчас | learn.microsoft.com/dotnet/aspire; datasette.io |
| Evolution E | DGM archive + Lean invariants + owner gate | OpenEvolve/ShinkaEvolve; GEPA/Trace/AT-AT; ADAS | авто-merge без sealed eval | sakana.ai/dgm; github algorithmicsuperintelligence/openevolve; arXiv 2509.19349; 2507.19457; microsoft/Trace; 2408.08435 |
| MAS концепт | кабинет=grain, среда=артефакты | JaCaMo/CArtAgO/Moise; Orleans; stigmergy/CHAM | BDI-runtime | jasss.org/19/3/12.html; MSR Orleans |
| Scientific MAS | watch | Academy (actor-based agentic scientific workflows, 2026) | — | arXiv Jan 2026 «Empowering Scientific Workflows with Federated Agents» |

---

## 8. Самопроверка аудитора (что я поймал и исправил в своём ответе)

1. **Начальная ошибка:** я шёл от голосового ТЗ («кабинеты с терминалами») и чуть
   не рекомендовал строить собственный терминал/boot-UI. Прочитав ADR-0002 и
   correction-audit, исправил: harness-first уже правильная инверсия; «окошко» =
   MCP-фасад ядра, а не новый терминал. Не рекомендовать свой GUI/loop.
2. **Расхождение в репо (UNKNOWN, уточнить у агента):** в листинге есть
   `BrokerTaskJournalWriter.cs` и `BrokerTaskRecovery.cs`, но контракт §2 заявляет
   транзакционные API и restart recovery как нереализованные. Это заготовки или
   рабочий слой? Не повышать статус до проверки.
3. **Пины прошлого аудита не перепроверены сегодня:** CPython 3.14.11, PyTorch 2.16.0,
   Roslyn 5.13.0, PS 7.6 LTS, CUDA 13.2 — принять как гипотезы, перепинить в P0'.
   Не утверждать актуальность без наблюдения.
4. **Тарифы кэша — снимок:** Anthropic 0.1×/1.25×/2×, OpenAI до ~90–95%, retention
   30min–24h — могли измениться. Ввести tariff-pin гейт, не хардкодить в экономику.
5. **CI ≠ Win11:** windows-2025 runner = Server. Репо это честно flags; не утверждать
   Win11-валидацию по CI. Все hardware/recovery acceptance — UNKNOWN до PoC на машине.
6. **Соблазн, который я отклонил:** LangGraph/Temporal/MAF «для durable». Под
   Windows-single-host + harness-first они добавляют чужую persistence/policy модель
   до измеренной потребности; критика Diagrid (2026) подтверждает, что «durable» у
   фреймворков часто не про ваш failure-model. Own FSM+SQLite+Quint дешевле и доказуемее.
7. **Приоритет математики:** я чуть не оставил code-intelligence первым (он уже
   реализован). Исправил: первая проверенная теорема EXP-003 важнее полного call-graph;
   математическая ось — центральная по замыслу владельца и отсутствует в активном дереве.
8. **MXC не панацея:** нашёл открытые issues (fallback без ACL, network-allow defaults,
   named-object leaks). Не рекомендовать «включить MXC и считать изолированным»;
   H4 обязан физически тестировать deny.
9. **Coyote maintenance:** основной репозиторий замедлился, есть community fork
   InterleaveX. Не рекомендовать Coyote как «живой стандарт» без проверки fork/версии.
10. **Не выдумывать звёзды/версии:** где нет снимка — не указываю. Stars — сигнал
    поиска, не критерий оптимальности (совпадает с методом прошлого аудита).

---

## 9. Итоговая формула для владельца

> **Не переписывать систему. Скомпилировать её нормы, достроить окошко и журнал,
> поднять математику в приоритет, сузить code-map, физически проверить изоляцию,
> и заложить proof-carrying эволюцию.**
>
> Коротчайший путь к «слону»: **первая Lean-теорема EXP-003 + boot-окошко MCP +
> recovery-журнал + H1/H4 bake-off**. Это даёт проверяемую полезную работу,
> переносимое математическое тело и агент-среду, которая не забывает инструкции,
> потому что инструкции больше не живут в контексте — они живут в коде.

**Следующее действие владельца:** ответить на Q1–Q8 (или делегировать мне выбрать
★-рекомендации), затем агенту — выполнить P0'→P1'→P2'/P3' параллельно.
Пуш — только по явному «отправляй».
