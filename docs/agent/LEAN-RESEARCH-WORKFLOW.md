# Lean Research Workflow v1

**Миссия.** Не увеличивать число теорем. Уменьшать математическую
неопределённость, от которой зависит главный вопрос marfagenez: какие свойства
среды и механизмы позволяют системе поддерживать собственную организацию,
менять поведение на основании опыта и участвовать в формировании условий
своего существования.

**Главная метрика:** число новых, корректных и полезных математических
отношений и следствий. Число деклараций — не метрика.

---

## 1. Три режима, которые нельзя смешивать

| режим | вход | выход | что НЕ делает |
|---|---|---|---|
| literature | статья, DOI, цитата | утверждение с локатором | не доказывает и не запускает |
| formal | формула/вопрос + определения | Lean-декларация + предпосылки | не объявляет эксперимент |
| experiment | предсказание + протокол | результат с provenance | не меняет формулу молча |

Один объект может иметь несколько независимых видов поддержки:
`literature_supported`, `formally_proved`, `experimentally_supported`,
`model_derived`, `hypothesis`, `refuted`, `blocked`.
Успех одного режима не повышает статус другого.

---

## 2. Замкнутый цикл

    KG gap / вопрос
        → Mathematical Scout: точная постановка
        → Lean Prover: доказательство или контрпример
        → Independent Auditor: соответствие исходной формуле
        → Integrator: KG + очередь
        → Lab: проверяемое предсказание
        → эксперимент
        → KG: результат и новый gap
        → следующий вопрос

Ни один шаг не принимает результат предыдущего автоматически.

---

## 3. Роли

| роль | продукт | не имеет права |
|---|---|---|
| Scout | `lean-task/v2` с точным утверждением | писать доказательство и принимать его |
| Prover | `lean-result/v2` + Lean-файл | принимать собственную связь с формулой |
| Auditor | независимый `semantic_audit` | доверять rationale автора |
| Integrator | узлы/рёбра KG, очередь | менять научный статус без review |

Один человек/агент не должен одновременно быть Scout, Prover и Auditor для
одной задачи.

---

## 4. Статусы задачи

    scouting_required → ready → claimed → in_progress → done
                                             ↘ blocked
                                             ↘ refuted

`blocked` — полноценный результат: отсутствует определение, единица,
область применимости или источник. Заменять `blocked` слабой теоремой
ради зелёной сборки запрещено.

---

## 5. Статусы результата

    proved | refuted | blocked | partial | duplicate | not_formalizable

`partial` не равен доказательству полной формулы.
`duplicate` — уже доказано в проекте или Mathlib; это не успех.
`not_formalizable` — например F-011, пока `R` не определена операционально.

---

## 6. Классы научного вклада

| класс | смысл | приоритет |
|---|---|---|
| M3 | меняет понимание механизма, даёт различающее предсказание или исключает класс моделей | 1 |
| M2 | новое для проекта следствие, граница, инвариант, контрпример | 2 |
| M1 | строгая формализация уже известного | 3 |

M1 необходим как фундамент, но не считается научным результатом сам по себе.

---

## 7. Обязательная постановка (task)

Поля (см. `docs/agent/schemas/lean-task-v2.schema.json`):

    task_id, created_at, status, priority, axis,
    source_formula_ids, source_question_ids,
    research_question, mathematical_object, domain,
    variables, units, definitions, assumptions, premises,
    target_statement,
    why_it_matters, expected_consequences,
    possible_counterexamples, related_lean_declarations,
    success_criteria, blocked_conditions

Запрещено начинать доказательство, если `mathematical_object`,
`target_statement` или `units` не определены. Это `blocked`,
а не повод придумать определение.

---

## 8. Обязательный результат

Поля (см. `docs/agent/schemas/lean-result-v2.schema.json`):

    task_id, result, m_class,
    lean_declarations, signature_hashes,
    source_formula_ids, relation_types,
    assumptions_used, axioms_used, dependencies,
    proof_build_status, toolchain, commit_sha,
    semantic_audit_status, semantic_audit_reason,
    new_consequences, counterexamples,
    lab_implications, kg_changes,
    limitations, next_step

`relation_types` — только `formalizes`, `proves_under_assumptions`,
`implements`, `adjacent_model`, `weaker_case`, `stronger_than`,
`refutes`, `depends_on`.

---

## 9. Ворота приёмки

1. Задача связана с исследовательским вопросом.
2. Утверждение имеет точные предпосылки и область применимости.
3. Доказательство проходит Lean kernel.
4. Нет `sorry`/`admit`/новых аксиом/`native_decide`-обхода.
5. Нет тавтологии (заключение ≠ гипотеза).
6. Указана точная модель; переменные не отождествлены по имени.
7. Связь с формулой проверена независимо.
8. Затронутые зависимости пересобраны (`lean_impact.py`).
9. Результат внесён в KG с provenance.
10. `blocked` и отрицательные результаты сохранены.

---

## 10. Fail-closed

- Неизвестно ≠ доказано.
- Соседняя модель ≠ формализация.
- Более слабое утверждение ≠ исходное.
- Автоматическая связь — только кандидат.
- `adjacent_model` и `weaker_case` никогда не повышаются до
  `formalizes` без отдельного review.
- `kernel hash` отсутствует ≠ `kernel hash` совпал.

---

## 11. Команды цикла

    # 1. инвентарь и связи
    python3 lab/lean_formula_index.py --commit "$(git rev-parse HEAD)"
    python3 tools/lean_baseline.py
    python3 tools/lean_research_queue.py

    # 2. семантика
    python3 checks/lean_graph.py            # ошибки: 0
    python3 checks/lean_graph.py --strict   # пока 71: граница приёмки

    # 3. влияние изменений
    python3 tools/lean_impact.py --changed laws/Medium/X.lean --run none

    # 4. KG proposal (не канонический KG)
    python3 tools/lean_kg_bridge.py

    # 5. лаборатория
    python3 tools/lean_lab_handoff.py

---

## 12a. Как граф, Lean и лаборатория связаны (карта для новых агентов)

Цель репо (GOAL.md §1): найти систему, которая **развивается, адаптируется и живёт конечный срок** одновременно. «Слон» (GOAL §1a) — система, поддерживающая себя против распада; части: хобот, ноги, желудок, **кожа (границы как состояния — в модели НЕТ, удалена 2026-11-14)**, память, стадо.

Граф `kg/nodes.jsonl` (1218 узлов / 927 рёбер): evidence 623, experiment 427, claim 121, formula 32, definition 10, gap 3, correspondence 2. Формулы несут `math.latex/units/checked`; гэпы — `left/right/missing_relation/required_test`.

Вывод теорем (LEAN-RESEARCH-WORKFLOW §2): KG gap → Scout (`lean-task/v2`) → Prover (`laws/Medium`) → Auditor (`semantic_audit`) → Integrator (KG) → Lab. Инструменты: `tools/lean_research_queue.py`, `tools/lean_frontier.py`, `lab/lean_formula_index.py` (индекс по git-дереву), `lab/lean-formula-links.json` (99 links / 188 adjacent / 41 weaker).

Ввод дизайна эксперимента: `lab_implication` в accepted-связи → `tools/lean_lab_handoff.py` → `experiment-spec/v2` (`lab/schemas/v2/`) → `tools/experiment_prerun.py` (G001–G010) → кампания владельца (`lab/policy/experiment-campaigns.json`) → прогон. Дизайн несёт `metric + units + falsifier + arm + decision_delta + cost + reproducibility`; формула даёт предсказание, граф — контекст (`kg_refs`, `prior_results`, `contradictions`, `gaps`), Lean — предпосылки.

Что искать и добавлять (приоритет по графу):

1. **8 формул без теоремы** (F-002, F-006, F-012, F-014, F-019, F-030 закрыты; F-021, F-028, F-011 заблокированы) — литература, дающая **операциональное определение** недостающих величин (R для F-011, ветвь для F-006, N для F-019), а не ещё одну теорему.
2. **Кожа / границы как состояния** — узла в графе нет; membrane/boundary/compartment — M3-пробел.
3. **Развитие + адаптация + смертность одновременно** — искать работы, где все три свойства в одной системе.
4. **27 неиспользуемых гипотез** — не литература, а работа Integrator/Auditor.
5. **literature_contract R11 (DOI hard-gate)** — каждый DOI должен резолвиться в offline doi-cache, иначе phantom-citation.

Правило для lit: добавлять атомы, которые (а) закрывают gap-узел, (б) дают операциональное определение для формулы без теоремы, (в) несут `full_text_examined` с sha256. Не добавлять «ещё одну теорию» без связи к формуле/узлу.

---

## 12. Что запрещено

- формализовать неопределённый объект («жизнь», «эмерджентность», `R`);
- доказывать гипотезу гипотезой;
- ослаблять утверждение молча;
- добавлять предпосылку только чтобы получить PASS;
- считать компиляцию научным результатом;
- переносить `ℝ`-теорему на Rust `f64` без моста;
- удалять историю связей вместо переклассификации.
