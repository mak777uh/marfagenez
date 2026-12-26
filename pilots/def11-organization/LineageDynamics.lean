import LineageExpanded

namespace Medium.COT

/-- One generation of damage load: current damage + new damage inflow - repair. -/
def damageLoadNext (damage damageInflow repair : Int) : Int :=
  damage + damageInflow - repair

/-- One generation of copy-error load: current errors + new error inflow - correction. -/
def errorLoadNext (errors errorInflow correction : Int) : Int :=
  errors + errorInflow - correction

/-- Iterated damage-load dynamics with constant inflows and repair per generation. -/
def iterateDamage : Nat → Int → Int → Int → Int
  | 0, damage, _, _ => damage
  | n + 1, damage, inflow, repair =>
      iterateDamage n (damageLoadNext damage inflow repair) inflow repair

/-- Iterated copy-error load dynamics with constant inflows and correction per generation. -/
def iterateErrors : Nat → Int → Int → Int → Int
  | 0, errors, _, _ => errors
  | n + 1, errors, inflow, correction =>
      iterateErrors n (errorLoadNext errors inflow correction) inflow correction

/-- With repair at least the damage inflow, damage load never exceeds its initial value. -/
theorem damage_load_nonincreasing_all (n : Nat) (damage inflow repair : Int)
    (h : repair >= inflow) : iterateDamage n damage inflow repair <= damage := by
  induction n generalizing damage with
  | zero => simp [iterateDamage]
  | succ n ih =>
      have hstep : damageLoadNext damage inflow repair <= damage := by
        unfold damageLoadNext
        omega
      have hnext : iterateDamage n (damageLoadNext damage inflow repair) inflow repair <=
          damageLoadNext damage inflow repair := ih (damageLoadNext damage inflow repair)
      simp [iterateDamage]
      exact Int.le_trans hnext hstep

/-- With correction at least the error inflow, copy-error load never exceeds its initial value. -/
theorem error_load_nonincreasing_all (n : Nat) (errors inflow correction : Int)
    (h : correction >= inflow) : iterateErrors n errors inflow correction <= errors := by
  induction n generalizing errors with
  | zero => simp [iterateErrors]
  | succ n ih =>
      have hstep : errorLoadNext errors inflow correction <= errors := by
        unfold errorLoadNext
        omega
      have hnext : iterateErrors n (errorLoadNext errors inflow correction) inflow correction <=
          errorLoadNext errors inflow correction := ih (errorLoadNext errors inflow correction)
      simp [iterateErrors]
      exact Int.le_trans hnext hstep

/-- Repair and error correction at least equal to their per-generation inflows preserve load limits for every finite horizon. -/
theorem repair_correction_preserve_load_limits (n : Nat)
    (damage errors damageInflow repair errorInflow correction damageMax errorMax : Int)
    (hRepair : repair >= damageInflow) (hCorrection : correction >= errorInflow)
    (hDamage : damage <= damageMax) (hErrors : errors <= errorMax) :
    iterateDamage n damage damageInflow repair <= damageMax ∧
      iterateErrors n errors errorInflow correction <= errorMax := by
  have hd := damage_load_nonincreasing_all n damage damageInflow repair hRepair
  have he := error_load_nonincreasing_all n errors errorInflow correction hCorrection
  exact ⟨Int.le_trans hd hDamage, Int.le_trans he hErrors⟩

/-- Concrete counterexample: repair below inflow accumulates damage past a limit. -/
theorem damage_repair_deficit_crosses_limit :
    ∃ (n : Nat) (damage inflow repair limit : Int),
      damage <= limit ∧ limit < iterateDamage n damage inflow repair := by
  refine ⟨2, 2, 3, 0, 5, ?_, ?_⟩ <;> decide

/-- Concrete counterexample: insufficient error correction accumulates errors past a limit. -/
theorem error_correction_deficit_crosses_limit :
    ∃ (n : Nat) (errors inflow correction limit : Int),
      errors <= limit ∧ limit < iterateErrors n errors inflow correction := by
  refine ⟨2, 2, 2, 0, 5, ?_, ?_⟩ <;> decide

end Medium.COT
