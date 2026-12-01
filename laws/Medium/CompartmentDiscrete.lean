import Mathlib
import Medium.RepairCapacity

/-!
# Discrete compartment contract

This module formalizes the raw explicit-Euler capacity update and the boundary/energy
parts of the Rust Compartment model over ℝ. Rust additionally clamps at zero and one.

Cost semantics are deliberately separated:
* repair capacity C is the amount available for one step;
* done is the amount of boundary integrity actually restored;
* repairCost * done is charged by current Rust;
* no repair-capacity upkeep term repairUpkeep * C is charged by current Rust.

The capacity stationary value agrees with the continuous equilibrium, but its
discrete convergence factor is 1 - 1/tau - gamma*load. This is not the ODE rate.
No theorem here equates ℝ arithmetic with Rust f64 arithmetic.
-/

namespace Medium.CompartmentDiscrete

/-- Raw explicit-Euler capacity update, before the max-zero clamp. -/
noncomputable def capacityStep (C0 tau gamma load C : ℝ) : ℝ :=
  C + (C0 - C) / tau - gamma * load * C

/-- Error multiplier for the explicit-Euler capacity update. -/
noncomputable def capacityErrorFactor (tau gamma load : ℝ) : ℝ :=
  1 - 1 / tau - gamma * load

/-- The exact error identity for the discrete capacity transition. -/
theorem capacity_step_error (C0 tau gamma load C : ℝ)
    (htau : tau ≠ 0)
    (hden : 1 + tau * gamma * load ≠ 0) :
    capacityStep C0 tau gamma load C - Medium.stationaryCapacity C0 tau gamma load
      = (C - Medium.stationaryCapacity C0 tau gamma load)
          * capacityErrorFactor tau gamma load := by
  unfold capacityStep capacityErrorFactor Medium.stationaryCapacity
  field_simp [htau, hden]
  ring

/-- The discrete capacity map strictly contracts error away from equilibrium
    whenever the explicit-Euler multiplier has absolute value below one. -/
theorem capacity_step_strictly_contracts
    (C0 tau gamma load C : ℝ)
    (htau : tau ≠ 0)
    (hden : 1 + tau * gamma * load ≠ 0)
    (hfactor : |capacityErrorFactor tau gamma load| < 1)
    (hneq : C ≠ Medium.stationaryCapacity C0 tau gamma load) :
    |capacityStep C0 tau gamma load C - Medium.stationaryCapacity C0 tau gamma load|
      < |C - Medium.stationaryCapacity C0 tau gamma load| := by
  rw [capacity_step_error C0 tau gamma load C htau hden, abs_mul]
  have hgap : 0 < |C - Medium.stationaryCapacity C0 tau gamma load| :=
    abs_pos.mpr (sub_ne_zero.mpr hneq)
  have hmul := mul_lt_mul_of_pos_left hfactor hgap
  simpa using hmul

/-- Если ремонтная способность уже достигла стационарного значения `C*`, то
    следующий явный шаг Эйлера возвращает то же значение `C*`.

    Это формализуемая часть предсказания `P3_b3_freezes_at_ko2` из
    `EXP-2026-4107`: «замирание» в неподвижной точке. Полная форма P3 —
    про Rust-логику k-out-of-m (`n < k ⇒ cap_now = 0`), которой в Lean нет;
    здесь доказано только то, что не требует этой логики.

    Гипотезы (почему каждая нужна):
    * `htau : tau ≠ 0` — знаменатель `tau` в шаге Эйлера; без него шаг не
      определён. Взято как `≠ 0`, а не `0 < tau`, потому что ровно в этой форме
      гипотеза нужна `capacity_step_error`; для замирания положительность `tau`
      не требуется.
    * `hden : 1 + tau * gamma * load ≠ 0` — знаменатель стационарной
      способности `C* = C0/(1+tau*gamma*load)`.
    * `hC : C = Medium.stationaryCapacity C0 tau gamma load` — посылка «мы в
      `C*`». Это не тавтология: заключение говорит о ДРУГОЙ функции
      (`capacityStep`), а не повторяет посылку.

    Множитель `capacityErrorFactor` в доказательстве не нужен: замирание
    следует из обнуления ошибки при любом его значении. Поэтому теорема верна
    и при `|factor| > 1` (расходящаяся динамика) — неподвижная точка остаётся
    неподвижной независимо от устойчивости. -/
theorem capacity_step_fixed_point (C0 tau gamma load C : ℝ)
    (htau : tau ≠ 0)
    (hden : 1 + tau * gamma * load ≠ 0)
    (hC : C = Medium.stationaryCapacity C0 tau gamma load) :
    capacityStep C0 tau gamma load C
      = Medium.stationaryCapacity C0 tau gamma load := by
  have herr := capacity_step_error C0 tau gamma load C htau hden
  -- ошибка обнулилась: множитель умножается на `C - C* = 0`
  have hzero : C - Medium.stationaryCapacity C0 tau gamma load = 0 := by
    rw [hC]; ring
  rw [hzero, zero_mul] at herr
  -- `step C - C* = 0` влечёт `step C = C*`
  exact sub_eq_zero.mp herr

/-- One raw boundary step: proportional decay, then actually completed repair. -/
def boundaryStep (q decay done : ℝ) : ℝ :=
  (1 - decay) * q + done

/-- At qmin, the minimum repair that prevents a downward crossing is decay*qmin. -/
theorem boundary_floor_iff_at_floor (qmin decay done : ℝ) :
    qmin ≤ boundaryStep qmin decay done ↔ decay * qmin ≤ done := by
  unfold boundaryStep
  constructor <;> intro h <;> nlinarith

/-- If repair covers loss at the floor, the next integrity stays above the floor,
    provided the per-step decay fraction is between zero and one. -/
theorem boundary_floor_preserved (q qmin decay done : ℝ)
    (hq : qmin ≤ q)
    (hdecay0 : 0 ≤ decay) (hdecay1 : decay ≤ 1)
    (hrepair : decay * qmin ≤ done) :
    qmin ≤ boundaryStep q decay done := by
  have hcoef : 0 ≤ 1 - decay := by linarith
  have hmul : (1 - decay) * qmin ≤ (1 - decay) * q :=
    mul_le_mul_of_nonneg_left hq hcoef
  unfold boundaryStep
  nlinarith

/-- Capacity required by boundary loss at qmin: decay*qmin/repairScale. -/
noncomputable def repairCapacityFloor (decay qmin repairScale : ℝ) : ℝ :=
  decay * qmin / repairScale

/-- The repair-rate condition is equivalent to exceeding the derived capacity floor. -/
theorem repair_capacity_floor_iff (decay qmin repairScale C : ℝ)
    (hscale : 0 < repairScale) :
    decay * qmin ≤ repairScale * C
      ↔ repairCapacityFloor decay qmin repairScale ≤ C := by
  unfold repairCapacityFloor
  rw [div_le_iff₀ hscale]
  simp [mul_comm]

/-- The stationary capacity meets a positive floor exactly up to its suppression
    threshold. Equality is included: at gamma = gamma*, the stationary capacity is
    exactly the floor. -/
theorem stationary_capacity_meets_floor_iff
    (C0 tau gamma load floor : ℝ)
    (htau : 0 < tau) (hgamma : 0 ≤ gamma)
    (hload : 0 < load) (hfloor : 0 < floor) :
    floor ≤ Medium.stationaryCapacity C0 tau gamma load
      ↔ gamma ≤ (C0 - floor) / (tau * load * floor) := by
  have hden : 0 < 1 + tau * gamma * load := by positivity
  have hcritDen : 0 < tau * load * floor := by positivity
  unfold Medium.stationaryCapacity
  rw [le_div_iff₀ hden, le_div_iff₀ hcritDen]
  constructor <;> intro h <;> nlinarith

/-- After deriving the minimum capacity from boundary decay, the same algebraic
    threshold can be written entirely in terms of the boundary parameters. -/
theorem stationary_capacity_meets_boundary_floor_iff
    (C0 tau gamma load decay qmin repairScale : ℝ)
    (htau : 0 < tau) (hgamma : 0 ≤ gamma) (hload : 0 < load)
    (hdecay : 0 < decay) (hqmin : 0 < qmin) (hscale : 0 < repairScale) :
    decay * qmin ≤ repairScale * Medium.stationaryCapacity C0 tau gamma load
      ↔ gamma ≤
        (C0 - repairCapacityFloor decay qmin repairScale)
          / (tau * load * repairCapacityFloor decay qmin repairScale) := by
  have hfloor : 0 < repairCapacityFloor decay qmin repairScale := by
    unfold repairCapacityFloor
    exact div_pos (mul_pos hdecay hqmin) hscale
  calc
    decay * qmin ≤ repairScale * Medium.stationaryCapacity C0 tau gamma load
        ↔ repairCapacityFloor decay qmin repairScale
            ≤ Medium.stationaryCapacity C0 tau gamma load :=
          repair_capacity_floor_iff decay qmin repairScale
            (Medium.stationaryCapacity C0 tau gamma load) hscale
    _ ↔ gamma ≤
        (C0 - repairCapacityFloor decay qmin repairScale)
          / (tau * load * repairCapacityFloor decay qmin repairScale) :=
      stationary_capacity_meets_floor_iff C0 tau gamma load
        (repairCapacityFloor decay qmin repairScale)
        htau hgamma hload hfloor

/-- Energy after charging the price of boundary integrity actually restored.
    There is no repair-capacity upkeep term in this model. -/
def energyAfterBoundaryRepair
    (energy income maintenance repairPrice done : ℝ) : ℝ :=
  energy + income - maintenance - repairPrice * done

/-- Affordable repair cannot reduce the energy reserve during this step. -/
theorem energy_non_decreasing_when_repair_affordable
    (energy income maintenance repairPrice done : ℝ)
    (haffordable : repairPrice * done ≤ income - maintenance) :
    energy ≤ energyAfterBoundaryRepair energy income maintenance repairPrice done := by
  unfold energyAfterBoundaryRepair
  linarith

/-- The maximum price per integrity unit compatible with the minimum repair flow. -/
theorem boundary_repair_price_ceiling_iff
    (price surplus decay qmin : ℝ)
    (hdecay : 0 < decay) (hqmin : 0 < qmin) :
    price * (decay * qmin) ≤ surplus
      ↔ price ≤ surplus / (decay * qmin) := by
  have hreq : 0 < decay * qmin := mul_pos hdecay hqmin
  exact (le_div_iff₀ hreq).symm

end Medium.CompartmentDiscrete
