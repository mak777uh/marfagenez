import MaintenanceTime

namespace Medium.COT

/-- Net lineage balance: faithful births minus reproduction cost, deaths, and damage/error losses. -/
def lineageNet (faithfulBirths reproductionCost deaths damage : Int) : Int :=
  faithfulBirths - reproductionCost - deaths - damage

/-- Exact accounting condition for nonnegative net lineage balance in the explicit model. -/
theorem lineage_persistence_condition (faithfulBirths reproductionCost deaths damage : Int) :
    0 <= lineageNet faithfulBirths reproductionCost deaths damage ↔
      reproductionCost + deaths + damage <= faithfulBirths := by
  unfold lineageNet
  omega

/-- Concrete positive example: faithful births exceed all costs and losses. -/
theorem lineage_positive_example :
    0 < lineageNet 10 1 1 1 := by
  unfold lineageNet
  omega

/-- Counterexample: even with positive faithful births the net can be negative when losses dominate. -/
theorem lineage_can_decline :
    ∃ faithfulBirths reproductionCost deaths damage : Int,
      0 < faithfulBirths ∧ lineageNet faithfulBirths reproductionCost deaths damage < 0 := by
  refine ⟨1, 1, 1, 1, ?_⟩
  unfold lineageNet
  omega

end Medium.COT
