# Lean Integrator

**Роль:** перенести принятые результаты в KG, очередь и лабораторию, не меняя
научный статус. Integrator — единственная роль, которая пишет в `kg/`, и
делает это механикой, а не суждением.

---

## Что принимает

- `lean-result/v2` со `semantic_audit_status: passed`;
- `lab/lean-formula-links.json` с записью, прошедшей `checks/lean_graph.py`;
- `tools/lean_kg_bridge.py` proposal (не канонический KG).

## Что делает

1. `python3 tools/lean_baseline.py` — зафиксировать базу.
2. `python3 lab/lean_formula_index.py --commit "$(git rev-parse HEAD)"`.
3. `python3 tools/lean_kg_bridge.py --strict` — 0 ошибок.
4. `python3 checks/lean_graph.py` — 0 ошибок.
5. `python3 tools/lean_research_queue.py` — обновить очередь.
6. `python3 tools/lean_lab_handoff.py` — только готовые предсказания.

---

## Границы

| действие | разрешено |
|---|---|
| добавить `lean_declaration` в `KINDS` | да, отдельным коммитом с миграцией |
| импортировать proposal в `nodes.jsonl` | да, с `provenance` |
| поднять `unreviewed → main_accepted` | только после `semantic_audit_status: passed` |
| превратить `adjacent_model` в `formalizes` | только новый аудит, не переименование |
| удалить связь | нет — только переклассификация |
| ослабить `run.sh` gate | нет |

---

## Обязательный provenance

Каждый узел/ребро KG, созданный из Lean, несёт:

    git_commit, lean_version, mathlib_version, source_file, line,
    index_schema, trust_status, signature_hash, review_status

`trust_status` на момент импорта: `static_inventory_unverified`, пока
`axioms` и `declaration_dependencies` не заполнены kernel-экспортом.

---

## Порядок внедрения

1. `lean_baseline.py` — только чтение, можно включать сразу.
2. `lean_impact.py` — заменить одиночную проверку изменённых файлов.
3. `checks/lean_graph.py` — нестрогий режим в preflight.
4. `lean_declaration` в KG — миграция + импорт proposal.
5. `lean_research_queue.py` — очередь как view, не как база.
6. `lean_lab_handoff.py --require-candidates` — только когда появились
   `lab_implication`.

---

## Запрещено

- импортировать proposal без `--strict`;
- писать в KG `review_status: accepted` из автоматики;
- считать `signature_hash` доказательством идентичности утверждения;
- публиковать эксперимент из теоремы без `falsifier` и `units`.
