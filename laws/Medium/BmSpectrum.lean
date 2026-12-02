import Mathlib

set_option autoImplicit false

namespace Medium

/- D-Q7r BmSpectrum v8 (research companion to the h=1.5625e-5 run):
    core solution theory + PRINCIPALITY of lambda_1 = mu^2/(4D) + D*(pi/L)^2,
    closing the honest NOT-CLAIMED gap of BmEigen (D-Q7q), by elementary means
    (no Sturm-Liouville machinery, no ODE existence/uniqueness theorems). -/

/- P1: pointwise zero derivative ⇒ constancy -/
theorem const_of_deriv_zero {F F' : ℝ → ℝ}
    (h : ∀ x, HasDerivAt F (F' x) x) (hz : ∀ x, F' x = 0) (a b : ℝ) : F a = F b :=
  is_const_of_deriv_eq_zero (fun x => (h x).differentiableAt)
    (fun x => by rw [(h x).deriv]; exact hz x) a b

/- P2: master first-order linear solution u' = c*u -/
theorem master_exp_sol (u : ℝ → ℝ) (c : ℝ)
    (h : ∀ x, HasDerivAt u (c * u x) x) (x : ℝ) :
    u x = u 0 * Real.exp (c * x) := by
  have hv : ∀ y, HasDerivAt (fun z => u z * Real.exp (-(c*z))) 0 y := by
    intro y
    have hu := h y
    have he : HasDerivAt (fun z => Real.exp (-(c*z))) (Real.exp (-(c*y)) * -(c)) y := by
      have h2 : HasDerivAt (fun z => -(c*z)) (-(c)) y :=
        (((hasDerivAt_id (x := y)).const_mul c).neg).congr_deriv (by ring)
      exact HasDerivAt.exp h2
    exact (hu.mul he).congr_deriv (by ring)
  have key : u x * Real.exp (-(c*x)) = u 0 := by
    have hk0 : u x * Real.exp (-(c*x)) = u 0 * Real.exp (-(c*(0:ℝ))) :=
      const_of_deriv_zero hv (fun y => rfl) x 0
    simpa using hk0
  have hprod : Real.exp (-(c*x)) * Real.exp (c*x) = 1 := by
    rw [← Real.exp_add]
    simp
  calc u x = u x * (Real.exp (-(c*x)) * Real.exp (c*x)) := by rw [hprod, mul_one]
    _ = (u x * Real.exp (-(c*x))) * Real.exp (c*x) := by ring
    _ = u 0 * Real.exp (c*x) := by rw [key]

/- P3: oscillatory energy: zero initial data ⇒ identically zero -/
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

/- P4: full characterization of oscillatory solutions -/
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

/- P5: hyperbolic case: two Dirichlet walls ⇒ trivial solution (log trick, no sinh) -/
theorem hyp_zero (f g : ℝ → ℝ) {c L : ℝ} (hc : c ≠ 0) (hL : L ≠ 0)
    (h1 : ∀ x, HasDerivAt f (g x) x) (h2 : ∀ x, HasDerivAt g (c*c * f x) x)
    (hf0 : f 0 = 0) (hfL : f L = 0) (x : ℝ) : f x = 0 := by
  have hup : ∀ y, HasDerivAt (fun z => g z + c * f z) (c * (g y + c * f y)) y := by
    intro y
    have h1' := h1 y
    have h2' := h2 y
    have hcf := HasDerivAt.const_mul c h1'
    exact (h2'.add hcf).congr_deriv (by ring)
  have hum : ∀ y, HasDerivAt (fun z => g z - c * f z) (-(c) * (g y - c * f y)) y := by
    intro y
    have h1' := h1 y
    have h2' := h2 y
    have hcf := HasDerivAt.const_mul c h1'
    exact (h2'.sub hcf).congr_deriv (by ring)
  have e1 : g x + c * f x = (g 0 + c * f 0) * Real.exp (c * x) :=
    master_exp_sol (fun z => g z + c * f z) c hup x
  have e2 : g x - c * f x = (g 0 - c * f 0) * Real.exp ((-c) * x) :=
    master_exp_sol (fun z => g z - c * f z) (-(c)) hum x
  have e1L : g L + c * f L = (g 0 + c * f 0) * Real.exp (c * L) :=
    master_exp_sol (fun z => g z + c * f z) c hup L
  have e2L : g L - c * f L = (g 0 - c * f 0) * Real.exp ((-c) * L) :=
    master_exp_sol (fun z => g z - c * f z) (-(c)) hum L
  rw [hf0] at e1 e2 e1L e2L
  simp only [mul_zero, add_zero, sub_zero] at e1 e2 e1L e2L
  rw [hfL] at e1L e2L
  simp only [mul_zero, add_zero, sub_zero] at e1L e2L
  have hg0 : g 0 = 0 := by
    by_contra hgz
    have hrw : g 0 * Real.exp (c*L) = g 0 * Real.exp ((-c) * L) := by rw [← e1L, ← e2L]
    have hcancel : Real.exp (c*L) = Real.exp ((-c) * L) := mul_left_cancel₀ hgz hrw
    have hq : Real.exp (c*L) / Real.exp ((-c) * L) = 1 := by
      rw [hcancel]; exact div_self (Real.exp_ne_zero _)
    rw [← Real.exp_sub] at hq
    rw [show c*L - (-c)*L = 2*(c*L) from by ring] at hq
    have hl : Real.log (Real.exp (2*(c*L))) = Real.log 1 := by rw [hq]
    rw [Real.log_exp, Real.log_one] at hl
    rcases mul_eq_zero.mp hl with h2a | hcl
    · exact absurd h2a (two_ne_zero)
    · rcases mul_eq_zero.mp hcl with h3 | h4
      · exact absurd h3 hc
      · exact absurd h4 hL
  rw [hg0] at e1 e2
  simp only [zero_mul] at e1 e2
  have hsum : c * f x = 0 := by linarith [e1, e2]
  rcases mul_eq_zero.mp hsum with h7 | h8
  · exact absurd h7 hc
  · exact h8

/- P6: linear case: zero second-order coefficient, two walls ⇒ trivial -/
theorem lin_zero (psi G : ℝ → ℝ) {L : ℝ} (hL : L ≠ 0)
    (h1 : ∀ x, HasDerivAt psi (G x) x) (h2 : ∀ x, HasDerivAt G 0 x)
    (hw0 : psi 0 = 0) (hwL : psi L = 0) (x : ℝ) : psi x = 0 := by
  have hGc : ∀ y, G y = G 0 := fun y => const_of_deriv_zero h2 (fun _ => rfl) y 0
  have hc : ∀ w, HasDerivAt (fun y => G 0 * y) (G 0) w := by
    intro w
    exact ((hasDerivAt_id (x := w)).const_mul (G 0)).congr_deriv (by ring)
  have hd0 : ∀ w, HasDerivAt (fun y => psi y - G 0 * y) 0 w := by
    intro w
    exact ((h1 w).sub (hc w)).congr_deriv (by rw [hGc w]; ring)
  have hlin : ∀ z, psi z - G 0 * z = psi 0 - G 0 * (0:ℝ) :=
    fun z => const_of_deriv_zero hd0 (fun _ => rfl) z 0
  have hLz : G 0 * L = 0 := by
    have h := hlin L
    rw [hwL, hw0, mul_zero, sub_zero] at h
    linarith
  rcases mul_eq_zero.mp hLz with hg0 | hl0
  · have hz := hlin x
    rw [hg0, hw0] at hz
    simp only [zero_mul, mul_zero, sub_zero, sub_self] at hz
    exact hz
  · exact absurd hl0 hL

/- S1a: first derivative of the gauge-transformed eigenpair -/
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

/- S1b: second derivative: g' = (t^2 - ell) * psi (elementary gauge transform) -/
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

/- S2+S3+S4+S5: PRINCIPALITY, normalized form (no divisions inside):
       nontrivial Dirichlet eigenfunction with (ell - t^2) L^2 < pi^2 is impossible;
       hence ell >= t^2 + (pi/L)^2 for every nontrivial Dirichlet eigenpair -/
theorem bm_principality_core (phi phi1 phi2 : ℝ → ℝ) (t ell L : ℝ)
    (hL : 0 < L) (hphi : ∀ x, HasDerivAt phi (phi1 x) x)
    (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, phi2 x + 2*t*phi1 x + ell*phi x = 0)
    (hw0 : phi 0 = 0) (hwL : phi L = 0) (hne : ∃ x0, phi x0 ≠ 0)
    (hwall : (ell - t*t)*L*L < Real.pi*Real.pi) : False := by
  obtain ⟨x0, hx0⟩ := hne
  have hd1 := bm_psi_deriv phi phi1 phi2 t hphi hphi1
  have hd2 := bm_g_deriv phi phi1 phi2 t ell hphi hphi1 hODE
  have hLne : L ≠ 0 := ne_of_gt hL
  have hpsi0 : Real.exp (t*(0:ℝ)) * phi 0 = 0 := by rw [hw0, mul_zero]
  have hpsiL : Real.exp (t*L) * phi L = 0 := by rw [hwL, mul_zero]
  by_cases hpos : 0 < ell - t*t
  · -- oscillatorischer Fall: k = sqrt (ell - t^2)
    obtain ⟨k, hk2, hkpos⟩ : ∃ k : ℝ, k*k = ell - t*t ∧ 0 < k :=
      ⟨Real.sqrt (ell - t*t),
        by have h := Real.sq_sqrt (le_of_lt hpos); rw [pow_two] at h; exact h,
        Real.sqrt_pos.mpr hpos⟩
    have hwk : k*k*L*L < Real.pi*Real.pi := by
      have h := hwall
      rwa [← hk2] at h
    have hd2' : ∀ x, HasDerivAt (fun z => Real.exp (t*z) * (phi1 z + t * phi z))
        (-(k*k) * (Real.exp (t*x) * phi x)) x := by
      intro x
      exact (hd2 x).congr_deriv (by rw [hk2]; ring)
    have hchar : Real.exp (t*L) * phi L
        = Real.exp (t*(0:ℝ)) * phi 0 * Real.cos (k*L)
          + (Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k) * Real.sin (k*L) :=
      (osc_charac _ _ (ne_of_gt hkpos) hd1 hd2' L).1
    rw [hpsiL, hpsi0] at hchar
    simp only [zero_mul] at hchar
    have hXsin : Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k * Real.sin (k*L) = 0 :=
      by linarith [hchar]
    rcases mul_eq_zero.mp hXsin with hX | hsin
    · rcases div_eq_zero_iff.mp hX with hsum | hkz
      · rcases mul_eq_zero.mp hsum with hexpz | hinner
        · exact absurd hexpz (Real.exp_ne_zero _)
        · have hchar0 : Real.exp (t*x0) * phi x0
            = Real.exp (t*(0:ℝ)) * phi 0 * Real.cos (k*x0)
              + (Real.exp (t*(0:ℝ)) * (phi1 0 + t*phi 0)/k) * Real.sin (k*x0) :=
            (osc_charac _ _ (ne_of_gt hkpos) hd1 hd2' x0).1
          rw [hinner] at hchar0
          simp only [hw0, mul_zero, zero_div, zero_mul, Real.exp_zero, add_zero] at hchar0
          rcases mul_eq_zero.mp hchar0 with hexpz2 | hphiz
          · exact absurd hexpz2 (Real.exp_ne_zero _)
          · exact absurd hphiz hx0
      · exact absurd hkz (ne_of_gt hkpos)
    · -- sin (k*L) = 0: kL = n*pi, n >= 1 → k^2 L^2 >= pi^2, Widerspruch mit hwk
      obtain ⟨n, hn⟩ := Real.sin_eq_zero_iff.mp hsin
      have hkLpos : 0 < k*L := mul_pos hkpos hL
      have hnpos : (0:ℤ) < n := by
        by_cases hnposR : (0:ℝ) < (n:ℝ)
        · exact_mod_cast hnposR
        · have hle : (n:ℝ) ≤ 0 := not_lt.mp hnposR
          have hnn : (0:ℝ) ≤ -(n:ℝ) := by linarith [hle]
          have hmulp : (0:ℝ) ≤ (-(n:ℝ))*Real.pi :=
            mul_nonneg hnn (le_of_lt Real.pi_pos)
          have hkey : (-(n:ℝ))*Real.pi = -((n:ℝ)*Real.pi) := by ring
          have hnpile : (n:ℝ)*Real.pi ≤ 0 := by linarith
          rw [hn] at hnpile
          exact absurd hnpile (not_le.mpr hkLpos)
      have hn1 : (1:ℤ) ≤ n := by omega
      have hpicast : (1:ℝ) ≤ (n:ℝ) := by exact_mod_cast hn1
      have hsub : (0:ℝ) ≤ (n:ℝ) - 1 := by linarith [hpicast]
      have hmul : (0:ℝ) ≤ ((n:ℝ) - 1)*Real.pi :=
        mul_nonneg hsub (le_of_lt Real.pi_pos)
      have hnp : Real.pi ≤ (n:ℝ)*Real.pi := by
        have hkey : ((n:ℝ) - 1)*Real.pi = (n:ℝ)*Real.pi - Real.pi := by ring
        linarith
      have hsq1 : (0:ℝ) ≤ ((n:ℝ)*Real.pi - Real.pi)*((n:ℝ)*Real.pi - Real.pi) :=
        mul_self_nonneg _
      have hmul2 : (0:ℝ) ≤ ((n:ℝ)*Real.pi - Real.pi)*Real.pi :=
        mul_nonneg (by linarith [hnp]) (le_of_lt Real.pi_pos)
      have hnge : Real.pi*Real.pi ≤ (n:ℝ)*(n:ℝ)*Real.pi*Real.pi := by
        have hkey : ((n:ℝ)*Real.pi - Real.pi)*((n:ℝ)*Real.pi - Real.pi)
            + 2*(((n:ℝ)*Real.pi - Real.pi)*Real.pi)
            = (n:ℝ)*(n:ℝ)*Real.pi*Real.pi - Real.pi*Real.pi := by ring
        linarith
      have hpm : k*L = (n:ℝ)*Real.pi := hn.symm
      have hsq : k*k*L*L = (n:ℝ)*(n:ℝ)*Real.pi*Real.pi := by
        calc k*k*L*L = (k*L)*(k*L) := by ring
          _ = (n:ℝ)*(n:ℝ)*Real.pi*Real.pi := by rw [hpm]; ring
      linarith [hwk, hsq, hnge]
  · have hnonpos : ell - t*t ≤ 0 := not_lt.mp hpos
    by_cases heq : ell - t*t = 0
    · -- linearer Fall: ell = t^2
      have hz0 : t*t - ell = 0 := by linarith [heq]
      have hd2z : ∀ x, HasDerivAt (fun z => Real.exp (t*z) * (phi1 z + t * phi z)) 0 x := by
        intro x
        exact (hd2 x).congr_deriv (by rw [hz0, zero_mul])
      have hres : Real.exp (t*x0) * phi x0 = 0 :=
        lin_zero _ _ hLne hd1 hd2z hpsi0 hpsiL x0
      rcases mul_eq_zero.mp hres with hexpz | hphiz
      · exact absurd hexpz (Real.exp_ne_zero _)
      · exact absurd hphiz hx0
    · -- hyperbolischer Fall: ell < t^2
      have hneg : ell - t*t < 0 := lt_of_le_of_ne hnonpos heq
      have hposc : 0 < t*t - ell := by linarith [hneg]
      obtain ⟨c, hc2, hcpos⟩ : ∃ c : ℝ, c*c = t*t - ell ∧ 0 < c :=
        ⟨Real.sqrt (t*t - ell),
          by have h := Real.sq_sqrt (le_of_lt hposc); rw [pow_two] at h; exact h,
          Real.sqrt_pos.mpr hposc⟩
      have hd2'' : ∀ x, HasDerivAt (fun z => Real.exp (t*z) * (phi1 z + t * phi z))
          (c*c * (Real.exp (t*x) * phi x)) x := by
        intro x
        exact (hd2 x).congr_deriv (by rw [← hc2])
      have hres : Real.exp (t*x0) * phi x0 = 0 :=
        hyp_zero _ _ (ne_of_gt hcpos) hLne hd1 hd2'' hpsi0 hpsiL x0
      rcases mul_eq_zero.mp hres with hexpz | hphiz
      · exact absurd hexpz (Real.exp_ne_zero _)
      · exact absurd hphiz hx0

/- Wrapper: PRINCIPALITY in the physical normalization
       lambda_1 = mu^2/(4D) + D*(pi/L)^2 is the SMALLEST Dirichlet eigenvalue
       of A = D*d^2 + mu*d (elementary, honest: no simplicity claim here) -/
theorem bm_principality (phi phi1 phi2 : ℝ → ℝ) (D mu lam L : ℝ)
    (hD : 0 < D) (hL : 0 < L)
    (hphi : ∀ x, HasDerivAt phi (phi1 x) x) (hphi1 : ∀ x, HasDerivAt phi1 (phi2 x) x)
    (hODE : ∀ x, D*phi2 x + mu*phi1 x + lam*phi x = 0)
    (hw0 : phi 0 = 0) (hwL : phi L = 0) (hne : ∃ x0, phi x0 ≠ 0) :
    mu*mu/(4*D) + D*(Real.pi/L)^2 ≤ lam := by
  by_contra hlam
  rw [not_le] at hlam
  have hDne : D ≠ 0 := ne_of_gt hD
  have hLne : L ≠ 0 := ne_of_gt hL
  -- normalized ODE: phi'' + 2t phi' + ell phi = 0 with t = mu/(2D), ell = lam/D
  have hODEn : ∀ x, phi2 x + 2*(mu/(2*D))*phi1 x + (lam/D)*phi x = 0 := by
    intro x
    have h := hODE x
    field_simp [hDne]
    linarith [h]
  -- polynomialized wall inequality from hlam
  have h4 : (0:ℝ) < 4*D*L*L :=
    mul_pos (mul_pos (mul_pos (by norm_num : (0:ℝ) < 4) hD) hL) hL
  have hlam' : lam*(4*D*L*L) < (mu*mu/(4*D) + D*(Real.pi/L)^2)*(4*D*L*L) :=
    mul_lt_mul_of_pos_right hlam h4
  rw [add_mul] at hlam'
  have hR1 : (mu*mu/(4*D))*(4*D*L*L) = mu*mu*L*L := by
    field_simp [hDne]
  have hR2 : (D*(Real.pi/L)^2)*(4*D*L*L) = 4*D*D*Real.pi*Real.pi := by
    rw [pow_two]
    field_simp [hLne]
  rw [hR1, hR2] at hlam'
  have hgoal : lam*(4*D*L*L) - mu*mu*L*L < 4*D*D*Real.pi*Real.pi := by
    linarith [hlam']
  have hwall : (lam/D - (mu/(2*D))*(mu/(2*D)))*L*L < Real.pi*Real.pi := by
    have hA3 : (lam/D - (mu/(2*D))*(mu/(2*D)))*L*L
        = (4*D*lam - mu*mu)*L*L/(4*D*D) := by
      field_simp [hDne]
      ring
    rw [hA3]
    rw [div_lt_iff₀ (mul_pos (mul_pos (by norm_num : (0:ℝ) < 4) hD) hD)]
    have hEq2 : (4*D*lam - mu*mu)*L*L = lam*(4*D*L*L) - mu*mu*L*L := by ring
    rw [hEq2]
    have hEq3 : Real.pi*Real.pi*(4*D*D) = 4*D*D*Real.pi*Real.pi := by ring
    rw [hEq3]
    linarith [hgoal]
  exact bm_principality_core phi phi1 phi2 (mu/(2*D)) (lam/D) L hL hphi hphi1 hODEn hw0 hwL hne hwall

#print axioms const_of_deriv_zero
#print axioms master_exp_sol
#print axioms osc_zero_of_zero_init
#print axioms osc_charac
#print axioms hyp_zero
#print axioms lin_zero
#print axioms bm_psi_deriv
#print axioms bm_g_deriv
#print axioms bm_principality_core
#print axioms bm_principality

end Medium
