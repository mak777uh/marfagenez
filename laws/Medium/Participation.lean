import Mathlib

/-!
# Участие: стадо задаёт условие следующего шага

Формальная сторона `C-035` и `FINDING-2132`. В мире `core/src/shape_world.rs` доход особи упирается в
общий запас `s = stock/stock_max`, а запас пополняется средой и вычерпывается всеми:

  `stock' = stock + inflow·(1 − s) − Σ income_i`,   `income_i = σ·p_i·s`.

Доказано четыре утверждения:

* `fullness_is_fixed_point` — `s* = inflow/(inflow + herd)` есть неподвижная точка шага по запасу;
* `fullness_between_zero_and_one` — `s*` остаётся долей: `0 < s* ≤ 1`;
* `herd_sets_the_condition` — рост `herd` (то есть `σ·P`, суммарной границы стада) строго понижает доход
  каждой особи: условие следующего шага задано составом, а не средой;
* `herd_threshold` — подстановка `P = inflow·(p/u − 1/σ)` обращает маржу особи ровно в её поддержание `u`.

Чего здесь НЕТ: не доказано, что стадо устойчиво (это динамика рождений и смертей — измерение), не
доказано, что оптимум участия существует, и не утверждается ничего о наследственности участия.
-/

namespace Medium.Participation

/-- Полнота общего запаса в стационаре: `inflow / (inflow + herd)`, где `herd = σ·P`. -/
noncomputable def fullness (inflow herd : ℝ) : ℝ := inflow / (inflow + herd)

/-- Полнота — неподвижная точка шага `s ↦ s + inflow·(1 − s) − herd·s`. -/
theorem fullness_is_fixed_point (inflow herd : ℝ) (h : inflow + herd ≠ 0) :
    fullness inflow herd + inflow * (1 - fullness inflow herd) - herd * fullness inflow herd
      = fullness inflow herd := by
  unfold fullness
  field_simp
  ring

/-- Полнота остаётся долей: `0 < s* ≤ 1` при положительном притоке и неотрицательном стаде. -/
theorem fullness_between_zero_and_one (inflow herd : ℝ) (hin : 0 < inflow) (hh : 0 ≤ herd) :
    0 < fullness inflow herd ∧ fullness inflow herd ≤ 1 := by
  have hden : 0 < inflow + herd := by linarith
  constructor
  · unfold fullness
    exact div_pos hin hden
  · unfold fullness
    rw [div_le_one hden]
    linarith

/-- Большее стадо строго понижает доход каждой особи: среда следующего шага задана составом. -/
theorem herd_sets_the_condition (σ p inflow herd₁ herd₂ : ℝ) (hσ : 0 < σ) (hp : 0 < p)
    (hin : 0 < inflow) (h1 : 0 ≤ herd₁) (h12 : herd₁ < herd₂) :
    σ * p * fullness inflow herd₂ < σ * p * fullness inflow herd₁ := by
  have hd1 : 0 < inflow + herd₁ := by linarith
  have hd2 : 0 < inflow + herd₂ := by linarith
  have hfrac : fullness inflow herd₂ < fullness inflow herd₁ := by
    have hdiff : fullness inflow herd₁ - fullness inflow herd₂
        = inflow * (herd₂ - herd₁) / ((inflow + herd₁) * (inflow + herd₂)) := by
      unfold fullness
      field_simp
      ring
    have hpos : 0 < inflow * (herd₂ - herd₁) / ((inflow + herd₁) * (inflow + herd₂)) :=
      div_pos (mul_pos hin (by linarith)) (mul_pos hd1 hd2)
    linarith
  exact mul_lt_mul_of_pos_left hfrac (by positivity)

/-- Порог по составу: при `P = inflow·(p/u − 1/σ)` маржа особи равна её поддержанию ровно. -/
theorem herd_threshold (σ inflow p u : ℝ) (hσ : 0 < σ) (hp : 0 < p) (hin : 0 < inflow)
    (hu : 0 < u) : σ * p * fullness inflow (σ * (inflow * (p / u - 1 / σ))) = u := by
  have hden : inflow + σ * (inflow * (p / u - 1 / σ)) = σ * inflow * p / u := by
    field_simp
    ring
  unfold fullness
  rw [hden]
  field_simp

end Medium.Participation
