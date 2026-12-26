import MaintenanceTime

namespace Medium.COT

/-- Repeated explicit stock evolution for n steps with constant income, maintenance and loss. -/
def iterateStock : Nat → Int → Int → Int → Int → Int
  | 0, stock, _, _, _ => stock
  | n + 1, stock, income, maintenance, loss =>
      iterateStock n (nextStock stock income maintenance loss) income maintenance loss

/-- If the one-step balance condition holds, stock never decreases over any finite horizon. -/
theorem maintenance_multi_step_nondecreasing (n : Nat) (stock income maintenance loss : Int)
    (h : maintenance + loss <= income) :
    stock <= iterateStock n stock income maintenance loss := by
  induction n generalizing stock with
  | zero => simp [iterateStock]
  | succ n ih =>
      have hstep : stock <= nextStock stock income maintenance loss := by
        rw [maintenance_nondecreasing_iff]
        exact h
      have hnext : nextStock stock income maintenance loss <=
          iterateStock n (nextStock stock income maintenance loss) income maintenance loss :=
        ih (nextStock stock income maintenance loss)
      simp [iterateStock]
      exact Int.le_trans hstep hnext

/-- Concrete finite-time decay when income is below maintenance and loss. -/
theorem maintenance_two_step_decay_example :
    iterateStock 2 1 0 2 0 < 1 := by
  decide

/-- A deficit can cross the zero boundary after finitely many steps. -/
theorem maintenance_finite_extinction_example :
    iterateStock 2 1 0 2 0 < 0 := by
  decide

end Medium.COT
