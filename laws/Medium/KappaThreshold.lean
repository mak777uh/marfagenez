import Mathlib

/-!
  F-021: the kappa rule has two thresholds, and the reserve pays the deficit.

  The canonical record F-021 (docs/FORMULA-ROUND2-F-021.md) splits the
  assimilation flux J_A: a share kappa*J_A goes to somatic maintenance and
  (1-kappa)*J_A to growth.  The corrected statement (the document was fixed
  after an audit that found the old balance identity false for 0<kappa<1) is:

      no deficit:   kappa*J_A >= J_M   => G = (1-kappa)*J_A, dR/dt = 0
      deficit:      kappa*J_A <  J_M   => G = 0, dR/dt = -(J_M - kappa*J_A)
      exhaustion:   tau_R = R_0 / (J_M - kappa*J_A)
      threshold:    kappa* = J_M / J_A

  This file is deliberately named KappaThreshold and not KappaRule: the
  existing laws/Medium/KappaRule.lean formalizes F-005 (PAL -> 1) and must
  not be shadowed.

  What is proved over the reals, for J_A > 0 and J_M > 0:

  * kappaStar_mul: kappa* * J_A = J_M;
  * no_deficit_iff: kappa*J_A >= J_M is the same as kappa >= kappa*;
  * growth_of_no_deficit and growth_zero_of_deficit: the two branches;
  * deficit_positive: the deficit is strictly positive below the threshold;
  * reserveTime_eq and reserveTime_pos: the exhaustion time and its sign;
  * growth_at_kappaStar and growth_below_kappaStar: the jump of G at kappa*.

  Model and units.  J_A and J_M are powers (J/s), kappa is a share (unit 1),
  R and R_0 are energies (J), t and tau_R are times (s), kappa* is a ratio of
  two powers (unit 1).

  This formalizes the corrected algebra only.  It does not claim that
  marfagenez implements the rule, and it does not formalize the document's
  step-2 balance line, which is still arithmetically wrong: the document
  writes kappa*J_A + (1-kappa)*J_A + Delta = J_A + Delta = J_M, but
  J_A + Delta = J_M + (1-kappa)*J_A, which equals J_M only at kappa = 1.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- The switching threshold kappa* = J_M / J_A. -/
noncomputable def kappaStar (J_A J_M : Real) : Real := J_M / J_A

/-- The growth share: the full (1-kappa) branch when there is no deficit,
and zero when the maintenance share alone is not enough. -/
noncomputable def kappaGrowth (kappa J_A J_M : Real) : Real :=
  if kappa * J_A >= J_M then (1 - kappa) * J_A else 0

/-- The deficit the reserve has to pay, zero when there is none. -/
noncomputable def kappaDeficit (kappa J_A J_M : Real) : Real :=
  if kappa * J_A >= J_M then 0 else J_M - kappa * J_A

/-- The time the reserve lasts, zero when there is no deficit. -/
noncomputable def kappaReserveTime (R_0 kappa J_A J_M : Real) : Real :=
  if kappa * J_A >= J_M then 0 else R_0 / (J_M - kappa * J_A)

/-- At the threshold the share is exactly the ratio of the two powers. -/
theorem kappaStar_mul (J_A J_M : Real) (hA : 0 < J_A) :
    kappaStar J_A J_M * J_A = J_M := by
  unfold kappaStar
  field_simp [ne_of_gt hA]

/-- The no-deficit condition is kappa >= kappa*. -/
theorem no_deficit_iff (kappa J_A J_M : Real) (hA : 0 < J_A) :
    kappa * J_A >= J_M ↔ kappa >= kappaStar J_A J_M := by
  unfold kappaStar
  rw [ge_iff_le, ge_iff_le, div_le_iff₀ hA]

/-- With no deficit the growth branch is the full (1-kappa)*J_A. -/
theorem growth_of_no_deficit (kappa J_A J_M : Real) (h : kappa * J_A >= J_M) :
    kappaGrowth kappa J_A J_M = (1 - kappa) * J_A := by
  unfold kappaGrowth
  simp [h]

/-- Below the threshold the growth branch is zero. -/
theorem growth_zero_of_deficit (kappa J_A J_M : Real) (h : kappa * J_A < J_M) :
    kappaGrowth kappa J_A J_M = 0 := by
  unfold kappaGrowth
  simp [not_le.mpr h]

/-- Below the threshold the deficit is strictly positive. -/
theorem deficit_positive (kappa J_A J_M : Real) (h : kappa * J_A < J_M) :
    0 < kappaDeficit kappa J_A J_M := by
  unfold kappaDeficit
  simp [not_le.mpr h]
  linarith

/-- Below the threshold the reserve lasts R_0 / (J_M - kappa*J_A). -/
theorem reserveTime_eq (R_0 kappa J_A J_M : Real) (h : kappa * J_A < J_M) :
    kappaReserveTime R_0 kappa J_A J_M = R_0 / (J_M - kappa * J_A) := by
  unfold kappaReserveTime
  simp [not_le.mpr h]

/-- With a positive reserve and a deficit the exhaustion time is positive. -/
theorem reserveTime_pos (R_0 kappa J_A J_M : Real) (hR : 0 < R_0)
    (h : kappa * J_A < J_M) :
    0 < kappaReserveTime R_0 kappa J_A J_M := by
  rw [reserveTime_eq R_0 kappa J_A J_M h]
  exact div_pos hR (by linarith)

/-- At the threshold there is no deficit, so growth is (1-kappa*)*J_A,
which equals J_A - J_M. -/
theorem growth_at_kappaStar (J_A J_M : Real) (hA : 0 < J_A) :
    kappaGrowth (kappaStar J_A J_M) J_A J_M = J_A - J_M := by
  have hge : kappaStar J_A J_M * J_A >= J_M := by
    rw [kappaStar_mul J_A J_M hA]
  rw [growth_of_no_deficit (kappaStar J_A J_M) J_A J_M hge]
  have hmul := kappaStar_mul J_A J_M hA
  nlinarith

/-- Just below the threshold growth is zero, so the jump at kappa* is
from 0 up to J_A - J_M. -/
theorem growth_below_kappaStar (kappa J_A J_M : Real) (hA : 0 < J_A)
    (h : kappa < kappaStar J_A J_M) :
    kappaGrowth kappa J_A J_M = 0 := by
  apply growth_zero_of_deficit
  have hlt : kappa * J_A < kappaStar J_A J_M * J_A := by
    exact (mul_lt_mul_of_pos_right h hA)
  rw [kappaStar_mul J_A J_M hA] at hlt
  exact hlt

end Medium
