import Medium

set_option autoImplicit false

namespace Medium

/- D-Q7q BmEigen: eigenpair verification for the killed-BM generator A = D*d^2 + mu*d on (0, L),
    Dirichlet walls. bme_phi x = exp(-mu*x/(2*D)) * sin(pi*x/L),
    lambda = mu^2/(4*D) + D*pi^2/L^2 (at D = sigma^2/2: mu^2/(2*sigma^2) + sigma^2*pi^2/(2*L^2),
    the D-Q7p two-term spectral form).
    Claims: bme_phi 0 = 0, bme_phi L = 0, D*bme_phi2 + mu*bme_phi1 = -lambda*bme_phi (pointwise, D != 0).
    NOT claimed: primality of lambda (Sturm-Liouville) — honest limitation.
    Rate bridges: scale 1e9, rate = lambda = c/p^2, p = 0.01; exact Decimal floors recomputed from
    frozen recon_2166.json sha 4f16d66e...; predictions_dq7q.json sha 792830bb....
    floor(drift) + floor(wall) + carry = floor(eig): gb=0.2 carry 0, gb=0.4 carry 1
    (wall floor 70626, not 70627 — the session-plan figure was a rounding), gb=0.8 carry 0. -/

noncomputable def bme_phi (mu D L : ℝ) : ℝ → ℝ :=
  fun x => Real.exp (-(mu*x)/(2*D)) * Real.sin (Real.pi * x / L)

noncomputable def bme_phi1 (mu D L : ℝ) : ℝ → ℝ :=
  fun x => Real.exp (-(mu*x)/(2*D)) *
    (-(mu/(2*D)) * Real.sin (Real.pi * x / L) + (Real.pi/L) * Real.cos (Real.pi * x / L))

noncomputable def bme_phi2 (mu D L : ℝ) : ℝ → ℝ :=
  fun x => Real.exp (-(mu*x)/(2*D)) *
    ((mu/(2*D))^2 * Real.sin (Real.pi * x / L)
      - 2*(mu/(2*D))*(Real.pi/L) * Real.cos (Real.pi * x / L)
      - (Real.pi/L)^2 * Real.sin (Real.pi * x / L))

/- Dirichlet wall at 0 -/
theorem bme_phi_zero (mu D L : ℝ) : bme_phi mu D L 0 = 0 := by
  simp [bme_phi]

/- Dirichlet wall at L (L != 0) -/
theorem bme_phi_wall (mu D L : ℝ) (hL : L ≠ 0) : bme_phi mu D L L = 0 := by
  have h : Real.pi * L / L = Real.pi := by
    field_simp
  unfold bme_phi
  rw [h, Real.sin_pi, mul_zero]

/- HasDerivAt core: exponential factor -/
theorem exp_factor_deriv (mu D x : ℝ) :
    HasDerivAt (fun y => Real.exp (-(mu*y)/(2*D)))
      (Real.exp (-(mu*x)/(2*D)) * -(mu/(2*D))) x := by
  have h2 : HasDerivAt (fun y => -(mu*y)/(2*D)) (-(mu/(2*D))) x := ((((hasDerivAt_id (x := x)).const_mul mu).neg).div_const (2*D)).congr_deriv (by ring)
  exact HasDerivAt.exp h2

/- HasDerivAt core: sine factor -/
theorem sin_factor_deriv (L x : ℝ) :
    HasDerivAt (fun y => Real.sin (Real.pi*y/L)) (Real.cos (Real.pi*x/L) * (Real.pi/L)) x := by
  have h1 : HasDerivAt (fun y => Real.pi*y/L) (Real.pi/L) x := (((hasDerivAt_id (x := x)).const_mul Real.pi).div_const L).congr_deriv (by ring)
  exact HasDerivAt.sin h1

/- HasDerivAt core: cosine factor -/
theorem cos_factor_deriv (L x : ℝ) :
    HasDerivAt (fun y => Real.cos (Real.pi*y/L)) (-(Real.sin (Real.pi*x/L)) * (Real.pi/L)) x := by
  have h1 : HasDerivAt (fun y => Real.pi*y/L) (Real.pi/L) x := (((hasDerivAt_id (x := x)).const_mul Real.pi).div_const L).congr_deriv (by ring)
  exact HasDerivAt.cos h1

/- HasDerivAt core: trig bracket s = -(mu/(2*D))*sin + (pi/L)*cos -/
theorem s_factor_deriv (mu D L x : ℝ) :
    HasDerivAt (fun y => -(mu/(2*D)) * Real.sin (Real.pi*y/L) + (Real.pi/L) * Real.cos (Real.pi*y/L))
      (-(mu/(2*D))*(Real.pi/L)*Real.cos (Real.pi*x/L) - (Real.pi/L)*(Real.pi/L)*Real.sin (Real.pi*x/L)) x := by
  have hs := (sin_factor_deriv L x).const_mul (-(mu/(2*D)))
  have hc := (cos_factor_deriv L x).const_mul (Real.pi/L)
  exact (hs.add hc).congr_deriv (by ring)

/- first derivative: bme_phi has derivative bme_phi1 -/
theorem phi_hasDerivAt (mu D L x : ℝ) :
    HasDerivAt (bme_phi mu D L) (bme_phi1 mu D L x) x := by
  have h := (exp_factor_deriv mu D x).mul (sin_factor_deriv L x)
  unfold bme_phi bme_phi1
  exact h.congr_deriv (by ring)

/- second derivative: bme_phi1 has derivative bme_phi2 -/
theorem phi1_hasDerivAt (mu D L x : ℝ) :
    HasDerivAt (bme_phi1 mu D L) (bme_phi2 mu D L x) x := by
  have h := (exp_factor_deriv mu D x).mul (s_factor_deriv mu D L x)
  unfold bme_phi1 bme_phi2
  exact h.congr_deriv (by ring)

/- MAIN: A*bme_phi = -lambda*bme_phi for A = D*d^2 + mu*d, pointwise, D != 0 -/
theorem bm_eigen_ode (mu D L x : ℝ) (hD : D ≠ 0) :
    D * bme_phi2 mu D L x + mu * bme_phi1 mu D L x
      = -((mu/(2*D))^2 * D + D * (Real.pi/L)^2) * bme_phi mu D L x := by
  have h2D : ((2:ℝ)*D) ≠ 0 := mul_ne_zero two_ne_zero hD
  simp only [bme_phi, bme_phi1, bme_phi2]
  field_simp
  ring

/- D = sigma^2/2 substitution: the eigenvalue matches the D-Q7p two-term spectral rate -/
theorem bm_lambda_D_of_sigma (mu sigma L : ℝ) :
    mu^2/(4*(sigma^2/2)) + (sigma^2/2)*Real.pi^2/L^2
      = mu^2/(2*sigma^2) + sigma^2*Real.pi^2/(2*L^2) := by ring

/- gb=0.2: drift 2499909 + wall 96590 = eig 2596499 (scale 1e9) -/
theorem rate_bridge_02 : (2499909 : ℤ) + 96590 = 2596499 := by decide
/- gb=0.4: drift 2499933 + wall 70626 + carry 1 = eig 2570560 (scale 1e9) -/
theorem rate_bridge_04 : (2499933 : ℤ) + 70626 + 1 = 2570560 := by decide
/- gb=0.8: drift 2499960 + wall 42455 = eig 2542415 (scale 1e9) -/
theorem rate_bridge_08 : (2499960 : ℤ) + 42455 = 2542415 := by decide

#print axioms bme_phi_zero
#print axioms bme_phi_wall
#print axioms exp_factor_deriv
#print axioms sin_factor_deriv
#print axioms cos_factor_deriv
#print axioms s_factor_deriv
#print axioms phi_hasDerivAt
#print axioms phi1_hasDerivAt
#print axioms bm_eigen_ode
#print axioms bm_lambda_D_of_sigma
#print axioms rate_bridge_02
#print axioms rate_bridge_04
#print axioms rate_bridge_08

end Medium
