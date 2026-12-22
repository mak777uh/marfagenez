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

1. `python3 tools/lean_baseline.py` — зафиксировать базу. Пишет снимок в
   `lab/state/lean-baseline/`; работает без индекса.
2. `python3 lab/lean_formula_index.py --commit "$(git rev-parse HEAD)" --dry-run`
   — сначала посмотреть, что получится.

   Индекс **не коммитится**: он собирается из git-дерева закреплённого
   коммита (`--commit` — полный sha, по умолчанию HEAD), поэтому новый модуль
   попадёт в индекс только после коммита. Сборка fail-closed: имя объявления
   обязано быть уникальным во всём `laws/Medium` + `laws/Legacy`, иначе
   `duplicate source declaration names` и rc≠0. Сейчас индекс красный на
   двойниках, пришедших с `Bm*`-модулями, — это долг дерева
   (docs/PROBLEMS.md, P-031: у четырёх инструментов нет настоящего вердикта,
   пока нет входа `lab/state/lean-index`), и Integrator называет его, а не
   обходит.
3. `python3 lab/lean_formula_index.py --commit "$(git rev-parse HEAD)"` —
   материализовать артефакт (путь печатает сам; по умолчанию
   `lab/state/lean-index`).
4. `python3 tools/lean_kg_bridge.py --strict` — 0 ошибок.
5. `python3 checks/lean_graph.py` — 0 ошибок.
6. `python3 checks/lean_lab_contract.py` — у каждой `main_accepted`-связи есть
   `lab_implication`.
7. `python3 tools/lean_research_queue.py` — обновить очередь.
8. `python3 tools/lean_lab_handoff.py` — только готовые предсказания.

Порядок не косметический: мост, `lean_graph` и очередь (шаги 4, 5 и 7)
читают артефакт индекса и без него возвращают rc≠0 с текстом
`no lean index artifact; run lab/lean_formula_index.py first`. База,
контракт лабы и handoff (шаги 1, 6, 8) работают и без артефакта.
Поэтому «инструмент подключён» здесь
означает «не сломан», а не «дерево проверено». Что подключено на самом деле,
показывают две команды:

    python3 checks/accepted_tools_wired.py
    grep -n "lean_" run.sh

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
`axioms` и `declaration_dependencies` не заполнены kernel-экспортом
(их даёт `lab/lean_index_export.py` — локально, вручную, untrusted: он
требует чистого дерева на закреплённом коммите).

`signature_hash` — хэш текста заголовка объявления
(`statement_source_sha256`), а не нормализованного выражения Lean:
совпадение означает «текст не правили», а не «утверждение то же».

---

## Контракт лабораторного следствия

Принятая связь обязана нести `lab_implication` с полями `prediction`,
`observable`, `falsifier`, `conditions`, `units`. Нет следствия — пишется
`no_lab_implication_reason`, и он виден в отчёте. Это проверяет
`checks/lean_lab_contract.py` в preflight, поэтому связь, принятая без
следствия, делает вывод формализатора недоступным для экспериментатора
молча — а так не должно быть.

---

## Запрещено

- импортировать proposal без `--strict`;
- писать в KG `review_status: accepted` из автоматики;
- считать `signature_hash` доказательством идентичности утверждения;
- публиковать эксперимент из теоремы без `falsifier` и `units`;
- выдавать proposal за канон KG: proposal — вход для решения, а не решение;
- «зеленить» индекс переименованием чужих объявлений или правкой
  `laws/Medium.lean`: это правка дерева, а не интеграция.
