import OrganizationAssembly

namespace Medium.COT

def cycleRxn : Rxn := { inputs := [Mol.a], outputs := [Mol.a], catalysts := [] }
def cycleNet : Net := { rxn := [cycleRxn] }
def cycleFlux (r : Rxn) : Int :=
  if r.inputs = [Mol.a] ∧ r.outputs = [Mol.a] ∧ r.catalysts = [] then 1 else 0

theorem cycle_mass_maintaining : MassMaintaining cycleNet [Mol.a] := by
  refine ⟨cycleFlux, ?_, ?_, ?_⟩
  · intro r hr hen
    simp [cycleNet] at hr
    subst hr
    simp [cycleFlux, cycleRxn]
  · intro r hnot
    have h1 : ¬ (r.inputs = [Mol.a] ∧ r.outputs = [Mol.a] ∧ r.catalysts = []) := by
      intro hc
      apply hnot
      rcases hc with ⟨hi, ho, hcat⟩
      simp [Rxn.Enabled, hi, ho, hcat]
    simp [cycleFlux, h1]
  · intro m hm
    simp at hm
    subst hm
    simp [isum, mult, cycleNet, cycleFlux, cycleRxn]

theorem cycle_closed : Closed cycleNet [Mol.a] := by
  intro r hr hen m hm
  simp [cycleNet] at hr
  subst hr
  simp [cycleRxn] at hm
  subst hm
  simp

theorem cycle_organization : Organization cycleNet [Mol.a] :=
  closed_and_mass_maintaining_organization cycleNet [Mol.a] cycle_closed cycle_mass_maintaining

theorem cycle_organization_nonvacuous :
    Organization cycleNet [Mol.a] ∧ [Mol.a] ≠ [] ∧ ∃ r ∈ cycleNet.rxn, r.Enabled [Mol.a] := by
  refine ⟨cycle_organization, ?_, ?_⟩
  · simp
  · refine ⟨cycleRxn, by simp [cycleNet], ?_⟩
    simp [cycleRxn, Rxn.Enabled]

end Medium.COT
