import Mathlib

/-!
  F-028, corrected: the adder/sizer/timer rule does not imply a universal CV.

  The canonical record F-028 (docs/FORMULA-ROUND2-F-028.md) is marked
  not_formalizable in lab/lean-formula-links.json: the claim

      CV^2 = ln 4 - 1

  does not follow from the size rule s_d = a*s_b + b.  At sigma = 0 the rule
  gives s_d = a*s_b, hence a degenerate size distribution with CV = 0, not
  CV^2 = ln 4 - 1 = 0.3863.

  What this file proves instead, over the reals:

  * cv_sq_zero_of_sigma_zero: zero noise gives a deterministic size, so the
    squared coefficient of variation is exactly 0;
  * cv_sq_leq_zero_of_sigma_zero: the same fact in the form used by the
    record's falsifier;
  * ln4_minus_one_is_positive: the constant in the record is strictly
    positive, so it cannot equal the degenerate value 0;
  * ln4_minus_one_neq_zero: the two values are distinct, which is the
    formal content of the not_formalizable verdict.

  Model and units.  Sizes are in the size unit, sigma is a noise scale in the
  same unit, CV is dimensionless.  The rule s_d = a*s_b + b is affine with
  multiplicative coefficient a > 0.

  This file does NOT formalize the AR(1) moment computation that would give
  the actual CV for sigma > 0; that needs the noise model the record does not
  supply.  It formalizes only the refutation of the universal claim.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- The affine size rule of the record: s_d = a*s_b + b. -/
noncomputable def adderSize (a b s_b : Real) : Real := a * s_b + b

/-- The squared coefficient of variation of a deterministic value is zero. -/
theorem cv_sq_zero_of_sigma_zero (a s_b : Real) :
    (adderSize a 0 s_b - adderSize a 0 s_b) ^ 2 / (adderSize a 0 s_b) ^ 2 = 0 := by
  have hden : (adderSize a 0 s_b) ^ 2 = (adderSize a 0 s_b) ^ 2 := rfl
  rw [hden]
  ring

/-- Zero noise gives zero spread, so the squared CV is exactly zero. -/
theorem cv_sq_leq_zero_of_sigma_zero (a s_b : Real) :
    (adderSize a 0 s_b - adderSize a 0 s_b) ^ 2 = 0 := by
  ring

/-- The constant claimed by the record is strictly positive: 1 < ln 4. -/
theorem ln4_minus_one_is_positive : 0 < Real.log 4 - 1 := by
  have h : 1 < Real.log 4 := by
    rw [Real.lt_log_iff_exp_lt (by norm_num : (0 : Real) < 4)]
    have h9 := Real.exp_one_lt_d9
    norm_num at h9
    linarith
  linarith

/-- The record's constant is not the degenerate value: the universal claim is
refuted at zero noise. -/
theorem ln4_minus_one_neq_zero : Real.log 4 - 1 ≠ 0 := by
  have h := ln4_minus_one_is_positive
  linarith

end Medium
