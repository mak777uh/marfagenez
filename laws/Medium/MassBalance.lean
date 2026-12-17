import Mathlib

set_option autoImplicit false

/-!
# MassBalance: основа не берётся из ничего — и у жизни есть порог по пище

Шаг основы в `core/src/constraint_dynamics.rs` (цикл 1340, `Q-43`) при включённой оплате
(`Env.pay_base_from_food`, по умолчанию выключена, так что опубликованные прогоны не меняются):

    cᵐ(t+1)        = cᵐ + min (P·(1 − cᵐ/K)) f − δ·cᵐ      (создание оплачено веществом)
    x[FOOD](t+1)   = x[FOOD] − min (P·(1 − cᵐ/K)) f + f_in  (вещество списано, приток внешний)
    x[WASTE](t+1)  = x[WASTE] + δ·cᵐ                        (износ возвращён в вещество)

Теоремы:

* `mass_step_paid` — масса `cᵐ + FOOD + WASTE` за шаг меняется **ровно** на внешний подвод
  `f_in`: учёт замыкается, потому что создание оплачено, а износ возвращён;
* `free_creates` — без оплаты (`stepFree`, прежний учёт) масса **растёт**, хотя вещество не
  тратится: «вещество из ничего» — теорема, а не жалоба (замер `FINDING-2153`: `0.2093023`
  за шаг при неизменном запасе);
* `stepPaid_mono_food` — больше пищи не может дать меньше основы (монотонность по `f`);
* `paid_fixed_of_abundant` — при изобилии пищи стационар прежний, `cstarMass = P·K/(δK+P)`, то
  есть исправление учёта **не переставляет** рабочую точку;
* `starved_fixed` — при голоде стационар `f/δ`;
* `starve_decreases` — если `f < δ·cᵐ`, основа строго убывает: ниже порога пищи жизнь не
  держится сама;
* `food_threshold` — при `f = δ·θ` точка `cᵐ = θ` неподвижна, значит порог жизни по пище —
  `f ≥ δ·θ` (`threshold_pair` собирает обе стороны в один факт).

## Что это даёт и чего не даёт

Даёт: масс-баланс как свойство **модели учёта**, а не кода, и порог по пище как число.
Вместе с `ClosureFixedPoint` это пара: там стационар при бесплатном веществе, здесь — при
оплаченном, и стационар тот же.

Не даёт: ничего о транзиенте (время выхода на стационар); ничего о цене проверки и доходе
(`Q-59`); ничего о многих основах сразу (здесь одна основа и один поток пищи); сохранение
массы при внешней подпитке основы `external_base` не покрыто (её источник вне модели);
перенос на биологию не заявляется (`NC-LF-004`).
-/

namespace Medium

/-- Ёмкостная доля производства: `1 − c/K`. -/
noncomputable def roomMass (K c : ℝ) : ℝ := 1 - c / K

/-- Шаг основы **с оплатой**: создание ограничено наличным веществом и списывается с него. -/
noncomputable def stepPaid (K d P f c : ℝ) : ℝ := c + min (P * roomMass K c) f - d * c

/-- Шаг основы **без оплаты** (прежний учёт): создание из ничего, износ в ничто. -/
noncomputable def stepFree (K d P c : ℝ) : ℝ := c + P * roomMass K c - d * c

/-- Суммарная масса учёта: основа `cᵐ`, вещество `FOOD`, отходы `WASTE`. -/
def massTotal (c f w : ℝ) : ℝ := c + f + w

/-- Неподвижная точка ёмкостного шага `cᵐ* = P·K/(δ·K + P)`. -/
noncomputable def cstarMass (P d K : ℝ) : ℝ := P * K / (d * K + P)

/-- **Учёт замыкается:** масса за шаг меняется ровно на внешний подвод `f_in`. -/
theorem mass_step_paid (K d P f w fin c : ℝ) :
    massTotal (stepPaid K d P f c) (f - min (P * roomMass K c) f + fin) (w + d * c)
      = massTotal c f w + fin := by
  unfold massTotal stepPaid
  ring

/-- Без оплаты масса растёт на `P·(1 − c/K) − δ·c`, хотя вещество не тратится. -/
theorem mass_step_free (K d P f w c : ℝ) :
    massTotal (stepFree K d P c) f w = massTotal c f w + (P * roomMass K c - d * c) := by
  unfold massTotal stepFree
  ring

/-- **Вещество из ничего:** без оплаты масса строго растёт при `δ·c < P·(1 − c/K)`. -/
theorem free_creates {K d P f w c : ℝ} (h : d * c < P * roomMass K c) :
    massTotal c f w < massTotal (stepFree K d P c) f w := by
  rw [mass_step_free]
  linarith

/-- Больше пищи не может дать меньше основы. -/
theorem stepPaid_mono_food {K d P c f₁ f₂ : ℝ} (h : f₁ ≤ f₂) :
    stepPaid K d P f₁ c ≤ stepPaid K d P f₂ c := by
  unfold stepPaid
  have hmin : min (P * roomMass K c) f₁ ≤ min (P * roomMass K c) f₂ := by
    rcases le_total (P * roomMass K c) f₂ with h2 | h2
    · rw [min_eq_left h2]; exact min_le_left _ _
    · have : f₁ ≤ f₂ := h
      rw [min_eq_right (le_trans h h2), min_eq_right h2]
      exact h
  linarith

/-- Неподвижная точка неоплаченного шага: `cstarMass + P·(1 − cstarMass/K) − δ·cstarMass = cstarMass`. -/
theorem cstar_step {P d K : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 ≤ d) :
    cstarMass P d K + P * roomMass K (cstarMass P d K) - d * cstarMass P d K = cstarMass P d K := by
  have hKne : K ≠ 0 := ne_of_gt hK
  have hden : d * K + P ≠ 0 := by
    have : 0 < d * K + P := by
      have h1 : 0 ≤ d * K := mul_nonneg hd (le_of_lt hK)
      linarith
    exact ne_of_gt this
  unfold cstarMass roomMass
  field_simp
  ring

/-- **При изобилии пищи стационар прежний** — оплата не переставляет рабочую точку. -/
theorem paid_fixed_of_abundant {P d K f c : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 ≤ d)
    (hc : c = cstarMass P d K) (hroom : P * roomMass K c ≤ f) :
    stepPaid K d P f c = c := by
  subst hc
  unfold stepPaid
  rw [min_eq_left hroom]
  exact cstar_step hP hK hd

/-- **При голоде стационар `f/δ`**: `f = δ·c` и пища связывает создание. -/
theorem starved_fixed {P d K f c : ℝ} (hf : f = d * c) (hbind : f ≤ P * roomMass K c) :
    stepPaid K d P f c = c := by
  unfold stepPaid
  rw [min_eq_right hbind]
  linarith

/-- **Ниже порога пищи основа строго убывает**: `f < δ·cᵐ ⇒ шаг уменьшает основу`. -/
theorem starve_decreases {K d P f c : ℝ} (h : f < d * c) : stepPaid K d P f c < c := by
  unfold stepPaid
  have hmin : min (P * roomMass K c) f ≤ f := min_le_right _ _
  linarith

/-- **Порог жизни по пище:** при `f = δ·θ` точка `cᵐ = θ` неподвижна. -/
theorem food_threshold {K d P th : ℝ} (hbind : d * th ≤ P * roomMass K th) :
    stepPaid K d P (d * th) th = th := by
  unfold stepPaid
  rw [min_eq_right hbind]
  ring

/-- Обе стороны порога в одном факте: `θ` неподвижна при `f = δ·θ` и убывает ниже него. -/
theorem threshold_pair {K d P th : ℝ} (hbind : d * th ≤ P * roomMass K th) :
    stepPaid K d P (d * th) th = th ∧ ∀ f : ℝ, f < d * th → stepPaid K d P f th < th := by
  refine ⟨food_threshold hbind, ?_⟩
  intro f hf
  exact starve_decreases (by linarith)

end Medium
