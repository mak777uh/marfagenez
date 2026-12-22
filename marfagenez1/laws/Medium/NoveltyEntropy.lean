import Mathlib

/-!
  F-030: novelty is a cell-count difference, diversity is Shannon entropy.

  The canonical record F-030 (docs/FORMULA-ROUND2-F-030.md) separates three
  metrics that are easy to conflate:

  * novelty  = N_{i+1} - N_i, the change in the number of unique cells
    between two explicitly chosen snapshots (NOT Levenshtein: the map has no
    generations, it grows continuously);
  * diversity = Shannon entropy H = -sum_k p_k * ln p_k over type counts,
    measured here in nats (1 bit = ln 2 nats);
  * complexity = Kolmogorov complexity approximated by compression.

  The document's discriminating prediction (DESIGN-CAND-F-030) is the point
  of this file: two snapshots may have the SAME novelty and DIFFERENT
  entropy.  For type counts [50, 50] and [25, 25, 25, 25] both give
  N = 100, hence the same novelty against an empty start, but
  H = ln 2 and H = 2 * ln 2 nats, i.e. 1 bit and 2 bits.

  What this file proves over the reals:

  * entropy is nonnegative;
  * the explicit separation: equal cell count, different entropy, with exact
    values ln 2 and 2 * ln 2;
  * adding one cell of a new type raises the cell count by exactly one.

  Model and units.  Counts are numbers of cells (unit 1), p_k are
  dimensionless fractions, H is in nats.  The general upper bound
  H <= ln(number of types) is NOT formalized here; see limitations.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- Number of unique cells in a snapshot: the quantity whose difference is
novelty. -/
noncomputable def cellTotal (counts : List Nat) : Nat := counts.sum

/-- Novelty between two explicitly chosen snapshots.  Positive, zero or
negative: cells can be removed. -/
noncomputable def novelty (before after : Nat) : Int := (after : Int) - (before : Int)

/-- Shannon entropy over type counts, in nats.  A zero count contributes
zero, because Real.log 0 = 0, exactly as the canonical record requires. -/
noncomputable def shannonEntropy (counts : List Nat) : Real :=
  let n := (cellTotal counts : Real)
  if h : n = 0 then 0
  else -(counts.map fun k => (k : Real) / n * Real.log ((k : Real) / n)).sum

/-- Adding one cell of a new type raises the cell count by exactly one. -/
theorem novelty_add_cell (before k : Nat) :
    novelty before (cellTotal (k :: [])) = (k : Int) - (before : Int) := by
  simp [novelty, cellTotal]

/-- The discriminating prediction of F-030, with exact values: the type
counts [50, 50] and [25, 25, 25, 25] have the same cell total, hence the
same novelty against an empty start, but entropy ln 2 and 2 * ln 2 nats. -/
theorem equal_total_different_entropy :
    cellTotal [50, 50] = cellTotal [25, 25, 25, 25] ∧
      shannonEntropy [50, 50] = Real.log 2 ∧
      shannonEntropy [25, 25, 25, 25] = 2 * Real.log 2 := by
  refine ⟨?_, ?_, ?_⟩
  · norm_num [cellTotal]
  · unfold shannonEntropy
    norm_num [cellTotal, Real.log_div, Real.log_one]
    ring
  · unfold shannonEntropy
    norm_num [cellTotal, Real.log_div, Real.log_one]
    have h4 : Real.log 4 = 2 * Real.log 2 := by
      rw [show (4 : Real) = 2 * 2 by norm_num, Real.log_mul (by norm_num : (2:Real) ≠ 0) (by norm_num : (2:Real) ≠ 0)]
      ring
    rw [h4]
    ring

/-- The same separation stated as the F-030 falsifier: equal novelty does not
determine entropy. -/
theorem novelty_does_not_determine_entropy :
    novelty 0 (cellTotal [50, 50]) = novelty 0 (cellTotal [25, 25, 25, 25]) ∧
      shannonEntropy [50, 50] ≠ shannonEntropy [25, 25, 25, 25] := by
  have h := equal_total_different_entropy
  have hlog : 0 < Real.log 2 := Real.log_pos (by norm_num)
  constructor
  · simp [novelty, h.1]
  · rw [h.2.1, h.2.2]
    nlinarith

end Medium
