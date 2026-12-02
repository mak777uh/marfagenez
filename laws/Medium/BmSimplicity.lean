import Mathlib

set_option autoImplicit false

namespace Medium

/- D-Q7r BmSimplicity v2: SIMPLICITY of the principal eigenvalue.
    Self-contained companion (project pattern: each research file compiles
    standalone with import Medium): carries the five BmSpectrum lemmas it
    needs (verbatim from BmSpectrum v9, sha c2a34f5c...), then proves:
    every Dirichlet solution of the killed-BM eigenvalue equation at the
    MINIMAL eigenvalue lam = mu^2/(4D) + D*(pi/L)^2 is a multiple of the
    ground state exp(-mu*x/(2D)) * sin (pi*x/L). With BmEigen (the shape is
    itself a solution) the principal eigenspace = span of the ground state:
    dimension 1. Elementary, no Sturm-Liouville. -/

/- P1 (BmSpectrum v9): pointwise zero derivative => constancy -/
theorem const_of_deriv_zero {F F' : ℝ → ℝ}
    (h : ∀ x, HasDerivAt F (F' x) x) (hz : ∀ x, F' x = 0) (a b : ℝ) : F a = F b :=
  is_const_of_deriv_eq_zero (fun x => (h x).differentiableAt)
    (fun x => by rw [(h x).deriv]; exact hz x) a b

/- P3 (BmSpectrum v9): oscillatory energy: zero initial data => identically zero -/
theorem osc_zero_of_zero_init (f g : ℝ → ℝ) {k : ℝ} (hk : k ≠ 0)
    (h1 : ∀ x, HasDerivAt f (g x) x) (h2 : ∀ x, HasDerivAt g (-(k*k) * f x) x)
    (hf0 : f 0 = 0) (hg0 : g 0 = 0) (x : ℝ) : f x = 0 ∧ g x = 0 := by
  have hk2 : (0:ℝ) < k*k := by
    rcases lt_or_gt_of_ne hk with hn | hp
    · have hnn : (0:ℝ) < -(k) * -(k) := mul_pos (neg_pos_of_neg hn) (neg_pos_of_neg hn)
      rwa [neg_mul_neg] at hnn
    · exact mul_pos hp hp
  have hdenom : k*k ≠ 0 := ne_of_gt hk2
  have hEd : ∀ y, HasDerivAt (fun z => f z * f z + g z * g z / (k*k)) 0 y := by
    intro y
    have hf := (h1 y).mul (h1 y)
    have hg := ((h2 y).mul (h2 y)).div_const (k*k)
    exact (hf.add hg).congr_deriv (by field_simp; ring)
  have hkz : f x * f x + g x * g x / (k*k) = f 0 * f 0 + g 0 * g 0 / (k*k) :=
    const_of_deriv_zero hEd (fun y => rfl) x 0
  rw [hf0, hg0] at hkz
  simp only [mul_zero, zero_div, add_zero] at hkz
  have hb : (0:ℝ) ≤ g x * g x / (k*k) :=
    div_nonneg (mul_self_nonneg (g x)) (le_of_lt hk2)
  have ha : (0:ℝ) ≤ f x * f x := mul_self_nonneg (f x)
  have hfz : f x * f x = 0 := le_antisymm (by linarith [hb, hkz]) ha
  have hgz : g x * g x = 0 := by
    have hdiv : g x * g x / (k*k) = 0 := by linarith [hb, hkz, hfz]
    rcases div_eq_zero_iff.mp hdiv with hga | hgb
    · exact hga
    · exact absurd hgb hdenom
  exact ⟨mul_self_eq_zero.mp hfz, mul_self_eq_zero.mp hgz⟩

/- P4 (BmSpectrum v9): full characterization of oscillatory solutions -/
theorem osc_charac (f g : ℝ → ℝ) {k : ℝ} (hk : k ≠ 0)
    (h1 : ∀ x, HasDerivAt f (g x) x) (h2 : ∀ x, HasDerivAt g (-(k*k) * f x) x) (x : ℝ) :
    f x = f 0 * Real.cos (k*x) + (g 0 / k) * Real.sin (k*x) ∧
    g x = g 0 * Real.cos (k*x) - k * f 0 * Real.sin (k*x) := by
  have hsin : ∀ y, HasDerivAt (fun z => Real.sin (k*z)) (Real.cos (k*y) * k) y := by
    intro y
    have hi : HasDerivAt (fun z => k*z) k y :=
      ((hasDerivAt_id (x := y)).const_mul k).congr_deriv (by ring)
    exact HasDerivAt.sin hi
  have hcos : ∀ y, HasDerivAt (fun z => Real.cos (k*z)) (-(Real.sin (k*y)) * k) y := by
    intro y
    have hi : HasDerivAt (fun z => k*z) k y :=
      ((hasDerivAt_id (x := y)).const_mul k).congr_deriv (by ring)
    exact HasDerivAt.cos hi
  have hA : ∀ y, HasDerivAt
      (fun z => f z - f 0 * Real.cos (k*z) - (g 0/k) * Real.sin (k*z))
      (g y + k * f 0 * Real.sin (k*y) - g 0 * Real.cos (k*y)) y := by
    intro y
    have h1' := h1 y
    have hc1 := (hcos y).const_mul (f 0)
    have hs1 := (hsin y).const_mul (g 0/k)
    exact ((h1'.sub hc1).sub hs1).congr_deriv (by field_simp; ring)
  have hB : ∀ y, HasDerivAt
      (fun z => g z + k * f 0 * Real.sin (k*z) - g 0 * Real.cos (k*z))
      (-(k*k) * (f y - f 0 * Real.cos (k*y) - (g 0/k) * Real.sin (k*y))) y := by
    intro y
    have h2' := h2 y
    have hs2 := (hsin y).const_mul (k * f 0)
    have hc2 := (hcos y).const_mul (g 0)
    exact ((h2'.add hs2).sub hc2).congr_deriv (by field_simp; ring)
  have h0 : f 0 - f 0 * Real.cos (k*0) - (g 0/k) * Real.sin (k*0) = 0 := by
    simp only [mul_zero, Real.cos_zero, Real.sin_zero]; ring
  have hp0 : g 0 + k * f 0 * Real.sin (k*0) - g 0 * Real.cos (k*0) = 0 := by
    simp only [mul_zero, Real.cos_zero, Real.sin_zero]; ring
  have hz1 : f x - f 0 * Real.cos (k*x) - (g 0/k) * Real.sin (k*x) = 0 :=
    (osc_zero_of_zero_init
      (fun z => f z - f 0 * Real.cos (k*z) - (g 0/k) * Real.sin (k*z))
      (fun z => g z + k * f 0 * Real.sin (k*z) - g 0 * Real.cos (k*z))
      hk hA hB h0 hp0 x).1
  have hz2 : g x + k * f 0 * Real.sin (k*x) - g 0 * Real.cos (k*x) = 0 :=
    (osc_zero_of_zero_init
      (fun z => f z - f 0 * Real.cos (k*z) - (g 0/k) * Real.sin (k*z))
      (fun z => g z + k * f 0 * Real.sin (k*z) - g 0 * Real.cos (k*z))
      hk hA hB h0 hp0 x).2
  constructor
  · linarith [hz1]
  · linarith [hz2]

/- S1a (BmSpectrum v9): first derivative of the gauge-transformed eigenpair -/
theorem bm_psi_deriv (phi phi1 phi2 : ℝ → ℝ) (t : ℝ)
    (hphi : ∀ x, HasDerivAt phi (phi1 x) x) (_hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x) :
    ∀ x, HasDerivAt (fun z => Real.exp (t*z) * phi z)
      (Real.exp (t*x) * (phi1 x + t * phi x)) x := by
  intro x
  have hex : HasDerivAt (fun z => Real.exp (t*z)) (Real.exp (t*x) * t) x := by
    have hi : HasDerivAt (fun z => t*z) t x :=
      ((hasDerivAt_id (x := x)).const_mul t).congr_deriv (by ring)
    exact HasDerivAt.exp hi
  exact (hex.mul (hphi x)).congr_deriv (by ring)

/- S1b (BmSpectrum v9): second derivative: g' = (t^2 - ell) * psi -/
theorem bm_g_deriv (phi phi1 phi2 : ℝ → ℝ) (t ell : ℝ)
    (hphi : ∀ x, HasDerivAt phi (phi1 x) x) (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, phi2 x + 2*t*phi1 x + ell*phi x = 0) :
    ∀ x, HasDerivAt (fun z => Real.exp (t*z) * (phi1 z + t * phi z))
      ((t*t - ell) * (Real.exp (t*x) * phi x)) x := by
  intro x
  have hex : HasDerivAt (fun z => Real.exp (t*z)) (Real.exp (t*x) * t) x := by
    have hi : HasDerivAt (fun z => t*z) t x :=
      ((hasDerivAt_id (x := x)).const_mul t).congr_deriv (by ring)
    exact HasDerivAt.exp hi
  have hh : HasDerivAt (fun z => phi1 z + t * phi z) (phi2 x + t * phi1 x) x := by
    have hcf := HasDerivAt.const_mul t (hphi x)
    exact ((hphi1 x).add hcf).congr_deriv (by ring)
  exact (hex.mul hh).congr_deriv (by linear_combination Real.exp (t*x) * (hODE x))

/- CORE: normalized simplicity. At the minimal eigenvalue
ell = t^2 + (pi/L)^2, every Dirichlet solution is a multiple of
exp(-t*x) * sin (pi*x/L). -/
theorem bm_simplicity_core (phi phi1 phi2 : ℝ → ℝ) (t ell L : ℝ)
    (hL : 0 < L) (hphi : ∀ x, HasDerivAt phi (phi1 x) x)
    (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, phi2 x + 2*t*phi1 x + ell*phi x = 0)
    (hw0 : phi 0 = 0) (hwL : phi L = 0)
    (hell : ell = t*t + (Real.pi/L)^2) :
    ∃ C : ℝ, ∀ x, phi x
      = C * (Real.exp (-(t*x)) * Real.sin (Real.pi * x / L)) := by
  obtain ⟨k, hk, hk2, hkpos⟩ :
      ∃ k : ℝ, k = Real.pi/L ∧ k*k = ell - t*t ∧ 0 < k :=
    ⟨Real.pi/L, rfl, by rw [hell]; ring, div_pos Real.pi_pos hL⟩
  have hd1 := bm_psi_deriv phi phi1 phi2 t hphi hphi1
  have hd2 := bm_g_deriv phi phi1 phi2 t ell hphi hphi1 hODE
  have hd2' : ∀ x, HasDerivAt (fun z => Real.exp (t*z) * (phi1 z + t * phi z))
      (-(k*k) * (Real.exp (t*x) * phi x)) x := by
    intro x
    exact (hd2 x).congr_deriv (by rw [hk2]; ring)
  have hpsi0 : Real.exp (t*(0:ℝ)) * phi 0 = 0 := by rw [hw0, mul_zero]
  have hchar : ∀ x, Real.exp (t*x) * phi x
      = (Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k) * Real.sin (k*x) := by
    intro x
    have hc : Real.exp (t*x) * phi x
        = Real.exp (t*(0:ℝ)) * phi 0 * Real.cos (k*x)
          + (Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k) * Real.sin (k*x) :=
      (osc_charac _ _ (ne_of_gt hkpos) hd1 hd2' x).1
    rw [hpsi0] at hc
    simp only [zero_mul, zero_add] at hc
    exact hc
  have hbridge : ∀ x, k*x = Real.pi*x/L := fun x => by rw [hk]; ring
  refine ⟨Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k, fun x => ?_⟩
  have hprod : Real.exp (t*x) * Real.exp (-(t*x)) = 1 := by
    rw [← Real.exp_add]; simp
  have hc2 := hchar x
  rw [hbridge x] at hc2
  calc phi x = (Real.exp (t*x) * Real.exp (-(t*x))) * phi x := by rw [hprod, one_mul]
    _ = Real.exp (-(t*x)) * (Real.exp (t*x) * phi x) := by ring
    _ = Real.exp (-(t*x)) * ((Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k)
        * Real.sin (Real.pi*x/L)) := by rw [hc2]
    _ = (Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k)
        * (Real.exp (-(t*x)) * Real.sin (Real.pi*x/L)) := by ring

/- WRAPPER: physical normalization. Every Dirichlet eigenfunction at the
minimal eigenvalue lam = mu^2/(4D) + D*(pi/L)^2 is a multiple of the ground
state exp(-mu*x/(2D)) * sin (pi*x/L): the principal eigenspace is
one-dimensional (simplicity). -/
theorem bm_simplicity (phi phi1 phi2 : ℝ → ℝ) (D mu lam L : ℝ)
    (hD : 0 < D) (hL : 0 < L)
    (hphi : ∀ x, HasDerivAt phi (phi1 x) x)
    (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, D*phi2 x + mu*phi1 x + lam*phi x = 0)
    (hw0 : phi 0 = 0) (hwL : phi L = 0)
    (hlam : lam = mu*mu/(4*D) + D*(Real.pi/L)^2) :
    ∃ C : ℝ, ∀ x, phi x
      = C * (Real.exp (-((mu/(2*D))*x)) * Real.sin (Real.pi * x / L)) := by
  have hDne : D ≠ 0 := ne_of_gt hD
  have hLne : L ≠ 0 := ne_of_gt hL
  have hODEn : ∀ x, phi2 x + 2*(mu/(2*D))*phi1 x + (lam/D)*phi x = 0 := by
    intro x
    have h := hODE x
    field_simp [hDne]
    linarith [h]
  have hell : lam/D = (mu/(2*D))*(mu/(2*D)) + (Real.pi/L)^2 := by
    rw [hlam]
    field_simp [hDne, hLne]
    ring
  exact bm_simplicity_core phi phi1 phi2 (mu/(2*D)) (lam/D) L hL hphi hphi1 hODEn hw0 hwL hell

#print axioms const_of_deriv_zero
#print axioms osc_zero_of_zero_init
#print axioms osc_charac
#print axioms bm_psi_deriv
#print axioms bm_g_deriv
#print axioms bm_simplicity_core
#print axioms bm_simplicity

end Medium
