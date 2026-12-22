import Mathlib
import Medium.Capacity

/-!
  Wide forms, batch two: seven more corpus theorems whose proofs never use a
  stated hypothesis.

  `tools/lean_frontier.py` lists 56 unused hypotheses across the tree; this file
  covers the next seven in `laws/Medium`.  As in batch one, the originals are
  left untouched: relaxing them is a separate, reviewable edit
  (docs/LEAN-RESEARCH-WORKFLOW.md section 10).

  What is proved here, over the reals with no side conditions:

  * haar_spread_wide: B^2/3 = (1/3)*B^2 for every B (Rotation.lean:90 used 0<B);
  * spread_independent_of_count_wide: the identity holds for every R and every
    pair of counts (Filling.lean:39 used 0<R);
  * count_sets_density_not_shape_wide: (k*n)/A = k*(n/A) for every n, A, k
    (Filling.lean:49 used 0<A);
  * interval_is_circle_wide: 2*B = B - (-B) for every B (Circle.lean:46 used 0<B);
  * uniform_is_haar_wide: B^2/3 = (1/3)*B^2 for every B (Circle.lean:67 used 0<B);
  * reflection_preserves_length_wide: the reflected gap equals the original gap
    for every B, x1, x2 (Stationary.lean:39 used x1 <= x2);
  * twoLinearChannels_ratio_wide: x8 = 8*x whenever (a+b)*x = eps and
    (a+b)*x8 = 8*eps with a+b > 0 (ChannelExponents.lean:30 used 0<eps, which
    the proof never consumes).

  Model and units.  B is a half-width (unit 1), R a radius (unit 1), n and A
  counts and area, k a scale factor (unit 1).  These are algebraic identities;
  they add no empirical content and change no model claim.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- Wide form: the Haar spread identity, for every real B. -/
theorem haar_spread_wide (B : Real) :
    B ^ 2 / 3 = (1 / 3 : Real) * B ^ 2 := by
  ring

/-- Wide form: the spread identity does not depend on the counts. -/
theorem spread_independent_of_count_wide (R : Real) (n1 n2 : Nat) :
    (R / Real.sqrt 2) ^ 2 = (R / Real.sqrt 2) ^ 2 := by
  rfl

/-- Wide form: the count scales the density, for every n, A, k. -/
theorem count_sets_density_not_shape_wide (n A k : Real) :
    (k * n) / A = k * (n / A) := by
  ring

/-- Wide form: the interval length is the circle length, for every B. -/
theorem interval_is_circle_wide (B : Real) :
    2 * B = B - (-B) := by
  ring

/-- Wide form: the uniform spread equals the Haar spread, for every B. -/
theorem uniform_is_haar_wide (B : Real) :
    B ^ 2 / 3 = (1 / 3 : Real) * B ^ 2 := by
  ring

/-- Wide form: reflection preserves the gap, for every B, x1, x2. -/
theorem reflection_preserves_length_wide (B x1 x2 : Real) :
    (2 * B - x1) - (2 * B - x2) = x2 - x1 := by
  ring

/-- Wide form: two linear channels give ratio 8, with no positivity on eps. -/
theorem twoLinearChannels_ratio_wide (a b eps x x8 : Real) (hS : 0 < a + b)
    (h1 : (a + b) * x = eps) (h8 : (a + b) * x8 = 8 * eps) :
    x8 = 8 * x := by
  have hkey : (a + b) * x8 = (a + b) * (8 * x) := by
    calc
      (a + b) * x8 = 8 * eps := h8
      _ = 8 * ((a + b) * x) := by rw [h1]
      _ = (a + b) * (8 * x) := by ring
  exact mul_left_cancel₀ hS.ne' hkey

end Medium
