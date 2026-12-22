import Mathlib
set_option autoImplicit false

namespace Medium

/- D-Q7o addendum (exper): BM-reference consistency and the coarse-grid artifact of MSG-55.
   Numeric bridges in INTEGER scale 10^15 (lesson of 2108: norm_num does not evaluate
   products of non-integer decimal literals).
   Context (D-Q7o atlas, c(gb,h) scaled by 10^15):
   - finest-grid anchors c*(gb): 253492300 / 255103100 / 254625900 (gb = 0.2 / 0.4 / 0.8)
   - coarse-grid anchors (h=0.001): 324990000 (gb=0.2), 701078000 (gb=0.8)
   - BM-reference delta^2/4 per gb: 249824200 / 249845200 / 249875400,
     with delta^2 scaled: 999296800 / 999380800 / 999501600.
   Story: the early "refutation" (MSG-55, D-Q7n N2_c) came from coarse-grid anchors;
   both coarse anchors sit far outside the 15% tolerance band around delta^2/4,
   while all converged anchors sit inside it (DriftAtlas.invariant_tol_*). -/

theorem bm_ref_scaled :
    (999296800:ℝ)/4 = 249824200 ∧
    (999380800:ℝ)/4 = 249845200 ∧
    (999501600:ℝ)/4 = 249875400 := by
  constructor
  · norm_num
  · constructor
    · norm_num
    · norm_num

/-- BM-reference delta^2/4 varies by less than 0.03% across gb:
    max = 249875400 (gb=0.8), min = 249824200 (gb=0.2);
    99979 * max <= 100000 * min. -/
theorem bm_ref_gb_spread :
    (99979:ℝ) * 249875400 <= 100000 * 249824200 := by norm_num

/-- Coarse-grid anchor at gb=0.2 (h=0.001, scaled 324990000) lies strictly outside
    the +15% band around delta^2/4 (upper bound 249824200 * 1.15 = 287297830):
    the early "refutation" signal was a grid artifact, not a property of c*. -/
theorem coarse_02_outside_tol :
    (287297830:ℝ) < 324990000 := by norm_num

/-- Coarse-grid anchor at gb=0.8 (h=0.001, scaled 701078000) lies strictly outside
    the +15% band around delta^2/4 (upper bound 249875400 * 1.15 = 287356710). -/
theorem coarse_08_outside_tol :
    (287356710:ℝ) < 701078000 := by norm_num

/-- The coarse anchor at gb=0.8 is more than twice the converged anchor c*(0.8):
    2 * 254625900 < 701078000. -/
theorem coarse_08_gt_double_star :
    (2:ℝ) * 254625900 < 701078000 := by norm_num

#print axioms bm_ref_scaled
#print axioms bm_ref_gb_spread
#print axioms coarse_02_outside_tol
#print axioms coarse_08_outside_tol
#print axioms coarse_08_gt_double_star

end Medium
