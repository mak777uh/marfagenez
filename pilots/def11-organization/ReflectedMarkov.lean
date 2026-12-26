import StochasticLineage

namespace Medium.COT

/-- Finite rational load states for buffer capacity 2: loads 0,1,2, and absorbing failure at 3. -/
inductive LoadState where
  | zero
  | one
  | two
  | fail
  deriving DecidableEq, Repr

/-- One rational Markov step with repair 1 and inflow in {0, 2}:
    inflow 0 has probability 1-p, inflow 2 has probability p;
    load is reflected at 0 and reaching load 3 enters absorbing fail. -/
def loadNext (p : Rat) (d : LoadState → Rat) : LoadState → Rat
  | LoadState.zero => (1 - p) * d LoadState.zero
  | LoadState.one => p * d LoadState.zero + (1 - p) * d LoadState.one
  | LoadState.two => p * d LoadState.one + (1 - p) * d LoadState.two
  | LoadState.fail => p * d LoadState.two + d LoadState.fail

/-- Distribution after n generations starting from load 0. -/
def loadDist (p : Rat) : Nat → LoadState → Rat
  | 0 => fun s => if s = LoadState.zero then 1 else 0
  | n + 1 => loadNext p (loadDist p n)

/-- Exact finite-buffer failure probability after three steps from zero is p^3,
    even when p < 1/2 (mean inflow 2p below repair 1): a pathwise burst counterexample
    to inferring zero finite-horizon failure from negative mean drift. -/
theorem load_failure_three_steps_from_zero (p : Rat) :
    loadDist p 3 LoadState.fail = p * p * p := by
  simp [loadDist, loadNext, Rat.mul_zero, Rat.add_zero]
  rw [Rat.mul_assoc]

/-- With zero probability of inflow 2, the finite reflected load never fails. -/
theorem load_zero_inflow_no_failure (n : Nat) :
    loadDist 0 n LoadState.fail = 0 := by
  induction n with
  | zero => simp [loadDist]
  | succ n ih =>
      simp [loadDist, loadNext, ih, Rat.mul_zero, Rat.add_zero]

/-- Any positive p gives positive three-step failure probability from zero. -/
theorem load_positive_failure_probability {p : Rat} (hp : 0 < p) :
    0 < loadDist p 3 LoadState.fail := by
  rw [load_failure_three_steps_from_zero]
  exact Rat.mul_pos (Rat.mul_pos hp hp) hp

end Medium.COT
