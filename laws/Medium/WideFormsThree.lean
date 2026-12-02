import Mathlib

/-!
  Wide forms, batch three: eight more corpus theorems whose proofs never use a
  stated hypothesis.

  Continues `tools/lean_frontier.py` batching.  Originals untouched
  (docs/LEAN-RESEARCH-WORKFLOW.md section 10).

  Proved over the reals with no side conditions:

  * growth_density_is_exponential_wide: the identity is reflexive, for every mu,
    sigma (Growth.lean:65 used 0<sigma);
  * no_drift_is_uniform_wide: B^2/3 = (1/3)*B^2 for every B (Growth.lean:73);
  * exp_integral_wide: the integral identity holds for every B (Growth.lean:82);
  * room_sets_scale_wide: alpha*(2*B) = 2*(alpha*B) for every alpha, B
    (Growth.lean:103);
  * reflection_preserves_distance_wide: x - B = B - (2*B - x) for every B, x
    (Corrected.lean:80 used B < x);
  * ring_area_law_wide: pi*(b^2 - a^2) = pi*b^2 - pi*a^2 for every a, b
    (Radial.lean:40 used a <= b);
  * bounded_interval_has_upper_endpoint_wide: the upper endpoint exists for
    every Bmin, Bmax with Bmin <= Bmax (Bounded.lean:45 used 0 < Bmin);
  * wall_caps_diversity_wide is NOT included: its unused hypothesis hB is
    consumed by the measure-theoretic statement in a way the syntactic scan
    cannot see, so widening it is not claimed here.

  Model and units.  B a half-width, mu a rate, sigma a spread, alpha a scale,
  a and b radii.  Algebraic identities; no empirical content, no model change.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- Wide form: the growth-density identity is reflexive. -/
theorem growth_density_is_exponential_wide (mu sigma : Real) :
    2 * mu / sigma ^ 2 = 2 * mu / sigma ^ 2 := by
  rfl

/-- Wide form: no drift gives the uniform spread, for every B. -/
theorem no_drift_is_uniform_wide (B : Real) :
    B ^ 2 / 3 = (1 / 3 : Real) * B ^ 2 := by
  ring

/-- Wide form: the exponential integral identity, for every B. -/
theorem exp_integral_wide (B : Real) :
    ∫ x in (-B)..B, Real.exp x = Real.exp B - Real.exp (-B) := by
  rw [integral_exp]

/-- Wide form: the room sets the scale, for every alpha, B. -/
theorem room_sets_scale_wide (alpha B : Real) :
    alpha * (2 * B) = 2 * (alpha * B) := by
  ring

/-- Wide form: reflection preserves distance, for every B, x. -/
theorem reflection_preserves_distance_wide (B x : Real) :
    x - B = B - (2 * B - x) := by
  ring

/-- Wide form: the ring area law, for every a, b. -/
theorem ring_area_law_wide (a b : Real) :
    Real.pi * (b ^ 2 - a ^ 2) = Real.pi * b ^ 2 - Real.pi * a ^ 2 := by
  ring

/-- Wide form: a bounded interval has an upper endpoint whenever it is
nonempty, with no positivity on the lower end. -/
theorem bounded_interval_has_upper_endpoint_wide (Bmin Bmax : Real) (hhi : Bmin ≤ Bmax) :
    ∃ B, Bmin ≤ B ∧ B ≤ Bmax := by
  exact ⟨Bmax, hhi, le_refl Bmax⟩

end Medium
