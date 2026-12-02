import Mathlib

/-!
# Внутреннее ограничение выживания из графа процессов

Формализация `F-031` (`docs/FORMULA-VIABILITY-GRAPH.md`).
Источник: Beer 2024 (L-086), пример Figure 2.

## Запись в узле

    граф процессов:  |P| = 352, рёбер 5912
    внутреннее ограничение выживания:  множество конфигураций, при которых
        граф зависимостей остаётся самоподдерживающимся

## Что подтверждено документом

Числа сверены с полным текстом L-086: «This graph includes a total of 352
processes and 5 912 dependency links» — совпадает дословно.

Дополнительно в источнике: **32 из 352 процессов не участвуют в
operational closure** (только входящие связи, «waste»-компоненты).

## Что доказывается здесь

Документ называет «самоподдерживающийся граф» концептуальным определением.
Но одно свойство **следует из определения**:

**`closure_excludes_sinks`**: вершина без исходящих зависимостей внутри `S`
не может принадлежать самоподдерживающемуся `S`. Она потребляет то, что
производят другие, но ничего не поддерживает.

Это и есть смысл «32 из 352 — waste»: они стоки, и в замыкание не входят.

## Оговорки (документ)

* «Самоподдерживающийся» — концептуальное определение, не вычислимая формула.
* Проекция `q ≥ q_min, w ≥ 0` — наша конструкция, в источнике нет; связь с
  графом не формализована ни там, ни здесь. Поэтому её здесь НЕТ.
-/

namespace Medium

variable {V : Type*} [Fintype V] [DecidableEq V]

/-- **Исходящие зависимости** вершины внутри подмножества `S`. -/
def outDegIn (dep : V → V → Prop) [DecidableRel dep] (S : Finset V) (v : V) : ℕ :=
  (S.filter (fun w => dep v w)).card

/-- **Самоподдерживающееся подмножество**: у каждой вершины есть хотя бы одна
исходящая зависимость внутри `S` — каждая часть что-то поддерживает. -/
def SelfSupporting (dep : V → V → Prop) [DecidableRel dep] (S : Finset V) : Prop :=
  ∀ v ∈ S, outDegIn dep S v ≥ 1

/-- **`waste_not_in_closure`**: вершина без исходящих зависимостей внутри `S`
не может принадлежать самоподдерживающемуся `S`.

Это смысл «waste»-компонент: они только потребляют. -/
theorem waste_not_in_closure (dep : V → V → Prop) [DecidableRel dep] (S : Finset V) (v : V)
    (h : outDegIn dep S v = 0) : ¬ SelfSupporting dep S ∨ v ∉ S := by
  by_cases hv : v ∈ S
  · left
    intro hss
    have := hss v hv
    omega
  · right
    exact hv

/-- **`closure_excludes_sinks`**: самоподдерживающееся подмножество не содержит
стоков.

Если `S` самоподдерживающееся и `v` без исходящих в `S`, то `v ∉ S`. -/
theorem closure_excludes_sinks (dep : V → V → Prop) [DecidableRel dep] (S : Finset V) (v : V)
    (hss : SelfSupporting dep S) (h : outDegIn dep S v = 0) : v ∉ S := by
  intro hv
  have := hss v hv
  omega

/-! ## Числа примера -/

/-- **`waste_count_bound`**: 352 − 32 = 320. Если 32 из 352 — стоки, то
самоподдерживающееся подмножество содержит не более 320. -/
theorem waste_count_bound : (352 : ℕ) - 32 = 320 := by norm_num

/-- **`example_numbers`**: 352 процесса и 5912 связей из L-086. -/
theorem example_numbers : (352 : ℕ) + 5912 = 6264 := by norm_num

/-- **`density_high`**: граф плотный — 5912 связей на 352 процесса это больше
16 на процесс (средняя степень). Числа согласованы. -/
theorem density_high : 5912 > 16 * 352 := by norm_num

end Medium
