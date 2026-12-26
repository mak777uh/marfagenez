import LineageDynamics

namespace Medium.COT

/-- Reflected load step W' = max(0, W + inflow - repair), written with an if. -/
def reflectedLoadNext (load inflow repair : Int) : Int :=
  if 0 <= load + inflow - repair then load + inflow - repair else 0

/-- Iterated reflected load under constant inflow and repair. -/
def iterateReflectedLoad : Nat → Int → Int → Int → Int
  | 0, load, _, _ => load
  | n + 1, load, inflow, repair =>
      iterateReflectedLoad n (reflectedLoadNext load inflow repair) inflow repair

/-- Run reflected load over an explicit list of inflows (constant repair). -/
def runReflectedInflows : List Int → Int → Int → Int
  | [], load, _ => load
  | x :: xs, load, repair => runReflectedInflows xs (reflectedLoadNext load x repair) repair

/-- One reflected step never exceeds a nonnegative starting load when repair covers inflow. -/
theorem reflected_load_step_le (load inflow repair : Int)
    (hload : 0 <= load) (h : repair >= inflow) :
    reflectedLoadNext load inflow repair <= load := by
  unfold reflectedLoadNext
  split
  · omega
  · exact hload

/-- Under repair >= inflow, reflected load never exceeds a nonnegative starting load. -/
theorem reflected_load_nonincreasing_all (n : Nat) (load inflow repair : Int)
    (hload : 0 <= load) (h : repair >= inflow) :
    iterateReflectedLoad n load inflow repair <= load := by
  induction n generalizing load with
  | zero => simp [iterateReflectedLoad]
  | succ n ih =>
      have hstep := reflected_load_step_le load inflow repair hload h
      have hnonneg : 0 <= reflectedLoadNext load inflow repair := by
        unfold reflectedLoadNext
        split <;> omega
      have hnext := ih (reflectedLoadNext load inflow repair) hnonneg
      simp [iterateReflectedLoad]
      exact Int.le_trans hnext hstep

/-- Concrete finite-horizon deficit example with nonnegative reflection. -/
theorem reflected_damage_deficit_example :
    iterateReflectedLoad 2 2 3 0 = 8 := by
  decide

/-- Pathwise counterexample to average-drift sufficiency: inflows [0,3] with repair 2 have total 3 < 4,
    yet reflection discards the unused repair in step 1 and load grows from 0 to 1. -/
theorem average_drift_pathwise_counterexample :
    runReflectedInflows [(0 : Int), 3] 0 2 = 1 ∧ isum [(0 : Int), 3] = 3 ∧ (3 : Int) < 2 * 2 := by
  decide

end Medium.COT
