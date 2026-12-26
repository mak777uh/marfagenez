import ReflectedMarkov

namespace Medium.COT

/-- One-step probability pairing: (1-p)*a + p*a = a. -/
theorem rat_one_sub_mul_add_mul (p a : Rat) : (1 - p) * a + p * a = a := by
  rw [← Rat.add_mul]
  have hp : (1 - p) + p = 1 := by
    rw [Rat.sub_eq_add_neg, Rat.add_assoc]
    rw [Rat.neg_add_cancel, Rat.add_zero]
  rw [hp, Rat.one_mul]

/-- The four-state reflected-buffer Markov transition preserves total probability mass. -/
theorem loadNext_mass (p : Rat) (d : LoadState → Rat) :
    loadNext p d LoadState.zero + loadNext p d LoadState.one +
      loadNext p d LoadState.two + loadNext p d LoadState.fail =
    d LoadState.zero + d LoadState.one + d LoadState.two + d LoadState.fail := by
  simp [loadNext]
  have ha := rat_one_sub_mul_add_mul p (d LoadState.zero)
  have hb := rat_one_sub_mul_add_mul p (d LoadState.one)
  have hc := rat_one_sub_mul_add_mul p (d LoadState.two)
  calc
    (1 - p) * d LoadState.zero +
        (p * d LoadState.zero + (1 - p) * d LoadState.one) +
        (p * d LoadState.one + (1 - p) * d LoadState.two) +
        (p * d LoadState.two + d LoadState.fail)
      = ((1 - p) * d LoadState.zero + p * d LoadState.zero) +
          ((1 - p) * d LoadState.one + p * d LoadState.one) +
          ((1 - p) * d LoadState.two + p * d LoadState.two) +
          d LoadState.fail := by ac_rfl
    _ = d LoadState.zero + d LoadState.one + d LoadState.two + d LoadState.fail := by
        rw [ha, hb, hc]

/-- Starting from zero load, the reflected-buffer distribution has total mass 1. -/
theorem loadDist_mass (p : Rat) (n : Nat) :
    loadDist p n LoadState.zero + loadDist p n LoadState.one +
      loadDist p n LoadState.two + loadDist p n LoadState.fail = 1 := by
  induction n with
  | zero =>
      simp [loadDist, Rat.add_zero]
  | succ n ih =>
      rw [loadDist, loadNext_mass]
      exact ih

end Medium.COT
