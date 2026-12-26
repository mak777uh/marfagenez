import OrganizationWitness

namespace Medium.COT

/-- n rounds of COT production closure from C: closureN N 0 C = C, closureN N (n+1) C = step N (closureN N n C). -/
def closureN (N : Net) : Nat → List Mol → List Mol
  | 0, C => C
  | n + 1, C => step N (closureN N n C)

/-- Closure iteration is extensive: every original molecule remains at every finite round. -/
theorem closureN_extensive (N : Net) (n : Nat) (C : List Mol) :
    ∀ m, m ∈ C → m ∈ closureN N n C := by
  induction n with
  | zero => intro m hm; exact hm
  | succ n ih =>
      intro m hm
      have h := step_extensive N (closureN N n C) m (ih m hm)
      simpa [closureN] using h

/-- On chainNet, one production round from [a] is not yet closed. -/
theorem chain_closure_one_step_not_closed :
    ¬ Closed chainNet (closureN chainNet 1 [Mol.a]) := by
  decide

/-- On chainNet, two production rounds from [a] yield a closed set containing e. -/
theorem chain_closure_two_steps_closed :
    Closed chainNet (closureN chainNet 2 [Mol.a]) ∧ Mol.e ∈ closureN chainNet 2 [Mol.a] := by
  decide

end Medium.COT
