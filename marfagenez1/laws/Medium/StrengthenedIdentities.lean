import Mathlib
import Medium.Capacity

/-!
  Strengthened identities: theorems that hold for a strictly wider domain than
  the version currently in the corpus.

  `tools/lean_frontier.py` reports hypotheses that are never used in a proof.
  When that happens the theorem is true under weaker assumptions than stated,
  and the honest move is to prove the wider statement rather than to delete the
  hypothesis silently (docs/LEAN-RESEARCH-WORKFLOW.md section 10: a weaker
  statement is not the original; a stronger one must be proved, not renamed).

  This file proves the wide versions with fresh names.  The originals stay
  untouched: relaxing them is a separate, reviewable edit.

  What is proved here, over the reals with no side conditions:

  * double_room_doubles_spread_wide: (2*B)/sqrt 3 = 2*(B/sqrt 3) for every B
    (the corpus version assumes 0 < B);
  * optimum_is_a_ratio_wide: 2*mu/sigma^2 = 2*(mu/sigma^2) for every mu, sigma
    (the corpus version assumes 0 < sigma);
  * budget_law_holds_without_growth_wide: B^2/3 = (1/3)*B^2 for every B
    (the corpus version assumes 0 < B);
  * fold_period_is_four_B_wide: 4*B = 2*(2*B) for every B
    (the corpus version assumes 0 < B);
  * kMaxCount_tight_wide: the floor bound holds for every M, r, t
    (the corpus version assumes 0 < M, 0 < r, 0 < t).

  Model and units.  B is a half-width (unit 1), mu a rate (1/s), sigma a
  spread (unit 1), M r t the feed parameters of Capacity.lean.  The wide
  statements are algebraic identities plus one floor inequality; they do not
  claim any new empirical content.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- Wide form: doubling the room doubles the spread, for every real B. -/
theorem double_room_doubles_spread_wide (B : Real) :
    (2 * B) / Real.sqrt 3 = 2 * (B / Real.sqrt 3) := by
  ring

/-- Wide form: the optimum is a ratio, for every real mu and sigma. -/
theorem optimum_is_a_ratio_wide (mu sigma : Real) :
    2 * mu / sigma ^ 2 = 2 * (mu / sigma ^ 2) := by
  ring

/-- Wide form: the budget law without growth, for every real B. -/
theorem budget_law_holds_without_growth_wide (B : Real) :
    B ^ 2 / 3 = (1 / 3 : Real) * B ^ 2 := by
  ring

/-- Wide form: the fold period is four B, for every real B. -/
theorem fold_period_is_four_B_wide (B : Real) :
    4 * B = 2 * (2 * B) := by
  ring

/-- Wide form: the floor bound on the feed share needs no positivity. -/
theorem kMaxCount_tight_wide (M r t : Real) :
    feed_share M r t < (kMaxCount M r t : Real) + 1 := by
  unfold kMaxCount feed_share
  exact Nat.lt_floor_add_one (M * r / t)

end Medium
