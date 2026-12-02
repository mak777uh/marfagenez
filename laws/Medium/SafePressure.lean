import Mathlib
set_option autoImplicit false

-- Перенесено в библиотеку 2026-12-02 (T3, план внешнего разбора).
-- СВЯЗИ С ФОРМУЛОЙ НЕТ, и она не выдумана: бленд H(p)=γp²+c/p² понижен самим
-- DQ7N до ПРИБЛИЖЕНИЯ, а формулы с такой моделью в docs/FORMULA-*.md нет.
-- Запись в lean-formula-links.json без formula_id была бы ровно той ошибкой
-- «совпало имя, не модель», которой аудит 02.12 нашёл 159 из 159.
-- Решение о связи принимает дизайнер: docs/PROBLEMS.md P-035.

namespace Medium

-- D-Q7n: бленд-форма скорости гибели H(p) = γ*p² + c/p².
-- Контекст: FINDING-DQ7n. N3: бленд ПОНИЖЕН до приближения (глубину минимума
-- он не предсказывает), но его безусловная математика фиксируется здесь:
-- нижняя грань 2√(γc), достижимость при p*⁴ = c/γ (p* = (c/γ)^(1/4)),
-- строгая антимонотонность левой ветви (ИНВЕРСИЯ: p → 0 ⇒ H → ∞),
-- строгая монотонность правой, мосты на замороженных константах predictions_dq7n.json
-- (γ₄ = 0.65636 — H(0.10)/p² при gb=0.4; B = 0.98 + gb; c₄ = 2.7674e-7).

theorem blend_ge_two_sqrt (γ c p : ℝ) (hγ : 0 < γ) (hc : 0 < c) (hp : 0 < p) :
    2 * Real.sqrt (γ * c) ≤ γ * p ^ 2 + c / p ^ 2 := by
  have h2 : (Real.sqrt γ * p) * (Real.sqrt c / p) = Real.sqrt γ * Real.sqrt c := by
    field_simp
  have h3 : Real.sqrt γ * Real.sqrt c = Real.sqrt (γ * c) :=
    (Real.sqrt_mul hγ.le c).symm
  have hkey : (Real.sqrt γ * p - Real.sqrt c / p) ^ 2
      = γ * p ^ 2 + c / p ^ 2 - 2 * Real.sqrt (γ * c) := by
    have h1 : (Real.sqrt γ * p - Real.sqrt c / p) ^ 2
        = γ * p ^ 2 - 2 * ((Real.sqrt γ * p) * (Real.sqrt c / p)) + c / p ^ 2 := by
      ring_nf
      rw [Real.sq_sqrt hγ.le, Real.sq_sqrt hc.le]
      ring
    rw [h1, h2, h3]
    ring
  have hnn : (0:ℝ) ≤ (Real.sqrt γ * p - Real.sqrt c / p) ^ 2 := sq_nonneg _
  linarith

theorem blend_min_at_pstar (γ c p : ℝ) (hγ : 0 < γ) (hc : 0 < c) (hp : 0 < p)
    (hp4 : p ^ 4 = c / γ) :
    γ * p ^ 2 + c / p ^ 2 = 2 * Real.sqrt (γ * c) := by
  have hg : γ * p ^ 4 = c := by
    rw [hp4]
    field_simp
  have hcp : c / p ^ 2 = γ * p ^ 2 := by
    rw [← hg]
    field_simp
  have hs : Real.sqrt (γ * c) = γ * p ^ 2 := by
    rw [← hg]
    rw [show γ * (γ * p ^ 4) = (γ * p ^ 2) ^ 2 from by ring]
    exact Real.sqrt_sq (mul_nonneg hγ.le (sq_nonneg p))
  rw [hcp, hs]
  ring

theorem blend_anti_mono_left (γ c p1 p2 : ℝ) (hγ : 0 < γ) (hc : 0 < c)
    (h1 : 0 < p1) (h2 : 0 < p2) (h12 : p1 < p2) (h2s : p2 ^ 4 ≤ c / γ) :
    γ * p2 ^ 2 + c / p2 ^ 2 < γ * p1 ^ 2 + c / p1 ^ 2 := by
  have hp2pos : 0 < p2 := lt_trans h1 h12
  have hp21 : 0 < p2 + p1 := by linarith
  have hsq : p1 ^ 2 < p2 ^ 2 := by nlinarith [h12, hp21]
  have hp2sq : 0 < p2 ^ 2 := by positivity
  have hp1sq : 0 < p1 ^ 2 := by positivity
  have h4 : p1 ^ 2 * p2 ^ 2 < c / γ := by
    have e1 : p1 ^ 2 * p2 ^ 2 < p2 ^ 2 * p2 ^ 2 := by nlinarith [hsq, hp2sq]
    have e2 : p2 ^ 2 * p2 ^ 2 = p2 ^ 4 := by ring
    linarith
  have hnum2 : 0 < c - γ * (p1 ^ 2 * p2 ^ 2) := by
    have hglt : γ * (p1 ^ 2 * p2 ^ 2) < γ * (c / γ) :=
      mul_lt_mul_of_pos_left h4 hγ
    have hgc : γ * (c / γ) = c := by field_simp
    linarith
  have hkey : (γ * p1 ^ 2 + c / p1 ^ 2 - (γ * p2 ^ 2 + c / p2 ^ 2)) * (p1 ^ 2 * p2 ^ 2)
      = (p2 ^ 2 - p1 ^ 2) * (c - γ * (p1 ^ 2 * p2 ^ 2)) := by
    field_simp
    ring
  have hnum : 0 < (p2 ^ 2 - p1 ^ 2) * (c - γ * (p1 ^ 2 * p2 ^ 2)) := by positivity
  have hden : 0 < p1 ^ 2 * p2 ^ 2 := by positivity
  have hpos : 0 < (γ * p1 ^ 2 + c / p1 ^ 2 - (γ * p2 ^ 2 + c / p2 ^ 2))
      * (p1 ^ 2 * p2 ^ 2) := by
    rw [hkey]
    exact hnum
  have hX : 0 < γ * p1 ^ 2 + c / p1 ^ 2 - (γ * p2 ^ 2 + c / p2 ^ 2) := by
    nlinarith [hpos, hden]
  linarith

theorem blend_mono_right (γ c p1 p2 : ℝ) (hγ : 0 < γ) (hc : 0 < c)
    (h1 : 0 < p1) (h2 : 0 < p2) (h12 : p1 < p2) (h1s : c / γ ≤ p1 ^ 4) :
    γ * p1 ^ 2 + c / p1 ^ 2 < γ * p2 ^ 2 + c / p2 ^ 2 := by
  have hp2pos : 0 < p2 := lt_trans h1 h12
  have hp21 : 0 < p2 + p1 := by linarith
  have hsq : p1 ^ 2 < p2 ^ 2 := by nlinarith [h12, hp21]
  have hp1sq : 0 < p1 ^ 2 := by positivity
  have h4 : c / γ < p1 ^ 2 * p2 ^ 2 := by
    have e1 : p1 ^ 2 * p1 ^ 2 < p1 ^ 2 * p2 ^ 2 := by nlinarith [hsq, hp1sq]
    have e2 : p1 ^ 2 * p1 ^ 2 = p1 ^ 4 := by ring
    linarith
  have hnum2 : 0 < γ * (p1 ^ 2 * p2 ^ 2) - c := by
    have hglt : γ * (c / γ) < γ * (p1 ^ 2 * p2 ^ 2) :=
      mul_lt_mul_of_pos_left h4 hγ
    have hgc : γ * (c / γ) = c := by field_simp
    linarith
  have hkey : (γ * p2 ^ 2 + c / p2 ^ 2 - (γ * p1 ^ 2 + c / p1 ^ 2)) * (p1 ^ 2 * p2 ^ 2)
      = (p2 ^ 2 - p1 ^ 2) * (γ * (p1 ^ 2 * p2 ^ 2) - c) := by
    field_simp
    ring
  have hnum : 0 < (p2 ^ 2 - p1 ^ 2) * (γ * (p1 ^ 2 * p2 ^ 2) - c) := by positivity
  have hden : 0 < p1 ^ 2 * p2 ^ 2 := by positivity
  have hpos : 0 < (γ * p2 ^ 2 + c / p2 ^ 2 - (γ * p1 ^ 2 + c / p1 ^ 2))
      * (p1 ^ 2 * p2 ^ 2) := by
    rw [hkey]
    exact hnum
  have hX : 0 < γ * p2 ^ 2 + c / p2 ^ 2 - (γ * p1 ^ 2 + c / p1 ^ 2) := by
    nlinarith [hpos, hden]
  linarith

-- Мосты на замороженных константах predictions_dq7n.json (sha256 ad96b526...):
-- γ_pred(gb) = γ₄ * B₄² / B(gb)², B = 0.98 + gb (γ₄=0.65636, B₄=1.38)
theorem gamma02_bridge :
    (0.8977:ℝ) - 0.0001 ≤ 0.65636 * (1.38:ℝ) ^ 2 / (1.18:ℝ) ^ 2
    ∧ 0.65636 * (1.38:ℝ) ^ 2 / (1.18:ℝ) ^ 2 ≤ 0.8977 + 0.0001 := by
  constructor <;> norm_num

theorem gamma08_bridge :
    (0.3945:ℝ) - 0.0001 ≤ 0.65636 * (1.38:ℝ) ^ 2 / (1.78:ℝ) ^ 2
    ∧ 0.65636 * (1.38:ℝ) ^ 2 / (1.78:ℝ) ^ 2 ≤ 0.3945 + 0.0001 := by
  constructor <;> norm_num

-- Hmin_blend_pred² = 4·γ₄·c₄ (c₄ = 2.7674e-7): 2√(γ₄c₄) = 8.5239e-4 (frozen)
theorem hmin04_sq_bridge :
    (0.00085:ℝ) ^ 2 ≤ 4 * (0.65636 * 0.00000027674)
    ∧ 4 * (0.65636 * 0.00000027674) ≤ (0.00086:ℝ) ^ 2 := by
  constructor <;> norm_num

-- p*⁴ = c₄/γ₄ (frozen p*_pred = 0.02548193816839575)
theorem pstar04_bridge :
    (0.02548:ℝ) ^ 4 ≤ 0.00000027674 / 0.65636
    ∧ 0.00000027674 / 0.65636 ≤ (0.02549:ℝ) ^ 4 := by
  constructor <;> norm_num

#print axioms blend_ge_two_sqrt
#print axioms blend_min_at_pstar
#print axioms blend_anti_mono_left
#print axioms blend_mono_right
#print axioms gamma02_bridge
#print axioms gamma08_bridge
#print axioms hmin04_sq_bridge
#print axioms pstar04_bridge

end Medium
