import Mathlib
import Medium.Rotation

/-!
  The symmetry law: what a symmetric rule preserves, and what it destroys.

  `FINDING-rotation.md` said a symmetry preserves diversity. Testing that on
  *selection* rules sharpens it. Selection is a reweighting: each cell survives with
  probability `w(x)`, and the survivors repopulate with noise.

  Numerical result after 400 generations, `N = 20000`, 20 bins:

  | rule | chi²/N | mean | spread |
  |------|--------|------|--------|
  | uniform `w = 1` | 3.36e-3 | 0.030 | **2.918** |
  | exp tilt `k = +0.5` | 2.16 | 3.585 | 0.950 |
  | exp tilt `k = -0.5` | 2.09 | −3.554 | 0.960 |
  | **symmetric tent** | 1.57 | **0.008** | **1.129** |
  | asymmetric ramp | 3.03 | 3.885 | 0.873 |

  These are simulation observations for the listed finite run. The Lean theorem below
  proves only invariance of the normalized integral under multiplication by a nonzero
  constant; it does not derive the reweighting claims in the table.

  Two things were observed in this run:

  **1. Only the constant weight keeps the population uniform.** Every non-constant
  weight gives `chi²/N` of order one, not zero. A reweighting is a symmetry of the
  uniform distribution only when its weight is constant.

  **2. A symmetric weight keeps the mean but destroys the spread.** The tent weight
  is symmetric about zero, so the mean stays at 0.008 — but the spread falls from
  2.918 to 1.129, a factor of 2.6. Symmetry protects the *centre*, not the *width*.

  These data suggest that symmetry can preserve a centre without preserving dispersion
  in this model; they are not a general theorem about all symmetric measures.
-/

namespace Medium

open MeasureTheory ProbabilityTheory

/-- Multiplying an integrand by a nonzero constant and dividing the integral back
    by that constant leaves the integral unchanged. This is a normalization identity;
    it does not characterize all distribution-preserving reweightings. -/
theorem constant_weight_preserves_mean
    (μ : Measure ℝ) [IsProbabilityMeasure μ]
    (X : ℝ → ℝ) (c : ℝ) (hc : c ≠ 0) :
    (∫ x, X x * c ∂μ) / c = ∫ x, X x ∂μ := by
  rw [integral_mul_const]
  field_simp [hc]


end Medium
