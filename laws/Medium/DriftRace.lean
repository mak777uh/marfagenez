import Mathlib

/-!
# DriftRace — диффузионная гонка дрейфа (D-Q7i)

Механика ширины и позиции края жизни в froz-динамике dq7e2, выведенная из первых
принципов и подтверждённая предрегистрированным прогоном D-Q7i (PiQ0/1/3/5 PASS):

- ширина: w = zq·√2/10·p, где p = m·gb — шумовой масштаб (произведение!),
  zq = Φ⁻¹(3/4) ≈ 0.6745 (коэффициент 0.09540, измерено 0.0936-0.0958 при p ≤ 0.02);
- позиция края: δ* = (0.98 + gb)·(e^{ln 6 / CAP} − 1), CAP = 400 (измерено |dev| ≤ 1.3e-4);
- позиция НЕ зависит от p и m; ширина НЕ зависит от m и gb по отдельности (PiQ5,
  размах m 8× при p = 0.01: max|Δw| = 1.6e-5);
- горизонт: w ∝ 1/√CAP (инвариант σ·√CAP, D-Q7b/c), δ* убывает с CAP
  (выходит на ln6·(0.98+gb)/CAP при больших CAP — асимптота, не рост);
- три режима по p: гонка (p ≤ 0.02) / транзиция (0.02 < p ≤ 0.08) / вымирание (0.08 < p).

Файл предназначен для laws/Medium/DriftRace.lean (интеграция: main, протокол MSG-41/43):
здесь `import Medium` + `namespace Medium`; при интеграции import-строка убирается.
-/

namespace Medium

/-! ## Шумовой масштаб и ширина гонки -/

/-- Шумовой масштаб динамики: произведение m·gb (пер-шаговый σ в приращениях c и m_org). -/
def noiseProduct (m gb : ℝ) : ℝ := m * gb

/-- Ширина диффузионной гонки: w = zq·√2/10·p.
    zq — квантиль 3/4 (Φ⁻¹(3/4) ≈ 0.6745); в теоремах — параметр. -/
noncomputable def driftRaceWidth (zq p : ℝ) : ℝ := zq * Real.sqrt 2 / 10 * p

/-- Ширина при произвольном горизонте CAP: w = 2·zq·√2·p/√cap (при cap = 400
    совпадает с driftRaceWidth). -/
noncomputable def driftRaceWidthCap (zq p cap : ℝ) : ℝ :=
  2 * zq * Real.sqrt 2 * p / Real.sqrt cap

theorem driftRaceWidth_zero (zq : ℝ) : driftRaceWidth zq 0 = 0 := by
  simp [driftRaceWidth]

theorem driftRaceWidth_pos (zq p : ℝ) (hz : 0 < zq) (hp : 0 < p) :
    0 < driftRaceWidth zq p := by
  have hs : 0 < Real.sqrt 2 := Real.sqrt_pos.mpr (by norm_num)
  have h10 : (0:ℝ) < 10 := by norm_num
  simp only [driftRaceWidth]
  exact mul_pos (div_pos (mul_pos hz hs) h10) hp

/-- Пропорциональность: ширина линейна по шуму. -/
theorem driftRaceWidth_linear (zq p₁ p₂ : ℝ) (h : p₁ ≠ 0) :
    driftRaceWidth zq p₂ = p₂ / p₁ * driftRaceWidth zq p₁ := by
  simp only [driftRaceWidth]
  field_simp

/-- PiQ5 (структурный итог): ширина зависит только от ПРОИЗВЕДЕНИЯ m·gb.
    Любое разложение шума на m и gb даёт одну и ту же ширину. -/
theorem driftRaceWidth_prod_invariant (zq m₁ gb₁ m₂ gb₂ : ℝ)
    (h : m₁ * gb₁ = m₂ * gb₂) :
    driftRaceWidth zq (noiseProduct m₁ gb₁) = driftRaceWidth zq (noiseProduct m₂ gb₂) :=
  by rw [noiseProduct, noiseProduct, h]

/-- Численный мост: для zq ∈ [0.674, 0.675] коэффициент лежит в [0.0952, 0.0956]. -/
theorem driftRaceWidth_coef_bounds (zq p : ℝ) (hp : 0 ≤ p)
    (h1 : 0.674 ≤ zq) (h2 : zq ≤ 0.675) :
    0.0952 * p ≤ driftRaceWidth zq p ∧ driftRaceWidth zq p ≤ 0.0956 * p := by
  have hA : (1.414:ℝ) < Real.sqrt 2 :=
    (Real.lt_sqrt (by norm_num)).mpr (by norm_num)
  have hB : Real.sqrt 2 < (1.415:ℝ) :=
    (Real.sqrt_lt (by norm_num) (by norm_num)).mpr (by norm_num)
  have hzq0 : (0:ℝ) ≤ zq := le_trans (by norm_num) h1
  have hlo : 0.674 * 1.414 ≤ zq * Real.sqrt 2 := by
    calc 0.674 * 1.414 ≤ zq * 1.414 := mul_le_mul_of_nonneg_right h1 (by norm_num)
      _ ≤ zq * Real.sqrt 2 := mul_le_mul_of_nonneg_left hA.le hzq0
  have hhi : zq * Real.sqrt 2 ≤ 0.675 * 1.415 := by
    calc zq * Real.sqrt 2 ≤ 0.675 * Real.sqrt 2 :=
          mul_le_mul_of_nonneg_right h2 (by positivity)
      _ ≤ 0.675 * 1.415 := mul_le_mul_of_nonneg_left hB.le (by norm_num)
  have h10 : (0:ℝ) < 10 := by norm_num
  constructor
  · have hlo' : (0.952:ℝ) ≤ zq * Real.sqrt 2 :=
      le_trans (by norm_num : (0.952:ℝ) ≤ 0.674 * 1.414) hlo
    have hstep : (0.952:ℝ) * p ≤ (zq * Real.sqrt 2) * p :=
      mul_le_mul_of_nonneg_right hlo' hp
    have hnum : (0.0952:ℝ) * p * 10 = 0.952 * p := by ring_nf
    rw [driftRaceWidth, div_mul_eq_mul_div, le_div_iff₀ h10, hnum]
    exact hstep
  · have hhi' : zq * Real.sqrt 2 ≤ 0.956 :=
      le_trans hhi (by norm_num : (0.675:ℝ) * 1.415 ≤ 0.956)
    have hstep : (zq * Real.sqrt 2) * p ≤ 0.956 * p :=
      mul_le_mul_of_nonneg_right hhi' hp
    have hnum : (0.0956:ℝ) * p * 10 = 0.956 * p := by ring_nf
    rw [driftRaceWidth, div_mul_eq_mul_div, div_le_iff₀ h10, hnum]
    exact hstep

/-! ## Позиция края -/

/-- Позиция края гонки: δ* = (0.98 + gb)·(e^{ln 6 / 400} − 1). Не зависит от p. -/
noncomputable def driftRaceEdge (gb : ℝ) : ℝ :=
  (0.98 + gb) * (Real.exp (Real.log 6 / 400) - 1)

/-- Тот же закон при произвольном горизонте. -/
noncomputable def driftRaceEdgeCap (gb cap : ℝ) : ℝ :=
  (0.98 + gb) * (Real.exp (Real.log 6 / cap) - 1)

/-- Позиция края положительна (верхняя стена достижима за CAP шагов при gb > −0.98). -/
theorem driftRaceEdge_pos (gb : ℝ) (hgb : -0.98 < gb) : 0 < driftRaceEdge gb := by
  have h6 : 0 < Real.log 6 := Real.log_pos (by norm_num)
  have hexp : 1 < Real.exp (Real.log 6 / 400) :=
    Real.one_lt_exp_iff.mpr (div_pos h6 (by norm_num))
  exact mul_pos (by linarith) (sub_pos.mpr hexp)

/-- Монотонность по gb: быстрее деление — правее край (dq7f: дрейф 0.0012-0.0015 ≈ закон). -/
theorem driftRaceEdge_mono (gb₁ gb₂ : ℝ) (h : gb₁ ≤ gb₂) :
    driftRaceEdge gb₁ ≤ driftRaceEdge gb₂ := by
  have h6 : 0 < Real.log 6 := Real.log_pos (by norm_num)
  have hexp : 1 < Real.exp (Real.log 6 / 400) :=
    Real.one_lt_exp_iff.mpr (div_pos h6 (by norm_num))
  have hconst : (0:ℝ) ≤ Real.exp (Real.log 6 / 400) - 1 := sub_nonneg.mpr hexp.le
  have hle : 0.98 + gb₁ ≤ 0.98 + gb₂ := by linarith
  simp only [driftRaceEdge]
  exact mul_le_mul_of_nonneg_right hle hconst

theorem driftRaceEdge_strictMono (gb₁ gb₂ : ℝ) (h : gb₁ < gb₂) :
    driftRaceEdge gb₁ < driftRaceEdge gb₂ := by
  have h6 : 0 < Real.log 6 := Real.log_pos (by norm_num)
  have hexp : 1 < Real.exp (Real.log 6 / 400) :=
    Real.one_lt_exp_iff.mpr (div_pos h6 (by norm_num))
  have hconst : (0:ℝ) < Real.exp (Real.log 6 / 400) - 1 := sub_pos.mpr hexp
  have hlt : 0.98 + gb₁ < 0.98 + gb₂ := by linarith
  simp only [driftRaceEdge]
  exact mul_lt_mul_of_pos_right hlt hconst

/-- PiQ6: позиция края НЕ зависит от шумового масштаба p (ни от m, ни от gb-части шума):
    в формуле члена p просто нет — шум двигает только ширину, не центр. -/
theorem driftRaceEdge_p_indep (gb p₁ p₂ : ℝ) :
    driftRaceEdge gb + 0 * p₁ = driftRaceEdge gb + 0 * p₂ := by simp

/-- Больше горизонт — меньше пер-шаговый край (асимптота ln6·(0.98+gb)/CAP при больших CAP). -/
theorem driftRaceEdgeCap_anti_cap (gb : ℝ) (c₁ c₂ : ℝ)
    (h1 : 0 < c₁) (h2 : 0 < c₂) (h : c₁ ≤ c₂) (hgb : -0.98 ≤ gb) :
    driftRaceEdgeCap gb c₂ ≤ driftRaceEdgeCap gb c₁ := by
  have h6 : 0 < Real.log 6 := Real.log_pos (by norm_num)
  have hc : Real.log 6 / c₂ ≤ Real.log 6 / c₁ := by
    rw [div_eq_mul_inv, div_eq_mul_inv]
    refine mul_le_mul_of_nonneg_left ?_ h6.le
    exact (inv_le_inv₀ h2 h1).mpr h
  have he : Real.exp (Real.log 6 / c₂) ≤ Real.exp (Real.log 6 / c₁) :=
    Real.exp_le_exp.mpr hc
  have hpos : (0:ℝ) ≤ 0.98 + gb := by linarith
  simp only [driftRaceEdgeCap]
  refine mul_le_mul_of_nonneg_left ?_ hpos
  exact sub_le_sub_right he 1

theorem driftRaceEdge_eq_cap400 (gb : ℝ) : driftRaceEdgeCap gb 400 = driftRaceEdge gb := rfl

/-! ## Горизонт: ширина ∝ 1/√CAP (инвариант σ·√CAP как следствие) -/

theorem driftRaceWidthCap_eq (zq p : ℝ) :
    driftRaceWidthCap zq p 400 = driftRaceWidth zq p := by
  have hsq : Real.sqrt ((20:ℝ) ^ 2) = 20 := Real.sqrt_sq (by norm_num)
  have h400 : ((20:ℝ) ^ 2) = 400 := by norm_num
  rw [h400] at hsq
  simp only [driftRaceWidthCap, driftRaceWidth, hsq]
  ring

theorem driftRaceWidthCap_anti (zq p c₁ c₂ : ℝ)
    (hzq : 0 ≤ zq) (hp : 0 ≤ p) (h1 : 0 < c₁) (h2 : 0 < c₂) (h : c₁ ≤ c₂) :
    driftRaceWidthCap zq p c₂ ≤ driftRaceWidthCap zq p c₁ := by
  have hs : Real.sqrt c₁ ≤ Real.sqrt c₂ := Real.sqrt_le_sqrt h
  have hinv : (Real.sqrt c₂)⁻¹ ≤ (Real.sqrt c₁)⁻¹ :=
    (inv_le_inv₀ (Real.sqrt_pos.mpr h2) (Real.sqrt_pos.mpr h1)).mpr hs
  have hK : (0:ℝ) ≤ 2 * zq * Real.sqrt 2 * p := by positivity
  simp only [driftRaceWidthCap, div_eq_mul_inv]
  exact mul_le_mul_of_nonneg_left hinv hK

/-- Ширина линейна по шуму при любом горизонте. -/
theorem driftRaceWidthCap_linear (zq p₁ p₂ cap : ℝ) (h : p₁ ≠ 0) :
    driftRaceWidthCap zq p₂ cap = p₂ / p₁ * driftRaceWidthCap zq p₁ cap := by
  by_cases hS : Real.sqrt cap = 0
  · simp [driftRaceWidthCap, hS, div_zero, mul_zero]
  · simp only [driftRaceWidthCap, div_eq_mul_inv]
    field_simp [h, hS]

/-! ## Режимы ширины (карта применимости механики) -/

inductive WidthRegime : Type
  | race : WidthRegime        -- p ≤ 0.02: механика точна (PiQ1, z ≤ 0.4)
  | transition : WidthRegime  -- 0.02 < p ≤ 0.08: отбор выживших (PiQ2: p* = 0.08)
  | extinction : WidthRegime -- 0.08 < p: край не существует (P(0.09)=0.14)

noncomputable def widthRegime (p : ℝ) : WidthRegime :=
  if p ≤ 0.02 then WidthRegime.race
  else if p ≤ 0.08 then WidthRegime.transition
  else WidthRegime.extinction

theorem widthRegime_race (p : ℝ) (h : p ≤ 0.02) : widthRegime p = WidthRegime.race := by
  rw [widthRegime, ite_eq_left h]

theorem widthRegime_transition (p : ℝ) (h1 : 0.02 < p) (h2 : p ≤ 0.08) :
    widthRegime p = WidthRegime.transition := by
  rw [widthRegime, ite_eq_right (by linarith), ite_eq_left h2]

theorem widthRegime_extinction (p : ℝ) (h : 0.08 < p) :
    widthRegime p = WidthRegime.extinction := by
  rw [widthRegime, ite_eq_right (by linarith), ite_eq_right (by linarith)]

/-! ## Феноменологические законы (совместимы на [0.0025, 0.08], PiQ3/PiQ4) -/

/-- C1: степенной закон w = a·p^α (фит dq7i: a = 0.04651, α = 0.8378). -/
noncomputable def driftPowerWidth (a α p : ℝ) : ℝ := a * p ^ (α : ℝ)

theorem powerWidth_propto (a α p₁ p₂ : ℝ) (h1 : 0 < p₁) (h2 : 0 < p₂) :
    driftPowerWidth a α p₂ = (p₂ / p₁) ^ (α : ℝ) * driftPowerWidth a α p₁ := by
  have hsplit : ((p₂ / p₁) * p₁) ^ (α : ℝ) = (p₂ / p₁) ^ (α : ℝ) * p₁ ^ (α : ℝ) :=
    Real.mul_rpow (le_of_lt (div_pos h2 h1)) h1.le
  have hsplit2 : (p₂:ℝ) = (p₂ / p₁) * p₁ := by field_simp [h1.ne']
  have key : (p₂:ℝ) ^ (α:ℝ) = ((p₂ / p₁) * p₁) ^ (α:ℝ) := by
    conv_lhs => rw [hsplit2]
  rw [driftPowerWidth, driftPowerWidth, key, hsplit]
  ring

/-- Сублинейность: при α < 1 и p > 1 удельная ширина w/p убывает с ростом p. -/
theorem powerWidth_slope_declines (a α p : ℝ)
    (ha : 0 < a) (hα : α < 1) (hp : 1 < p) :
    driftPowerWidth a α p / p < driftPowerWidth a α 1 := by
  have hexp : p ^ ((α:ℝ) - 1) < p ^ (0:ℝ) :=
    Real.rpow_lt_rpow_of_exponent_lt hp (by linarith)
  rw [Real.rpow_zero] at hexp
  have hkey : p ^ ((α:ℝ) - 1) = p ^ (α:ℝ) * p⁻¹ := by
    have hstep : p ^ ((α:ℝ) - 1) = p ^ ((α:ℝ) + (-(1:ℝ))) := by congr 1
    rw [hstep, Real.rpow_add (by linarith), Real.rpow_neg (by linarith) 1, Real.rpow_one]
  have hw1 : driftPowerWidth a α 1 = a := by
    simp [driftPowerWidth, Real.one_rpow]
  have hdiv : driftPowerWidth a α p / p = a * p ^ ((α:ℝ) - 1) := by
    rw [hkey, driftPowerWidth, div_eq_mul_inv]
    ring
  rw [hdiv, hw1]
  have hstep : a * p ^ ((α:ℝ) - 1) < a * 1 := mul_lt_mul_of_pos_left hexp ha
  rwa [mul_one] at hstep

/-- C2 (излом, отвергнут по бритве PiQ4, оставлен как запись): ниже излома линейно,
    выше — степенно. -/
noncomputable def kinkWidth (p : ℝ) : ℝ :=
  if p ≤ 0.02 then 0.09457 * p else 0.00193 * (p / 0.02) ^ (0.7567 : ℝ)

theorem kinkWidth_low (p : ℝ) (h : p ≤ 0.02) : kinkWidth p = 0.09457 * p := by
  rw [kinkWidth, ite_eq_left h]

theorem kinkWidth_high (p : ℝ) (h : 0.02 < p) :
    kinkWidth p = 0.00193 * (p / 0.02) ^ (0.7567 : ℝ) := by
  rw [kinkWidth, ite_eq_right (by linarith)]

end Medium

#print axioms Medium.driftRaceWidth
#print axioms Medium.driftRaceEdge
#print axioms Medium.driftRaceWidth_coef_bounds
#print axioms Medium.powerWidth_slope_declines
