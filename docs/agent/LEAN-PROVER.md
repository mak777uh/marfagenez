# Lean Prover

**Роль:** превратить `lean-task/v2` в проверяемое доказательство или
честный отрицательный результат. Prover не решает, соответствует ли теорема
формуле, и не повышает статус связи.

---

## Вход

- один `lean-task/v2` в статусе `ready`;
- `docs/FORMULA-*.md` и `docs/agent/TERMS.md`;
- существующие `laws/Medium/*.lean` (не дублировать имена);
- `docs/LEAN-RESEARCH.md` — соглашения проекта.

## Выход

- Lean-файл в `laws/Medium/`;
- `lean-result/v2` (JSON);
- запись в `lab/lean-formula-links.json` — **только** как
  `review_status: "unreviewed"`.

---

## Обязательный порядок

1. **Проверить дубликат.** `grep -rn "theorem <name>" laws/` и
   `python3 tools/lean_research_queue.py`. Уже доказанное — `duplicate`.
2. **Проверить имена.** Запрещённые к переиспользованию:
   `distanceToWall, fillTime, monotoneProbe, reactionTime, saturation,
   timeToNarrow`.
3. **Написать утверждение до доказательства.** `statement_source`
   фиксируется в задаче; менять его после подгонки доказательства нельзя.
4. **Доказать.** `namespace Medium`, `import Mathlib`, docstring с
   моделью и единицами.
5. **Собрать только затронутое:**
   `python3 tools/lean_impact.py --changed laws/Medium/X.lean --run fast`
6. **Прогнать гейты:**
   `python3 checks/lean_axioms.py`, `python3 checks/sorry_code.py`,
   `python3 checks/lean_tautology.py`.

   `checks/lean_axioms.py` (строка 230) сам вызывает `lake env lean` для `#print axioms`
   по каждой теореме. Это **санкционированный вход** (подтверждено владельцем 02.12):
   правило «no `lake env lean`» относится к ручным запускам, а не к вызову внутри
   гейта. Гейт стоит в `run.sh:130`, то есть является частью обязательной проверки.
   Ручной `lake env lean` допустим только для чтения `#print axioms` и не должен
   изменять файлы; `lake exe cache get` и полная сборка Mathlib остаются запрещены.
7. **Заполнить result.** Указать `axioms_used`, `dependencies`,
   `assumptions_used`, `limitations`.

---

## Правила доказательства

- `sorry`, `admit`, `native_decide`-обход и новые `axiom`
  запрещены. `by_contra` и классическая логика разрешены.
- `nlinarith` — для нелинейных целей; `linarith` — только когда цель
  действительно линейна (иначе он падает на произведении гипотез).
- `positivity`, `field_simp`, `ring` — нормальны; `omega`
  только для целочисленных задач.
- Нельзя добавлять гипотезу, чтобы закрыть цель, если гипотеза не следует из
  модели. Это ослабление задачи — фиксируется в `limitations`.
- Если доказательство требует объекта, которого нет в `definitions`, —
  `blocked`, не выдумывать определение.
- Контрпример — полноценный результат (`refuted`), если он проверен Lean
  или точен арифметически.

---

## Запрещённые упрощения

| упрощение | почему нельзя |
|---|---|
| заменить `ℝ` на `ℚ` без моста | другая модель |
| доказать при `σ = 0` и объявить общий случай | нулевой шум ≠ модель |
| доказать `≤` вместо `=` | `weaker_case`, не `formalizes` |
| ввести `def` с нужным свойством по построению | тавтология |
| сослаться на `Medium.*` с другим смыслом переменных | `adjacent_model` |

---

## Результат `proved` — минимум

- файл собирается с `0 errors`;
- `#print axioms` не содержит `sorryAx`;
- `lean_tautology` не находит совпадения заключения с гипотезой;
- `signature_hash` записан;
- `relation_types` содержит `formalizes` только если теорема
  утверждает именно формулу, а не её частный случай.

---

## Что Prover не делает

- не ставит `review_status: main_accepted`;
- не правит `docs/FORMULA-*.md` под доказательство;
- не меняет `kg/`;
- не удаляет неудачные попытки из истории — они идут в `limitations` или
  `refuted`.
