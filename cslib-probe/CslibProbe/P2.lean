/-
CSLIB-PROBE · P2 — различающая HML-формула для не-бисимулярной пары.

Критерий заморожен в `cslib-probe/PREREG.md` §2. Опора — `Cslib.Logics.HML.Basic`
по тегу v4.36.0.

Пара: `0` (есть `a`-переход) и `1` (переходов нет). Формула «есть `a`-переход»
строится явно (динамический ромб по `a`), а не берётся гипотезой;
не-бисимулярность доказывается разбором перехода, а не ссылкой на их
мета-теорему `theoryEq_eq_bisimilarity`.
-/
import Cslib.Logics.HML.Basic

namespace CslibProbe

open Cslib
open Cslib.LTS
open Cslib.Logic
open Cslib.Logic.Modal

open scoped Cslib.Logic.Modal
open scoped Cslib.Logic.InferenceSystem
open scoped Cslib.LTS

/-- Система: `0 --a--> 1`, у состояния `1` переходов нет. -/
def ltsP2 : LTS (Fin 2) Bool where
  Tr s _μ s' := s = 0 ∧ s' = 1

/-- Модель: та же система, атомов нет (формула использует только модальности). -/
def mP2 : HML.Model (Fin 2) Bool Unit where
  lts := ltsP2
  v := fun _ _ => False

/-- **P2 (1).** Явная различающая формула: динамический ромб «есть `a`-переход»
по единственной метке `true`, с тривиальным продолжением `⊤`. -/
def p2_formula : HML.Proposition Bool Unit :=
  HasDynamicDiamond.dynDiamond true (⊤ : HML.Proposition Bool Unit)

/-- **P2 (2).** `0` удовлетворяет формуле (свидетель — состояние `1`). -/
theorem p2_sat : ⇓Modal[(HML.Model.toModal mP2), (0 : Fin 2) ⊨ p2_formula] := by
  refine (Satisfies.hml_dynDiamond_iff_exists (m := mP2) (s := (0 : Fin 2))
    (μ := true) (φ := (⊤ : HML.Proposition Bool Unit))).mpr ?_
  exact ⟨1, ⟨rfl, rfl⟩, by simp⟩

/-- `1` формуле не удовлетворяет: у него нет ни одного перехода. -/
theorem p2_not_sat : ¬ ⇓Modal[(HML.Model.toModal mP2), (1 : Fin 2) ⊨ p2_formula] := by
  intro h
  have h' := (Satisfies.hml_dynDiamond_iff_exists (m := mP2) (s := (1 : Fin 2))
    (μ := true) (φ := (⊤ : HML.Proposition Bool Unit))).mp h
  obtain ⟨s', htr, -⟩ := h'
  exact absurd htr.1 (by decide)

/-- **P2 (3).** Пара не бисимулярна: из `0 ~ 1` и перехода `0 --a--> 1` следует
`a`-переход из состояния `1`, которого нет. -/
theorem p2_not_bisim : ¬ ((0 : Fin 2) ~[ltsP2] (1 : Fin 2)) := by
  intro h
  obtain ⟨s', htr, -⟩ := Bisimilarity.follow_fst (lts₁ := ltsP2) (lts₂ := ltsP2) (μ := true) h
    (⟨rfl, rfl⟩ : ltsP2.Tr (0 : Fin 2) true 1)
  exact absurd htr.1 (by decide)

end CslibProbe
