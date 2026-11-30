import Std

/-!
  The threshold law, part three, proved without Mathlib.

  A cell spends `cost` and earns `income · C`. The cell survives exactly when the income
  covers the cost.

  This file proves monotonicity in the map value and zero-income impossibility. The
  equality-to-survival restatement was removed because it only repeated its premise.
-/

namespace Medium

/-- **The monotone map law.**
    A higher map value can only help: if the cell survives at `C`, it survives at any
    higher `C`. -/
theorem higher_map_survives
    (income C1 C2 cost : Nat)
    (hC : C1 <= C2)
    (h : cost <= income * C1) :
    cost <= income * C2 := by
  calc cost <= income * C1 := h
  _ <= income * C2 := Nat.mul_le_mul_left income hC

/-- **The zero-income law.**
    With zero income, no positive cost can be covered. -/
theorem zero_income_dies
    (C cost : Nat)
    (hcost : 0 < cost) :
    ¬ (cost <= 0 * C) := by
  intro h
  rw [Nat.zero_mul] at h
  exact Nat.not_le.mpr hcost h


end Medium
