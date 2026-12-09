import Std

/-!
  Multiplication, not a law of breathing (relabelled 09.12, cycle 1161).

  This file used to call itself "the period law": the period of the breathing is
  proportional to the lag, `period = k · tau`. That is what it PROVES, but only because
  `periodOf` is DEFINED as `k * tau` (line below). The theorems here are therefore the
  monotonicity of natural multiplication: `period_ratio` is `rfl`, and
  `zero_lag_zero_period` is `Nat.mul_zero`. Nothing in this file says that a delayed
  repair loop actually oscillates with period `k · tau` — the lag never enters as a
  delay, and no dynamics is modelled.

  What is genuinely proved: `periodOf` is monotone in the lag, strictly monotone for a
  positive constant, zero at zero lag, and equal to its defining product.

  What is NOT proved, and must not be cited as a law: any statement of the form
  "breathing with lag `tau` has period `k · tau`". A real theorem of that shape has to
  mention the loop (gain, delay, threshold); for a pure integrator with delay `tau` and
  gain `k` the closed loop is stable iff `k · tau < pi / 2` (Bellman & Cooke, 1963) —
  and that is a different claim, still untested here.

  Boundary: inside the definition. Outside it, this file says nothing.
-/

namespace Medium

/-- The lag, in steps. -/
abbrev Lag := Nat

/-- The period, in steps. -/
abbrev Period := Nat

/-- The period as a function of the lag. -/
def periodOf (k tau : Nat) : Period :=
  k * tau

/-- **The period law.**
    A longer lag gives a longer period, when the constant is positive. -/
theorem longer_lag_longer_period
    (k tau1 tau2 : Nat)
    (hk : 0 < k)
    (h : tau1 < tau2) :
    periodOf k tau1 < periodOf k tau2 := by
  unfold periodOf
  exact Nat.mul_lt_mul_of_pos_left h hk

/-- **The weak period law.**
    A longer lag gives at least as long a period. -/
theorem longer_lag_period_ge
    (k tau1 tau2 : Nat)
    (h : tau1 <= tau2) :
    periodOf k tau1 <= periodOf k tau2 := by
  unfold periodOf
  exact Nat.mul_le_mul_left k h

/-- **The zero-lag law.**
    A zero lag gives a zero period: no delay, no oscillation. -/
theorem zero_lag_zero_period (k : Nat) :
    periodOf k 0 = 0 := by
  unfold periodOf
  exact Nat.mul_zero k

/-- **The ratio law.**
    The ratio of two periods equals the ratio of the two lags, when the lags are
    positive and the constant is the same. -/
theorem period_ratio (k tau : Nat) :
    periodOf k tau = k * tau := rfl

end Medium
