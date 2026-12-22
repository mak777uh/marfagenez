import Mathlib

/-!
  F-002: recurrent damage has a finite plateau only for retention below one.

  The canonical record F-002 (docs/FORMULA-ROUND2-F-002.md) states the
  generational recurrence

      D_{n+1} = h * D_n + delta * T,      b = delta * T

  and the candidate plateau D* = b / (1 - h) for h < 1.  The document also
  insists on a distinction that is easy to lose: a finite D_n is not D*.
  At b = 0.2, h = 0.99, D_0 = 0 the document reports D_57 = 8.72... while
  D* = 20.

  What this file proves, over the reals, with no analytic limit machinery:

  * the one-step error identity around the plateau;
  * the plateau is the unique fixed point for h != 1;
  * the closed form D_n = D* + (D_0 - D*) * h^n;
  * for 0 <= h < 1 and D_0 <= D* the load is monotone and bounded by D*;
  * for 0 < h < 1 and D_0 < D* the load is strictly below D* at every
    finite n, with gap exactly (D* - D_0) * h^n > 0 -- this is the formal
    content of "a finite horizon is not a plateau";
  * at h = 1 the load is D_0 + n * b (no plateau);
  * for h > 1, D >= 0, b > 0 the step strictly increases;
  * the plateau is at least b and unbounded as h approaches one from below;
  * with zero increment the recurrence is D * h^n (constant at h = 1).

  Model and units.  D is the inherited damage load in one generation
  (unit 1), h the retained fraction per generation (unit 1), b the damage
  per generation (unit 1).  The document is explicit that the constant-T
  premise fails for the project mechanism, where T = 1/mu(D) depends on D;
  this file therefore formalizes the algebra inside that premise and does
  not claim the plateau law for marfagenez.

  No theorem here equates real arithmetic with Rust f64 arithmetic.
-/

namespace Medium

/-- One generation of recurrent damage: retention h of the previous load
plus the per-generation increment b = delta * T. -/
noncomputable def damageStep (h b D : ℝ) : ℝ := h * D + b

/-- The candidate plateau of the recurrence, defined for h != 1. -/
noncomputable def damagePlateau (h b : ℝ) : ℝ := b / (1 - h)

/-- The load after n generations, as an explicit function of the start. -/
noncomputable def damageLoad (h b D : ℝ) : ℕ → ℝ
  | 0 => D
  | n + 1 => damageStep h b (damageLoad h b D n)

/-- One step moves the error around the plateau by exactly the factor h. -/
theorem damageStep_sub_plateau (h b D : ℝ) (hh : h ≠ 1) :
    damageStep h b D - damagePlateau h b = (D - damagePlateau h b) * h := by
  unfold damageStep damagePlateau
  have hden : 1 - h ≠ 0 := sub_ne_zero.mpr (Ne.symm hh)
  field_simp [hden]
  ring

/-- For h != 1 the plateau is the only fixed point of the step. -/
theorem damageStep_fixed_iff (h b D : ℝ) (hh : h ≠ 1) :
    damageStep h b D = D ↔ D = damagePlateau h b := by
  constructor
  · intro hstep
    have hz := damageStep_sub_plateau h b D hh
    rw [hstep] at hz
    have hmul : (D - damagePlateau h b) * (1 - h) = 0 := by linarith [hz]
    rcases mul_eq_zero.mp hmul with h1 | h2
    · linarith
    · exact False.elim (hh (by linarith [h2]))
  · intro hD
    subst hD
    have hz := damageStep_sub_plateau h b (damagePlateau h b) hh
    rw [sub_self, zero_mul] at hz
    exact sub_eq_zero.mp hz

/-- Closed form of the recurrence: the error decays exactly as h^n. -/
theorem damageLoad_closed_form (h b D : ℝ) (hh : h ≠ 1) (n : ℕ) :
    damageLoad h b D n = damagePlateau h b + (D - damagePlateau h b) * h ^ n := by
  induction n with
  | zero => simp [damageLoad, pow_zero, mul_one]
  | succ n ih =>
    rw [damageLoad, ih]
    have hE : damagePlateau h b + (D - damagePlateau h b) * h ^ n - damagePlateau h b
        = (D - damagePlateau h b) * h ^ n := by ring
    have hz := damageStep_sub_plateau
      h b (damagePlateau h b + (D - damagePlateau h b) * h ^ n) hh
    rw [hE] at hz
    have hpow : h ^ n * h = h ^ (n + 1) := by rw [pow_add, pow_one]
    calc
      damageStep h b (damagePlateau h b + (D - damagePlateau h b) * h ^ n)
          = damagePlateau h b + ((D - damagePlateau h b) * h ^ n) * h := by linarith [hz]
      _ = damagePlateau h b + (D - damagePlateau h b) * (h ^ n * h) := by ring
      _ = damagePlateau h b + (D - damagePlateau h b) * h ^ (n + 1) := by rw [hpow]

/-- The gap to the plateau is exactly (D* - D_0) * h^n. -/
theorem damage_gap (h b D : ℝ) (hh : h ≠ 1) (n : ℕ) :
    damagePlateau h b - damageLoad h b D n = (damagePlateau h b - D) * h ^ n := by
  rw [damageLoad_closed_form h b D hh n]
  ring

/-- Below the plateau the load never exceeds it, for retention in [0, 1). -/
theorem damageLoad_le_plateau (h b D : ℝ) (hh0 : 0 ≤ h) (hh1 : h < 1)
    (hD : D ≤ damagePlateau h b) (n : ℕ) :
    damageLoad h b D n ≤ damagePlateau h b := by
  rw [damageLoad_closed_form h b D (ne_of_lt hh1) n]
  have hn : 0 ≤ h ^ n := pow_nonneg hh0 n
  have hle : D - damagePlateau h b ≤ 0 := by linarith
  have hprod : (D - damagePlateau h b) * h ^ n ≤ 0 := by nlinarith [hn]
  linarith

/-- Below the plateau the load is monotone nondecreasing. -/
theorem damageLoad_mono (h b D : ℝ) (hh0 : 0 ≤ h) (hh1 : h < 1)
    (hD : D ≤ damagePlateau h b) (n : ℕ) :
    damageLoad h b D n ≤ damageLoad h b D (n + 1) := by
  rw [damageLoad_closed_form h b D (ne_of_lt hh1) n,
    damageLoad_closed_form h b D (ne_of_lt hh1) (n + 1)]
  have hn : 0 ≤ h ^ n := pow_nonneg hh0 n
  have hle : D - damagePlateau h b ≤ 0 := by linarith
  have hsteple : h ^ (n + 1) - h ^ n ≤ 0 := by
    rw [pow_add, pow_one]
    have hmul : h ^ n * h ≤ h ^ n * 1 := by nlinarith [hn]
    linarith
  have hprod : (D - damagePlateau h b) * (h ^ (n + 1) - h ^ n) ≥ 0 :=
    mul_nonneg_of_nonpos_of_nonpos hle hsteple
  linarith

/-- Strict version: at every finite generation the load is still below the
plateau.  This is the formal statement that a finite horizon is not a
plateau. -/
theorem damageLoad_lt_plateau (h b D : ℝ) (hh0 : 0 < h) (hh1 : h < 1)
    (hD : D < damagePlateau h b) (n : ℕ) :
    damageLoad h b D n < damagePlateau h b := by
  rw [damageLoad_closed_form h b D (ne_of_lt hh1) n]
  have hn : 0 < h ^ n := pow_pos hh0 n
  have hneg : D - damagePlateau h b < 0 := by linarith
  have hprod : (D - damagePlateau h b) * h ^ n < 0 := mul_neg_of_neg_of_pos hneg hn
  linarith

/-- The two halves of the finite-horizon warning in one statement: the load
is strictly below the plateau, and the positive gap is exactly
(D* - D_0) * h^n. -/
theorem damageLoad_not_plateau (h b D : ℝ) (hh0 : 0 < h) (hh1 : h < 1)
    (hD : D < damagePlateau h b) (n : ℕ) :
    damageLoad h b D n < damagePlateau h b ∧
      0 < damagePlateau h b - damageLoad h b D n := by
  have hlt := damageLoad_lt_plateau h b D hh0 hh1 hD n
  have hn : 0 < h ^ n := pow_pos hh0 n
  have hpos : 0 < (damagePlateau h b - D) * h ^ n := by
    have hgap : 0 < damagePlateau h b - D := by linarith
    exact mul_pos hgap hn
  constructor
  · exact hlt
  · rw [damage_gap h b D (ne_of_lt hh1) n]
    exact hpos

/-- At zero increment the recurrence is D * h^n; at h = 1 this is the
constant D, which is why "growth for h >= 1" needs b > 0. -/
theorem damageLoad_zero_increment (h D : ℝ) (n : ℕ) :
    damageLoad h 0 D n = D * h ^ n := by
  induction n with
  | zero => simp [damageLoad]
  | succ n ih =>
    rw [damageLoad, ih]
    unfold damageStep
    ring

/-- At h = 1 there is no plateau: the load grows by b each generation. -/
theorem damageLoad_one (b D : ℝ) (n : ℕ) :
    damageLoad 1 b D n = D + n * b := by
  induction n with
  | zero => simp [damageLoad]
  | succ n ih =>
    rw [damageLoad, ih]
    unfold damageStep
    have hcast : ((n + 1 : ℕ) : ℝ) = (n : ℝ) + 1 := by push_cast; ring
    rw [hcast]
    ring

/-- Above one, with a nonnegative start and a positive increment, one step
strictly increases the load. -/
theorem damageStep_gt_of_gt_one (h b D : ℝ) (hh : 1 < h) (hD : 0 ≤ D) (hb : 0 < b) :
    D < damageStep h b D := by
  unfold damageStep
  nlinarith

/-- The plateau is never below the per-generation increment. -/
theorem damagePlateau_ge (h b : ℝ) (hh0 : 0 ≤ h) (hh1 : h < 1) (hb : 0 ≤ b) :
    b ≤ damagePlateau h b := by
  unfold damagePlateau
  have hden : 0 < 1 - h := by linarith
  have hone : 1 ≤ 1 / (1 - h) := by
    rw [le_div_iff₀ hden]
    linarith
  have hmul : b * 1 ≤ b * (1 / (1 - h)) := mul_le_mul_of_nonneg_left hone hb
  simpa [div_eq_inv_mul, mul_comm] using hmul

/-- The plateau is unbounded as the retention approaches one from below:
for every positive target there is a retention below one whose plateau
exceeds it.  The witness is h = M / (b + M), which lies in [0, 1) and
gives plateau exactly b + M. -/
theorem damagePlateau_unbounded (b M : ℝ) (hb : 0 < b) (hM : 0 < M) :
    ∃ h : ℝ, 0 ≤ h ∧ h < 1 ∧ M < damagePlateau h b := by
  have hden : 0 < b + M := by positivity
  refine ⟨M / (b + M), by positivity, ?_, ?_⟩
  · rw [div_lt_iff₀ hden]
    linarith
  · unfold damagePlateau
    have hstep : 1 - M / (b + M) = b / (b + M) := by
      have hone : (1 : ℝ) = (b + M) / (b + M) := by rw [div_self hden.ne']
      rw [hone, ← sub_div]
      congr 1
      ring
    rw [hstep]
    have hpos : 0 < b / (b + M) := by positivity
    rw [lt_div_iff₀ hpos]
    calc
      M * (b / (b + M)) = M * b / (b + M) := by ring
      _ < b := by
        rw [div_lt_iff₀ hden]
        nlinarith

end Medium
