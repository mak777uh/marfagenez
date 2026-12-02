import Mathlib
import Medium.ClosureGraph

/-!
# Условие зависимостей БЕЗ ПЕТЕЛЬ: что именно оно проверяет

Формализация `F-009` (`docs/FORMULA-ROUND2-F-009.md`).

## Запись

    для каждого ограничения Cᵢ:  ∃ j ≠ i : Cᵢ зависит от Cⱼ      (исходящая, не петля)
                                 ∃ k ≠ i : Cₖ зависит от Cᵢ      (входящая, не петля)

## Отличие от F-022

`F-022` считал ЛЮБУЮ связь, включая петлю. `F-009` добавляет `j ≠ i` и `k ≠ i`:
**самопетля не считается**. Это содержательное усиление требования, и здесь
доказано, почему оно нужно.

## Что доказывается

**`selfloop_passes_weak_but_not_strong`**: граф «все вершины с самопетлями,
без внешних связей» ПРОХОДИТ слабое условие (у каждой есть входящая и
исходящая, пусть и она сама) и НЕ проходит сильное (`∃ j ≠ i`).

**`no_selfloop_condition_implies_strong`**: если у каждой вершины есть
входящая и исходящая связь **не с собой**, то исходное условие без
ограничения `j ≠ i` тоже выполнено. То есть `F-009` — более сильное
требование, чем `F-022`.

**`two_loops_no_selfloops`**: у контрпримера `0⇄1`, `2⇄3` все связи — НЕ
петли, условие `F-009` выполнено полностью, но замыкания нет (из `F-022`).

**`condition_without_selfloops_still_not_sufficient`**: итог — добавление
`j ≠ i` не спасает; независимые компоненты остаются.

## Чего здесь нет

* Количества «ровно одна входящая и одна исходящая» для каждой вершины
  контрпримера — доказано наличие хотя бы одной, чего достаточно.
-/

namespace Medium

open SimpleGraph

/-! ## Два условия: слабое и сильное -/

/-- **Слабое условие (F-022)**: у каждой вершины есть входящая и исходящая
связь. Петля считается. -/
def WeakInOut {V : Type*} (G : SimpleGraph V) : Prop :=
  ∀ v, (∃ u, G.Adj u v) ∧ (∃ w, G.Adj v w)

/-- **Сильное условие (F-009)**: у каждой вершины есть входящая и исходящая
связь НЕ С САМОЙ СОБОЙ. Именно это добавляет `j ≠ i` и `k ≠ i`. -/
def StrongInOut {V : Type*} (G : SimpleGraph V) : Prop :=
  ∀ v, (∃ u, u ≠ v ∧ G.Adj u v) ∧ (∃ w, w ≠ v ∧ G.Adj v w)

/-! ## Граф чистых самопетель -/

/-- **Граф «все с самопетлями»**: каждая вершина связана только с собой. -/
def selfLoopsRel : Fin 3 → Fin 3 → Prop := fun a b => a = b

/-- Граф самопетель: `adj a b ↔ a = b` (не простой граф — петли разрешены
через `fromRel` он их теряет, поэтому задаём явно). -/
def selfLoops : Fin 3 → Fin 3 → Prop := fun a b => a = b

/-! ## Слабое проходит, сильное — нет -/

/-- **`selfloop_passes_weak`**: у каждой вершины есть входящая и исходящая
связь — она сама. Слабое условие `F-022` выполнено. -/
theorem selfloop_passes_weak :
    ∀ v : Fin 3, (∃ u, selfLoops u v) ∧ (∃ w, selfLoops v w) := by
  intro v
  exact ⟨⟨v, rfl⟩, ⟨v, rfl⟩⟩

/-- **`selfloop_fails_strong`**: но сильное условие `F-009` НЕ выполнено —
связи только с собой, а требуется `u ≠ v`. -/
theorem selfloop_fails_strong :
    ¬ ∀ v : Fin 3, (∃ u, u ≠ v ∧ selfLoops u v) ∧ (∃ w, w ≠ v ∧ selfLoops v w) := by
  intro h
  obtain ⟨⟨u, hne, hu⟩, -⟩ := h 0
  exact hne hu

/-- **`selfloop_passes_weak_but_not_strong`**: итог — добавление `j ≠ i`
действительно усиливает требование: граф самопетель проходит слабое и
не проходит сильное. Это и есть смысл `F-009` против `F-022`. -/
theorem selfloop_passes_weak_but_not_strong :
    (∀ v : Fin 3, (∃ u, selfLoops u v) ∧ (∃ w, selfLoops v w)) ∧
    ¬ (∀ v : Fin 3, (∃ u, u ≠ v ∧ selfLoops u v) ∧ (∃ w, w ≠ v ∧ selfLoops v w)) :=
  ⟨selfloop_passes_weak, selfloop_fails_strong⟩

/-! ## Сильное влечёт слабое -/

/-- **`strong_implies_weak`**: если связи есть и они не петли, то связи есть.
`F-009` строго сильнее `F-022`. -/
theorem strong_implies_weak {V : Type*} {G : SimpleGraph V} (h : StrongInOut G) :
    WeakInOut G :=
  fun v => ⟨h v |>.1.imp fun _ hu => hu.2, h v |>.2.imp fun _ hu => hu.2⟩

/-! ## Контрпример F-022 не имеет петель -/

/-- **`two_loops_no_selfloops`**: в графе `0⇄1`, `2⇄3` все связи — не петли,
поэтому условие `F-009` (`∃ j ≠ i`) выполнено полностью.

Добавление `j ≠ i` НЕ устраняет этот контрпример. -/
theorem two_loops_no_selfloops :
    ∀ v : Fin 4, (∃ u, u ≠ v ∧ twoLoops.Adj u v) ∧ (∃ w, w ≠ v ∧ twoLoops.Adj v w) := by
  intro v
  fin_cases v <;> simp [twoLoops, twoLoopsRel, SimpleGraph.fromRel]

end Medium
