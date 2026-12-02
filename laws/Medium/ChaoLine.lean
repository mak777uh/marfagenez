import Mathlib

/-!
  F-019 / F-006: the Chao critical line is a line in the (Pi, lambda) plane,
  not a universal number.

  The canonical records F-019 and F-006 (docs/FORMULA-ROUND2-F-019.md,
  docs/FORMULA-ROUND2-F-006.md) state the symmetric-division criterion

      Pi * lambda <= 1/6

  and both documents are explicit about what is and is not derived: the
  *dimension* of the product, the *form* of the critical line
  lambda_crit = 1/(6*Pi) and the *classification* of points are verified;
  the constant 1/6 itself is imported from the Chao model and is NOT derived
  there (no equilibrium equation, no discriminant).

  This file formalizes exactly that verified part, and nothing more:

  * critical_rate: Pi * lambda = 1/6 with Pi > 0 gives lambda = 1/(6*Pi);
  * critical_rate_antitone: a larger Pi forces a strictly smaller critical
    rate, so 1/6 is not a universal rate threshold;
  * le_criterion_iff: Pi * lambda <= 1/6 is equivalent to
    lambda <= 1/(6*Pi) for Pi > 0 (the classification of points);
  * critical_rate_mul: at the critical rate the product is exactly 1/6.

  Model and units.  Pi is a time (unit s), lambda a rate (unit 1/s), the
  product Pi*lambda is dimensionless.  The constant 1/6 is a hypothesis,
  matching the canonical record; deriving it needs the Chao equilibrium
  equation, which the record does not contain.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- The critical rate of the Chao line, defined for Pi > 0. -/
noncomputable def chaoCriticalRate (Pi : Real) : Real := 1 / (6 * Pi)

/-- On the critical line the product is exactly 1/6, and the rate is the
reciprocal of 6*Pi. -/
theorem critical_rate (Pi lambda : Real) (hPi : 0 < Pi)
    (h : Pi * lambda = 1 / 6) :
    lambda = chaoCriticalRate Pi := by
  unfold chaoCriticalRate
  field_simp [ne_of_gt hPi]
  linarith

/-- A larger characteristic time forces a strictly smaller critical rate:
the criterion is a line, not a universal number. -/
theorem critical_rate_antitone (Pi1 Pi2 : Real) (h1 : 0 < Pi1) (h2 : 0 < Pi2)
    (h : Pi1 < Pi2) :
    chaoCriticalRate Pi2 < chaoCriticalRate Pi1 := by
  unfold chaoCriticalRate
  have h6 : 0 < 6 * Pi1 := by positivity
  have h6b : 0 < 6 * Pi2 := by positivity
  have hlt : 6 * Pi1 < 6 * Pi2 := by nlinarith
  rw [one_div (6 * Pi2), one_div (6 * Pi1), inv_lt_inv₀ h6b h6]
  exact hlt

/-- The classification of points: the criterion Pi*lambda <= 1/6 is the same
as lambda <= 1/(6*Pi) when Pi > 0. -/
theorem le_criterion_iff (Pi lambda : Real) (hPi : 0 < Pi) :
    Pi * lambda <= 1 / 6 ↔ lambda <= chaoCriticalRate Pi := by
  unfold chaoCriticalRate
  rw [le_div_iff₀ (by positivity : 0 < 6 * Pi)]
  constructor <;> intro h <;> nlinarith

/-- At the critical rate the product is exactly 1/6. -/
theorem critical_rate_mul (Pi : Real) (hPi : 0 < Pi) :
    Pi * chaoCriticalRate Pi = 1 / 6 := by
  unfold chaoCriticalRate
  field_simp [ne_of_gt hPi]

/-- The two worked points of the record: Pi = 0.6 s gives 1/3.6 /s, and
Pi = 6 s gives 1/36 /s; the larger Pi gives the smaller rate. -/
theorem critical_rate_examples :
    chaoCriticalRate 0.6 = 1 / 3.6 ∧ chaoCriticalRate 6 = 1 / 36 := by
  constructor <;> unfold chaoCriticalRate <;> norm_num

end Medium
