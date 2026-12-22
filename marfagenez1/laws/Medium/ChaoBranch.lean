import Mathlib

/-!
  F-006: the square-root branch behind the -1/2 exponent.

  The canonical record F-006 (docs/FORMULA-ROUND2-F-006.md, kg node F-006) is
  marked postulated.  It illustrates the finite-load / divergent-derivative
  behaviour near h_c with the local expansion

      D*(h) = D_c + C*sqrt(h_c - h),      eps = h_c - h.

  What this file proves over the reals, for C > 0 and h < h_c:

  * chaoBranch: the branch D_c + C*sqrt(h_c - h);
  * chaoBranch_diff: the difference quotient identity in cleared form,
      (D*(h2) - D*(h)) * (sqrt(h_c-h2) + sqrt(h_c-h)) = -C * (h2 - h),
    which is the algebraic content of the -1/2 exponent: the change in the
    branch is a fixed finite quantity divided by a denominator that
    vanishes as h2 -> h_c.

  This is the honest content of the -1/2 claim, stated without calculus.
  It does NOT prove that Chao has this branch; the record itself says the
  branch equation is absent.

  Model and units.  h and h_c are retention shares (unit 1), D_c and C are
  loads (unit 1).

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- The square-root branch of the record: D_c + C*sqrt(h_c - h). -/
noncomputable def chaoBranch (D_c C h_c h : Real) : Real :=
  D_c + C * Real.sqrt (h_c - h)

/-- The difference quotient identity of the branch, cleared of denominators. -/
theorem chaoBranch_diff (D_c C h_c h h2 : Real)
    (hh : h < h_c) (hh2 : h2 < h_c) :
    (chaoBranch D_c C h_c h2 - chaoBranch D_c C h_c h)
        * (Real.sqrt (h_c - h2) + Real.sqrt (h_c - h))
      = -C * (h2 - h) := by
  have hA : 0 <= h_c - h2 := by linarith
  have hB : 0 <= h_c - h := by linarith
  have hsqA := Real.sq_sqrt hA
  have hsqB := Real.sq_sqrt hB
  unfold chaoBranch
  calc
    (D_c + C * Real.sqrt (h_c - h2) - (D_c + C * Real.sqrt (h_c - h)))
        * (Real.sqrt (h_c - h2) + Real.sqrt (h_c - h))
        = C * (Real.sqrt (h_c - h2) * Real.sqrt (h_c - h2)
              - Real.sqrt (h_c - h) * Real.sqrt (h_c - h)) := by ring
    _ = C * ((h_c - h2) - (h_c - h)) := by
          rw [← pow_two, ← pow_two, Real.sq_sqrt hA, Real.sq_sqrt hB]
    _ = -C * (h2 - h) := by ring

end Medium
