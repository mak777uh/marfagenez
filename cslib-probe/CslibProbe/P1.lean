/-
CSLIB-PROBE · P1 — «бисимуляция ⇒ trace equivalence» на игрушечной паре LTS.

Критерий заморожен в `cslib-probe/PREREG.md` §1. Опора — CSLib по тегу v4.36.0,
модули `Cslib.Foundations.Semantics.LTS.{Bisimulation,TraceEq}`.

Пара нарочно разной мощности (3 состояния против 2). Шаг системы задан одной
функцией `stepNat` на натуральных числах, поэтому обе системы — её ограничения на
`Fin 3` и `Fin 2`, а отношение `r` сравнивает сами числа. Лишнее состояние `2`
в первой системе недостижимо. На `main` (4.37.0-rc2) то же утверждение живёт
в `LTS/Deterministic.lean` под именем `bisim_tfae`; на теге `v4.36.0` такого
файла нет, и «tfae»-направление — `Deterministic.traceEq_iff_simulationEquiv`.
-/
import Cslib.Foundations.Semantics.LTS.Bisimulation
import Cslib.Foundations.Semantics.LTS.TraceEq

namespace CslibProbe

open Cslib
open Cslib.LTS

open scoped Cslib.LTS

/-! ### Игрушечная пара -/

/-- Шаг системы на числах: `0 --a--> 1`, `1 --b--> 1`, всё остальное — тупик. -/
def stepNat (n : ℕ) (μ : Bool) : Option ℕ :=
  if n = 0 ∧ μ = true then some 1 else if n = 1 ∧ μ = false then some 1 else none

/-- Первая система: три состояния, из них `2` недостижимо. -/
def sysA : LTS (Fin 3) Bool where
  Tr s μ s' := stepNat (s : ℕ) μ = some (s' : ℕ)

/-- Вторая система: тот же шаг на двух состояниях. -/
def sysB : LTS (Fin 2) Bool where
  Tr s μ s' := stepNat (s : ℕ) μ = some (s' : ℕ)

/-- Отношение: равенство чисел, то есть соответствие достижимых состояний
(`0↔0`, `1↔1`); состояние `2` первой системы не связано ни с чем. -/
def r : Fin 3 → Fin 2 → Prop := fun s t => (s : ℕ) = (t : ℕ)

instance : sysA.Deterministic where
  deterministic s μ := by
    intro a b ha hb
    have h1 : stepNat (s : ℕ) μ = some (a : ℕ) := ha
    have h2 : stepNat (s : ℕ) μ = some (b : ℕ) := hb
    exact Fin.ext (Option.some.inj (h1.symm.trans h2))

instance : sysB.Deterministic where
  deterministic s μ := by
    intro a b ha hb
    have h1 : stepNat (s : ℕ) μ = some (a : ℕ) := ha
    have h2 : stepNat (s : ℕ) μ = some (b : ℕ) := hb
    exact Fin.ext (Option.some.inj (h1.symm.trans h2))

/-- Шаг либо не определён, либо ведёт в `1`: других исходов у `stepNat` нет. -/
theorem stepNat_some {n k : ℕ} {μ : Bool} (h : stepNat n μ = some k) : k = 1 := by
  unfold stepNat at h
  by_cases h1 : n = 0 ∧ μ = true
  · rw [if_pos h1] at h
    exact (Option.some.inj h).symm
  · rw [if_neg h1] at h
    by_cases h2 : n = 1 ∧ μ = false
    · rw [if_pos h2] at h
      exact (Option.some.inj h).symm
    · rw [if_neg h2] at h
      simp at h

/-- `r` — бисимуляция: обе системы — ограничения одного шага, поэтому переход
одной стороны повторяется другой стороной в том же состоянии. -/
theorem p1_rel_isBisim : IsBisimulation sysA sysB r := by
  rintro s₁ s₂ h μ
  have hnat : (s₁ : ℕ) = (s₂ : ℕ) := h
  constructor
  · rintro s' h'
    have hk : (s' : ℕ) = 1 := stepNat_some h'
    refine ⟨1, ?_, ?_⟩
    · have hstep : stepNat (s₂ : ℕ) μ = some (s' : ℕ) := by
        rw [← hnat]
        exact h'
      simpa [sysB, hk] using hstep
    · change (s' : ℕ) = ((1 : Fin 2) : ℕ)
      simpa using hk
  · rintro s' h'
    have hk : (s' : ℕ) = 1 := stepNat_some h'
    refine ⟨1, ?_, ?_⟩
    · have hstep : stepNat (s₁ : ℕ) μ = some (s' : ℕ) := by
        rw [hnat]
        exact h'
      simpa [sysA, hk] using hstep
    · change ((1 : Fin 3) : ℕ) = (s' : ℕ)
      simpa using hk.symm

/-- **P1 (1).** Бисимуляция влечёт trace-эквивалентность — через их леммы
`IsBisimulation.isSimulation` / `IsBisimulation.flip_isSimulation` и
`IsSimulation.traces_subset` в обе стороны. -/
theorem p1_bisim_imp_traceeq (hb : IsBisimulation sysA sysB r) (h : r (0 : Fin 3) (0 : Fin 2)) :
    TraceEq sysA sysB (0 : Fin 3) (0 : Fin 2) :=
  Set.Subset.antisymm (hb.isSimulation.traces_subset h) (hb.flip_isSimulation.traces_subset h)

/-- **P1 (2).** То же утверждение в форме их «tfae»: для детерминированных LTS
trace-эквивалентность равносильна симуляционной эквивалентности. Получено их
теоремой, а не переписано руками. -/
theorem p1_tfae_on_pair :
    ((0 : Fin 3) ~tr[sysA,sysB] (0 : Fin 2)) ↔ (0 : Fin 3) ≤≥[sysA,sysB] (0 : Fin 2) :=
  Deterministic.traceEq_iff_simulationEquiv _ _

end CslibProbe
