import Mathlib

/-!
  F-003: the root law of damage self-limitation.

  The canonical record F-003 (kg node F-003, checked by run FINDING-309) states

      lambda*D^2 + mu0*D = delta/(1 - h)          equilibrium: growth = mortality
      D* = ( -mu0 + sqrt(mu0^2 + 4*lambda*delta/(1-h)) ) / (2*lambda)

  What this file proves over the reals, for lambda > 0, mu0 >= 0, delta > 0
  and h < 1 (so K = delta/(1-h) > 0):

  * damageK_pos: the equilibrium load K = delta/(1-h) is positive;
  * damageRoot_pos: the closed form D* is strictly positive;
  * damageRoot_eq: D* is exactly the positive root of
    lambda*D^2 + mu0*D = K.

  Model and units.  D is the damage load (unit 1), lambda a damage rate
  (1/s), mu0 a baseline mortality (1/s), delta an input rate (1/s), h a
  retention share (unit 1).  K has unit 1.

  The record also gives two approximate regimes (linear and root); those
  approximations are NOT formalized here, only the exact root identity.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- The equilibrium load K = delta/(1-h). -/
noncomputable def damageK (delta h : Real) : Real := delta / (1 - h)

/-- The closed form of the record for the equilibrium load. -/
noncomputable def damageRoot (lam mu0 K : Real) : Real :=
  (-mu0 + Real.sqrt (mu0 ^ 2 + 4 * lam * K)) / (2 * lam)

/-- The equilibrium load is positive when the input is positive and h < 1. -/
theorem damageK_pos (delta h : Real) (hd : 0 < delta) (hh : h < 1) :
    0 < damageK delta h := by
  unfold damageK
  exact div_pos hd (by linarith)

/-- The closed form is strictly positive. -/
theorem damageRoot_pos (lam mu0 K : Real) (hl : 0 < lam) (hK : 0 < K) (hm : 0 <= mu0) :
    0 < damageRoot lam mu0 K := by
  unfold damageRoot
  have hsq0 : 0 <= mu0 ^ 2 + 4 * lam * K := by nlinarith
  have hsq := Real.sq_sqrt hsq0
  have hsqrt : 0 <= Real.sqrt (mu0 ^ 2 + 4 * lam * K) := Real.sqrt_nonneg _
  have h4 : 0 < 4 * lam * K := by positivity
  have hgt : mu0 ^ 2 < mu0 ^ 2 + 4 * lam * K := by linarith
  have hlt : mu0 < Real.sqrt (mu0 ^ 2 + 4 * lam * K) := by
    nlinarith
  have hnum : 0 < -mu0 + Real.sqrt (mu0 ^ 2 + 4 * lam * K) := by linarith
  exact div_pos hnum (by linarith)

/-- The closed form is exactly the positive root of lambda*D^2 + mu0*D = K. -/
theorem damageRoot_eq (lam mu0 K : Real) (hl : lam ≠ 0)
    (hsq0 : 0 <= mu0 ^ 2 + 4 * lam * K) :
    lam * damageRoot lam mu0 K ^ 2 + mu0 * damageRoot lam mu0 K = K := by
  unfold damageRoot
  set r := Real.sqrt (mu0 ^ 2 + 4 * lam * K) with hr
  have hsq : r ^ 2 = mu0 ^ 2 + 4 * lam * K := by
    rw [hr]
    exact Real.sq_sqrt hsq0
  have hden : 2 * lam ≠ 0 := mul_ne_zero (by norm_num) hl
  field_simp [hden]
  nlinarith

end Medium
