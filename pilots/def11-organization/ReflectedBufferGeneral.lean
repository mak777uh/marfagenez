import ReflectedMarkov

namespace Medium.COT

/-- Downward reflected load step (inflow 0, repair 1). -/
def downLoad (s : Nat) : Nat :=
  if s = 0 then 0 else s - 1

/-- Upward step (inflow 2, repair 1); reaching L enters absorbing failure state L. -/
def upLoad (L s : Nat) : Nat :=
  if s = L then L
  else if s + 1 >= L then L
  else s + 1

/-- Finite-horizon failure probability from state s with buffer failure threshold L. -/
def failProb (L : Nat) (p : Rat) : Nat → Nat → Rat
  | 0, s => if s = L then 1 else 0
  | n + 1, s =>
      if s = L then 1
      else
        (1 - p) * failProb L p n (downLoad s) +
          p * failProb L p n (upLoad L s)

/-- If fewer than the required upward steps remain, failure is impossible. -/
theorem failProb_lt_zero (L : Nat) (p : Rat) (n s : Nat) (h : s + n < L) :
    failProb L p n s = 0 := by
  induction n generalizing s with
  | zero =>
      have hs : s ≠ L := by omega
      simp [failProb, hs]
  | succ n ih =>
      have hs : s ≠ L := by omega
      have hdown : downLoad s + n < L := by
        unfold downLoad
        split <;> omega
      have hupEq : upLoad L s = s + 1 := by
        have hlt : ¬ (s + 1 >= L) := by omega
        unfold upLoad
        rw [if_neg hs, if_neg hlt]
      have hup : upLoad L s + n < L := by omega
      rw [failProb, if_neg hs, ih (downLoad s) hdown, ih (upLoad L s) hup]
      simp [Rat.mul_zero, Rat.add_zero]

/-- If exactly n upward steps are needed and n steps remain, failure occurs iff all n steps are upward,
    so its probability is p^n. -/
theorem failProb_minimal_boundary (L : Nat) (p : Rat) (n s : Nat) (h : s + n = L) :
    failProb L p n s = ratPow p n := by
  induction n generalizing s with
  | zero =>
      have hs : s = L := by omega
      simp [failProb, hs, ratPow]
  | succ n ih =>
      have hs : s ≠ L := by omega
      have hdown : downLoad s + n < L := by
        unfold downLoad
        split <;> omega
      have hupEq : upLoad L s + n = L := by
        unfold upLoad
        rw [if_neg hs]
        by_cases hge : s + 1 >= L
        · rw [if_pos hge]
          have hn : n = 0 := by omega
          rw [hn]
          rfl
        · rw [if_neg hge]
          omega
      rw [failProb, if_neg hs, failProb_lt_zero L p n (downLoad s) hdown,
        ih (upLoad L s) hupEq]
      simp [Rat.mul_zero, Rat.zero_add, ratPow]

/-- General finite-buffer theorem: from zero load, after L steps failure probability is p^L. -/
theorem reflected_buffer_failure_general (L : Nat) (p : Rat) :
    failProb L p L 0 = ratPow p L := by
  exact failProb_minimal_boundary L p L 0 (by omega)

/-- Before L steps, overflow from zero is impossible. -/
theorem reflected_buffer_no_failure_before_L (L : Nat) (p : Rat) (n : Nat) (h : n < L) :
    failProb L p n 0 = 0 := by
  exact failProb_lt_zero L p n 0 (by omega)

/-- Positive upward probability gives positive L-step overflow probability. -/
theorem reflected_buffer_failure_positive (L : Nat) (p : Rat) (hp : 0 < p) :
    0 < failProb L p L 0 := by
  rw [reflected_buffer_failure_general]
  induction L with
  | zero =>
      rw [ratPow]
      decide
  | succ n ih =>
      simp [ratPow]
      exact Rat.mul_pos hp ih

end Medium.COT
