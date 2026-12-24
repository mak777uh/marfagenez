# Бриф для нового внешнего аудита: нормальный научный контур

**ID:** EXT-AUDIT-BRIEF-NORMAL-CONTOUR-001
**Дата:** 2026-12-24
**Статус:** вход для внешнего аудита. Не аудит и не канонический план.
**Репозиторий:** <https://github.com/mak777uh/marfagenez>
**Ветка:** `plan/agent-first-20261224`
**Снимок кода/отчёта:** [`91c603d635d9a963bc38685148ec3727b0fdfcb0`](https://github.com/mak777uh/marfagenez/commit/91c603d635d9a963bc38685148ec3727b0fdfcb0)
**Очищенная очередь:** [GOAL-QUEUE.md](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/GOAL-QUEUE.md)

> Владелец: **минимальный контур больше не цель. Нужно сразу сделать нормальный научный контур, никуда не спешим.** Single-agent Gate P1-science закрыт, но это только база. Ниже — очищенная очередь C1–C10 и большой список вопросов. Аудитор обязан провести полный независимый обзор всего контура и добавить собственные находки, а не только ответить на вопросы.

---

## 1. Что уже есть

- **Workbench:** `src/Marfagenez.Workbench`; SQLite WAL/CAS; Audit Ledger; Goal Queue; Decision Log; Project Goal; cabinets/roles; WorkItems/Attempts; mailbox; artifacts; checkpoints; events; impact; adapter profiles; math/lit/experiment tables; legacy kg import; resource/experiment planning.
- **Проверки:** 82 Workbench + 57 role scenario + 60 stress = 199 PASS; `run.ps1 verify` exit 0; optional hardened tests — `scripts/verify-hardened.ps1`.
- **Отчёт:** [scientific-contour-validation-report.md](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/audits/2026-12-24-scientific-contour-validation-report.md); [метрики](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/reports/2026-12-24-workbench-stress-metrics.json); [Gate status](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/spec/GATE-P1-SCIENCE-STATUS.md).
- **Схемы:** [MATHGRAPH-V0](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/spec/MATHGRAPH-V0.md), [PUBLICATION-EVIDENCE-GRAPH-V0](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/spec/PUBLICATION-EVIDENCE-GRAPH-V0.md), [EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/spec/EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md), [WORKBENCH-V0-CONTRACT](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/spec/WORKBENCH-V0-CONTRACT.md), [UNIVERSAL-HARNESS-ADAPTER](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/spec/UNIVERSAL-HARNESS-ADAPTER.md).
- **Решения:** [DECISIONS.md](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/DECISIONS.md); политика аудитов — [AUDIT-POLICY.md](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/AUDIT-POLICY.md).
- **Код-индекс:** `src/Marfagenez.CodeIntelligence` (Roslyn C#, CLI/MCP, SQLite) существует отдельно; в `mzf`/bootstrap не встроен; многоязычности/map-digest нет.
- **Старое:** `marfagenez1/` read-only архив; `recovered-historical-intake/2026-12-24/`; старые security/ACP/broker/MCP-gateway тесты — optional hardened.

---

## 2. Очищенная очередь — что нужно сделать (C1–C10)

Полная версия с деталями — в [GOAL-QUEUE.md](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/GOAL-QUEUE.md). Кратко:

- **C1 — Code map integration:** `mzf code` над существующим CodeIntelligence; freshness (commit+dirty), `map-digest` в bootstrap, task-specific map, затем PowerShell/Python/Lean, SCIP/Tree-sitter/Aider как доноры.
- **C2 — MCP stdio + universal adapter:** `mzf mcp` JSON-RPC/MCP tools; capabilities честно; adapter contract/profile/capabilities; DSH-first reference; внешние harnesses после single-agent фазы.
- **C3 — Integrity/backup/crash:** `mzf backup` (VACUUM INTO + CAS manifest + event head), restore drill, внешний якорь hash-chain, kill mid-transaction/fault injection, проверка CAS.
- **C4 — Workbench lifecycle/context:** полный WorkItem FSM (blocked/review/accepted?), worktree на claim, file-claims, priority/aging/fair-share, mini/big lanes, `workspace.delta`/cursor/ContextBundle, role proposals, context/cache/observability.
- **C5 — Audit Ledger полностью:** перенос исторических релевантных аудитов (или явный архив), extraction/span anchors, disposition→Goal/WorkItem/Decision, coverage regression, owner-audit cadence.
- **C6 — MathGraph full:** импорт FORMULA-доков/Lean-указателей/evidence provenance, полная схема/views (`depends/impact/evidence/gaps/delta`), status axes, Lean-пилот с mathlib pinned, accounting 100%, 0 эскалаций, replay, первый цикл MathObject→Lean→Experiment→Evidence.
- **C7 — Publication/Evidence Graph:** OpenAlex/Crossref/arXiv/DataCite adapters, snapshots/лимиты, Work/WorkVersion/Author/Venue/Citation/Dataset/EvidencePassage, stance edges/decision-delta, views/CLI, литературный агент и `recovered-historical-intake`.
- **C8 — Laboratory runner:** реальный детерминированный runner, CPU/GPU/engine/budget selection, optimization history, mini/big lanes/aging/fair-share, run manifest/env pin, failure modes.
- **C9 — Impact/practical utility/metrics:** impact-контур ролей, практическая ось главной цели (архивация информации и др.), adoption/decision-delta/optimization savings/reproducibility/cold-start/coordination overhead, work-benchmark prereg.
- **C10 — Queue as data/ops:** импортировать очищенную очередь в Workbench goal table, генерировать Markdown из БД; verify/stress/ADR/документация; удалять stale-дубли.

**Gate Normal Contour:** C1–C9 реализованы и проверены; `run.ps1 verify` exit 0; stress/role/audit/import/experiment зелёные; отчёт/метрики собраны; очередь без stale-дублей. C10 — эксплуатационная поддержка. Внешние harnesses — после single-agent фазы и не блокируют Gate. Математика/наполнение MathGraph — после Gate и решения владельца.

### Соответствие очереди и вопросов

| Пункт очереди | Вопросы |
|---|---|
| C1 Code map | 1–8 |
| C2 MCP/adapter | 9–15 |
| C3 Backup/integrity | 16–21 |
| C4 Lifecycle/context | 22–30 |
| C5 Audit Ledger | 31–35 |
| C6 MathGraph | 36–43 |
| C7 Publication/Evidence | 44–50 |
| C8 Lab runner/resources | 51–58 |
| C9 Impact/practical utility | 59–65 |
| C10 Queue as data/ops | 66–70 |
| Общие/архитектурные | 71–80 |
| Impact/ROI и будущая польза | 81–88 |

---

## 3. Что мы уже считаем решённым

- native harnesses, не свой agent loop;
- доверенная локальная среда; security/H4/AppContainer — optional hardened, не gate;
- один SQLite + CAS, не graph DB/Temporal/собственный GUI;
- универсальный adapter contract; DSH — reference, не архитектурная привязка;
- Main автономен; обязательного внутреннего reviewer нет; внешние аудиты владельца;
- math graph/publication/evidence раздельные, typed refs;
- mathlib pinned для первого Lean-пилота; старые статусы не наследуются;
- single-agent фаза сейчас; внешние harnesses/субагенты позже;
- старые релевантные аудиты имеют markdown-разборы; массовый перелив в ledger не делали.

---

## 4. Большой список вопросов

### A. Code map (C1)

1. Как встроить существующий Roslyn-индекс в `mzf` без дублирования бизнес-логики: общий store/CLI/MCP или отдельный процесс? Где граница?
2. Какая freshness-модель достаточна: commit SHA + dirty hash + mtime? Как учитывать ignored/untracked/большие файлы? Что считать stale?
3. Что должен содержать `map-digest` для bootstrap: файлы/модули, символы, зависимости, entrypoints, тесты, конфиги? Какой token budget и формат?
4. Как строить task-specific карту: graph ranking Aider-подхода, centrality, recent changes, query refs? Нужен ли отдельный planner?
5. Какие языки реально нужны в первой версии: C#/PowerShell/Python/Lean? Стоит ли сразу SCIP/Tree-sitter или отложить?
6. Как представлять UNKNOWN/partial coverage и не давать агенту доверять derived-карте как истине? Нужен ли обязательный exact-source lookup?
7. Где хранить индекс: `%USERPROFILE%\.marfagenez\code-index`, отдельно от CAS/БД? Как очищать/переиндексировать?
8. Какие тесты/бенчмарки карты: planted mutations, freshness stale, missing project, large repo latency, token budget?

### B. MCP stdio и universal adapter (C2)

9. Какой минимальный набор MCP tools нужен: capabilities/bootstrap/work/msg/artifact/checkpoint/goal? Нужны ли resources/prompts?
10. Как реализовать JSON-RPC/MCP без SDK: ручной протокол или официальный пакет? Как гарантировать stdout purity?
11. Как быть с несколькими MCP-клиентами/процессами: один stdio-процесс на клиента + общая SQLite, или daemon? Где предел?
12. Какие MCP ошибки/таймауты/частичные ответы/отмена? Как не блокировать stdio?
13. Какова conformance-матрица для любого harness: обязательные tools, lifecycle, event mapping, capability flags? Что считать `verified`?
14. Как adapter profile связать с реальным harness без зашитых имён: конфиг/плагин/CLI? Где хранить секреты/токены (не в Workbench)?
15. Нужен ли MCP уже сейчас, или CLI достаточно для single-agent? Если MCP — то какие риски/объём?

### C. Backup / restore / integrity (C3)

16. Какой формат backup: `VACUUM INTO` + CAS manifest + event head + schema version? Нужно ли шифрование/сжатие?
17. Как делать restore drill: в temp-каталог, проверка hash-chain/CAS/схемы, затем атомарная замена? Как не повредить live БД?
18. Какой внешний якорь hash-chain: Git-тег, подписанный отчёт, owner digest? Кто и когда его ставит?
19. Как тестировать kill mid-transaction/artefact write: нужен ли failpoint в коде, SQLite atomicity, повторный claim/requeue?
20. Какие RPO/RTO приемлемы для single-machine trusted setup? Что делать при потере WAL/диска?
21. Нужно ли сохранять CAS и БД в одном backup-манифесте? Как проверять orphan artifacts?

### D. Workbench lifecycle/context (C4)

22. Какой полный WorkItem FSM нужен: queued/assigned/running/blocked/review/accepted/rejected/failed/cancelled? Где review и кто reviewer (не обязательный для Main)?
23. Нужен ли worktree/каталог на claim в single-agent фазе? Как чистить/сливать? Не усложняет ли это?
24. Как реализовать file-claims/leases и не мешать одному агенту с несколькими кабинетами? Нужны ли они вообще?
25. Какой priority/aging/fair-share для очереди и лаборатории? Нужны ли квоты mini/big, кто их задаёт?
26. Какой ContextBundle v0/v1: role, mission, WorkItem/acceptance, next step, inbox, refs, cursor, limits? Как измерять cold-start/токены?
27. Как реализовать `workspace.delta`/cursor: события, версии, ack? Что делать при stale cursor?
28. Как измерять cache-hit/token cost, если harness не отдаёт usage? Нужен ли proxy/учёт или только пассивный журнал?
29. Как сделать proposals от worker к Main first-class: таблица/команда/сообщение? Нужно ли approval/decision record?
30. Как роли видят очередь/главную цель, но не могут менять? Достаточно ли текущих actor-проверок при `--cabinet`; что с system-вызовами без actor?

### E. Audit Ledger (C5)

31. Переносить ли исторические релевантные аудиты в ledger построчно? Если да — как мапить markdown-разборы на блоки; если нет — как официально закрыть S4?
32. Какая granularity утверждений: строка/абзац/таблица/самостоятельный пункт? Как не терять смысл?
33. Как делать extraction: markdown-AST + LLM-assisted + span anchors? Как проверять полноту без LLM-самоотчёта?
34. Как связать disposition с Goal/WorkItem/Decision/change? Нужен ли auto-create и дедуп?
35. Какой owner-audit cadence и отчёт покрытия? Как хранить raw hash и версии?

### F. MathGraph (C6)

36. Как импортировать `FORMULA-*` доки, Lean-указатели, run/evidence provenance; что делать с `nodes.jsonl`/`graph.json` только как cross-check?
37. Какая окончательная схема MathGraph: 7 узлов/8 рёбер достаточно? Нужны ли Symbol/Model/Applicability как отдельные узлы?
38. Как организовать views/CLI: `depends`, `impact`, `evidence`, `gaps`, `delta`; какой JSON/человеческий формат?
39. Как относиться к `lean-formula-links.json` (`implements`/`adjacent_model`/`weaker_case`)? Какие статусы можно повышать только после re-verify?
40. Какой Lean-пилот: mathlib pinned, Windows cache spike, `#print axioms`, non-vacuity, replay; какие леммы/формулы?
41. Как делать accounting 100% legacy-узлов и 0 эскалаций; что считать `merged_into`/`quarantined`/`orphan`?
42. Что является первым MathObject/циклом: definition/formula/claim, proof, experiment, evidence, updated MathObject? Как измерять успех?
43. Как не смешивать formal/computational/empirical/literature status? Нужны ли отдельные таблицы/поля?

### G. Publication/Evidence Graph (C7)

44. Какие провайдеры первыми: OpenAlex/Crossref/arXiv/DataCite? Europe PMC/OpenCitations — когда? Как проверять лимиты/лицензии?
45. Как устроить provider adapters: rate limits, Retry-After, backoff, budget, raw snapshot в CAS, dedup, ошибки?
46. Какие поля Work/WorkVersion/Author/Venue/Citation/Dataset/ProviderSnapshot/EvidencePassage нужны в v0?
47. Как связывать publications с MathObject/claim/experiment: stance edges, decision_delta, quote/locator/hash; что не auto-accept?
48. Как представлять citation graph: только DOI→DOI или также references/cited_by; как не смешивать цитирование с поддержкой?
49. Какие views/CLI нужны литературному агенту: works/show/search/evidence/stance/proposals/delta? Нужен ли MCP?
50. Как запустить литературного агента: старт с `recovered-historical-intake`/136 L, какие первые 20 проверок, как мерить adoption/review precision?

### H. Laboratory runner/resources (C8)

51. Какой реальный runner: Python/uv, .NET, shell? Как задавать ExperimentSpec, env, seeds, inputs, outputs, limits?
52. Как выбирать CPU/GPU/engine: resource profiles, availability, expected runtime/cost, fallback? Что делать при 403/OOM/timeout?
53. Как фиксировать optimization history: expected/actual saving, attempts, failures; как метрика влияет на выбор?
54. Как реализовать mini/big lanes, priority/aging/fair-share, daily caps, non-preemptible big-run?
55. Какой run manifest: hardware/driver, protocol/env, seeds, inputs hashes, outputs, exit, limitations, cost?
56. Как проверять воспроизводимость/pinned re-run; что делать при несовместимости окружения (UNKNOWN/VOID)?
57. Какие failure scenarios тестировать: GPU busy/unavailable, OOM, timeout, crash, duplicate result, incompatible protocol, disk full?
58. Как отделить дизайн (Main/математик) от исполнения (runner); где LLM только диагностика?

### I. Impact, practical utility, metrics (C9)

59. Как определить impact роли: математик → лаборатория/научный граф; литература → математика/лаборатория/Main; лаборатория → математика/научный граф; Main → очередь/решения?
60. Как измерять adoption/decision-delta, review precision, optimization savings, reproducibility, cold-start, coordination overhead? Какие пороги?
61. Как операционализировать главную цель: L1–L4 + практическая ось (архивация информации и др.)? Как измерять «задача со временем выполняется лучше»?
62. Какой первый work-benchmark: coding-agent continuity, сжатие/roundtrip, OCR, другое? Нужна ли предрегистрация в `evals/`?
63. Как избежать Goodhart и имитации: sealed holdout, planted defects, external audit, парные метрики?
64. Как связать impact с MathObject/claim/experiment/evidence и не плодить мусорные связи?
65. Какие отчёты/дашборды нужны владельцу и агенту; что автоматизировать, что оставить markdown?

### J. Queue as data/ops (C10)

66. Как импортировать очищенную очередь в Workbench `goal` table: schema mapping, priority, type, deps, source, status? Нужен ли один goal на C1..C10 или подзадачи?
67. Как генерировать `GOAL-QUEUE.md` из БД без ручного дублирования? Нужны ли отдельные projections/README?
68. Как обновлять `run.ps1 verify`, stress/role tests, ADR/решения при каждом срезе?
69. Как удалять stale/дубли и сохранять историю? Нужен ли `goal archive`/superseded?
70. Какие CI/проверки нужны для нормального контура: active verify, optional hardened, stress metrics, freshness/import/backup?

### K. Общие/архитектурные

71. Где наш план всё ещё минимален/недостаточен для нормального контура? Что бы вы добавили/убрали?
72. Что лишнее/переусложнено: Workbench CLI, graph tables, adapter profiles, security остатки, 199 тестов?
73. Какие архитектурные изменения нужны до математики: MCP, code map, backup, context, lab runner?
74. Какие риски/провалы мы не назвали: производительность SQLite, CAS, потеря WAL, concurrency, schema drift, audit fatigue?
75. Как оценить готовность нормального контура: какие 5–10 acceptance-метрик/доказательств?
76. Какой порядок C1–C10 оптимален, что можно параллелить, что не делать?
77. Какие внешние стандарты/инструменты стоит использовать (MCP, SCIP, RO-Crate, PROV-O, Lean/mathlib, OpenAlex/Crossref/DataCite)?
78. Что стоит проверить в коде/документах отдельно: security остатки, audit coverage, graph invariants, runner?
79. Какие вопросы/сомнения у вас остались после чтения? Где бриф недостаточен?
80. Что бы вы сделали первым, если бы были Main на нашей месте?

### L. Impact/ROI и будущая польза

81. Какие из C1–C10 дают наибольший **измеримый impact** для нормального научного контура, а какие можно отложить без потери качества?
82. Как измерить эффект code map, MCP, context bundle, backup и lab runner на скорость/качество решений агента, а не только на число пройденных тестов?
83. Какие метрики/бенчмарки снять до и после внедрения каждого пункта, чтобы отличить реальную пользу от «золочения»?
84. Что из перечисленного — инвестиция в будущую полезность, а что — преждевременная сложность? Где проходит граница?
85. Как поддерживать очередь/документы актуальными: кто владелец каждого пункта, когда удалять/объединять, как не плодить дубли?
86. Какие старые/замороженные наработки (integrity-паттерны, event chain, leases, MCP gateway, security-код) стоит переиспользовать как полезные идеи без возврата security-гейта?
87. Как оценить стоимость/риск каждого пункта: время, сложность, токены, обслуживание, зависимость от внешних сервисов?
88. Какой поэтапный план C1–C10 с проверяемыми результатами и точками остановки вы бы предложили, чтобы не увязнуть и не сделать лишнего?

---

## 5. Что от аудитора требуется

1. Провести **полный независимый обзор** кода/плана/очереди/отчёта, а не только ответить на вопросы.
2. Проверить факты по репозиторию; не принимать бриф на веру.
3. Ответить на вопросы, но добавить собственные находки/предложения (включая широкие).
4. Отделить проверенные факты, рекомендации, варианты, UNKNOWN.
5. Указать, что бы вы изменили в порядке C1–C10 и в архитектуре до начала математики.
6. Read-only; не исполнять `marfagenez1/`; не требовать H4/security-гейт для доверенных harnesses.

---

**Связанные материалы:** [GOAL-QUEUE](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/GOAL-QUEUE.md) · [validation report](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/audits/2026-12-24-scientific-contour-validation-report.md) · [Gate status](https://github.com/mak777uh/marfagenez/blob/91c603d635d9a963bc38685148ec3727b0fdfcb0/spec/GATE-P1-SCIENCE-STATUS.md) · [AUDIT-POLICY](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/AUDIT-POLICY.md) · [DECISIONS](https://github.com/mak777uh/marfagenez/blob/plan/agent-first-20261224/DECISIONS.md)
