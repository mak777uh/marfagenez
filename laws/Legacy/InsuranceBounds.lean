import Mathlib

namespace Medium

/-- Second-order lower bound for log(1+x): for x ≥ 0 the exact log-growth is at least
x - x^2/2, i.e. the insurance price is at most the quadratic correction. -/
theorem log_one_add_ge_sub_sq_div_two (x : ℝ) (hx : 0 ≤ x) :
    x - x^2/2 ≤ Real.log (1 + x) := by
  have hderiv : ∀ t : ℝ, 0 < 1 + t →
      HasDerivAt (fun s : ℝ => Real.log (1 + s) - s + s^2/2) (t^2/(1+t)) t := by
    intro t ht
    have h1 : HasDerivAt (fun s : ℝ => Real.log (1 + s)) (1/(1+t)) t := by
      have hlin : HasDerivAt (fun s : ℝ => 1 + s) 1 t := by
        simpa [add_comm] using (hasDerivAt_id t).const_add 1
      have := hlin.log (by positivity : (1 + t) ≠ 0)
      simpa using this
    have h2 : HasDerivAt (fun s : ℝ => Real.log (1 + s) - s + s^2/2) (1/(1+t) - 1 + t) t := by
      have h := h1.sub (hasDerivAt_id t) |>.add ((hasDerivAt_id t).pow 2 |>.div_const 2)
      convert h using 1
      · ext s; simp
      · simp
    have heq : 1/(1+t) - 1 + t = t^2/(1+t) := by field_simp; ring
    rw [← heq]
    exact h2
  have hmono : MonotoneOn (fun s : ℝ => Real.log (1 + s) - s + s^2/2) (Set.Ici 0) := by
    apply monotoneOn_of_deriv_nonneg (convex_Ici 0)
    · have hcont_log : ContinuousOn (fun s : ℝ => Real.log (1 + s)) (Set.Ici 0) := by
        apply ContinuousOn.log
        · exact continuousOn_const.add continuousOn_id
        · intro s hs; have hs0 : 0 ≤ s := hs; positivity
      have hcont_sq : ContinuousOn (fun s : ℝ => s^2/2) (Set.Ici 0) := by
        exact (continuousOn_id.pow 2).div_const 2
      exact hcont_log.sub continuousOn_id |>.add hcont_sq
    · intro t ht
      have ht0 : 0 < t := by simpa using ht
      exact (hderiv t (by linarith)).differentiableAt.differentiableWithinAt
    · intro t ht
      have ht0 : 0 < t := by simpa using ht
      rw [(hderiv t (by linarith)).deriv]
      positivity
  have h0 : (0:ℝ) ∈ Set.Ici (0:ℝ) := Set.mem_Ici.mpr le_rfl
  have h := hmono h0 (Set.mem_Ici.mpr hx) hx
  dsimp only at h
  have hf0 : Real.log (1 + (0:ℝ)) - 0 + 0^2/2 = 0 := by norm_num
  rw [hf0] at h
  linarith

/-- Third-order upper bound for log(1+x): for x ≥ 0 the quadratic correction
x - x^2/2 overshoots by at most x^3/3. -/
theorem log_one_add_le_sub_sq_add_cube (x : ℝ) (hx : 0 ≤ x) :
    Real.log (1 + x) ≤ x - x^2/2 + x^3/3 := by
  have hderiv : ∀ t : ℝ, 0 < 1 + t →
      HasDerivAt (fun s : ℝ => s - s^2/2 + s^3/3 - Real.log (1 + s)) (t^3/(1+t)) t := by
    intro t ht
    have h1 : HasDerivAt (fun s : ℝ => Real.log (1 + s)) (1/(1+t)) t := by
      have hlin : HasDerivAt (fun s : ℝ => 1 + s) 1 t := by
        simpa [add_comm] using (hasDerivAt_id t).const_add 1
      have := hlin.log (by positivity : (1 + t) ≠ 0)
      simpa using this
    have h2 : HasDerivAt (fun s : ℝ => s - s^2/2 + s^3/3 - Real.log (1 + s))
        (1 - t + t^2 - 1/(1+t)) t := by
      have hpoly : HasDerivAt (fun s : ℝ => s - s^2/2 + s^3/3) (1 - t + t^2) t := by
        have h := (hasDerivAt_id t).sub ((hasDerivAt_id t).pow 2 |>.div_const 2)
          |>.add ((hasDerivAt_id t).pow 3 |>.div_const 3)
        convert h using 1
        · ext s; simp
        · simp
      have := hpoly.sub h1
      convert this using 1
    have heq : 1 - t + t^2 - 1/(1+t) = t^3/(1+t) := by field_simp; ring
    rw [← heq]
    exact h2
  have hmono : MonotoneOn (fun s : ℝ => s - s^2/2 + s^3/3 - Real.log (1 + s)) (Set.Ici 0) := by
    apply monotoneOn_of_deriv_nonneg (convex_Ici 0)
    · have hcont_log : ContinuousOn (fun s : ℝ => Real.log (1 + s)) (Set.Ici 0) := by
        apply ContinuousOn.log
        · exact continuousOn_const.add continuousOn_id
        · intro s hs; have hs0 : 0 ≤ s := hs; positivity
      have hcont_poly : ContinuousOn (fun s : ℝ => s - s^2/2 + s^3/3) (Set.Ici 0) := by
        exact (continuousOn_id.sub ((continuousOn_id.pow 2).div_const 2)).add ((continuousOn_id.pow 3).div_const 3)
      exact hcont_poly.sub hcont_log
    · intro t ht
      have ht0 : 0 < t := by simpa using ht
      exact (hderiv t (by linarith)).differentiableAt.differentiableWithinAt
    · intro t ht
      have ht0 : 0 < t := by simpa using ht
      rw [(hderiv t (by linarith)).deriv]
      positivity
  have h0 : (0:ℝ) ∈ Set.Ici (0:ℝ) := Set.mem_Ici.mpr le_rfl
  have h := hmono h0 (Set.mem_Ici.mpr hx) hx
  dsimp only at h
  have hf0 : (0:ℝ) - 0^2/2 + 0^3/3 - Real.log (1 + 0) = 0 := by norm_num
  rw [hf0] at h
  linarith

/-- Quantified error of the insurance approximation: the quadratic correction
x - x^2/2 differs from log(1+x) by at most x^3/3. -/
theorem insurance_error_bound (x : ℝ) (hx : 0 ≤ x) :
    |Real.log (1 + x) - (x - x^2/2)| ≤ x^3/3 := by
  have h1 := log_one_add_ge_sub_sq_div_two x hx
  have h2 := log_one_add_le_sub_sq_add_cube x hx
  rw [abs_le]
  constructor
  · have hx3 : 0 ≤ x^3/3 := by positivity
    linarith
  · linarith

/-- For negative deviations (-1 < x ≤ 0) the quadratic correction x - x^2/2
underestimates log(1+x): the insurance price is at least x^2/2. -/
theorem log_one_add_le_sub_sq_div_two_of_nonpos (x : ℝ) (hx1 : -1 < x) (hx0 : x ≤ 0) :
    Real.log (1 + x) ≤ x - x^2/2 := by
  have hderiv : ∀ t : ℝ, -1 < t →
      HasDerivAt (fun s : ℝ => Real.log (1 + s) - s + s^2/2) (t^2/(1+t)) t := by
    intro t ht
    have ht1 : 0 < 1 + t := by linarith
    have h1 : HasDerivAt (fun s : ℝ => Real.log (1 + s)) (1/(1+t)) t := by
      have hlin : HasDerivAt (fun s : ℝ => 1 + s) 1 t := by
        simpa [add_comm] using (hasDerivAt_id t).const_add 1
      have := hlin.log (by positivity : (1 + t) ≠ 0)
      simpa using this
    have h2 : HasDerivAt (fun s : ℝ => Real.log (1 + s) - s + s^2/2) (1/(1+t) - 1 + t) t := by
      have h := h1.sub (hasDerivAt_id t) |>.add ((hasDerivAt_id t).pow 2 |>.div_const 2)
      convert h using 1
      · ext s; simp
      · simp
    have heq : 1/(1+t) - 1 + t = t^2/(1+t) := by field_simp; ring
    rw [← heq]
    exact h2
  have hmono : MonotoneOn (fun s : ℝ => Real.log (1 + s) - s + s^2/2) (Set.Ioi (-1)) := by
    apply monotoneOn_of_deriv_nonneg (convex_Ioi (-1))
    · have hcont_log : ContinuousOn (fun s : ℝ => Real.log (1 + s)) (Set.Ioi (-1)) := by
        apply ContinuousOn.log
        · exact continuousOn_const.add continuousOn_id
        · intro s hs; have hs1 : -1 < s := hs; linarith
      have hcont_sq : ContinuousOn (fun s : ℝ => s^2/2) (Set.Ioi (-1)) := by
        exact (continuousOn_id.pow 2).div_const 2
      exact hcont_log.sub continuousOn_id |>.add hcont_sq
    · intro t ht
      have ht1 : -1 < t := by simpa using ht
      exact (hderiv t ht1).differentiableAt.differentiableWithinAt
    · intro t ht
      have ht1 : -1 < t := by simpa using ht
      rw [(hderiv t ht1).deriv]
      have hpos : 0 < 1 + t := by linarith
      positivity
  have h0 : (0:ℝ) ∈ Set.Ioi (-1) := by simp
  have h := hmono hx1 h0 hx0
  dsimp only at h
  have hf0 : Real.log (1 + (0:ℝ)) - 0 + 0^2/2 = 0 := by norm_num
  rw [hf0] at h
  linarith

end Medium
