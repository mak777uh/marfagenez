import Mathlib
import Medium.Teaching

/-!
  The second-quantity law: adding a capability does not escape the trade-off.

  `Medium/Teaching.lean` concluded that every help narrows, and noted that this is a
  limitation of a model with **one** quantity. So a second quantity was added:

      x = position (the trait, bounded by the wall)
      k = capability (how well the child holds position, not bounded)

  Teaching was modelled as raising `k` — either by pulling toward the population mean
  or by pure addition. Neither escapes the trade-off.

  ## Attempt 1: teaching pulls k toward the mean

  | teach | mean k | growth | range | product |
  |---|---|---|---|---|
  | 0 | 1.80 | 0.690 | 0.522 | **0.360** |
  | 0.3 | 1.80 | 0.697 | 0.507 | 0.353 |
  | 1.0 | 1.80 | 0.692 | 0.506 | 0.350 |

  The `k` values are **identical** for every teaching strength. The transfer term
  `(mean − k)` is zero when all children have the same capability, so it does nothing.
  Pulling toward the mean cannot raise the mean.

  ## Attempt 2: teaching adds k

  | teach | mean k | growth | range | product |
  |---|---|---|---|---|
  | 0 | 1.00 | 0.506 | 0.741 | **0.376** |
  | 0.5 | 54.5 | 0.982 | 0.024 | 0.024 |
  | 1.0 | 2 969 | 0.992 | 0.009 | 0.009 |
  | 2.0 | 8.7 × 10⁶ | 0.992 | 0.008 | 0.008 |
  | 4.0 | 7.4 × 10¹³ | 0.992 | 0.008 | 0.008 |

  **Additive teaching runs away.** `k` grows without bound because every child's
  capability raises the population mean, which raises every child's capability. This
  is the positive feedback of `FINDING-feedback.md`: a self-referential quantity with
  no external ceiling diverges.

  And the range collapses to `0.008` — the child becomes a point pressed to the wall.

  ## What this shows

  > **Adding a second quantity does not escape the trade-off. Either the transfer is
  > a pull (which cannot raise the mean) or it is additive (which runs away). There is
  > no third option in this model.**

  The reason is structural. A capability that raises the child's effective room also
  raises their drift, because the room and the wall are the same wall. Making the wall
  wider is the same as pushing the child further into it.

  ## The honest conclusion

  The one-dimensional model cannot represent help that widens. Every mechanism
  available to it — copying, teaching by pull, teaching by addition — either does
  nothing or narrows. This is a statement about the model's expressive power, not
  about children.

  Formal boundary: the tables are simulation results. The Lean statement below proves
  only a one-step increase under a positive multiplicative feedback factor; it does not
  prove that the simulated population diverges or that there is no third mechanism.
-/

namespace Medium

open MeasureTheory ProbabilityTheory Real



def additiveTransfer (teach capability : ℝ) : ℝ := (1 + teach) * capability

/-- Positive multiplicative feedback increases a positive capability in one step.
    This is deliberately not called divergence: unbounded growth needs a recurrence
    theorem plus assumptions across all steps. -/
theorem additive_transfer_one_step_increases
    (teach capability : ℝ)
    (hteach : 0 < teach) (hcapability : 0 < capability) :
    capability < additiveTransfer teach capability := by
  unfold additiveTransfer
  nlinarith

end Medium
