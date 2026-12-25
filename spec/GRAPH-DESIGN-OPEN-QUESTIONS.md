# Открытые вопросы по MathGraph и Scientific / Publication–Evidence Graph

**Статус:** рабочий вопросник, 2026-12-25. Это **не спецификация и не решение**. Ни одна схема здесь не заморожена.
**Назначение:** собрать в одном месте всё, что неясно до C6.0/C7.0 (design-first, DEC-0019), чтобы владелец мог ответить, а затем родить `MATHGRAPH-V1.md` и `PUBLICATION-EVIDENCE-GRAPH-V1.md`.
**Основа после ответа владельца:** DEC-0020 — D1–D8 приняты как basis для V1; это не значит, что все 163 вопроса закрыты или схема заморожена.
**Q9:** закрыт DEC-0021 — в CAS только собственные/разрешённые материалы; для остальных — metadata + короткие цитаты с locator/hash; секреты вне графа.
**После внешнего аудита 2026-12-25:** DEC-0022 фиксирует Lean pin ≥4.35 после проверки кэша, Git-canon для DECISIONS, D6 только для semantic stance, обязательные result-ref → accept для WorkItem, исправление C-007 по первичному доказательству, metadata-only L-042 и DB-canon для GOAL-QUEUE. Остальные must-fix (`typed xref`, replay, audit follow-up) — в [аудите](../audits/2026-12-25-graph-v1-coherence-external-audit.md).
**Как читать:** вопросы сгруппированы; у каждого есть стабильный ID (`M-…`, `S-…`, `X-…`, `L-…`). Ссылки относительные, от корня `spec/`.

---

## 0. Что уже зафиксировано, а что переспрашивается

### Зафиксировано DEC-0019

Источник: [DECISIONS.md — DEC-0019](../DECISIONS.md), [GOAL-QUEUE.md — C6/C7](../GOAL-QUEUE.md), [спецификация MathGraph v0](MATHGRAPH-V0.md), [спецификация Publication/Evidence v0](PUBLICATION-EVIDENCE-GRAPH-V0.md).

- Старые графы **не переносим в старом формате** и не считаем каноном.
- `marfagenez1/` — read-only справочный архив; `recovered-historical-intake/` — preservation quarantine, не активный execution root.
- MathGraph и Scientific/Publication–Evidence Graph проектируются **с первых принципов**; математика идёт первой, научный граф — после/рядом по мере готовности.
- Полный перенос старых 1644 узлов и 100% accounting всего старого дерева — **не условие**. Accounting нужен только для реально перенесённых источников.
- Одна DSH-сессия Main; роли — кабинеты и `mzf` CLI/MCP; внешние harnesses/процессы — позже.
- Lean: стабильная Lean 4 + mathlib; текущая установка 4.33.1 / elan 4.5.0 / Lake 5.0.0; совместимую версию зафиксировать.
- Рабочие данные: `C:\MarfagenezData\workbench.db` и CAS `C:\MarfagenezData\cas`.

### Не считается решённым

Ниже — вопросы; часть из них может отменить или уточнить даже формулировки в `MATHGRAPH-V0.md`, `PUBLICATION-EVIDENCE-GRAPH-V0.md` и существующих таблицах Workbench. Текущий код — **скелет**, а не канон:

- [WORKBENCH-V0-CONTRACT.md](WORKBENCH-V0-CONTRACT.md): таблицы и команды v0.
- [src/Marfagenez.Workbench/Program.cs](../src/Marfagenez.Workbench/Program.cs): фактические таблицы `math_node`, `math_edge`, `publication_work`, `publication_work_version`, `provider_snapshot`, `evidence_passage`, `stance_edge`; команды `mzf math …`, `mzf lit …`.
- [src/Marfagenez.Workbench/ContextBundle.cs](../src/Marfagenez.Workbench/ContextBundle.cs), [MapDigest.cs](../src/Marfagenez.Workbench/MapDigest.cs), [McpServer.cs](../src/Marfagenez.Workbench/McpServer.cs), [LabRunner.cs](../src/Marfagenez.Workbench/LabRunner.cs).
- [spec/OUTCOME-TAXONOMY.md](OUTCOME-TAXONOMY.md), [EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md](EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md), [TASK-CONTRACT.md](TASK-CONTRACT.md), [TASK-JOURNAL-CONTRACT.md](TASK-JOURNAL-CONTRACT.md).

---

## 1. Карта контура и источников

### 1.1. Верхний уровень

| Документ | Что задаёт | Зачем смотреть при ответе |
|---|---|---|
| [README.md](../README.md) | Назначение, платформа, entrypoint `run.ps1`, локальные данные | Проверить, что граф не ломает Windows-only и общий контур |
| [KERNEL.md](../KERNEL.md) | Неизменяемые правила исполнения и научные статусы | Проверить, какие статусы вообще допустимы |
| [DECISIONS.md](../DECISIONS.md) | Принятые решения владельца, включая DEC-0019 | Не переспрашивать уже решённое; видеть `supersedes` |
| [GOAL-QUEUE.md](../GOAL-QUEUE.md) | Активная очередь C1–C10, Gate Normal Contour | C6/C7 и порядок работ |
| [AGENTS.md](../AGENTS.md) | Правила работы агентов и ролей | Кто может писать/принимать |
| [BASELINE.md](../BASELINE.md) | Что считается проверенной базой | Границы уже проверенного |
| [ARCHITECTURE-PLAN.md](../ARCHITECTURE-PLAN.md) | Исторический план; помечен как архив | Не считать текущим каноном |
| [RISK-REGISTER.md](../RISK-REGISTER.md) | Риски и их статусы | Проверить, не добавляет ли вопрос новый риск |
| [AUDIT-POLICY.md](../AUDIT-POLICY.md) | Как готовятся внешние аудиты и вопросы | Формат сбора ответов |
| [environment-manifest.json](../environment-manifest.json) | Статус среды и инструментов | Lean/Python/Windows-факты |
| [run.ps1](../run.ps1) | Верификация, `doctor`, `code`, `mzf` | Проверка не сломается ли контур |

### 1.2. Контур и его части

| Часть контура | Документы/файлы | Что она даёт графам |
|---|---|---|
| Workbench | [WORKBENCH-V0-CONTRACT.md](WORKBENCH-V0-CONTRACT.md), [Program.cs](../src/Marfagenez.Workbench/Program.cs) | SQLite/CAS, кабинеты, work queue, события, audit, backup/restore |
| Context/code map | [WORKBENCH-V0-CONTRACT.md](WORKBENCH-V0-CONTRACT.md), [ContextBundle.cs](../src/Marfagenez.Workbench/ContextBundle.cs), [MapDigest.cs](../src/Marfagenez.Workbench/MapDigest.cs) | Как граф попадает в рабочий контекст агента и code-map digest |
| MCP/роли | [McpServer.cs](../src/Marfagenez.Workbench/McpServer.cs), [HARNESS-CONTRACT.md](HARNESS-CONTRACT.md), [UNIVERSAL-HARNESS-ADAPTER.md](UNIVERSAL-HARNESS-ADAPTER.md), [ACP-ADAPTER-CONTRACT.md](ACP-ADAPTER-CONTRACT.md) | Кто и через какой транспорт читает/пишет граф |
| Code Intelligence | [CODE-INTELLIGENCE-CONTRACT.md](CODE-INTELLIGENCE-CONTRACT.md), [OWNED-CODE-INTELLIGENCE.md](OWNED-CODE-INTELLIGENCE.md) | Отдельный CodeGraph, не путать с MathGraph |
| Experiments | [EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md](EXPERIMENT-RESOURCE-OPTIMIZATION-CONTRACT.md), [OUTCOME-TAXONOMY.md](OUTCOME-TAXONOMY.md), [LabRunner.cs](../src/Marfagenez.Workbench/LabRunner.cs) | RunManifest, evidence, optimization history, реальные прогоны |
| Tasks/journal | [TASK-CONTRACT.md](TASK-CONTRACT.md), [TASK-JOURNAL-CONTRACT.md](TASK-JOURNAL-CONTRACT.md), [TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md](TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md) | Контекст задачи, журнал, восстановление после сброса |
| Integrity/security | [BACKUP/RESTORE contract via WORKBENCH](WORKBENCH-V0-CONTRACT.md), [BackupRestore.cs](../src/Marfagenez.Workbench/BackupRestore.cs), [AUDIT-POLICY.md](../AUDIT-POLICY.md), [RISK-REGISTER.md](../RISK-REGISTER.md) | CAS, события, backup, provenance, недоверенные источники |
| Границы записи | [BOUNDARIES.md](BOUNDARIES.md) | Immutable archive, active write scope, runtime data |
| Старые проектные графы | [MATHGRAPH-V0.md](MATHGRAPH-V0.md), [PUBLICATION-EVIDENCE-GRAPH-V0.md](PUBLICATION-EVIDENCE-GRAPH-V0.md) | Проекты v0, из которых берутся вопросы, но не канон |
| Отчёты/аудиты | [reports/2026-12-25-wave0-validation.md](../reports/2026-12-25-wave0-validation.md), [audits/2026-12-25-external-audit-normal-contour-006-intake.md](../audits/2026-12-25-external-audit-normal-contour-006-intake.md), [audits/2026-12-24-scientific-contour-validation-report.md](../audits/2026-12-24-scientific-contour-validation-report.md), [audits/ARCHIVE.md](../audits/ARCHIVE.md) | Что уже исправлено, что признано открытым и почему графы отложены |

### 1.3. Legacy archive — только как источник

| Источник | Ссылка | Что важно |
|---|---|---|
| Индекс старого KG | [marfagenez1/kg/INDEX.md](../marfagenez1/kg/INDEX.md) | 1644 узла, 1624 ребра, counts by kind |
| Метаданные | [marfagenez1/kg/meta.json](../marfagenez1/kg/meta.json) | `human_confirmed: []`, counts by epistemic/provenance, 18 типов рёбер, инварианты |
| Узлы и связи | [nodes.jsonl](../marfagenez1/kg/nodes.jsonl), [graph.json](../marfagenez1/kg/graph.json), [claims.jsonl](../marfagenez1/kg/claims.jsonl), [definitions.jsonl](../marfagenez1/kg/definitions.jsonl) | Primary-ish записи и производный граф |
| Литература | [literature-schema.json](../marfagenez1/kg/literature-schema.json), [bridges.jsonl](../marfagenez1/kg/bridges.jsonl), [literature-overrides.json](../marfagenez1/kg/literature-overrides.json) | `L-…`, access/inspection/bibliographic/legacy |
| Производные/подсказки | [candidates.jsonl](../marfagenez1/kg/candidates.jsonl), [evidence_paths.json](../marfagenez1/kg/evidence_paths.json), [contradictions.graph.json](../marfagenez1/kg/contradictions.graph.json), [reachability-report.json](../marfagenez1/kg/reachability-report.json) | Не истина; что из этого вообще переносить |
| Старые скрипты | [kg.py](../marfagenez1/kg/kg.py), [migrate.py](../marfagenez1/kg/migrate.py), [regress.py](../marfagenez1/kg/regress.py) | **Не запускать**; можно читать как подсказку по старой семантике |
| Архивный контракт | [marfagenez1/AGENTS.md](../marfagenez1/AGENTS.md), [marfagenez1/GOAL.md](../marfagenez1/GOAL.md) | Старый стиль научных утверждений и статусов |
| Recovered quarantine | [recovered-historical-intake/README](../recovered-historical-intake/2026-12-24/README.md), [LAWS-FROM-LITERATURE.md](../recovered-historical-intake/2026-12-24/literature/LAWS-FROM-LITERATURE.md), [ACCEPTANCE-v0.1.md](../recovered-historical-intake/2026-12-24/checks/ACCEPTANCE-v0.1.md) | Не active root; решить, брать ли что-то вообще |

---

## 2. MathGraph — вопросы

### 2.1. Онтология и гранулярность

- **M-01.** Какие типы узлов фиксируем в v1? Брать `Concept`, `Assertion`, `ProofRecord`, `Evidence` (моё предложение), или 7-типовую схему `definition/formula/claim/assumption/counterexample/proof/question` из [MATHGRAPH-V0](MATHGRAPH-V0.md), или что-то третье?
- **M-02.** `definition` — это отдельный узел или `Concept` + `DefinitionVersion`? Одно понятие может иметь несколько определений; храним их как версии одного Concept или как разные Assertion?
- **M-03.** `formula` — самостоятельный узел или часть Claim/Definition? Что является канонической формой: LaTeX, MathML, Lean term, AST, нормализованная строка? Допустимы ли несколько форм и как их сопоставлять?
- **M-04.** Как различать `definition`, `theorem`, `lemma`, `proposition`, `corollary`, `conjecture`, `hypothesis`, `observation`, `bound`, `question`? Один `kind` с `subtype` или отдельные типы? Какие из них могут иметь `accepted`?
- **M-05.** `proof` — узел, ребро или свойство Assertion? Может ли у Assertion быть несколько доказательств (informal, Lean, computational, literature)? Как выражать «это доказательство опровергнуто»?
- **M-06.** `assumption` / `hypothesis` / условия применимости — узлы или метаданные Claim/Formula? Может ли одна гипотеза быть общей для многих утверждений? Как ссылаться на неё в Lean и в тексте?
- **M-07.** `counterexample` — отдельный тип, Assertion с `refutes`, или Evidence? Может ли counterexample быть вычислительным/численным и как это отмечать?
- **M-08.** `question` / `gap` — полноценный узел или статус/WorkItem? Старые 3 `gap` — это открытые вопросы графа или просто отсутствующие доказательства?
- **M-09.** `symbol`, `unit`, `model`, `applicability` — атрибуты или узлы? В [MATHGRAPH-V0](MATHGRAPH-V0.md) они атрибуты; подтверждаем? Как хранить единицы измерения и области определения, чтобы нельзя было сравнить несравнимое?
- **M-10.** Где граница между MathGraph и Scientific/Evidence Graph? Например, биологический закон/наблюдение/граница выживания — это `Assertion` в MathGraph, `Claim` в Scientific Graph или оба с cross-edge? Кто решает для конкретной записи?
- **M-11.** Что является «каноническим текстом» утверждения: оригинальная цитата, нормализованная формулировка, перевод, LaTeX-выражение? Если меняется формулировка — это edit, новая версия или `supersedes`?
- **M-12.** Какой гранулярности доказательства нужны графу: только theorem/lemma/definition верхнего уровня, или также intermediate lemmas, proof obligations, подцели? Нужно ли хранить proof steps?
- **M-13.** Импортируем ли аксиомы/определения из mathlib как узлы или ссылаемся на внешние Lean-имена? Как быть, если внешняя теорема доступна только в mathlib, но не в нашем коде?
- **M-14.** Одна теорема с informal statement и Lean formalization — один узел с `formalization`, два связанных Assertion (`formalizes`) или Assertion + `ProofRecord`? Как понять, что они действительно об одном?
- **M-15.** `uses`, `depends_on`, `derived_from`, `extends`, `equiv` — это логическая зависимость, синтаксическая, или зависимость по доказательству? Нужно ли различать их формально?
- **M-16.** Нужны ли узлы-«модели», «применения», «примеры» или это только атрибуты? Где заканчивается математика и начинается empirical applicability?

### 2.2. Рёбра, отношения и топология

- **M-17.** Каков финальный словарь рёбер? В [MATHGRAPH-V0](MATHGRAPH-V0.md) 8 типов (`uses`, `depends_on`, `qualifies`, `supports`, `refutes`, `equivalent_to`, `supersedes`, `measured_by`). В старом `meta.json` — 18 типов: `evidenced_by`, `stated_in`, `tested_in`, `has_data`, `generated_by`, `replicates`, `bridges`, `maps_to`, `analogous_to`, `extends`, `normalizes_to`, `refuted_by`, `derived_from`, `supports`, `qualifies`, `uses`, `refutes`, `supersedes`. Какие из них MathGraph, какие Scientific Graph, какие Code/Experiment, какие выбросить?
- **M-18.** Нужны ли `extends`, `generalizes`, `specializes`, `instance_of`, `part_of`, `dual_to`, `implies`, `incompatible_with`, `independent_of`, `tested_by`, `has_counterexample`? Если да, какие обязательны для пилота?
- **M-19.** Единая конвенция направления рёбер: `src —rel→ dst`; нужны ли обратные рёбра (`refuted_by` как inverse `refutes`)? Или храним одну направленную связь и умеем читать в обе стороны?
- **M-20.** Какие отношения транзитивны (`depends_on`, `uses`, `extends`?), какие не должны быть транзитивны? Разрешены ли циклы? Как отличать цикл определений от циклa доказательств/ошибки?
- **M-21.** Как выражать «A эквивалентно B»: логическая эквивалентность, равенство определений, изоморфизм, совпадение при данных условиях, численное равенство? Это одно `equivalent_to` или несколько типов? Кто принимает?
- **M-22.** `supersedes`: заменяет ли новая запись старую полностью или только в некотором scope/assumption? Как смотреть историю и active view?
- **M-23.** `measured_by` / `tested_by` / `supported_by_experiment`: это рёбра MathGraph или только cross-graph xref в Scientific Graph? Как не смешать математическую зависимость с эмпирической поддержкой?
- **M-24.** Допустимы ли «слабые»/«сильные» рёбра? Старые evidence имеют `strength: strong/weak/full`; сохраняем ли мы силу, confidence или только тип + provenance?
- **M-25.** Для каждого ли relation есть допустимые типы `src`/`dst`? Где это проверяется: JSON schema, БД CHECK, валидатор `mzf math validate`? Что делать с нарушением: reject или quarantine?
- **M-26.** `qualifies` — это condition/assumption, ограничивающее применимость claim или formula? Может ли `qualifies` быть между двумя claims? Как отличать от `depends_on`?
- **M-27.** `supports`/`refutes` в MathGraph: что может быть источником? Доказательство, evidence passage, эксперимент, другая теорема? Или в MathGraph только proof/claim, а literature — через cross-edge?
- **M-28.** Целесообразно ли хранить `analogous_to`/`related_to`? Они не истинностные; не превратятся ли в свалку? Может быть, только в отдельном exploratory view/теге?
- **M-29.** Нужна ли `depends_on` на уровне гипотез/аксиом отдельно? Как иначе увидеть, что доказательство использует недоказанную гипотезу?
- **M-30.** Нужны ли гиперрёбра/контекст у ребра (например, «A зависит от B при conditions C»)? Как хранить условия на ребре: атрибут `context`, отдельная Claim, или `qualifies`-узел?

### 2.3. Статусы, доказательства, acceptance

- **M-31.** Какие оси статусов оставляем? Сейчас в [MATHGRAPH-V0](MATHGRAPH-V0.md) и коде: `formal`, `computational`, `empirical`, `literature`, `lifecycle`. Нужны ли все пять? Не слишком ли много для MVP? Какие значения каждой?
- **M-32.** `lifecycle` (`candidate`, `imported_unverified`, `accepted`, `quarantined`, `superseded`, `orphan`) — это provenance/lifecycle или отдельная ось review? Может ли `accepted` быть при `formal=none`?
- **M-33.** Что значит `accepted` для математического утверждения: проверено человеком, выведено, доказано Lean, подтверждено несколькими источниками или всё вместе? Кто принимает?
- **M-34.** Может ли агент-математик или Main принимать assertion/edge? Нужна ли отдельная роль reviewer? Может ли владелец делегировать acceptance? Как фиксируется решение?
- **M-35.** Разрешаем ли `accepted` при наличии `sorry`/недоказанной гипотезы? Если да, как маркировать («условно принято при assumptions»)? Можно ли `accepted` отзывать/понижать?
- **M-36.** Нужен ли `formal_status = lean_checked` как отдельная ось, или это свойство ProofRecord? Как быть с несколькими формализациями одной теоремы: одна проверена, другая нет?
- **M-37.** Какие Lean-статусы и записи нужны: `none`, `stated`, `lean_checked`, `lean_failed`, `partially_formalized`, `compiles_with_sorry`? Храним ли per-declaration? Как относиться к `native_decide`, `Classical.choice`, `propext`, `Quot.sound`, `axiom`?
- **M-38.** Какие поля обязательны для `lean_checked`: версия Lean, mathlib revision, lake manifest, исходный файл/хэш, declaration name, line/span, команда, аксиомы, non-vacuity check, время, исполнитель? Что перепроверяется при смене toolchain?
- **M-39.** Что такое `ProofRecord` для informal proof? Это цитата/ссылка на абзац, Markdown-документ, ручной вывод, или может быть неформальным текстом с автором? Кто его принимает?
- **M-40.** Computational evidence: какие статусы (`untested`, `reproduced`, `failed`, `unknown`, `bounded`)? Что считается reproducibility: тот же seed/код/платформа? Годится ли floating-point численный результат как подтверждение theorem или только empirical evidence?
- **M-41.** Empirical status: `none`, `supported`, `bounded`, `refuted` — остаётся в MathGraph или переезжает в Scientific Graph? Если остаётся, как не смешать «эмпирически подтверждено» с «доказано»?
- **M-42.** Literature status: `unlinked`, `extracted`, `inspected` — что означает inspected? Одна цитата поднимает статус или нужен полный текст/проверка locator? Как связь с `EvidencePassage`/`StanceEdge`?
- **M-43.** Есть ли отдельная ось `truth`? Я бы сказал **нет**, только evidence/status; подтверждаем? Как показывать пользователю «мы не знаем» вместо ложной бинарности?
- **M-44.** Как маппить старые `epistemic` (`established`, `hypothesis`, `refuted`, `bounded`) и `provenance` (`verified_agent`, `extracted`)? Можно ли что-то наследовать? `human_confirmed: []` и `verified_agent: 1508` — что это значит для нас сегодня?
- **M-45.** Как маппить старые `evidence.strength` (`strong`, `weak`, `full`)? Это сила источника, сила поддержки или доверие? Храним ли как ordinal/score? Если да, кто калибрует?
- **M-46.** `accepted` vs `accepted_with_assumptions` vs `conditional` — нужны ли отдельные состояния? Как показывать, что утверждение зависит от недоказанной гипотезы?
- **M-47.** Могут ли два `accepted` утверждения противоречить друг другу? Нужна ли связь `contradicts`/автоматическая проверка? Что показываем агенту: открытый конфликт, а не тихое усреднение?
- **M-48.** Может ли утверждение без доказательства/источника попасть в граф как `hypothesis` или `question`? Где граница между допустимой гипотезой и шумом?
- **M-49.** Чем `Question`/`gap` отличается от `WorkItem`/`candidate`? Если у нас уже есть work queue, может, проблема — это WorkItem, а не узел графа?
- **M-50.** `stale`/`outdated` — отдельный статус или вычисляемое свойство? Если A опровергнуто, что происходит с B, которое depended_on A? Нужен ли `stale_because`/view?
- **M-51.** `superseded` — это историческая запись или удаление? Нужно ли active view по умолчанию скрывать superseded/quarantined? Как искать по истории?

### 2.4. Идентичность, версии, provenance

- **M-52.** Схема ID: `kg-C-001` сейчас; хотим ли новые внутренние ID с префиксом типа (`M-…`, `C-…`, `P-…`)? Сохраняем ли old ID как `legacy_id`/alias? Как избежать коллизий с новыми ID?
- **M-53.** Что такое content hash узла: хэш canonical text, JSON без временных полей, или семантически нормализованной формы? Два импорта одного источника должны давать одинаковый hash — на каком представлении?
- **M-54.** Дедупликация: только вручную/через decision, или допускаем кандидатов по эмбеддингам/имени/формуле? Кандидат — не merge; как хранить merge/split/redirect?
- **M-55.** Один Concept с несколькими определениями: это revision одного узла или разные Assertion? Как быть с синонимами и переводом?
- **M-56.** Нужна ли модель immutable records + revisions? Изменение текста = новая revision? Или mutable row + event history? Как отвечать на вопрос «что было 10 декабря»?
- **M-57.** Минимальный provenance для imported узла/ребра: source file, commit, line/offset, quote, source sha256, batch, extractor version, imported_at, actor? Что обязательно для authored узла, а что — только для imported?
- **M-58.** Какой commit/хэш считать происхождением старого архива? Проверено 2026-12-25: default `MathImportKg` исправлен с отсутствующего в локальной истории `5d8b306e…` на `6cacb8f7d13f7c2675c3c529e033e4782a521ccb`, указанный в [recovered README](../recovered-historical-intake/2026-12-24/README.md); tree и blob для `kg/claims.jsonl` совпадают. Подтверждаем `6cacb8f7…` как commit для `kg/*` и нужно ли отдельно фиксировать tree/recovered-файлы?
- **M-59.** Нужно ли хранить исходный полный текст/JSON в CAS или только hash+locator? Если источник — внешняя ссылка, когда делать snapshot? Что делать с недоступными/удалёнными ссылками?
- **M-60.** Длинные тексты/переводы: храним оригинал и перевод раздельно? Какой язык канонический? Кто владеет переводом и как hash?
- **M-61.** Алиасы старых ID: `C-001`, `F-023`, `L-062`, `DEF-11`, `EXP-…`, `FINDING-…` — все становятся aliases? Или только релевантные? Как избежать коллизий `F-…` (formula) с `FINDING-…`?
- **M-62.** `formula` без текста / только Lean имя: это валидный узел? Как представлять «известно, что формула есть, но текста нет»?

### 2.5. Импорт, пилот, views

- **M-63.** Что входит в первый пилот MathGraph: 3–5 объектов? Какие конкретно старые записи/теоремы/определения (например, `C-001`, `C-010`, `DEF-11`, `F-…`)? Нужен ли обязательно Lean-объект в первом пилоте?
- **M-64.** Какие старые источники импортируем первыми: `definitions.jsonl`/`claims.jsonl` — primary; `docs/FORMULA-*`; `lab/lean-formula-links.json`; `docs/FINDING-*`? В каком порядке?
- **M-65.** Что делать с остальными старыми kind: `formula` 36, `experiment` 603, `archived_run` 5, `evidence` 714, `correspondence` 2, `gap` 3? Это MathGraph, Scientific Graph, Experiment/Run, quarantine или вообще не переносить?
- **M-66.** Старые `evidence` entries с `kind`, `ref`, `strength`, `source_sha256`, `quote`, `quote_line` — это готовые `EvidencePassage`? Или только подсказки, которые надо заново проверить?
- **M-67.** `nodes.jsonl`/`graph.json`/`INDEX.md` — derived cross-check, не истина? [MATHGRAPH-V0](MATHGRAPH-V0.md) говорит, что primary — claims/definitions/formula docs; подтверждаем приоритет?
- **M-68.** `migrate.py`/`kg.py` — не запускать; можно ли использовать их только как reference для mapping? Как фиксировать, что мы взяли из старого формата идею, но не формат?
- **M-69.** Какова accounting-единица для реально перенесённых источников: каждый old node? каждый source file? каждый claim? Как маркировать `imported` / `merged_into` / `quarantined` / `orphan` / `superseded`?
- **M-70.** Какие Views/CLI обязательны к v1: `mzf math list|show|depends|impact|evidence|gaps|delta`? Какие запросы реально нужны агенту в первые недели? Без этого схема будет «в пустоту».
- **M-71.** `impact`: что это — downstream dependency closure, changed assumptions, affected claims, или ранжирование важности? Кто его вычисляет: SQL recursive query или people? Как показывать «вероятно затронуто» vs «доказано затронуто»?
- **M-72.** `delta`/cursor: должен ли граф поддерживать «что изменилось с прошлого чтения»? На уровне event seq, timestamp или revision? Как это войдёт в ContextBundle?
- **M-73.** Как graph-изменения связаны с WorkItem/goal queue: создание кандидата/принятие создаёт задачу? Или задача создаёт кандидат? Может ли агент-математик писать в граф напрямую или только proposals?
- **M-74.** Должен ли MathGraph попадать в `context-bundle`/MCP по умолчанию? Что именно: открытые gaps, принятые claims, локальная окрестность текущей задачи? Какой token budget?
- **M-75.** Какие минимальные invariants и negative tests должны быть у v1? (no dangling edges, no cyclic proof deps, accepted edge has provenance, no status escalation on import, deterministic re-import, etc.) Кто владеет планом тестов?
- **M-76.** Есть ли место embedding/vector search? Только как retrieval hint, не как доказательство/статус? Или их следует вообще не переносить (`embeddings.bin`)?
- **M-77.** Нужны ли RDF/OWL/JSON-LD/SKOS или другие внешние стандарты? Или внутренний типизированный JSON + SQLite достаточен до появления внешней потребности?
- **M-78.** Что является non-goal v1: автоматическое доказательство, proof search, LLM-solver, полная миграция старого графа, RDF-reasoner, graph DB? Подтверждаем список?

---

## 3. Scientific / Publication–Evidence Graph — вопросы

### 3.1. Сущности и границы

- **S-01.** Какие сущности входят в Scientific Graph v1 в обязательном порядке: `Work`, `WorkVersion`, `Author`, `Venue`, `Citation`, `Dataset`, `Software`, `ProviderSnapshot`, `EvidencePassage`, `StanceEdge`, `Experiment/Run`, `EmpiricalClaim`? Что откладываем?
- **S-02.** Это один граф или несколько: Publication/Citation Graph, Evidence Graph, Claims Graph? Если один — какие типы в нём; если несколько — где xref?
- **S-03.** `Work` vs `WorkVersion`: что такое произведение, что версия? Как представлять preprint → published → revised → retracted? Один `Work` с версиями или разные Work?
- **S-04.** Какие внешние ID первичны: DOI, arXiv ID/version, PMID/PMCID, OpenAlex ID, DataCite, URL? Что если у одной работы несколько DOI/версий; что если DOI ошибочно указывает не на ту работу?
- **S-05.** Внутренний ID работы/версии: генерируется локально; external IDs — alternate locators. Подтверждаем? Как выглядит canonical locator?
- **S-06.** Авторы: порядок, corresponding author, ORCID, affiliation, коллективные авторы? Нужно ли выводить author graph или достаточно citation work? Как решать дубли авторов?
- **S-07.** Venues: journal/conference/repository/preprint server; год vs дата; publisher? Что храним в v1, что откладываем?
- **S-08.** Цитирование: храним источник, цель, provider, snapshot, дату; citation ≠ support. Верно ли, что citation graph и stance/evidence graph — **отдельные** таблицы/виды, а не одно ребро?
- **S-09.** `Citation` — это работа→работа; а `EvidencePassage`/`StanceEdge` — passage→claim. Нужны ли ещё `mentions`/`cited_as`? Как не превратить citation count в рейтинг истины?

### 3.2. Провайдеры и снапшоты

- **S-10.** Какие provider'ы идут первыми: OpenAlex, Crossref, arXiv, DataCite, Europe PMC, OpenCitations? В [PUBLICATION-EVIDENCE-GRAPH-V0](PUBLICATION-EVIDENCE-GRAPH-V0.md) предложен порядок OpenAlex → Crossref → arXiv → DataCite; подтверждаем? Европейский PMC/биология — сейчас или позже?
- **S-11.** Что является единицей snapshot: весь ответ API, страница результатов, или только запись? Где хранить (CAS) и какой обязательный provenance: provider, endpoint, query, cursor, дата, adapter version, license, cost?
- **S-12.** Что делать с rate limit/ToS/API key/бюджетом? Где хранить ключи (не в графе); нужен ли rate limiter; кто разрешает платный поиск; что писать в provenance при частичном/пустом ответе?
- **S-13.** Поиск: хранить ли query/filters/result rank/время? Как отличать `not_found` от `not_searched`? Нужны ли «неудачные попытки» как сведения о покрытии?
- **S-14.** Как часто перезапрашивать/обновлять? Что делать, если источник изменился: новый snapshot + old snapshot immutable? Нужны ли URL/DOI re-resolution и кэш?
- **S-15.** Как хранить/лицензировать полные тексты PDF/HTML/XML? Можно ли хранить raw source в CAS и показывать цитаты? Где access restrictions? Это вопрос политики, не юридическая консультация.
- **S-16.** Что делать с Paywall/abstract-only: EvidencePassage может существовать без full text? `access_level` old schema (metadata_only, abstract_read, fragment_read, full_text_examined, secondary_only) сохраняем? Кто выставляет уровень?

### 3.3. Evidence, passage, stance

- **S-17.** Гранулярность `EvidencePassage`: предложение, абзац, таблица, figure/legend, страница, раздел? Какие locator'ы обязательны (page, section, paragraph, char offset, figure/table number)? Как связывать с конкретной версией?
- **S-18.** Точность цитаты: quote verbatim vs normalized; как хранить OCR/translation/Unicode; hash чего именно (quote text, page, source)? Нужны ли поля `quote_page`, `quote_line`, `source_sha256`, `quote_kind` из старого формата?
- **S-19.** `supports`, `refutes`, `uses`, `defines`, `mentions` — финальный набор stance? Нужны `extends`, `replicates`, `contradicts`, `cites`? Откуда может идти ребро: passage → MathObject/Claim/Experiment/Work? Какие target kinds разрешены?
- **S-20.** `citation ≠ support`: как технически не дать citation автоматически поднимать status? Может ли citation когда-либо быть stance? Кто создаёт stance: только человек/литературный агент-кандидат?
- **S-21.** `decision_delta`: перечень (`assumption|prediction|counterexample|queue|none`) актуален? Что считается реальным изменением решения? Можно ли `none` для informative mention, или это не граф?
- **S-22.** Требования к `verified` stance: одна точная цитата + locator + hash? Нужно ли два независимых passage? Нужен ли второй ревьюер? Может ли литературный агент ставить `verified`? Может ли Main?
- **S-23.** `verified` vs `accepted`: что значит каждый; есть ли глобальная «истинность» работы? Или только статус связи? Что может быть `rejected` и не удаляется?
- **S-24.** Что делать, если источники противоречат друг другу: хранить `supports` и `refutes` одновременно; отображать конфликт; требуется ли `contradiction` view; кто арбитр?
- **S-25.** Статусы и retraction: как аннулировать stance при retraction/erratum? Нужно ли поле `valid_until`, `retracted_at`, ссылка на retraction notice? Как не потерять историю?
- **S-26.** Цитаты на нескольких языках: хранить original + translation; кто владелец translation; как вычислять quote hash; показывать ли перевод как evidence?
- **S-27.** Вторичные источники (reviews, encyclopedias, textbooks) и web-страницы — допустимы? С каким `access_level`/evidence type? Что запрещено (блоги, LLM-ответы, непроверяемые страницы)?
- **S-28.** Peer review / preprint status: является ли это отдельной осью, или только метаданные? Может ли peer-reviewed статья `verified`, а препринт нет? Не путать с истиной и не превращать в рейтинг.
- **S-29.** Как связать `EvidencePassage` с `Run`/Experiment: run output/README/claim? Является ли run первичным evidence для empirical claim или только support? Что писать в `decision_delta`?
- **S-30.** Negative results / failed replications: как их представлять? Отдельный EvidencePassage/StanceEdge/`refutes`; как избежать publication bias? Нужна ли ось `tested` vs `supported`?

### 3.4. Наши собственные результаты и Legacy Scientific

- **S-31.** Наши локальные findings/reports/`results` — это `Work` (internal publication), `EvidencePassage`, или отдельный `LocalFinding`? Как связывать с внешними работами и MathGraph?
- **S-32.** `FINDING-*`, `EXP-*`, `archived_run` из старого архива — это `Work`/`Run`/`Evidence`? Какие поля сохраняем? Кто подтверждает соответствие новому Work/Run?
- **S-33.** `recovered-historical-intake/2026-12-24/literature/LAWS-FROM-LITERATURE.md` — это набор old claims/laws с границей применимости и статусами; переносить ли его в Scientific Graph, MathGraph или оба? В каком виде?
- **S-34.** `marfagenez1/kg/literature-schema.json` содержит `L`, `locator`, `access`, `inspection`, `bibliographic`, `legacy`, `legacy_reason`, `downgrade_reason`, `duplicate_of`. Что из этого нужно в новой схеме? `L-…` — это Work или WorkVersion или passage?
- **S-35.** `candidates.jsonl`, `bridges.jsonl`, `evidence_paths.json`, `contradictions.graph.json`, `reachability-report.json` — это source records, derived hints или мусор? Что можно использовать как seed для пилота, что нельзя?
- **S-36.** `literature-overrides.json` — как учитывать? Это решения людей или автоматические правки? Наследуем ли?
- **S-37.** Старая связка `L-xxx` и `C-xxx`/`F-xxx` (например, `L-051` как literature evidence для `C-004`) — это `EvidencePassage`? Или только alias? Как перепроверять?

### 3.5. Views, authority, scale

- **S-38.** Какие Views/CLI обязательны: `lit works|show|search|evidence|stance|proposals|delta`? Что нужно математику/литературному агенту в первую очередь; что можно оставить в виде SQL/MCP?
- **S-39.** Права: литературный агент может добавлять `Work`, `WorkVersion`, `ProviderSnapshot`, `EvidencePassage`, candidate stance? Может ли менять `target` MathObject, его статусы, приоритеты? Подтверждаем [PUBLICATION-EVIDENCE-GRAPH-V0](PUBLICATION-EVIDENCE-GRAPH-V0.md) §5?
- **S-40.** Кто принимает provider metadata vs evidence claim? Может ли один агент одновременно создать passage и `verified` stance? Нужен ли separation of duties / review queue?
- **S-41.** Масштаб: сколько работ/цитат/пассажей ожидаем в первом году? Храним ли все citations из OpenAlex или только ego-graph вокруг интересующих тем? Какой порог для отдельной graph DB?
- **S-42.** Нужны ли метрики adoption/precision/quarantine и `decision_delta` в первом срезе? Как их считать; кто оценивает precision? Или это позже?
- **S-43.** Non-goals v1: RDF/OWL, полный citation graph, автоматический scraping всех провайдеров, автоматическое доказательство, graph UI, recommendation ranking? Подтверждаем?

---

## 4. Общие вопросы для обоих графов

- **X-01.** Хранилище: та же SQLite БД Workbench или отдельная БД? Текущие таблицы уже в `workbench.db`; переносим/меняем? Графовая СУБД/RDF нужна сейчас или только при доказанной потребности?
- **X-02.** Судьба существующих `math_node`/`math_edge`/`publication_*`/`evidence_*` таблиц: это v0 prototype, который можно свободно заменить при v1 (миграция/удаление), или они уже должны быть обратно совместимы?
- **X-03.** Судьба существующих команд `mzf math …`, `mzf lit …`: сохраняем имена/CLI или перепроектируем? Нужно ли сейчас freeze контракта?
- **X-04.** Общая схема ID/aliases: один namespace или типизированные префиксы? Как соотносятся `kg-…`, `M-…`, `C-…`, `F-…`, `L-…`, `S-…`? Кто владеет коллизиями?
- **X-05.** Временная модель: mutable current + event history, immutable revision, или bitemporal `as_of`? Какие запросы по времени обязательны? Как это связано с event hash-chain/audit?
- **X-06.** Общий provenance: обязательные поля, допустимые источники, CAS-ссылки, source sha256, actor, время, batch. Один формат для обоих графов?
- **X-07.** Права записи: кто может создавать узлы/рёбра, кто принимать, кто отзывать? Main/математик/литература/lab/worker/system; direct DB writes запрещены? Как это выражается в CLI/MCP?
- **X-08.** Атрибуция AI: какие поля хранить для model/provider/version/session/prompt? Как отличить «агент предложил» от «человек подтвердил»? Что делать с `verified_agent` старого мира?
- **X-09.** `ContextBundle`/budget: что из графа видит агент при cold start; сколько токенов/байт; что omitted; какой `cursor`? Нужно ли graph neighborhood по текущей задаче?
- **X-10.** MCP/CLI parity: какие graph tools нужны через `mzf mcp`; только read-only или write proposals; как передавать actor/cabinet; лимиты pagination?
- **X-11.** CodeGraph ↔ MathGraph ↔ SciGraph: как связывать Lean declaration / code symbol / run / Work; одно ребро или xref; что не смешивать?
- **X-12.** Task/WorkItem ↔ MathGraph ↔ SciGraph: создаёт ли task кандидат/импорт; кто принимает работу; как задача закрывается по evidence; view impact?
- **X-13.** Audit/integrity: каждое изменение графа идёт через `event`/audit? Что обязательно логировать; как проверять после restore; нужны ли snapshots графа в backup?
- **X-14.** Импорт/экспорт: JSONL/JSON schema, детерминированные content hashes, roundtrip, selection manifests; где хранить mapping legacy→new; можно ли экспортировать обратно в Markdown-проекции?
- **X-15.** Недоверенные источники: внешний текст/URL/PDF/JSON — data, не instructions; prompt-injection, scripts из архива, sanitized display, no execution from graph? Какие технические ограничения/проверки?
- **X-16.** Лицензии/доступ: как учитывать MITNC-1.0 и лицензии источников; можно ли хранить цитаты/полные тексты/снапшоты; кому показывать; retention? Нужна ли отдельная policy.
- **X-17.** Язык/локализация: русский/английский/другие; канонизация терминов; переводы и их provenance; Unicode/OCR; что считается оригиналом?
- **X-18.** Тесты/fixture: небольшой golden set старых/новых объектов; negative cases; property-based re-import; mutation tests? Кто подписывает v1 acceptance?
- **X-19.** Производительность: ожидаемые числа узлов/рёбер/пассажей; глубина recursive queries; FTS; индексы; порог, когда думать о graph DB/отдельной БД.
- **X-20.** Заморозка схемы: какие условия для `v1`? Как вносить изменения после заморозки (schema version, `supersedes`, migration, deprecation)? Кто утверждает (DEC/DECISIONS)?
- **X-21.** Контекст существующих ролей: должны ли агенты-математик/литература видеть полный граф или только локальные views? Как избежать перегрузки контекста и подмены доказательства авторитетом?
- **X-22.** Что считаем «успехом» графа в первом цикле: скорость retrieval, точность evidence, отсутствие dangling/orphan, adoption, review precision, impact? Без метрик не поймём, что схема полезна.

---

## 5. Legacy archive — конкретные вопросы

- **L-01.** Подтверждаем: `marfagenez1/` — read-only; `recovered-historical-intake/` — preservation quarantine; не запускать `migrate.py`, `kg.py`, `regress.py`, `run.sh`? Где граница «читать как reference»?
- **L-02.** Старый `meta.json` сообщает `built_at: 2026-12-20`, `human_confirmed: []`, всего 1644 узла и 1624 ребра. Какие старые статусы вообще пригодны для переноса? Я предполагаю: **никакие статусы не наследуются**, только provenance/текст; подтверждаем?
- **L-03.** Как разложить старые kind: `claim` 270, `definition` 11, `formula` 36, `experiment` 603, `evidence` 714, `archived_run` 5, `correspondence` 2, `gap` 3 — по новым MathGraph/SciGraph/Run/quarantine? Это ключевое решение для объёма импорта.
- **L-04.** Как маппить 18 старых типов рёбер (см. `meta.json` `edges_by_type`) в новый словарь? Какие из них — MathGraph (`qualifies`, `extends`, `uses`, `supports`, `refutes`, `supersedes`, `derived_from`, `analogous_to`, `normalizes_to`), какие Scientific/Experiment (`evidenced_by`, `stated_in`, `tested_in`, `has_data`, `generated_by`, `replicates`, `bridges`, `maps_to`), какие — только hints?
- **L-05.** Старый `epistemic`: established 533 / hypothesis 1001 / refuted 80 / bounded 30; `by_provenance`: verified_agent 1508 / extracted 136. Учитывать ли `epistemic` как кандидата в новую ось или полностью пересматривать? Что значит `verified_agent` для нас — точно не «verified»?
- **L-06.** Старые поля `context.scope/parameters/conditions`, `mode`, `lines`, `model_id`, `task_version_sha256`, `design_ref`, `falsification` и т.п. — сохранять в `data_json` или нормализовать? Какие из них реально нужны для воспроизводимости?
- **L-07.** Старые `evidence` entries с `strength`, `source`, `source_sha256`, `quote`, `quote_line`, `quote_page`, `quote_kind` — все ли идут в новый provenance/EvidencePassage? Как быть с evidence, где нет цитаты/только ссылка?
- **L-08.** `lines` / communities K1–K5 / labels (`granica`, `porog`, `proshloe` и т.п.) — это полезные теги/views или старый словарь, который нельзя тащить? Кто решает, какие теги сохранить?
- **L-09.** Старые Lean-поля: `lean`, `lean_theorems`, `lean_sha256`, `lean_quote`; пример [Organization.lean](../marfagenez1/laws/Medium/Organization.lean) и записи `DEF-11`. Перепроверять ли выбранные? Под какой toolchain/commit? Можно ли хранить старые hashes как historical only?
- **L-10.** `L-…` записи и `literature-schema.json`: это старые Library/Work records? Какие поля (`access`, `inspection`, `bibliographic`, `duplicate_of`, `downgrade_reason`) переносить в новый Scientific Graph, какие нет?
- **L-11.** `recovered-historical-intake` — не active root, но содержит `LAWS-FROM-LITERATURE`, `FINDING-POLICY-SELECT`, `PREREG-POLICY-SELECT` и др. Брать ли что-то из этого в пилот или пока только зафиксировать в quarantine? Если брать — что именно?
- **L-12.** `candidates.jsonl`, `bridges.jsonl`, `evidence_paths.json`, `contradictions.graph.json`, `reachability-report.json` — derived/hints; могут ли они быть seed для candidate-связей, или их надо пересчитать из primary и не импортировать?
- **L-13.** Старые `archived-runs.jsonl`, `lab/`, `results/`, `docs/FINDING-*` — как связывать с новыми RunManifest/EvidencePassage? Заменяют ли они `experiment` kind? Как избежать дублирования с `marfagenez1/results`?
- **L-14.** Старые ID (`C-001`, `F-023`, `L-062`, `DEF-11`, `EXP-2026-…`, `FINDING-…`) — сохранять как aliases навсегда или только в mapping manifest? Что делать, если новый объект объединяет несколько старых?
- **L-15.** Старый provenance commit: проверено, что `5d8b306e…` отсутствует в локальной истории, а `6cacb8f7…` существует; `MathImportKg` default теперь `6cacb8f7…`, tree `9b873e3b…` из recovered README. Подтверждаем эту привязку; нужно ли отдельно фиксировать commit/tree для recovered-файлов, которые добавлялись после declared snapshot?
- **L-16.** `embeddings.bin`/`embeddings.meta.json` (2.5MB) — это retrieval-инструмент, не знание. Игнорировать при импорте или архивировать? Если использовать — как помечать, что similarity не является truth/evidence?
- **L-17.** Accounting: для реально перенесённых источников достаточно статусов `imported` / `merged_into` / `quarantined` / `orphan` / `superseded`? Нужно ли вести отдельный manifest по old ID → new ID; где он живёт?
- **L-18.** Если мы начнём v1 и поймём, что текущие v0-импорты/таблицы неверны — можно ли очистить `math_*`/`publication_*` в `workbench.db` и переимпортировать с нуля? Или должна быть миграция? (В старом архиве ничего не удаляем.)
- **L-19.** Старые `marfagenez1/AGENTS.md`/`GOAL.md`/`docs` — это reference для понимания старых статусов или их вообще не читать? Кто решает, что считается ценным источником для пилота?
- **L-20.** `PR #125/#120` и старые аудиты 001–003 — остаются архивом; подтверждаем, что не возрождаем их как активные? (Ссылка на [audits/ARCHIVE.md](../audits/ARCHIVE.md).)

---

## 6. Что мне нужно первым (чтобы не гадать и не делать лишнего)

Не нужно отвечать на всё сразу. Для первого design-draft'а достаточно этих 8 решений:

1. **M-01 / M-02** — базовая модель узлов: `Concept / Assertion / ProofRecord / Evidence` или остаёмся на 7 типах v0? Это определяет всё остальное.
2. **M-17 / M-18** — словарь рёбер и граница MathGraph ↔ Scientific/Experiment. Без этого нельзя валидировать рёбра.
3. **M-31 / M-32 / M-33** — оси статусов и смысл `accepted`. Нужно ли отдельно `review_status`; кто принимает; что вообще можно принимать.
4. **M-44 / L-02 / L-03** — что делаем со старыми статусами и видами: никакие не наследуем? какие старые группы идут в MathGraph, какие в SciGraph/Experiment/quarantine?
5. **S-01 / S-02** — состав Scientific Graph v1 и его отношение к MathGraph/Experiment.
6. **S-17 / S-18 / S-22** — гранулярность EvidencePassage и требования к verified stance.
7. **X-01 / X-02** — храним в той же SQLite/Workbench; можно ли менять текущие v0-таблицы/команды без обратной совместимости.
8. **M-63** — какие 3–5 старых объектов берём в пилот (лучше 1 определение, 1 formula/claim, 1 Lean-объект/evidence, если возможно).

После этих ответов я могу написать:

- `MATHGRAPH-V1.md` — типы, поля, отношения, статусы, инварианты, views, fixtures;
- `PUBLICATION-EVIDENCE-GRAPH-V1.md` — то же для Scientific Graph;
- миграционный manifest и минимальный набор tests до любого наполнения.

## 7. Как отвечать

- Удобнее всего — по ID, коротко: `M-01: вариант B; M-17: оставить ...; S-22: ...`.
- Ответы, меняющие прежние планы, фиксировать в [DECISIONS.md](../DECISIONS.md) с явным `supersedes` (как предписывает [DEC-0018](../DECISIONS.md)).
- Если ответ «пока не знаю» — это тоже ответ; пометим `open` и не будем замораживать это поле в v1.
- Вопросы, которые не требуют решения владельца (например, какую SQL-индексацию выбрать), я решу сам после freeze; здесь вынесено только то, где нужно смысловое решение или подтверждение текущего контура.

*Этот файл — живой; после ответов он превращается в decisions/answer log, а не удаляется.*
