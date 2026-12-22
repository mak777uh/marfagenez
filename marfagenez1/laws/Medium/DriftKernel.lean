import Mathlib

set_option autoImplicit false

namespace Medium

/- D-Q7p DriftKernel: analytic kernel of the delta^2/4 invariant.
    Integer bridges use scale 10^15 (c quantities) / 10^9 (moment quantities),
    floors are conservative (under-estimate), thresholds carry +2 rounding margin.
    Frozen source: recon_2166.json sha 4f16d66e..., verdicts_dq7p.json sha 884d6bea... -/

/- analytic seed: log(1+x) <= x for x > -1 (via Mathlib log_le_sub_one_of_pos) -/
theorem log_le_add_one {x : ℝ} (hx : -1 < x) : Real.log (1 + x) <= x := by
  have h0 : (0:ℝ) < 1 + x := by nlinarith
  have h1 : Real.log (1 + x) <= (1 + x) - 1 := Real.log_le_sub_one_of_pos h0
  have h3 : (1:ℝ) + x - 1 = x := by ring
  rw [h3] at h1
  exact h1

/- log((B+delta)/B) <= delta/B with delta/B = 1/1180 (B = 1.18) -/
theorem drift_leading_02 : Real.log (1 + 1 / 1180) <= 1 / 1180 :=
  log_le_add_one (by norm_num)

/- log((B+delta)/B) <= delta/B with delta/B = 1/1380 (B = 1.38) -/
theorem drift_leading_04 : Real.log (1 + 1 / 1380) <= 1 / 1380 :=
  log_le_add_one (by norm_num)

/- log((B+delta)/B) <= delta/B with delta/B = 1/1780 (B = 1.78) -/
theorem drift_leading_08 : Real.log (1 + 1 / 1780) <= 1 / 1780 :=
  log_le_add_one (by norm_num)

/- mu_eff within 0.05% of leading order delta/B (scale 1e9) -/
theorem mu_bridge_02 : abs (847159 - 847457 : ℤ) <= 426 := by decide

/- mu_eff within 0.05% of leading order delta/B (scale 1e9) -/
theorem mu_bridge_04 : abs (724413 - 724637 : ℤ) <= 365 := by decide

/- mu_eff within 0.05% of leading order delta/B (scale 1e9) -/
theorem mu_bridge_08 : abs (561657 - 561797 : ℤ) <= 283 := by decide

/- var_eff within 0.1% of leading order 2p^2/B^2 (scale 1e9) -/
theorem var_bridge_02 : abs (143541 - 143636 : ℤ) <= 146 := by decide

/- var_eff within 0.1% of leading order 2p^2/B^2 (scale 1e9) -/
theorem var_bridge_04 : abs (104957 - 105019 : ℤ) <= 108 := by decide

/- var_eff within 0.1% of leading order 2p^2/B^2 (scale 1e9) -/
theorem var_bridge_08 : abs (63092 - 63123 : ℤ) <= 66 := by decide

/- c_bm (drift term, exact GH moments) within 0.1% of delta^2/4 (scale 1e15) -/
theorem invariant_bridge_02 : abs (249990922 - 250000000 : ℤ) <= 250002 := by decide

/- c_bm (drift term, exact GH moments) within 0.1% of delta^2/4 (scale 1e15) -/
theorem invariant_bridge_04 : abs (249993362 - 250000000 : ℤ) <= 250002 := by decide

/- c_bm (drift term, exact GH moments) within 0.1% of delta^2/4 (scale 1e15) -/
theorem invariant_bridge_08 : abs (249996010 - 250000000 : ℤ) <= 250002 := by decide

/- generic: a strictly positive wall term strictly increases the rate -/
theorem wall_pos {c e : ℤ} (he : 0 < e) : c < c + e := by omega

/- O1 (confirmatory): |c_eig - c*_ref| <= 1% of anchor (scale 1e15) -/
theorem wall_excess_02 : abs (259649929 - 259137707 : ℤ) <= 2591380 := by decide

/- O1 (confirmatory): |c_eig - c*_ref| <= 1% of anchor (scale 1e15) -/
theorem wall_excess_04 : abs (257056061 - 255102999 : ℤ) <= 2551032 := by decide

/- O1 (confirmatory): |c_eig - c*_ref| <= 1% of anchor (scale 1e15) -/
theorem wall_excess_08 : abs (254241587 - 254626000 : ℤ) <= 2546262 := by decide

/- closed form: eig2 = pi^2*p^4/(B^2*L^2) within 0.1% (scale 1e15) -/
theorem closed_wall_02 : abs (9659007 - 9665455 : ℤ) <= 9668 := by decide

/- closed form: eig2 = pi^2*p^4/(B^2*L^2) within 0.1% (scale 1e15) -/
theorem closed_wall_04 : abs (7062698 - 7066887 : ℤ) <= 7069 := by decide

/- closed form: eig2 = pi^2*p^4/(B^2*L^2) within 0.1% (scale 1e15) -/
theorem closed_wall_08 : abs (4245577 - 4247626 : ℤ) <= 4250 := by decide

#print axioms log_le_add_one
#print axioms wall_pos
#print axioms drift_leading_02
#print axioms mu_bridge_02
#print axioms var_bridge_02
#print axioms invariant_bridge_02
#print axioms wall_excess_02
#print axioms closed_wall_02
#print axioms drift_leading_04
#print axioms mu_bridge_04
#print axioms var_bridge_04
#print axioms invariant_bridge_04
#print axioms wall_excess_04
#print axioms closed_wall_04
#print axioms drift_leading_08
#print axioms mu_bridge_08
#print axioms var_bridge_08
#print axioms invariant_bridge_08
#print axioms wall_excess_08
#print axioms closed_wall_08

end Medium
