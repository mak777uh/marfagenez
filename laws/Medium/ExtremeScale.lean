import Mathlib

/-!
  F-014: the extreme-noise scale sigma_g*sqrt(2*ln N) is a scale, not a
  universal exact band threshold.

  The canonical record F-014 (docs/FORMULA-ROUND2-F-014.md, kg node F-014)
  states

      delta_c ~ sigma_g * sqrt(2 * ln N)

  and is explicit that this is a large-N tail scale, not an exact threshold:
  the record omits both the failure probability p and the one-sided vs
  two-sided distinction.

  What this file proves over the reals, for sigma_g > 0 and N > 1:

  * extremeScale_pos: the scale is strictly positive;
  * extremeScale_div: the scale divided by sigma_g is sqrt(2*ln N),
    so it is a multiple of the noise scale, not a probability.

  Model and units.  sigma_g is a noise scale (unit 1 in the record), N is
  a count of independent noises (unit 1), the scale has the unit of sigma_g.

  This file does NOT formalize the normal-tail probability statement
  P(M_N > delta) = 1 - Phi(delta/sigma_g)^N, nor the monotonicity or
  unboundedness of the scale; those need the normal CDF or more analysis.
  It formalizes only the positivity and the scaling that the record claims.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- The extreme-noise scale of the record: sigma_g*sqrt(2*ln N). -/
noncomputable def extremeScale (sigma_g N : Real) : Real :=
  sigma_g * Real.sqrt (2 * Real.log N)

/-- The scale is strictly positive. -/
theorem extremeScale_pos (sigma_g N : Real) (hs : 0 < sigma_g) (hN : 1 < N) :
    0 < extremeScale sigma_g N := by
  unfold extremeScale
  apply mul_pos hs
  apply Real.sqrt_pos.mpr
  have hlog : 0 < Real.log N := (Real.log_pos_iff (by linarith)).mpr hN
  linarith

/-- Dividing by the noise scale leaves sqrt(2*ln N): the scale is a
multiple of sigma_g, not a probability. -/
theorem extremeScale_div (sigma_g N : Real) (hs : sigma_g ≠ 0) :
    extremeScale sigma_g N / sigma_g = Real.sqrt (2 * Real.log N) := by
  unfold extremeScale
  field_simp [hs]

end Medium
