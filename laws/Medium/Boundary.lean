import Std

/-!
  The boundary law, proved without Mathlib.

  A boundary is a difference between two environments. If the inside is richer than the
  outside, the inside holds more cells.

  What this file proves: a difference in the environment gives a difference in the
  population, and the difference is monotone in the environment.
-/

namespace Medium

/-- The number of cells in a region. -/
abbrev Population := Nat

/-- The environment: a richness per site. -/
abbrev Richness := Nat

/-- The growth of a population: proportional to the richness, with a floor at zero. -/
def growth (richness : Richness) (rate : Nat) : Population :=
  richness * rate

/-- **The boundary law.**
    If the inside is richer than the outside, and the growth is monotone in the
    richness, then the inside holds at least as many cells as the outside. -/
theorem richer_holds_more
    (inside outside rate : Nat)
    (h : outside <= inside) :
    growth outside rate <= growth inside rate := by
  unfold growth
  exact Nat.mul_le_mul_right rate h

/-- **The strict boundary law.**
    If the inside is strictly richer, and the rate is positive, the inside holds
    strictly more cells. -/
theorem strictly_richer_holds_more
    (inside outside rate : Nat)
    (h : outside < inside)
    (hrate : 0 < rate) :
    growth outside rate < growth inside rate := by
  unfold growth
  exact Nat.mul_lt_mul_of_pos_right h hrate

/-- **The no-difference law.**
    If the two environments are equal, the two populations are equal: there is no
    boundary. -/
theorem equal_env_no_boundary
    (inside outside rate : Nat)
    (h : inside = outside) :
    growth inside rate = growth outside rate := by
  rw [h]

/-- **Zero rate erases the boundary.**
    With no growth rate both populations are empty, so no boundary can exist. -/
theorem zero_rate_no_boundary (inside outside : Nat) :
    growth inside 0 = growth outside 0 := by
  simp [growth]

/-- **A region with no richness holds no cells.** -/
theorem growth_zero (rate : Nat) : growth 0 rate = 0 := by
  simp [growth]

/-- **The boundary is transitive.**
    Richness is ordered transitively, so the population order is too. -/
theorem boundary_trans
    (inside middle outside rate : Nat)
    (h1 : outside <= middle) (h2 : middle <= inside) :
    growth outside rate <= growth inside rate := by
  exact le_trans (richer_holds_more middle outside rate h1)
    (richer_holds_more inside middle rate h2)

/-- **A strict step inside a weak chain is strict overall.** -/
theorem strict_boundary_trans
    (inside middle outside rate : Nat)
    (h1 : outside < middle) (h2 : middle <= inside) (hrate : 0 < rate) :
    growth outside rate < growth inside rate := by
  exact lt_of_lt_of_le (strictly_richer_holds_more middle outside rate h1 hrate)
    (richer_holds_more inside middle rate h2)

/-- **A weak step into a strict rise is strict overall.** -/
theorem strict_boundary_trans'
    (inside middle outside rate : Nat)
    (h1 : outside <= middle) (h2 : middle < inside) (hrate : 0 < rate) :
    growth outside rate < growth inside rate := by
  exact lt_of_le_of_lt (richer_holds_more middle outside rate h1)
    (strictly_richer_holds_more inside middle rate h2 hrate)

/-- **Growth is additive in the environment.**
    Two disjoint environments of richness a and b hold as many cells as one
    environment of richness a + b. -/
theorem growth_add_env (a b rate : Nat) :
    growth (a + b) rate = growth a rate + growth b rate := by
  unfold growth
  exact Nat.add_mul a b rate

/-- **Growth is additive in the rate.**
    Splitting the rate into two phases yields the same population as one phase. -/
theorem growth_add_rate (richness r1 r2 : Nat) :
    growth richness (r1 + r2) = growth richness r1 + growth richness r2 := by
  unfold growth
  exact Nat.mul_add richness r1 r2

/-- **Growth is monotone in the rate.**
    A faster rate never holds fewer cells in the same environment. -/
theorem growth_mono_rate (richness r1 r2 : Nat) (h : r1 <= r2) :
    growth richness r1 <= growth richness r2 := by
  unfold growth
  exact Nat.mul_le_mul_left richness h

/-- **A richer environment at a faster rate dominates on both axes.** -/
theorem richer_and_faster
    (inside outside rate1 rate2 : Nat)
    (h : outside <= inside) (hr : rate1 <= rate2) :
    growth outside rate1 <= growth inside rate2 := by
  exact le_trans (growth_mono_rate outside rate1 rate2 hr)
    (richer_holds_more inside outside rate2 h)

end Medium
