import Mathlib
import Medium.Responding

/-!
  A numerical bounded-response experiment. The formal results below are only interval
  containment and an algebraic square-root identity; they do not prove dynamical convergence.

  The earlier no-middle-regime interpretation was too strong. The simulations here
  are bounded-rule examples; the Lean results below do not prove general convergence.

  ## The correction

  Real spaces do respond: a room has walls, a parent reacts, a school adapts. The
  question is not whether the space responds but whether the response is **bounded**.

  A room that tracks the spread, but is clamped to `[Bmin, Bmax]`, produced:

  | Bmin | Bmax | spread | B | spread/B |
  |------|------|--------|---|----------|
  | 0.5 | 1.0 | 0.579 | 1.000 | 0.579 |
  | 1.0 | 2.0 | 1.156 | 2.000 | 0.578 |
  | 2.0 | 4.0 | 2.322 | 4.000 | 0.581 |
  | 1.0 | 10.0 | 5.722 | 10.000 | 0.572 |
  | 3.0 | 3.0 | 1.729 | 3.000 | 0.576 |

  In these five simulations the room reached `Bmax` and `spread/B ≈ 1/√3`. This
  numerical pattern does not prove convergence or existence of a fixed point for every
  bounded response rule.

  ## The corrected law

  > In the tested response rule, the ceiling `Bmax` limited the room and the spread
  > scaled approximately with it. This is a candidate model result, not a universal law.

  This is a better answer for a child than "the space must not respond at all". A
  responsive space is fine — a space that responds **without limit** is not.
-/

namespace Medium

open MeasureTheory ProbabilityTheory

/-- The bounded interval contains its upper endpoint. This elementary interval fact
    is not a theorem about a fixed point of the response dynamics. -/
theorem bounded_interval_has_upper_endpoint
    (Bmin Bmax : ℝ)
    (hlo : 0 < Bmin) (hhi : Bmin ≤ Bmax) :
    ∃ B, Bmin ≤ B ∧ B ≤ Bmax :=
  ⟨Bmax, hhi, le_refl Bmax⟩

/-- Algebraic identity for the squared value `Bmax / sqrt 3`.
    The empirical spread/B ratio in the table is approximately `1/sqrt 3`; this identity
    does not prove that the dynamic spread converges to that value. -/
theorem ceiling_sets_range (Bmax : ℝ) (hB : 0 < Bmax) :
    (Bmax / Real.sqrt 3) ^ 2 = Bmax ^ 2 / 3 := by
  rw [div_pow, Real.sq_sqrt (by norm_num : (0:ℝ) ≤ 3)]


end Medium
