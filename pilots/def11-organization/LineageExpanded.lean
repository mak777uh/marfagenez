import LineagePersistence

namespace Medium.COT

/-- Faithful births are gross births minus erroneous copies (integer-count model). -/
def faithfulBirthsFrom (grossBirths copyErrors : Int) : Int :=
  grossBirths - copyErrors

/-- Effective damage is gross damage minus repaired damage (integer-count model). -/
def effectiveDamage (grossDamage repair : Int) : Int :=
  grossDamage - repair

/-- Expanded lineage balance from gross births, copy errors, reproduction cost, deaths, damage and repair. -/
def lineageNetModel (grossBirths copyErrors reproductionCost deaths grossDamage repair : Int) : Int :=
  faithfulBirthsFrom grossBirths copyErrors - reproductionCost - deaths -
    effectiveDamage grossDamage repair

/-- Expanded persistence condition for the explicit integer-count model. -/
theorem lineage_expanded_persistence_condition
    (grossBirths copyErrors reproductionCost deaths grossDamage repair : Int)
    (hErrors : copyErrors <= grossBirths) (hRepair : repair <= grossDamage) :
    0 <= lineageNetModel grossBirths copyErrors reproductionCost deaths grossDamage repair ↔
      reproductionCost + deaths + grossDamage <= grossBirths - copyErrors + repair := by
  unfold lineageNetModel faithfulBirthsFrom effectiveDamage
  omega

/-- Equivalent cost ceiling when net lineage balance is nonnegative. -/
theorem reproduction_cost_ceiling
    (grossBirths copyErrors reproductionCost deaths grossDamage repair : Int)
    (hErrors : copyErrors <= grossBirths) (hRepair : repair <= grossDamage)
    (hnet : 0 <= lineageNetModel grossBirths copyErrors reproductionCost deaths grossDamage repair) :
    reproductionCost <= grossBirths - copyErrors + repair - deaths - grossDamage := by
  unfold lineageNetModel faithfulBirthsFrom effectiveDamage at hnet
  omega

/-- Concrete positive example: births after errors exceed reproduction cost, deaths and unrepaired damage. -/
theorem lineage_expanded_positive_example :
    0 < lineageNetModel 10 1 2 1 3 1 := by
  decide

/-- Counterexample: positive gross births can still yield negative net when errors and losses dominate. -/
theorem lineage_expanded_can_decline :
    ∃ grossBirths copyErrors reproductionCost deaths grossDamage repair,
      0 < grossBirths ∧ copyErrors <= grossBirths ∧ repair <= grossDamage ∧
      lineageNetModel grossBirths copyErrors reproductionCost deaths grossDamage repair < 0 := by
  refine ⟨1, 1, 1, 0, 1, 0, ?_, ?_, ?_, ?_⟩ <;> decide

end Medium.COT
