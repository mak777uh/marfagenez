# MATHGRAPH-V1 — математический граф (design baseline / freeze-candidate; partially implemented)

**Статус:** **Design baseline / freeze-candidate, partially implemented.** Реальный binding launch subset для Cycle 1 — [GRAPH-V1-MINIMAL-DOD.md](GRAPH-V1-MINIMAL-DOD.md) и [DEC-0023](../DECISIONS.md); этот документ — более широкий дизайн-ориентир, а не заявление, что все его views/relations реализованы. Не является заявлением, что граф наполнен.
**Связанные решения:** [DEC-0019](../DECISIONS.md), [DEC-0020](../DECISIONS.md), [DEC-0022](../DECISIONS.md). **Аудит:** [2026-12-25-graph-v1-coherence-external-audit.md](../audits/2026-12-25-graph-v1-coherence-external-audit.md). **Вопросы/история:** [GRAPH-DESIGN-OPEN-QUESTIONS.md](GRAPH-DESIGN-OPEN-QUESTIONS.md).

## 1. Назначение и границы

MathGraph хранит **математические объекты, утверждения, доказательства и их проверяемые связи**, отдельно от:

- кодовых графов Code Intelligence;
- научных публикаций, цитат и эмпирических свидетельств (Scientific/Publication–Evidence Graph);
- очереди задач, опыта/WorkItems и ролей.

Граф не хранит глобальную «истину». Он хранит типизированные сущности, ревизии, доказательства, статусы-views и записи о принятии. `accepted` — социальное/организационное решение о допуске в рабочий корпус, а не логическая тавтология. Истинностная ось `truth` отсутствует.

**Главные не-цели V1:** автоматический theorem proving, auto-accept, graph DB/RDF-стек, полный перенос legacy KG и LLM-вывод как доказательство.

## 2. Объектная модель

### 2.1. Четыре вида записей (D1-C)

| Вид | Что это | Ключевые поля |
|---|---|---|
| `Concept` | Математическое понятие/конструкция/объект, к которому могут относиться определения | `concept_id`, `label`, `aliases`, `domain_tags`, `lifecycle` |
| `Assertion(kind=…)` | Утверждение, определение, теорема, гипотеза, наблюдение, граница, вопрос и т.п. | `assertion_id`, `kind`, `statement`, `scope/assumptions`, `lifecycle` |
| `ProofRecord` | Конкретная попытка/запись доказательства или формализации | `proof_id`, `target`, `evidence_kind`, `result`, `provenance` |
| `EvidenceRef` | Типизированная ссылка на внешнее/вычислительное свидетельство | `evidence_ref_id`, `target_kind/id`, `artifact/run/passage/ref` |

`question`/`gap` — **не** самостоятельный вид записи V1: это WorkItem/очередь; вычисляемый gap-view показывает Assertions без доказательства/источника. `counterexample` — Assertion с `kind=counterexample` или Assertion + `refutes`; `assumption` — Assertion(kind=assumption). `formula` — Assertion(kind=formula), не отдельная таблица-дубль: каноническая формула в `statement`, обязательное Lean-представление в `context.formula_lean` (плюс `extensions` для единиц/обозначений/применимости). `symbol/unit/model/applicability` — типизированные или явно расширяемые атрибуты, не сваленные в один непроверяемый JSON.

### 2.2. Assertion kinds

Словарь: `definition`, `formula`, `theorem`, `lemma`, `proposition`, `corollary`, `conjecture`, `hypothesis`, `assumption`, `observation`, `bound`, `axiom`, `counterexample`. `kind` обязателен и проверяется allowlist; тип утверждения не означает его истинности.

Определение — `Assertion(kind=definition)`; оно связывается с `Concept` ребром `defines`. У одного Concept может быть несколько определений и несколько ревизий; они не сливаются автоматически.

### 2.3. Ревизии и инварианты идентичности

- Внутренний стабильный `object_id` вида `mg:assertion:<id>` / `mg:concept:<id>`; legacy ID сохраняется в provenance/aliases.
- Содержательная запись неизменяема: изменение statement/definition/scope создаёт новую ревизию; `current_revision_id` указывает на активную.
- Content hash — SHA-256 канонической формы (NFC, отсортированные ключи JSON, без времени/идентификатора ревизии); временные и actor-поля в hash не входят.
- `equivalent_to`/`supersedes` — только candidate до подтверждения; одинаковый текст/эмбеддинг не является доказательством эквивалентности.
- Узел не удаляется физически: lifecycle/история сохраняют причину (`superseded`, `quarantined`, `orphan`, `archived`).

## 3. Рёбра и направления

### 3.1. Математические рёбра (доменный allowlist)

| rel | src → dst | Семантика | Политика |
|---|---|---|---|
| `defines` | Assertion(definition) → Concept | Определение вводит/описывает Concept | allow; inverse view `defined_by` |
| `depends_on` | Assertion → Assertion | Логическая зависимость доказательства/формулировки | **DAG**; цикл запрещён; транзитивный view |
| `qualifies` | Assertion(assumption/condition) → Assertion | Ограничение применимости | allow; qualifies не является `depends_on` |
| `implies` | Assertion → Assertion | Логическое следование | candidate; allow; принимается с proof/decision |
| `equivalent_to` | Assertion ↔ Assertion / Concept ↔ Concept | Эквивалентность/изоморфизм под условиями | candidate; симметрично; basis требуется для accepted |
| `contradicts` | Assertion ↔ Assertion | Несовместимость | candidate/accepted с rationale; конфликт никогда не скрывается |
| `supersedes` | Assertion → Assertion | Новая запись заменяет старую в scope | DAG; старые записи остаются историей |
| `specializes` / `generalizes` | Assertion/Concept → … | Частный/общий случай | candidate; allow; не автоматический статус |

`uses`/`derived_from` не дублируют `depends_on`: они либо нормализуются в `depends_on` + provenance, либо используются только как legacy hints. `analogous_to`, `bridges`, `maps_to`, `related_to` — exploratory tags/hints, не математические рёбра V1.

### 3.2. Proof links (не путать с `implies`)

`ProofRecord` связывается с Assertion отдельным словарём:

- `proves` — полное доказательство/проверенная формализация;
- `proves_under_assumptions` — доказательство при явных assumptions;
- `formalizes` — формальная реализация/связь с Lean-декларацией без заявления полной доказанности;
- `weaker_case` — доказан только более слабый случай;
- `adjacent_model` — соседняя модель/допущение, не тот же statement.

`formalizes` не означает `lean_checked`; `adjacent_model`/`weaker_case` не повышают формальный статус целевого Assertion.

### 3.3. Cross-domain ссылки

Ссылки на Run/Experiment/Evidence/Artifact/Code/commit/Work идут через typed `object_link`/typed refs, а не через смешение доменных таблиц. Для математического утверждения `EvidenceRef`/`tested_by`/`measured_by` — **evidence context**, не замена ProofRecord и не автоматическое повышение formal_status.

## 4. ProofRecord

`ProofRecord` — отдельная версионируемая запись; у одного Assertion может быть несколько ProofRecord с разными результатами/окружениями.

Минимальные поля:

- `proof_id`, `target_object_id` (+ `proof_link`), `evidence_kind`: `informal | lean | computational | literature | axiom`.
- `statement_snapshot`/`assumptions_refs`, `scope`, `rationale`.
- Для Lean: `lean_toolchain`, `mathlib_rev`/`lake_manifest_sha256`, `package_revisions`, source repo commit/ref, module/file/declaration, `source_sha256`, declaration line/span.
- `command`, `checker_kind` (`leanchecker`/`lake check`/comparator/etc.), `checker_version`, `verification_mode`, `exit_code`, `result`: `checked | failed | incomplete | blocked | unknown`.
- `axiom_report_raw` (`#print axioms`), `checked_extra_axioms`, `axiom_waiver` (actor/rationale/scope), `sorry_present`/`sorryAx` must fail accepted clean.
- `non_vacuity` (witness/negative control refs), `artifacts`/CAS refs, `executor`, `started/finished`.
- `provenance`: actor/cabinet, source, revision, event id, timestamp; legacy hints отдельно.

**Правила Lean:** pinned replay; `propext`, `Classical.choice`, `Quot.sound` — стандартный allowlist; `sorryAx` — никогда clean; `native_decide`/custom axioms/`Lean.ofReduceBool` legacy — `checked_extra_axioms` + явный waiver; смена toolchain/mathlib делает зависящие проверки `STALE`, требует re-check. Sandbox `lake check` Linux-only не заявляется доступным на Windows; на Windows — доступные `leanchecker`/`#print axioms`/предписанные проверки. Точный пин — после проверки cache (DEC-0022).

Для informal proof — Markdown/текст с автором, scope и evidence-refs; informal acceptance никогда не отображается как `lean_checked`. Computational proof — reproducible script/seed/env/CAS output; floating-point результат не равен формальному доказательству теоремы.

## 5. Статусы как вычисляемые views

Постоянно хранится lifecycle/revision/acceptance/proof records; отображаемые оси вычисляются.

- **lifecycle:** `candidate | active | quarantined | superseded | archived` (+ import bucket).
- **review:** `proposed | under_review | accepted | rejected | withdrawn` — acceptance events; `accepted` ≠ truth.
- **formal:** `none | stated | lean_checked | lean_failed | blocked | unknown` — по ProofRecord, только pinned replay; stale при смене пина/окружения.
- **computational:** `untested | reproduced | failed | unknown`.
- **empirical:** `none | supported | bounded | refuted` — evidence context, не truth.
- **literature:** `unlinked | extracted | inspected` — evidence passage/links; citation ≠ support.
- **stale/needs_review:** вычисляемый флаг от изменения зависимости/toolchain/provider; не автоматическое опровержение.

`accepted_with_assumptions` — вычисляемый флаг по транзитивному замыканию `depends_on/qualifies` и acceptance scope. `accepted` не означает `lean_checked`; `lean_checked` не обязательно accepted. Противоречащие accepted Assertions разрешены как видимый конфликт; никакого composite truth score.

## 6. AcceptanceRecord и права

- `accepted` — событие/запись `AcceptanceRecord`: actor/cabinet, object/revision, scope, evidence_refs, assumptions_refs, toolchain pin (если Lean), rationale, timestamp, revocable.
- **Main** может принять при машинно-проверяемом основании (Lean replay/valid proof) или явно пометить informal; владелец может отозвать и делает spot-audit. Отдельный обязательный внутренний reviewer не вводится (DEC-0008).
- Импорт никогда не повышает review/formal/empirical/literature статус. Старые `epistemic`, `verified_agent`, `strength`, `verified_agent`-история — `legacy_payload`, не наследуются.
- Для semantic stance действует отдельная D6-процедура Scientific Graph; MathGraph–stance не смешиваются.

## 7. Views и CLI (минимальный v1)

- `mzf math list|show <id>|depends <id>|impact <id>|evidence <id>|gaps|delta [--cursor]` — read-only.
- `mzf math add|link|accept` — mutations только через service/actor rules; кандидаты допускаются, импорт — только разрешённые источники.
- Graph neighborhood для ContextBundle: Assertion + assumptions + accepted proof/evidence refs + unresolved conflicts + stale; tokens/budget явно.
- `impact` — downstream closure по принятым `depends_on`, отдельно candidate-влияние и stale/needs_review.
- `delta` — event cursor/revision cursor; no silent FULL refresh.

## 8. Проверяемые инварианты V1

1. Нет dangling object/link refs; kind-pairs соответствуют relation_registry; запрещённые циклы не создаются.
2. `accepted` требует AcceptanceRecord с actor/evidence/rationale; нет auto-accept при импорте.
3. `lean_checked` невозможен без pinned replay, сохранённых hashes/manifest/axiom report и non-vacuity/negative controls; `sorryAx` fail.
4. `citation` не создаёт `supports`; stance применяется только к научным/эмпирическим целям по правилам SciGraph.
5. `equivalent_to`/`supersedes` не создаются автоматически по similarity; ревизии неизменяемы; старые ID — aliases.
6. `depends_on` — DAG; удаление/замена не стирает историю; contradictions сохраняются.
7. Любой replay/projection имеет deterministic digest и проверяется на чистой БД до freeze.
8. Любая мутация сопровождается event/actor/provenance; restore/backup проверяют graph projections.

## 9. Пилот и freeze

Пилот P1/M2: `DEF-11` (core Lean, negative controls), `F-018↔C-007` (counterexample after correction), `F-013` (assumptions/asymptotics), `L-042` через SciGraph. До freeze:
- закрыть GV1-01 (version-aware ProofRecord), GV1-02 (WorkVersion identity), GRAPH-PILOT-01 (C-007);
- полный replay Graph V1 projections на чистой БД;
- зелёные negative tests из §8;
- отчёт с фактическим toolchain/результатами и всеми `UNKNOWN/BLOCKED`.

После freeze изменения — schema_version + DEC/migration; не подменять решения молча.

## 10. Legacy mapping (только выбранные источники)

- Primary `claims.jsonl`/`definitions.jsonl` → Assertion candidates, с `legacy_id`, source line/hash, `legacy_epistemic/provenance` в payload; статусы не наследуются.
- `formula` docs / `lean` links → representations/proof hints; `lean-formula-links.json` (в `lab/`) — candidates для ProofRecord-link, не ready proof.
- `evidence` entries → EvidenceRef/passage candidates с обязательной перепроверкой locator/quote; `candidates/bridges/evidence_paths/contradictions/reachability` — derived hints, не истина.
- `nodes.jsonl/graph.json/INDEX/meta` — cross-check/trace, не canonical; `migrate.py`/`kg.py` не запускать; `embeddings.bin` не evidence и не переносится в граф.
- Accounting — только реально перенесённые источники; buckets `imported/deferred/quarantined`; никакого 100% legacy gate.
