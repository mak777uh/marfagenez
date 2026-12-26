import LineageExpanded

namespace Medium.COT

/-- Rational finite-horizon power. -/
def ratPow (q : Rat) : Nat → Rat
  | 0 => 1
  | n + 1 => q * ratPow q n

/-- Copy fidelity as a rational fraction of gross births after copy errors. -/
def copyFidelity (grossBirths copyErrors : Nat) : Rat :=
  ((grossBirths - copyErrors : Nat) : Rat) / (grossBirths : Rat)

/-- Per-step repair chance as a rational fraction. -/
def repairChance (repair damageInflow : Nat) : Rat :=
  (repair : Rat) / ((repair + damageInflow : Nat) : Rat)

/-- One-generation lineage survival probability: faithful copy and successful repair. -/
def lineageSurvivalStep (grossBirths copyErrors repair damageInflow : Nat) : Rat :=
  copyFidelity grossBirths copyErrors * repairChance repair damageInflow

/-- One Markov step for a Boolean lineage state: true = alive, false = extinct (absorbing). -/
def lineageDistNext (q : Rat) (d : Bool → Rat) : Bool → Rat
  | true => q * d true
  | false => (1 - q) * d true + d false

/-- Rational distribution after n generations from one alive lineage. -/
def lineageDist (q : Rat) : Nat → Bool → Rat
  | 0 => fun s => if s then 1 else 0
  | n + 1 => lineageDistNext q (lineageDist q n)

theorem lineageDist_alive (q : Rat) (n : Nat) :
    lineageDist q n true = ratPow q n := by
  induction n with
  | zero => rfl
  | succ n ih =>
      simp [lineageDist, lineageDistNext, ratPow, ih]

theorem lineageDist_dead (q : Rat) (n : Nat) :
    lineageDist q n false = 1 - ratPow q n := by
  induction n with
  | zero =>
      simp [lineageDist, ratPow]
      rw [Rat.sub_self]
  | succ n ih =>
      simp [lineageDist, lineageDistNext, ratPow, ih]
      rw [lineageDist_alive q n]
      have hsub : (1 - q) * ratPow q n = ratPow q n - q * ratPow q n := by
        rw [Rat.sub_eq_add_neg, Rat.add_mul, Rat.one_mul, Rat.neg_mul, Rat.sub_eq_add_neg]
      rw [hsub]
      rw [Rat.sub_eq_add_neg, Rat.sub_eq_add_neg, Rat.sub_eq_add_neg]
      calc
        ratPow q n + -(q * ratPow q n) + (1 + -ratPow q n)
            = (ratPow q n + -ratPow q n) + 1 + -(q * ratPow q n) := by ac_rfl
        _ = 0 + 1 + -(q * ratPow q n) := by rw [Rat.add_neg_cancel]
        _ = 1 + -(q * ratPow q n) := by rw [Rat.zero_add]

theorem lineageDist_mass (q : Rat) (n : Nat) :
    lineageDist q n true + lineageDist q n false = 1 := by
  induction n with
  | zero =>
      simp [lineageDist]
      rw [Rat.add_zero]
  | succ n ih =>
      have hq : q + (1 - q) = 1 := by
        rw [Rat.sub_eq_add_neg, Rat.add_comm 1 (-q), ← Rat.add_assoc, Rat.add_neg_cancel,
          Rat.zero_add]
      have hbase : q * lineageDist q n true + (1 - q) * lineageDist q n true =
          lineageDist q n true := by
        rw [← Rat.add_mul, hq, Rat.one_mul]
      simp [lineageDist, lineageDistNext]
      rw [← Rat.add_assoc, hbase]
      exact ih

/-- Exact finite-horizon survival probability for the explicit rational model. -/
theorem stochastic_lineage_survival_formula (grossBirths copyErrors repair damageInflow n : Nat) :
    lineageDist (lineageSurvivalStep grossBirths copyErrors repair damageInflow) n true =
      ratPow (copyFidelity grossBirths copyErrors * repairChance repair damageInflow) n :=
  lineageDist_alive (lineageSurvivalStep grossBirths copyErrors repair damageInflow) n

/-- At extinction, probability is one minus the survival power. -/
theorem stochastic_lineage_extinction_formula (grossBirths copyErrors repair damageInflow n : Nat) :
    lineageDist (lineageSurvivalStep grossBirths copyErrors repair damageInflow) n false =
      1 - ratPow (copyFidelity grossBirths copyErrors * repairChance repair damageInflow) n :=
  lineageDist_dead (lineageSurvivalStep grossBirths copyErrors repair damageInflow) n

end Medium.COT
