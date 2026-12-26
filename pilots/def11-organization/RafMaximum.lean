import RafUnion

namespace Medium.COT

/-- Reaction list R is a subset of the reactions of network N. -/
def ReactionSubset (R : List Rxn) (N : Net) : Prop :=
  ∀ r ∈ R, r ∈ N.rxn

/-- M is a maximum RAF of finite network N: M is RAF, lies in N, and contains every RAF subset of N. -/
def MaxRAF (F : List Mol) (N : Net) (M : List Rxn) : Prop :=
  RAF F M ∧ ReactionSubset M N ∧
    ∀ R, ReactionSubset R N → RAF F R → ∀ r ∈ R, r ∈ M

/-- Semantic union of all RAF subsets of N: a reaction belongs iff it belongs to some RAF subset of N. -/
def InAllRAFUnion (F : List Mol) (N : Net) (r : Rxn) : Prop :=
  ∃ R, ReactionSubset R N ∧ RAF F R ∧ r ∈ R

/-- A maximum RAF's reactions are exactly the semantic union of all RAF subsets of N. -/
theorem maxRAF_members_iff_allRAFUnion {F : List Mol} {N : Net} {M : List Rxn}
    (hM : MaxRAF F N M) :
    ∀ r, r ∈ M ↔ InAllRAFUnion F N r := by
  intro r
  constructor
  · intro hr
    exact ⟨M, hM.2.1, hM.1, hr⟩
  · intro h
    rcases h with ⟨R, hRN, hRAF, hr⟩
    exact hM.2.2 R hRN hRAF r hr

/-- Maximum RAF is unique in reaction membership when it exists. -/
theorem maxRAF_unique_members {F : List Mol} {N : Net} {M M' : List Rxn}
    (hM : MaxRAF F N M) (hM' : MaxRAF F N M') :
    ∀ r, r ∈ M ↔ r ∈ M' := by
  intro r
  constructor
  · intro hr
    exact hM'.2.2 M hM.2.1 hM.1 r hr
  · intro hr
    exact hM.2.2 M' hM'.2.1 hM'.1 r hr

/-- Every RAF subset of N is contained in any MaxRAF. -/
theorem raf_subset_of_maxRAF {F : List Mol} {N : Net} {M R : List Rxn}
    (hM : MaxRAF F N M) (hRN : ReactionSubset R N) (hR : RAF F R) :
    ∀ r ∈ R, r ∈ M :=
  hM.2.2 R hRN hR

end Medium.COT
