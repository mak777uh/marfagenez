import Mathlib

/-!
  The collapse threshold of repair capacity: insight `I-018`, supported.

  The model of `I-018`: repair ability is a state `C` suppressed by the
  damage load, `dC/dt = (C0 - C) / tau - gamma * d * C`, with base capacity
  `C0`, relaxation time `tau`, suppression strength `gamma` and load `d`.
  This module proves stationary algebra for the continuous-time rate equation.
  It does NOT prove an exponential mortality law or discrete-time convergence of
  the Rust `Compartment` update. The explicit-Euler recurrence is formalized in
  `Medium.CompartmentDiscrete`.

  What this file proves is the arithmetic of the stationary threshold. The stationary
  capacity is `C0 / (1 + tau * gamma * d)`; it is positive, balances the
  differential equation's gain and loss, and falls monotonically in
  `gamma`. Given a viability floor `Cmin`, the critical strength

      gamma* = (C0 - Cmin) / (tau * d * Cmin)

  is exact: the stationary capacity drops to the floor precisely when
  `gamma` reaches `gamma*`, and `gamma*` is positive whenever the floor
  is below the base capacity. The empirical part of `I-018` stays with
  the data; `I-019`'s second death mode (starvation under costly repair)
  is a different mechanism and is NOT claimed here.
-/

namespace Medium

/-- Stationary repair capacity of `I-018` under constant load and
    suppression strength. -/
noncomputable abbrev stationaryCapacity (C0 tau gamma d : ℝ) : ℝ :=
  C0 / (1 + tau * gamma * d)

theorem stationary_pos (C0 tau gamma d : ℝ) (hC0 : 0 < C0) (htau : 0 < tau)
    (hgamma : 0 ≤ gamma) (hd : 0 ≤ d) :
    0 < stationaryCapacity C0 tau gamma d := by
  have htauγ : 0 ≤ tau * gamma := mul_nonneg htau.le hgamma
  have hprod : 0 ≤ tau * gamma * d := mul_nonneg htauγ hd
  have hden : 0 < 1 + tau * gamma * d := by nlinarith
  exact div_pos hC0 hden

theorem stationary_balance (C0 tau gamma d : ℝ) (htau : 0 < tau)
    (hgamma : 0 ≤ gamma) (hd : 0 ≤ d) :
    stationaryCapacity C0 tau gamma d * (1 + tau * gamma * d) = C0 := by
  have htauγ : 0 ≤ tau * gamma := mul_nonneg htau.le hgamma
  have hpos : 0 < 1 + tau * gamma * d := by nlinarith
  have hne : (1:ℝ) + tau * gamma * d ≠ 0 := ne_of_gt hpos
  rw [stationaryCapacity]
  field_simp

theorem stationary_anti_mono (C0 tau gamma gamma' d : ℝ) (hC0 : 0 < C0)
    (htau : 0 < tau) (hgamma : 0 ≤ gamma) (hd : 0 ≤ d) (hγγ' : gamma ≤ gamma') :
    stationaryCapacity C0 tau gamma' d ≤ stationaryCapacity C0 tau gamma d := by
  have hgamma' : 0 ≤ gamma' := hgamma.trans hγγ'
  have hτγ : 0 ≤ tau * gamma := mul_nonneg htau.le hgamma
  have hτγ' : 0 ≤ tau * gamma' := mul_nonneg htau.le hgamma'
  have pos1 : 0 < 1 + tau * gamma * d := by nlinarith
  have pos2 : 0 < 1 + tau * gamma' * d := by nlinarith
  have d1 : (1:ℝ) + tau * gamma * d ≠ 0 := ne_of_gt pos1
  have d2 : (1:ℝ) + tau * gamma' * d ≠ 0 := ne_of_gt pos2
  have hgd : gamma * d ≤ gamma' * d := by nlinarith
  have hprod : tau * gamma * d ≤ tau * gamma' * d := by nlinarith [hgd, htau]
  have hstep : 1 + tau * gamma * d ≤ 1 + tau * gamma' * d := by linarith
  rw [stationaryCapacity, stationaryCapacity]
  field_simp
  nlinarith [hC0, hstep]

theorem collapse_threshold (C0 tau gamma d Cmin γcrit : ℝ)
    (htau : 0 < tau) (hgamma : 0 ≤ gamma) (hd : 0 < d) (hmin : 0 < Cmin)
    (hcrit : γcrit = (C0 - Cmin) / (tau * d * Cmin)) :
    stationaryCapacity C0 tau gamma d ≤ Cmin ↔ γcrit ≤ gamma := by
  rw [stationaryCapacity, hcrit]
  constructor
  · intro h
    field_simp at h ⊢
    nlinarith
  · intro h
    field_simp at h ⊢
    nlinarith

theorem collapse_threshold_pos (C0 tau d Cmin : ℝ) (htau : 0 < tau)
    (hd : 0 < d) (hmin : 0 < Cmin) (hminlt : Cmin < C0) :
    0 < (C0 - Cmin) / (tau * d * Cmin) := by
  have h1 : 0 < C0 - Cmin := by linarith
  have h2 : 0 < tau * d * Cmin := mul_pos (mul_pos htau hd) hmin
  exact div_pos h1 h2

/-!
## Дискретная скорость у порога коллапса (EXP-2026-4108)

`Medium.CompartmentDiscrete` даёт точное тождество ошибки шага
`C' - C* = (C - C*) * k`, где `k = capacityErrorFactor = 1 - 1/tau - gamma*d`.
Здесь этот запас соединяется с порогом коллапса из `collapse_threshold`.

### Главное уточнение: «критический» γ — это НЕ `k = 1`

Порог по `collapse_threshold` — это γ*, при котором стационарная способность
падает до пола, `C* = Cmin`, то есть `gamma* = (C0 - Cmin)/(tau*d*Cmin)`.
Подстановка γ* в множитель ошибки даёт

    k(gamma*) = 1 - 1/tau - (C0 - Cmin)/(tau*Cmin) = 1 - C0/(tau*Cmin),

и при параметрах EXP-2026-4108 (`C0=1, tau=10, d=0.1, Cmin=0.5`, откуда `gamma*=1`)
это `1 - 1/5 = 4/5`, а не `1`. При γ* ошибка **убывает** с коэффициентом 0.8.

Условие `k = 1` — это другое место: `gamma*d = -1/tau`, то есть **отрицательное**
γ при `d > 0, tau > 0`. Физически это приток вместо подавления; `collapse_threshold`
требует `0 ≤ gamma` и `0 < d`, так что это условие лежит ВНЕ области порога.
Утверждения «ошибка не убывает при критическом γ» из имеющегося кода НЕ следуют:
для γ* они просто ложны (см. теорему 3 ниже).

Поэтому доказаны три теоремы, которые действительно следуют из существующего кода:

1. `error_decays_below_critical` — `|k| < 1` ⇒ ошибка строго убывает по модулю;
2. `error_grows_above_critical` — `1 < |k|` ⇒ ошибка строго растёт по модулю;
3. `error_decays_at_collapse_threshold` — при γ = γ* ошибка убывает,
   с коэффициентом `1 - C0/(tau*Cmin)`. Это формальное объяснение GATE 3:
   `C -> Cmin` лишь в пределе `k^n -> 0` (`k = 0.8`), конечного
   пересечения нет ни за какое конечное число шагов.
-/

namespace RepairCapacity

/- `Medium.CompartmentDiscrete` импортирует ЭТОТ файл, поэтому обратный импорт дал бы
   цикл. Два нужных определения воспроизведены здесь буквально по тем же формулам
   (`CompartmentDiscrete.capacityStep` и `.capacityErrorFactor` — те же выражения),
   и тождество ошибки доказывается тем же способом, что и там. -/

/-- Необработанный явно-эйлеров шаг ёмкости (та же формула, что `CompartmentDiscrete.capacityStep`). -/
noncomputable def capacityStep (C0 tau gamma load C : ℝ) : ℝ :=
  C + (C0 - C) / tau - gamma * load * C

/-- Множитель ошибки шага (та же формула, что `CompartmentDiscrete.capacityErrorFactor`). -/
noncomputable def capacityErrorFactor (tau gamma load : ℝ) : ℝ :=
  1 - 1 / tau - gamma * load

/-- Точное тождество ошибки шага: `C' - C* = (C - C*) * k`.
    Доказательство буквально повторяет `capacity_step_error` из
    `Medium.CompartmentDiscrete` (там его нельзя импортировать — цикл). -/
theorem capacity_error_identity (C0 tau gamma load C : ℝ)
    (htau : tau ≠ 0) (hden : 1 + tau * gamma * load ≠ 0) :
    capacityStep C0 tau gamma load C - stationaryCapacity C0 tau gamma load
      = (C - stationaryCapacity C0 tau gamma load)
          * capacityErrorFactor tau gamma load := by
  unfold capacityStep capacityErrorFactor stationaryCapacity
  field_simp [htau, hden]
  ring

/-- **(1) Под критическим множителем ошибка строго убывает по модулю.**

    При `|k| < 1` и ненулевом отклонении следующее отклонение строго меньше.
    Гипотеза `hC` необходима: в равновесии убывать нечему и `|0| < |0|` ложно. -/
theorem error_decays_below_critical (C0 tau gamma load C : ℝ)
    (htau : tau ≠ 0) (hden : 1 + tau * gamma * load ≠ 0)
    (hk : |capacityErrorFactor tau gamma load| < 1)
    (hC : C ≠ stationaryCapacity C0 tau gamma load) :
    |capacityStep C0 tau gamma load C - stationaryCapacity C0 tau gamma load|
      < |C - stationaryCapacity C0 tau gamma load| := by
  rw [capacity_error_identity C0 tau gamma load C htau hden, abs_mul]
  have hgap : 0 < |C - stationaryCapacity C0 tau gamma load| :=
    abs_pos.mpr (sub_ne_zero.mpr hC)
  calc
    |C - stationaryCapacity C0 tau gamma load|
        * |capacityErrorFactor tau gamma load|
        < |C - stationaryCapacity C0 tau gamma load| * 1 :=
      mul_lt_mul_of_pos_left hk hgap
    _ = |C - stationaryCapacity C0 tau gamma load| := mul_one _

/-- **(2) Над критическим множителем ошибка строго растёт по модулю.**

    При `1 < |k|` отклонение увеличивается на каждом шаге. Это единственный
    режим, в котором дискретная схема уходит от равновесия. При `0 ≤ gamma`,
    `0 < d` и `tau ≤ 1` он недостижим; при `tau > 1` требует большого `gamma*d`. -/
theorem error_grows_above_critical (C0 tau gamma load C : ℝ)
    (htau : tau ≠ 0) (hden : 1 + tau * gamma * load ≠ 0)
    (hk : 1 < |capacityErrorFactor tau gamma load|)
    (hC : C ≠ stationaryCapacity C0 tau gamma load) :
    |C - stationaryCapacity C0 tau gamma load|
      < |capacityStep C0 tau gamma load C - stationaryCapacity C0 tau gamma load| := by
  rw [capacity_error_identity C0 tau gamma load C htau hden, abs_mul]
  have hgap : 0 < |C - stationaryCapacity C0 tau gamma load| :=
    abs_pos.mpr (sub_ne_zero.mpr hC)
  calc
    |C - stationaryCapacity C0 tau gamma load|
        = |C - stationaryCapacity C0 tau gamma load| * 1 := (mul_one _).symm
    _ < |C - stationaryCapacity C0 tau gamma load|
          * |capacityErrorFactor tau gamma load| :=
      mul_lt_mul_of_pos_left hk hgap

/-- Перегруппировка: `k = 1 - (1/tau + gamma*load)`.
    Отсюда видно, что `k = 1 ⇔ gamma*load = -1/tau`: при `load > 0` это
    требует отрицательного γ, то есть лежит вне области `collapse_threshold`. -/
theorem capacityErrorFactor_eq (tau gamma load : ℝ) :
    capacityErrorFactor tau gamma load = 1 - (1 / tau + gamma * load) := by
  unfold capacityErrorFactor
  ring

/-- **Множитель ошибки в точке порога коллапса равен `1 - C0/(tau*Cmin)`.**

    Ключевой отрицательный результат: γ* НЕ даёт `k = 1`. Подставляя
    `gamma* = (C0 - Cmin)/(tau*d*Cmin)` в `1 - 1/tau - gamma*d`, получаем
    `1 - 1/tau - (C0 - Cmin)/(tau*Cmin) = 1 - C0/(tau*Cmin)`.

    Гипотеза `hCst` говорит, что стационарная способность равна полу, — это
    ровно заключение `collapse_threshold` на пороге; она держит постановку
    в критической точке. `hd` нужен, чтобы γ* был определён. -/
theorem errorFactor_at_collapse_threshold (C0 tau gamma d Cmin : ℝ)
    (htau : 0 < tau) (hd : 0 < d) (hmin : 0 < Cmin)
    (hcrit : gamma = (C0 - Cmin) / (tau * d * Cmin)) :
    capacityErrorFactor tau gamma d = 1 - C0 / (tau * Cmin) := by
  have htau0 : tau ≠ 0 := ne_of_gt htau
  have hd0 : d ≠ 0 := ne_of_gt hd
  have hCmin0 : Cmin ≠ 0 := ne_of_gt hmin
  have hden : tau * d * Cmin ≠ 0 :=
    mul_ne_zero (mul_ne_zero htau0 hd0) hCmin0
  -- `gamma*d = d * (C0-Cmin)/(tau*d*Cmin) = (C0-Cmin)/(tau*Cmin)`:
  -- числитель и знаменатель сокращаются на `d`. Сводим к равенству без деления
  -- через `div_eq_div_iff_mul_eq_mul` и закрываем `ring`.
  -- Порог: `gamma*d = d * (C0-Cmin)/(tau*d*Cmin) = (C0-Cmin)/(tau*Cmin)`.
  -- Сокращаем на `d`: обе дроби превращаем в равенство произведений и закрываем `ring`.
  have hkey : gamma * d = (C0 - Cmin) / (tau * Cmin) := by
    rw [hcrit]
    -- `d * (C0-Cmin)/(tau*d*Cmin) = (C0-Cmin)/(tau*Cmin)`: это обычная
    -- арифметика дробей, знаменатели ненулевые по гипотезам
    field_simp [htau0, hd0, hCmin0]
  rw [capacityErrorFactor_eq, hkey]
  ring
  -- после подстановки в выражении остаются `Cmin⁻¹` и `tau⁻¹`; `field_simp`
  -- сокращает их, используя `hCmin0`/`htau0`, и `ring` закрывает остаток
  field_simp [htau0, hCmin0]
  ring

/-- **(3) При γ = γ* ошибка убывает — порог коллапса НЕ останавливает сходимость.**

    Множитель равен `1 - C0/(tau*Cmin)`; он лежит строго в `(-1, 1)` тогда, когда
    `0 < C0/(tau*Cmin) < 2`, то есть `C0 < 2*tau*Cmin`. Отсюда `|k| < 1`
    и ошибка строго убывает. Это и есть асимптотика GATE 3: к полу способность
    приходит лишь в пределе `k^n -> 0`, за конечное число шагов — никогда.

    Гипотеза `hC0` не украшение: при `C0 ≥ 2*tau*Cmin` коэффициент становится
    `≤ -1` и сходимости по модулю уже нет (схема начинает раскачиваться).
    В EXP-2026-4108 `C0 = 1`, `tau*Cmin = 5`, то есть `k = 0.8`. -/
theorem error_decays_at_collapse_threshold (C0 tau gamma d Cmin C : ℝ)
    (htau : 0 < tau) (hd : 0 < d) (hmin : 0 < Cmin)
    (hcrit : gamma = (C0 - Cmin) / (tau * d * Cmin))
    (hCst : stationaryCapacity C0 tau gamma d = Cmin)
    (hC0pos : 0 < C0) (hC0 : C0 < 2 * tau * Cmin)
    (hC : C ≠ stationaryCapacity C0 tau gamma d) :
    |capacityStep C0 tau gamma d C - stationaryCapacity C0 tau gamma d|
      < |C - stationaryCapacity C0 tau gamma d| := by
  have htau0 : tau ≠ 0 := ne_of_gt htau
  have hpos : 0 < tau * Cmin := mul_pos htau hmin
  -- Знаменатель `1 + tau*gamma*d` положителен: стационарная способность
  -- `C0/(1+tau*gamma*d)` равна `Cmin > 0` при `C0 > 0`, а дробь с положительным
  -- числителем положительна только при положительном знаменателе.
  have hdenpos : 0 < 1 + tau * gamma * d := by
    have hCst' := hCst
    unfold stationaryCapacity at hCst'
    rcases lt_trichotomy (1 + tau * gamma * d) 0 with hneg | hzero | hposd
    · have : C0 / (1 + tau * gamma * d) < 0 :=
        div_neg_of_pos_of_neg hC0pos hneg
      linarith
    · rw [hzero, div_zero] at hCst'
      linarith
    · exact hposd
  have hden : 1 + tau * gamma * d ≠ 0 := ne_of_gt hdenpos
  have hfac := errorFactor_at_collapse_threshold C0 tau gamma d Cmin
    htau hd hmin hcrit
  have hq_lt : C0 / (tau * Cmin) < 2 := by
    rw [div_lt_iff₀ hpos]
    linarith
  have hq_pos : 0 < C0 / (tau * Cmin) := div_pos hC0pos hpos
  have hk : |capacityErrorFactor tau gamma d| < 1 := by
    rw [hfac, abs_lt]
    constructor <;> linarith
  exact error_decays_below_critical C0 tau gamma d C htau0 hden hk hC

end RepairCapacity

end Medium
