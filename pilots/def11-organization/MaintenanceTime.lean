import OrganizationWitness

namespace Medium.COT

/-- One explicit discrete resource step: next stock = stock + income - maintenance - loss. -/
def nextStock (stock income maintenance loss : Int) : Int :=
  stock + income - maintenance - loss

/-- Model-scoped repair/damage loss: product of per-step damage and repair cost. -/
def damageCost (dr rc : Int) : Int := dr * rc

/-- Stock is nondecreasing in one step iff maintenance plus loss does not exceed income. -/
theorem maintenance_nondecreasing_iff (stock income maintenance loss : Int) :
    stock <= nextStock stock income maintenance loss ↔ maintenance + loss <= income := by
  unfold nextStock
  omega

/-- Conditional maintenance inequality for the explicit loss = damage * repair-cost model. -/
theorem maintenance_inequality_nondecreasing (stock income maintenance dr rc : Int)
    (h : maintenance + damageCost dr rc <= income) :
    stock <= nextStock stock income maintenance (damageCost dr rc) := by
  rw [maintenance_nondecreasing_iff]
  exact h

/-- Concrete nondecreasing example under the condition. -/
theorem maintenance_growth_example :
    (10 : Int) <= nextStock 10 5 2 1 := by
  unfold nextStock
  omega

/-- Without the inequality the stock can strictly decrease even from a nonnegative value. -/
theorem maintenance_deficit_not_universal :
    ∃ stock income maintenance dr rc : Int,
      0 <= stock ∧ nextStock stock income maintenance (damageCost dr rc) < stock := by
  refine ⟨1, 0, 1, 1, 1, ?_⟩
  unfold nextStock damageCost
  omega

/-- A deficit can cross the zero viability boundary in one step. -/
theorem maintenance_can_break_viability :
    ∃ stock income maintenance dr rc : Int,
      0 <= stock ∧ nextStock stock income maintenance (damageCost dr rc) < 0 := by
  refine ⟨1, 0, 2, 1, 1, ?_⟩
  unfold nextStock damageCost
  omega

end Medium.COT
