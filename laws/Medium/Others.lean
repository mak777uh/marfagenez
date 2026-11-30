import Mathlib
import Medium.Choice

/-!
  Simulation of imitation and a formal pairwise contraction identity.

  Thirty-two notes described **one child in a room**. A child is never alone. This
  file asks what the presence of other children does.

  ## The coupling

  Each child is pulled toward a reference with strength `κ`:

      x_i(t+1) = x_i(t) + μ + κ·(ref − x_i(t)) + σ·noise

  `κ > 0` is imitation, `κ < 0` is repulsion, `κ = 0` is independence.

  ## The measurement (simulation, not a Lean theorem)

  `B = 3`, `μ = 0.05`, `σ = 0.4`, 4000 children, 6000 steps:

  | κ | mean | spread | spread/base | growth |
  |---|---|---|---|---|
  | −0.5 | 0.086 | **2.271** | 1.311 | 0.029 |
  | −0.2 | 0.245 | **2.541** | 1.467 | 0.082 |
  | **0** | 1.552 | 1.270 | 0.733 | 0.517 |
  | 0.1 | 2.117 | 0.627 | 0.362 | 0.706 |
  | 0.3 | 2.344 | 0.431 | 0.249 | 0.781 |
  | 0.9 | 2.483 | **0.332** | 0.192 | **0.828** |

  In this simulation, imitation raised measured growth and reduced measured range. From `κ = 0` to `κ = 0.9` the growth
  rises from `0.517` to `0.828` while the range falls from `0.733` to `0.192` — a
  factor of 3.8.

  In this simulation, repulsion did the opposite. At `κ = −0.2` the range is `1.467` — wider than a
  lone child can have — but the growth collapses to `0.082`.

  ## The optimum (empirical sweep)

  Measuring `growth × range`:

  | κ | imitating the mean | imitating the best |
  |---|---|---|
  | **0** | **0.380** | **0.384** |
  | 0.05 | 0.292 | 0.268 |
  | 0.2 | 0.218 | 0.181 |
  | 0.7 | 0.167 | 0.129 |

  **Independence wins.** Any imitation lowers the product, and imitating the *best*
  is worse than imitating the *mean*.

  ## What this says about a child's space

  > **Other children are not neutral. Imitation buys height at the price of range,
  > and repulsion buys range at the price of height. A child who is left to their own
  > drift keeps the best balance of both.**

  This is uncomfortable, because it says the presence of others is a **cost** in this
  model. But the model has no cooperation, no teaching, no shared discovery — only
  copying. What it measures is the cost of *conformity*, not the value of
  *company*.

  The honest statement: **in a model where others are only a reference to copy, they
  narrow the child.** Whether real company does more than that is outside what this
  model can say.
-/

namespace Medium

/-! The formal theorems at the end prove only exact contraction of pairwise distance
under the deterministic affine imitation map. Growth and population-range comparisons
remain simulation observations. -/

open MeasureTheory ProbabilityTheory Real



def imitationStep (strength reference value : ℝ) : ℝ :=
  (1 - strength) * value + strength * reference

/-- Pulling two values toward the same reference scales their separation exactly.
    This is a deterministic contraction identity, not a claim about population growth. -/
theorem imitation_pairwise_distance (strength reference x y : ℝ) :
    |imitationStep strength reference x - imitationStep strength reference y|
      = |1 - strength| * |x - y| := by
  unfold imitationStep
  have h : (1 - strength) * x + strength * reference
      - ((1 - strength) * y + strength * reference)
      = (1 - strength) * (x - y) := by ring
  rw [h, abs_mul]

/-- For coupling strengths strictly between zero and one, pairwise distances shrink.
    This does not prove the empirical growth or growth-times-range table. -/
theorem imitation_strictly_contracts_pairwise_distance
    (strength reference x y : ℝ)
    (hstrength : 0 < strength) (hstrength1 : strength < 1)
    (hxy : x ≠ y) :
    |imitationStep strength reference x - imitationStep strength reference y|
      < |x - y| := by
  rw [imitation_pairwise_distance]
  have hfactor : |1 - strength| < 1 := by
    rw [abs_lt]
    constructor <;> linarith
  have hgap : 0 < |x - y| := abs_pos.mpr (sub_ne_zero.mpr hxy)
  nlinarith

end Medium
