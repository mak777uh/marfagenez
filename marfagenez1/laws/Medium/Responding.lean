import Mathlib
import Medium.Child

/-!
  The responding-space law: a space that reacts to a life destroys it.

  The child question, made sharp. `FINDING-child-space.md` said a space cannot give
  variation, only refrain from destroying it. This file asks what happens when the
  space **reacts** to the child.

  Three responses, same noise, 6000 steps, `N = 8000`:

  | space | mean | spread | B | spread/B |
  |-------|------|--------|---|----------|
  | fixed `B = 3` | 0.0242 | **1.725** | 3.000 | 0.575 |
  | around the mean | −0.0000 | **0.029** | 0.050 | 0.582 |
  | around the spread | −0.0004 | **21.55** | 53.87 | 0.400 |

  In this run, the mean-proportional room was small and the spread-proportional room
  was much larger. These measurements concern this implementation and parameter set.

  ## The slow-response test

  A real environment adapts over time rather than instantly. So the room was made to
  relax toward `k · spread` with time constant `τ`:

  | τ | spread | B |
  |---|--------|---|
  | 1 | 24.94 | 62.36 |
  | 10 | 24.96 | 62.36 |
  | 100 | 24.89 | 61.92 |
  | ∞ (fixed) | **1.741** | 3.011 |

  In this tested parameter sweep, finite `τ` gave a much larger spread than a fixed
  room. The Lean fixed-point algebra below does not prove trajectory divergence or
  exclude every possible intermediate regime.

  ## What this says about a child's space

  > In this particular simulation, the tested adaptive rules either compressed or
  > greatly expanded the measured range. That observation is not universal.

  This is a model-specific simulation result, not a universal law about adaptive
  boundaries. The formal results below concern only fixed points of the stated scalar map.
-/

namespace Medium

open MeasureTheory ProbabilityTheory

/-- If the mean is zero, a room proportional to it is zero. This algebraic fact does
    not prove that the mean or population spread converges to zero. -/
theorem mean_zero_implies_proportional_room_zero
    (k m : ℝ)
    (hm : m = 0) :
    k * m = 0 := by
  rw [hm]
  ring

/-- Under the fixed-point equation `s = k*s` with `k > 1`, only the zero solution
    exists. This does not prove that a trajectory diverges. -/
theorem proportional_spread_has_only_zero_fixed_point
    (k s : ℝ)
    (hk : 1 < k)
    (h : s = k * s) :
    s = 0 := by
  nlinarith

/-- A fixed point of the scalar relaxation map satisfies `s = k*s`; with `k > 1`
    this forces `s = 0`. This is not a stability or divergence theorem. -/
theorem relaxation_fixed_point_for_superunit_target_is_zero
    (τ k s : ℝ)
    (hτ : 0 < τ)
    (hk : 1 < k)
    (hfix : s + (k * s - s) / τ = s) :
    s = 0 := by
  have : (k * s - s) / τ = 0 := by linarith
  have : k * s - s = 0 := by
    field_simp at this
    linarith
  nlinarith


end Medium
