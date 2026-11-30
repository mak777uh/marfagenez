import Mathlib
import Medium.Timescale

/-!
  The feedback law: what happens when the wall depends on the population.

  Every file so far treated the wall as fixed. But a living environment is not fixed:
  the ceiling is made of the population itself — the food it can gather, the space it
  can occupy. So the wall is a function of the population's own statistics.

  Numerical experiment. Three rules, three outcomes:

  | rule | outcome |
  |------|---------|
  | `B = const` (fixed) | spread settles at `B²/3` |
  | `B = k · mean` | **collapse** — mean → 0, wall → 0, spread → 0 |
  | `B = k · std` | **explosion** — spread grows without bound |

  These three outcomes are observations from the listed simulation, not a general theorem.

  * For the stated negative-feedback scalar containment condition, the only fixed
    point allowed by the Lean hypotheses is zero.
  * For the stated positive-feedback equation `s = k*s`, with `k > 1`, the only fixed
    point is also zero. This does not describe the direction or rate of trajectories.

  Formal scope: the Lean results below constrain fixed points for the stated scalar
  proportional rules. They do not prove trajectory collapse, unbounded growth, or
  stochastic stability of the fixed-wall model.
-/

namespace Medium

open MeasureTheory ProbabilityTheory

/-- Any scalar fixed point satisfying `|m| ≤ k*m` with `0 ≤ k < 1` has `m = 0`.
    This is an equilibrium restriction, not a result about trajectory convergence. -/
theorem negative_feedback_has_only_zero_equilibrium
    (k m : ℝ)
    (hk0 : 0 ≤ k)
    (hk : k < 1)
    (hin : |m| ≤ k * m) :
    m = 0 := by
  -- Step 1: m ≥ 0.  If m < 0 then k*m ≤ 0 while |m| > 0.
  have hm : 0 ≤ m := by
    by_contra h
    push_neg at h
    have h1 : k * m ≤ 0 := by nlinarith
    have h2 : 0 < |m| := abs_pos.mpr (ne_of_lt h)
    linarith
  -- Step 2: |m| = m, so m ≤ k*m.  With k < 1 and m ≥ 0, k*m ≤ m.
  have habs : |m| = m := abs_of_nonneg hm
  rw [habs] at hin
  have hle : k * m ≤ m := by nlinarith
  -- Step 3: m ≤ k*m and k*m ≤ m give k*m = m, hence m*(k-1) = 0.
  have heq : k * m = m := le_antisymm hle hin
  have hzero : m * (k - 1) = 0 := by linarith
  rcases mul_eq_zero.mp hzero with h | h
  · exact h
  · linarith

/-- The scalar fixed-point equation `s = k*s` has only the zero solution when
    `k > 1`. It does not prove outward dynamics or unbounded growth. -/
theorem positive_feedback_has_only_zero_fixed_point
    (k s : ℝ)
    (hk : 1 < k)
    (h : s = k * s) :
    s = 0 := by
  nlinarith

/-- Algebraic identity for `B²/3`; it does not prove stochastic stability under a
    fixed wall. -/
theorem fixed_wall_spread_identity (B : ℝ) :
    B ^ 2 / 3 = (1 / 3 : ℝ) * B ^ 2 := by
  ring


end Medium
