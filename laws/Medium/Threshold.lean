import Std

/-!
  The threshold law, proved without Mathlib.

  A cell spends `cost` and earns `income · C`, where `C` is the map. The cell survives
  exactly when the income covers the cost.

  This file proves monotonicity in income and zero-map impossibility. The direct
  `survives`/`dies` predicate restatements were removed because they merely repeated
  their premises and added no mathematical result.
-/

namespace Medium

/-- The income needed to survive, given the cost and the map value. -/
def threshold (cost C : Nat) : Nat :=
  if C = 0 then 0 else (cost + C - 1) / C

/-- **The monotone income law.**
    A higher income can only help: if the cell survives at `income`, it survives at any
    higher income. -/
theorem higher_income_survives
    (income1 income2 C cost : Nat)
    (hinc : income1 <= income2)
    (h : cost <= income1 * C) :
    cost <= income2 * C := by
  calc cost <= income1 * C := h
  _ <= income2 * C := Nat.mul_le_mul_right C hinc

/-- **The zero-map law.**
    With a zero map, no income can cover a positive cost. -/
theorem zero_map_no_survival
    (income cost : Nat)
    (hcost : 0 < cost) :
    ¬ (cost <= income * 0) := by
  intro h
  rw [Nat.mul_zero] at h
  exact Nat.not_le.mpr hcost h

/-- **The threshold is positive when the cost is positive.**
    If the cost is positive and the map is positive, the threshold is positive. -/
theorem threshold_pos
    (cost C : Nat)
    (hcost : 0 < cost)
    (hC : 0 < C) :
    0 < threshold cost C := by
  unfold threshold
  rw [ite_eq_right (Nat.ne_of_gt hC)]
  apply Nat.div_pos
  · omega
  · exact hC


/-- **Zero cost needs no income.**
    A cell with nothing to pay survives at any map, including the zero map. -/
theorem threshold_zero_cost (C : Nat) : threshold 0 C = 0 := by
  unfold threshold
  by_cases hC : C = 0
  · simp [hC]
  · rw [ite_eq_right hC, Nat.zero_add]
    exact Nat.div_eq_of_lt (by omega : C - 1 < C)

/-- **A unit map makes the threshold equal the cost.**
    With one unit of map per cell, the threshold is the cost itself. -/
theorem threshold_one (cost : Nat) : threshold cost 1 = cost := by
  simp [threshold]

/-- **The threshold is monotone in the cost.**
    A costlier cell needs at least as much income. -/
theorem threshold_mono_cost (cost1 cost2 C : Nat) (h : cost1 <= cost2) :
    threshold cost1 C <= threshold cost2 C := by
  unfold threshold
  by_cases hC : C = 0
  · simp [hC]
  · simp only [ite_eq_right hC]
    apply Nat.div_le_div_right
    omega

/-- **The threshold never exceeds the cost plus the map.**
    A coarse bound that needs no division reasoning. -/
theorem threshold_le_add (cost C : Nat) (hC : 0 < C) :
    threshold cost C <= cost + C := by
  unfold threshold
  rw [ite_eq_right (Nat.ne_of_gt hC)]
  have hdiv := Nat.div_le_self (cost + C - 1) C
  omega

end Medium
