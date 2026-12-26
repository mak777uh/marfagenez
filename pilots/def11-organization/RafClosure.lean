import ClosureOperator

namespace Medium.COT

/-- A molecule is involved in a reaction set if it occurs as input, output or catalyst. -/
def Involved (R : List Rxn) (m : Mol) : Prop :=
  ∃ r ∈ R, m ∈ r.inputs ∨ m ∈ r.outputs ∨ m ∈ r.catalysts

/-- Reflexive autocatalysis: each reaction in R has a catalyst involved in R. -/
def RA (R : List Rxn) : Prop :=
  ∀ r ∈ R, ∃ c ∈ r.catalysts, Involved R c

/-- Whether all inputs of a reaction occur in the available molecule list. -/
def inputsMetB (C : List Mol) (r : Rxn) : Bool :=
  r.inputs.all (fun m => decide (m ∈ C))

/-- One food-generation step: add outputs of R-reactions whose inputs are already available. -/
def outputsOf : List Rxn → List Mol
  | [] => []
  | r :: rs => r.outputs ++ outputsOf rs

def fgenNext (R : List Rxn) (C : List Mol) : List Mol :=
  C ++ outputsOf (R.filter (fun r => inputsMetB C r))

/-- n steps of food generation from R starting with available molecules C. -/
def fgenN (R : List Rxn) : Nat → List Mol → List Mol
  | 0, C => C
  | n + 1, C => fgenN R n (fgenNext R C)

/-- All inputs of R are available within n food-generation steps from F. -/
def FGeneratedWithin (F : List Mol) (R : List Rxn) (n : Nat) : Prop :=
  ∀ r ∈ R, ∀ m ∈ r.inputs, m ∈ fgenN R n F

/-- R is food-generated from F by some finite number of steps. -/
def FGeneratedFrom (F : List Mol) (R : List Rxn) : Prop :=
  ∃ n, FGeneratedWithin F R n

/-- Reaction-set RAF predicate: reflexively autocatalytic and food-generated. -/
def RAF (F : List Mol) (R : List Rxn) : Prop :=
  RA R ∧ FGeneratedFrom F R

/-- Concrete RAF cycle raf1 -> raf2 -> raf3 from food, using the existing raf reactions. -/
theorem raf_cycle_is_raf : RAF [Mol.food] [raf1, raf2, raf3] := by
  constructor
  · intro r hr
    simp at hr
    rcases hr with rfl | rfl | rfl
    · exact ⟨Mol.a, by simp [raf1], raf1, by simp, by simp [raf1]⟩
    · exact ⟨Mol.b, by simp [raf2], raf2, by simp, by simp [raf2]⟩
    · exact ⟨Mol.a, by simp [raf3], raf3, by simp, by simp [raf3]⟩
  · refine ⟨2, ?_⟩
    intro r hr m hm
    simp at hr
    rcases hr with rfl | rfl | rfl
    · simp [raf1] at hm
      subst hm
      decide
    · simp [raf2] at hm
      subst hm
      decide
    · simp [raf3] at hm
      subst hm
      decide

/-- Non-equivalence witness: the RAF reaction set exists while one COT closure round from food
    produces no a, because raf1 needs catalyst a already present. -/
theorem raf_not_molecular_closure_one_step :
    RAF [Mol.food] [raf1, raf2, raf3] ∧ Mol.a ∉ closureN rafNet 1 [Mol.food] := by
  constructor
  · exact raf_cycle_is_raf
  · decide

end Medium.COT
