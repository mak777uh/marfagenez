/-
# Порог платёжеспособности формы (F-004)

Формула F-004 сравнивает доход формы с её содержанием:

    income(p) = c_y · σ · p · f̄
    cost(p)   = f₀ + μ·n + κ·n²/p

Здесь `p` — число форм в группе, доход линеен по `p`, а стоимость
содержит фиксированную часть `B = f₀ + μ·n` и часть `C/p`, убывающую
с ростом `p` (`C = κ·n²`). Форма жива, пока `income(p) ≥ cost(p)`.

Обозначим `I₀ = c_y·σ·f̄`. Тогда условие равносильно

    B + C/p ≤ I₀·p   ⇔   I₀·p² − B·p − C ≥ 0        (при p > 0)

и, поскольку `I₀ > 0`, множеству живых соответствует `p ≥ p*`, где

    p* = (B + √(B² + 4·I₀·C)) / (2·I₀)

— единственный положительный корень. Это ровно то утверждение, которое нужно
формализовать; оно доказано для `p > 0`, `I₀ > 0`, `B ≥ 0`,
`C ≥ 0`.

**Граница модели.** В аудите связей три связи F-004 были сняты как
`ДРУГАЯ_МОДЕЛЬ`: `netPerStep = income − maintenance − damageRate·repairCost`
описывает организм (`core/src/organism.rs`), а не форму. Теоремы ниже
описывают именно доход/расход формы и не должны склеиваться с организмом по
совпадению имён.

Единицы: `I₀`, `B`, `C` — доход/стоимость в единицу времени,
`p` — безразмерное число форм.
-/
import Mathlib

namespace Medium

noncomputable section

/-- Доход формы при масштабе `p`: `I₀·p`. -/
def formIncome (I0 p : ℝ) : ℝ := I0 * p

/-- Содержание формы: `B + C/p`. -/
def formCost (B C p : ℝ) : ℝ := B + C / p

/-- Форма жива, если доход не меньше содержания. -/
def formAlive (I0 B C p : ℝ) : Prop := formCost B C p ≤ formIncome I0 p

/-- Порог `p* = (B + √(B² + 4·I₀·C)) / (2·I₀)`. -/
def formThreshold (I0 B C : ℝ) : ℝ :=
  (B + Real.sqrt (B ^ 2 + 4 * I0 * C)) / (2 * I0)

/-- Разложение квадратного трёхчлена на корни. -/
theorem form_quadratic_factor (B C I0 p : ℝ) (hI : 0 < I0) (hC : 0 ≤ C) :
    I0 * p ^ 2 - B * p - C
      = I0 * (p - (B + Real.sqrt (B ^ 2 + 4 * I0 * C)) / (2 * I0))
            * (p - (B - Real.sqrt (B ^ 2 + 4 * I0 * C)) / (2 * I0)) := by
  have hs : (Real.sqrt (B ^ 2 + 4 * I0 * C)) ^ 2 = B ^ 2 + 4 * I0 * C :=
    Real.sq_sqrt (by nlinarith)
  have hs' : (Real.sqrt (I0 * C * 4 + B ^ 2)) ^ 2 = B ^ 2 + 4 * I0 * C := by
    rw [show I0 * C * 4 + B ^ 2 = B ^ 2 + 4 * I0 * C by ring]; exact hs
  field_simp
  ring_nf
  rw [hs']
  ring

/-- Порог положителен при `I₀ > 0`. -/
theorem formThreshold_pos (I0 B C : ℝ) (hI : 0 < I0) (hB : 0 ≤ B) (hC : 0 < C) :
    0 < formThreshold I0 B C := by
  have hs : 0 < Real.sqrt (B ^ 2 + 4 * I0 * C) :=
    Real.sqrt_pos.mpr (by nlinarith)
  have h2 : 0 < B + Real.sqrt (B ^ 2 + 4 * I0 * C) := by linarith [hB]
  unfold formThreshold
  exact div_pos h2 (by linarith)

/-- Порог является корнем уравнения `I₀·p² − B·p − C = 0`. -/
theorem formThreshold_root (I0 B C : ℝ) (hI : 0 < I0) (hC : 0 ≤ C) :
    I0 * (formThreshold I0 B C) ^ 2 - B * formThreshold I0 B C - C = 0 := by
  have h := form_quadratic_factor B C I0 (formThreshold I0 B C) hI hC
  rw [h]
  simp only [formThreshold]
  ring

/-- **Основная теорема F-004.** При `p > 0` форма жива тогда и только
тогда, когда масштаб не меньше порога. -/
theorem formAlive_iff_threshold (I0 B C p : ℝ)
    (hI : 0 < I0) (hC : 0 ≤ C) (hp : 0 < p) :
    formAlive I0 B C p ↔ formThreshold I0 B C ≤ p := by
  set s := Real.sqrt (B ^ 2 + 4 * I0 * C) with hsdef
  set r := (B + s) / (2 * I0) with hrdef
  set r2 := (B - s) / (2 * I0) with hr2def
  have hs2 : s ^ 2 = B ^ 2 + 4 * I0 * C := Real.sq_sqrt (by nlinarith)
  have hsb : B ≤ s := by nlinarith [Real.sqrt_nonneg (B ^ 2 + 4 * I0 * C)]
  have hr2 : r2 ≤ 0 := by
    rw [hr2def]
    apply div_nonpos_of_nonpos_of_nonneg _ (by linarith)
    nlinarith
  have hpr2 : 0 < p - r2 := by linarith
  have hfac : I0 * p ^ 2 - B * p - C = I0 * (p - r) * (p - r2) := by
    rw [hrdef, hr2def]
    field_simp
    ring_nf
    rw [hs2]
    ring
  have hmul : B + C / p ≤ p * I0 ↔ 0 ≤ I0 * p ^ 2 - B * p - C := by
    have hdiv : B + C / p = (B * p + C) / p := by field_simp
    rw [hdiv, div_le_iff₀ hp]
    constructor <;> intro h <;> nlinarith
  have halive : formAlive I0 B C p ↔ 0 ≤ I0 * p ^ 2 - B * p - C := by
    have h1 : formAlive I0 B C p ↔ B + C / p ≤ p * I0 := by
      simp [formAlive, formCost, formIncome, mul_comm]
    rw [h1, hmul]
  have hthr : formThreshold I0 B C = r := by rw [hrdef]; rfl
  rw [halive, hfac, hthr]
  constructor
  · intro h
    by_contra hc
    have hc' : p - r < 0 := by have := not_le.mp hc; linarith
    have hneg : I0 * (p - r) * (p - r2) < 0 :=
      mul_neg_of_neg_of_pos (mul_neg_of_pos_of_neg hI hc') hpr2
    linarith
  · intro h
    have h1 : 0 ≤ p - r := by linarith
    exact mul_nonneg (mul_nonneg hI.le h1) hpr2.le

/-- Множество живых масштабов — полупрямая `[p*, ∞)`. -/
theorem formAlive_of_threshold_le (I0 B C p : ℝ)
    (hI : 0 < I0) (hC : 0 ≤ C) (hp : 0 < p)
    (h : formThreshold I0 B C ≤ p) : formAlive I0 B C p :=
  (formAlive_iff_threshold I0 B C p hI hC hp).mpr h

/-- Ниже порога форма не выживает. -/
theorem not_formAlive_of_lt_threshold (I0 B C p : ℝ)
    (hI : 0 < I0) (hC : 0 ≤ C) (hp : 0 < p)
    (h : p < formThreshold I0 B C) : ¬ formAlive I0 B C p := by
  intro halive
  have := (formAlive_iff_threshold I0 B C p hI hC hp).mp halive
  linarith

end

end Medium
