import Mathlib
import Medium.Others

/-!
  The noise-source law: every mechanism that lowers noise lowers the range.

  Three different models of "other children" were tested, and all three reduced the
  product of growth and range:

  | mechanism | what it does | product |
  |---|---|---|
  | copying (pull toward a reference) | contracts the population | 0.380 → 0.167 |
  | teaching as raised drift | pushes everyone up | 0.380 → 0.155 |
  | teaching as reduced noise | helps children hold their ground | 0.373 → 0.069 |

  The third result is the revealing one. Teaching modelled as *reduced noise* is the
  most benign version — it pulls nobody toward anybody and gives every child a firmer
  grip. It still destroys the range.

  ## Why

  From `Medium/Noise.lean`: noise is exactly what lets a child grow without losing
  range. Lower the noise and the child becomes a point pressed to the wall.

      σ ↓  ⇒  α = 2μ/σ² ↑  ⇒  density piles at the wall  ⇒  range ↓

  In the three tested mechanisms, lower noise coincided with a lower measured
  growth-range product. The Lean theorem below proves only the noise-to-tilt relation;
  these three outcome comparisons remain model-specific simulation results.

  ## The uncomfortable conclusion

  > **In this model, being helped is the same as being narrowed. Every transfer from
  > others — copying or teaching — reduces the noise, and the noise is what keeps the
  > child wide.**

  This is a limitation of the model, not a claim about life. The model has one
  quantity (a trait on a line) and one source of width (noise). In such a model,
  anything that steadies the child must narrow them, because there is nothing else
  for the width to come from.

  A model in which company could widen a child would need a second quantity — one
  that others can *add* rather than *converge*. This model has no such quantity.

  ## Formal scope

  The result proved below is monotonicity of the tilt parameter as noise falls. The
  comparison of independence, copying, and teaching strategies is empirical in this
  one-dimensional simulation; it is not encoded as a Lean theorem here.
-/

namespace Medium

open MeasureTheory ProbabilityTheory Real

/-- **Lower noise means higher tilt.**
    Reducing a child's noise raises `α = 2μ/σ²`, which presses the density against
    the wall.

    This is the mechanism behind every result in this file: all three "others" models
    reduce noise, and all three narrow the child. -/
theorem lower_noise_higher_tilt
    (μ σ₁ σ₂ : ℝ)
    (hμ : 0 < μ) (hσ₁ : 0 < σ₁) (hσ₂ : 0 < σ₂)
    (h : σ₂ < σ₁) :
    2 * μ / σ₁ ^ 2 < 2 * μ / σ₂ ^ 2 := by
  have h1 : 0 < σ₁ ^ 2 := by positivity
  have h2 : 0 < σ₂ ^ 2 := by positivity
  have hsq : σ₂ ^ 2 < σ₁ ^ 2 := by nlinarith
  rw [div_lt_div_iff_of_pos_left (by positivity : (0:ℝ) < 2 * μ) h1 h2]
  nlinarith


end Medium
