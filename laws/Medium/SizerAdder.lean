import Mathlib

/-!
  F-015: sizer / adder / timer are one affine rule with three regimes.

  The canonical record F-015 (docs/FORMULA-ADDER.md, kg node F-015) states

      s_d = a*s_b + b        a = 0 (sizer), 1 (adder), 2 (timer)
      s_b' = (a/2)*s_b + b/2
      stability of the distribution  <=>  |a| < 2
      stationary variance            =  sigma^2 / (1 - (a/2)^2)

  What this file proves over the reals:

  * sizer/adder/timer are the three named cases a = 0, 1, 2;
  * the offspring map has fixed point b/(2-a) for a != 2;
  * one offspring step multiplies the error by a/2;
  * the map is a strict contraction when |a| < 2;
  * the stationary variance identity has the closed form
    sigma^2/(1-(a/2)^2) when |a| < 2.

  Model and units.  s_b and s_d are sizes (um), a is a dimensionless ratio,
  b is a size (um), sigma is a size noise scale (um).  The variance is in um^2.

  This formalizes the affine rule and its regimes.  It does not claim that
  marfagenez implements the sizer/adder/timer distinction, and it does not
  measure a biological size distribution.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- The division size rule: s_d = a*s_b + b. -/
noncomputable def divisionSize (a b s_b : Real) : Real := a * s_b + b

/-- The offspring map: s_b' = (a/2)*s_b + b/2. -/
noncomputable def offspringSize (a b s_b : Real) : Real := (a / 2) * s_b + b / 2

/-- The three named regimes of the record. -/
theorem sizer_is_a_zero (b s_b : Real) : divisionSize 0 b s_b = b := by
  simp [divisionSize]

theorem adder_is_a_one (b s_b : Real) : divisionSize 1 b s_b = s_b + b := by
  simp [divisionSize]

theorem timer_is_a_two (b s_b : Real) : divisionSize 2 b s_b = 2 * s_b + b := by
  simp [divisionSize]

/-- The offspring fixed point is b/(2-a), for a != 2. -/
theorem offspring_fixed (a b : Real) (ha : a ≠ 2) :
    offspringSize a b (b / (2 - a)) = b / (2 - a) := by
  unfold offspringSize
  have hden : 2 - a ≠ 0 := sub_ne_zero.mpr (Ne.symm ha)
  field_simp [hden]
  ring

/-- One offspring step multiplies the error by a/2. -/
theorem offspring_error (a b s : Real) (ha : a ≠ 2) :
    offspringSize a b s - b / (2 - a) = (s - b / (2 - a)) * (a / 2) := by
  unfold offspringSize
  have hden : 2 - a ≠ 0 := sub_ne_zero.mpr (Ne.symm ha)
  field_simp [hden]
  ring

/-- The map is a strict contraction when |a| < 2. -/
theorem offspring_contraction (a b s : Real) (ha : |a| < 2) (h : s ≠ b / (2 - a)) :
    |offspringSize a b s - b / (2 - a)| < |s - b / (2 - a)| := by
  have ha2 : a ≠ 2 := by
    intro hEq
    rw [hEq] at ha
    norm_num at ha
  rw [offspring_error a b s ha2, abs_mul]
  have hf : |a / 2| < 1 := by
    rw [abs_div]
    norm_num
    linarith
  have hg : 0 < |s - b / (2 - a)| := abs_pos.mpr (sub_ne_zero.mpr h)
  nlinarith

/-- The stationary variance of the record, in the multiplicative form that
the recursion V = (a/2)^2*V + sigma^2 fixes: V = sigma^2/(1-(a/2)^2). -/
theorem stationary_variance (a sigma : Real) (ha : |a| < 2) :
    sigma ^ 2 = (1 - (a / 2) ^ 2) * (sigma ^ 2 / (1 - (a / 2) ^ 2)) := by
  have hf : |a / 2| < 1 := by
    rw [abs_div]
    norm_num
    linarith
  have hsq : (a / 2) ^ 2 < 1 := by
    rcases abs_lt.mp hf with ⟨h1, h2⟩
    nlinarith [pow_two_nonneg (a / 2)]
  have hden : 1 - (a / 2) ^ 2 ≠ 0 := by linarith
  have h := div_mul_cancel₀ (a := sigma ^ 2) hden
  linarith

end Medium
