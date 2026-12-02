# Lean Research Modules v1 — что добавлено и как это запускать

**Статус:** отдельные модули, НЕ подключены к run.sh, kg/ и lab/ pipeline.
**Дата:** 02.12.2026. **База:** cfe44600 (ветка insurance/F-016).

Цель набора — закрыть разрыв между тремя вещами, которые уже есть в репозитории:

1. инвентарь Lean-деклараций (`lab/lean_formula_index.py`);
2. реестр связей формула↔теорема (`lab/lean-formula-links.json`);
3. научная очередь (`lab/math_backlog.py`, `tools/lean_frontier.py`).

Модули ниже **не заменяют** их и **не пишут** в канонический KG. Они готовят
проверяемые артефакты, которые main может принять или отклонить.

---

## 1. Состав

| файл | что делает | команда |
|---|---|---|
| `tools/lean_baseline.py` | снимок состояния + сверка 308 аудита с 312 реестра | `python3 tools/lean_baseline.py` |
| `tools/lean_impact.py` | обратное транзитивное замыкание импортов; fast/medium/full | `python3 tools/lean_impact.py --changed laws/Medium/X.lean` |
| `tools/lean_kg_bridge.py` | LeanDeclaration-узлы и типизированные рёбра как **proposal** | `python3 tools/lean_kg_bridge.py` |
| `checks/lean_graph.py` | семантический валидатор реестра (fail-closed) | `python3 checks/lean_graph.py` |
| `tools/lean_research_queue.py` | очередь задач из формул без формализации | `python3 tools/lean_research_queue.py` |
| `tools/lean_lab_handoff.py` | принятые теоремы → проверяемые предсказания | `python3 tools/lean_lab_handoff.py` |
| `tools/lean_contract.py` | проверка task/result JSON без внешних зависимостей | `python3 tools/lean_contract.py --selftest` |

Документы ролей и схемы: `docs/agent/LEAN-RESEARCH-WORKFLOW.md`,
`docs/agent/LEAN-SCOUT.md`, `docs/agent/LEAN-PROVER.md`,
`docs/agent/LEAN-AUDITOR.md`, `docs/agent/LEAN-INTEGRATOR.md`,
`docs/agent/schemas/`, `docs/agent/templates/`.

---

## 2. Что каждый модуль НЕ делает

- не меняет `laws/`;
- не меняет `kg/nodes.jsonl`, `kg/kg.py`, `kg/migrate.py`;
- не меняет `run.sh` и не ослабляет существующие gates;
- не повышает `review_status`;
- не публикует задачи в Control Plane;
- не запускает эксперименты.

Артефакты пишутся только в `lab/state/lean-*/` (runtime state).

---

## 3. Проверенные результаты на 02.12.2026

Baseline (после добавления двух Lean-модулей F-001/F-004):

    commit 8929fb90 (insurance/F-016)
    source: 109 Lean files, 836 declarations (regex), 657 theorem/lemma
    sorry=0, admit=0
    KG: 1218 nodes
    links: 83 links + 188 adjacent + 41 weaker = 312
    review: 8 main_accepted, 304 unreviewed
    reconciliation: 308 audit + 4 added = 312; missing 0, duplicates 0, mismatches 0
    added: 4 связи F-016

P3 index (уже существовал): 104 файла, 783 декларации, 32 формулы, 83 links,
13 формул без формализующей связи.

KG bridge: 783 узла `lean:Medium...`, 312 рёбер, 0 ошибок.
Новые модули в индекс попадут только после коммита (индекс строится по git-дереву).

Semantic validator: 0 ошибок, 72 предупреждения; `--strict` даёт 71 ошибку —
ровно столько `formalizes` ещё `unreviewed`. Это не регресс, а
честная граница приёмки.

Queue: 13 формул без формализации, из них 1 `blocked` (F-011: R не определена),
79 `unreviewed` формализующих связей по 17 формулам.

Lab handoff: 8 принятых связей, 0 готовых предсказаний — ни у одной нет
`lab_implication`. Это контрактный пробел, а не ошибка инструмента.

---

## 4. Порядок внедрения (предложение main)

1. Принять `tools/lean_baseline.py` как воспроизводимый baseline.
2. Подключить `tools/lean_impact.py` вместо одиночной проверки изменённых
   файлов; сначала в режиме `--run none`, затем `--run medium`.
3. Подключить `checks/lean_graph.py` в preflight в нестрогом режиме;
   `--strict` включить после независимого аудита 71 `formalizes`.
4. Принять `lean_declaration` в `KINDS` и импортировать proposal
   из `lean_kg_bridge.py` отдельной миграцией.
5. Ввести роли Scout/Prover/Auditor/Integrator по документам.
6. Только после этого — `--require-candidates` в lab handoff и новые
   предсказания для лаборатории.

---

## 5. Ограничения

- `signature_hash` — хэш исходного текста, не kernel-выражения.
  `kernel_statement_hash` пока `null`.
- `axioms` и `declaration_dependencies` в индексе пока `null`:
  их заполняет `lab/lean_index_export.py` (локально, untrusted).
- `tools/lean_impact.py` видит импорты, но не видит `open`/`export`
  и метапрограммы; для полной гарантии нужен периодический `lake build Medium Legacy`.
- Артефакты в `lab/state/` не являются источником истины.
