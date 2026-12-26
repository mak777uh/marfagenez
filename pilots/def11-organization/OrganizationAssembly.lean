import MassMaintaining

namespace Medium.COT

theorem closed_and_mass_maintaining_organization (N : Net) (C : List Mol)
    (hc : Closed N C) (hm : MassMaintaining N C) : Organization N C :=
  ⟨hc, mass_maintaining_implies_selfmaintaining N C hm⟩

def mcR1 : Rxn := { inputs := [Mol.a], outputs := [Mol.b], catalysts := [] }
def mcR2 : Rxn := { inputs := [], outputs := [Mol.a], catalysts := [] }
def mcNet : Net := { rxn := [mcR1, mcR2] }
def mcFlux (r : Rxn) : Int :=
  if r.inputs = [Mol.a] ∧ r.outputs = [Mol.b] ∧ r.catalysts = [] then 1
  else if r.inputs = [] ∧ r.outputs = [Mol.a] ∧ r.catalysts = [] then 2
  else 0

theorem mc_mass_maintaining : MassMaintaining mcNet [Mol.a] := by
  refine ⟨mcFlux, ?_, ?_, ?_⟩
  · intro r hr hen
    simp [mcNet] at hr
    rcases hr with rfl | rfl <;> simp [mcFlux, mcR1, mcR2]
  · intro r hnot
    have h1 : ¬ (r.inputs = [Mol.a] ∧ r.outputs = [Mol.b] ∧ r.catalysts = []) := by
      intro hc
      apply hnot
      rcases hc with ⟨hi, _, hcat⟩
      simp [Rxn.Enabled, hi, hcat]
    have h2 : ¬ (r.inputs = [] ∧ r.outputs = [Mol.a] ∧ r.catalysts = []) := by
      intro hc
      apply hnot
      rcases hc with ⟨hi, _, hcat⟩
      simp [Rxn.Enabled, hi, hcat]
    simp [mcFlux, h1, h2]
  · intro m hm
    simp at hm
    subst hm
    simp [isum, mult, mcNet, mcFlux, mcR1, mcR2]

theorem mc_not_closed : ¬ Closed mcNet [Mol.a] := by
  intro hcl
  have hen : mcR1.Enabled [Mol.a] := by simp [mcR1, Rxn.Enabled]
  have hmem := hcl mcR1 (by simp [mcNet]) hen Mol.b (by simp [mcR1])
  simp at hmem

theorem mass_maintaining_not_closed : ∃ N C, MassMaintaining N C ∧ ¬ Closed N C :=
  ⟨mcNet, [Mol.a], mc_mass_maintaining, mc_not_closed⟩

end Medium.COT
