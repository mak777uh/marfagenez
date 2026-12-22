import Mathlib

/-!
  F-012: the Price identity splits the change of a mean trait into selection
  and transmission.

  The canonical record F-012 (docs/FORMULA-ROUND2-F-012.md) states

      Delta z_bar = Cov(w, z) / w_bar + E[w * Delta z] / w_bar

  with N parents, parent trait z_i, absolute fitness w_i, and mean offspring
  trait z_i + Delta z_i.  All averages use the same 1/N factor.

  To keep the algebra free of type-cast friction this file states the identity
  in the equivalent un-normalised form: the canonical record multiplied by N.
  The normalised form is recovered by dividing by N, which needs N > 0; that
  direction is recorded as a limitation, not silently assumed.

  What is proved over the reals, for any N > 0 and any w z dz : Fin N -> Real
  with positive total fitness:

  * centred_sum: the centred covariance sum equals the uncentred sum minus the
    mean-trait correction (the algebraic heart of the record);
  * selection_identity and transmission_identity: the two terms separately;
  * price_identity_unnormalised: the canonical record multiplied through by N.

  Model and units.  z and Delta z carry U_z, w is a number of offspring
  (unit 1), Cov carries U_z.  Total fitness must be positive; at zero neither
  the weighted mean nor the division is defined.

  This is an algebraic identity, not an empirical law, and it is not yet
  applied to marfagenez (the document marks that application postulated).

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- Total fitness, the denominator of every weighted mean. -/
noncomputable def wSum (N : Nat) (w : Fin N -> Real) : Real := Finset.univ.sum fun i => w i

/-- Total trait. -/
noncomputable def zSum (N : Nat) (z : Fin N -> Real) : Real := Finset.univ.sum fun i => z i

/-- Mean trait of the parents. -/
noncomputable def zBar (N : Nat) (z : Fin N -> Real) : Real := zSum N z / (N : Real)

/-- Mean fitness. -/
noncomputable def wBar (N : Nat) (w : Fin N -> Real) : Real := wSum N w / (N : Real)

/-- The centred covariance sum, before dividing by N. -/
noncomputable def covSum (N : Nat) (w z : Fin N -> Real) : Real :=
  Finset.univ.sum fun i => (w i - wBar N w) * (z i - zBar N z)

/-- The transmission sum, before dividing by N. -/
noncomputable def eSum (N : Nat) (w dz : Fin N -> Real) : Real :=
  Finset.univ.sum fun i => w i * dz i

/-- The offspring sum, before dividing by total fitness. -/
noncomputable def zPrimeSum (N : Nat) (w z dz : Fin N -> Real) : Real :=
  Finset.univ.sum fun i => w i * (z i + dz i)

/-- The centred sum equals the uncentred sum minus the mean-trait correction.
This is the algebraic heart of the record. -/
theorem centred_sum (N : Nat) (hN : 0 < N) (w z : Fin N -> Real) :
    covSum N w z = (Finset.univ.sum fun i => w i * z i) - zBar N z * wSum N w := by
  have hNr : (N : Real) ≠ 0 := by exact_mod_cast (ne_of_gt hN)
  have hwN : wBar N w * (N : Real) = wSum N w := by
    unfold wBar
    field_simp [hNr]
  have hzN : zBar N z * (N : Real) = zSum N z := by
    unfold zBar
    field_simp [hNr]
  unfold covSum
  simp_rw [sub_mul, mul_sub]
  simp_rw [Finset.sum_sub_distrib]
  have h1 : (Finset.univ.sum fun i => wBar N w * z i) = wBar N w * zSum N z := by
    rw [← Finset.mul_sum]
    rfl
  have h2 : (Finset.univ.sum fun i => w i * zBar N z) = zBar N z * wSum N w := by
    simp_rw [mul_comm (w _) (zBar N z)]
    rw [← Finset.mul_sum]
    rfl
  have h3 : (Finset.univ.sum fun _ : Fin N => wBar N w * zBar N z)
      = (N : Real) * wBar N w * zBar N z := by
    rw [Finset.sum_const]
    simp [Fintype.card_fin]
    ring
  rw [h1, h2, h3]
  have h4 : wBar N w * zSum N z = zBar N z * wSum N w := by
    calc
      wBar N w * zSum N z = wBar N w * (zBar N z * (N : Real)) := by rw [hzN]
      _ = zBar N z * (wBar N w * (N : Real)) := by ring
      _ = zBar N z * wSum N w := by rw [hwN]
  rw [h4]
  have h5 : (N : Real) * wBar N w * zBar N z = zBar N z * wSum N w := by
    calc
      (N : Real) * wBar N w * zBar N z = (wBar N w * (N : Real)) * zBar N z := by ring
      _ = wSum N w * zBar N z := by rw [hwN]
      _ = zBar N z * wSum N w := by ring
  rw [h5]
  ring

/-- The selection term identity: N * Cov / w_sum = N * (sum w z / w_sum - z_bar). -/
theorem selection_identity (N : Nat) (hN : 0 < N) (w z : Fin N -> Real)
    (hw : wSum N w ≠ 0) :
    (N : Real) * covSum N w z / wSum N w
      = (N : Real) * ((Finset.univ.sum fun i => w i * z i) / wSum N w - zBar N z) := by
  rw [centred_sum N hN]
  field_simp [hw]

/-- The transmission term identity. -/
theorem transmission_identity (N : Nat) (w dz : Fin N -> Real) (hw : wSum N w ≠ 0) :
    (N : Real) * eSum N w dz / wSum N w
      = (N : Real) * ((Finset.univ.sum fun i => w i * dz i) / wSum N w) := by
  unfold eSum
  field_simp [hw]

/-- The Price identity, un-normalised: the canonical record multiplied by N. -/
theorem price_identity_unnormalised (N : Nat) (hN : 0 < N) (w z dz : Fin N -> Real) :
    (N : Real) * (zPrimeSum N w z dz - zBar N z * wSum N w)
      = (N : Real) * covSum N w z + (N : Real) * eSum N w dz := by
  have hsplit : zPrimeSum N w z dz
      = (Finset.univ.sum fun i => w i * z i) + eSum N w dz := by
    unfold zPrimeSum eSum
    simp_rw [mul_add]
    rw [Finset.sum_add_distrib]
  rw [hsplit, centred_sum N hN]
  ring

end Medium
