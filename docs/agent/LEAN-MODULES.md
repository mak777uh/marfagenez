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

## 3. Проверенные результаты на 02.12.2026 (обновлено после 7 модулей)

Baseline (снимок tools/lean_baseline.py, HEAD ee91d484, ветка insurance/F-016):

    source: 119 Lean files, 905 declarations (regex), 718 theorem/lemma
    sorry=0, admit=0
    KG: 1218 nodes
    links: 99 links + 188 adjacent + 41 weaker = 328
    review: 8 main_accepted, 320 unreviewed
    reconciliation: audit 308 + added 20 = registry 328; missing 0, duplicated 0,
                    verdict/section mismatches 0

Добавлено формализатором 02.12 (7 модулей, 58 деклараций, все собираются):

    laws/Medium/DamagePlateau.lean         F-002,  16 декл
    laws/Medium/NoveltyEntropy.lean        F-030,   6 декл
    laws/Medium/StrengthenedIdentities.lean          5 декл
    laws/Medium/WideFormsTwo.lean                    7 декл
    laws/Medium/WideFormsThree.lean                  7 декл
    laws/Medium/PriceIdentity.lean         F-012,  11 декл
    laws/Medium/ChaoLine.lean              F-019/F-006, 6 декл

Каждый модуль: lake build <module> rc=0; #print axioms только
[propext, Classical.choice, Quot.sound]; sorry_code 0; lean_tautology 0;
lean_graph 0 errors; lean_contract --result ok.

Semantic validator: 0 ошибок, 72 предупреждения; --strict даёт 95 ошибок —
столько formalizes ещё unreviewed. Это не регресс, а честная граница
приёмки. W003: index commit != HEAD — индекс отстал, пересборка зона Integrator.

Queue: 11 формул без формализации (F-002, F-006, F-012, F-019, F-030 закрыты),
из них 1 blocked (F-011: R не определена).

Lab handoff: 8 принятых связей, 8 готовых предсказаний (все 8 получили
lab_implication 02.12), 0 not_ready.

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
