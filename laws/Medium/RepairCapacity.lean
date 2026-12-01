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

  ## Что добавлено для EXP-2026-4107 (ветка `lean/from-4107`)

  Эксперимент `EXP-2026-4107` (FINDING `passed`, 7/7 предсказаний, 16/16 контролей)
  проверял лестницу, а не пару. Ниже — две теоремы, которые следуют из уже
  доказанного без новой модели:

  * `capacity_step_fixed_point` — в неподвижной точке `C = C*` явный шаг Эйлера
    не меняет состояние (`CompartmentDiscrete.capacityStep` возвращает `C*`).
    Это формализуемая часть `P3_b3_freezes_at_ko2`. Лежит в
    `Medium/CompartmentDiscrete.lean`: этот модуль импортирует `RepairCapacity`,
    поэтому обратная ссылка здесь создала бы цикл импортов.
  * `stationary_anti_mono_ladder` — антитонность по `gamma` переносится на
    ЯВНУЮ ЦЕПОЧКУ индексов: из `gamma_i ≤ gamma_j` при `i ≤ j` следует
    `C*(gamma_j) ≤ C*(gamma_i)`. Технически транзитивность, но записана
    теоремой, потому что эксперимент проверял именно лестницу.

  Чего здесь НЕТ и почему (это ограничение, а не пробел в доказательстве):
  `P5_d_ladder_abs_monotone` — про `aurd_abs` и политику ремонта
  `v = min(k_d·d, cap, …)`; в Lean этой политики нет. Кроме того, `C*(d)`
  при `d ≥ 0` ВОЗРАСТАЕТ по `d`, так что «лестница d» не может быть
  антимонотонной по `C*`. `P3_b3_freezes_at_ko2` в полной форме — про
  Rust-логику k-out-of-m (`n < k ⇒ cap_now = 0`), которой в Lean тоже нет.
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

/-! ### (a2) Явная цепочка антитонности `C*` по `gamma`

`stationary_anti_mono` знает только ПАРУ индексов. Эксперимент
`EXP-2026-4107` проверял лестницу целиком, поэтому цепочка нужна отдельной
теоремой: если `gamma 0 ≤ gamma 1 ≤ … ≤ gamma n` и все `gamma i ≥ 0`, то

    C*(gamma n) ≤ … ≤ C*(gamma 1) ≤ C*(gamma 0).

Формализация — индукция по `k = j - i` (без `Finset`: нужен один длинный
проход, а не сумма по множеству). На каждом шаге рекурсии ПРИМЕНЯЕТСЯ
`stationary_anti_mono` к паре `gamma (i+m) ≤ gamma (i+m+1)`: это и есть
транзитивность, но с явно выписанными гипотезами на каждой паре, так что
наличие всех `hC0`, `htau`, `hd`, `hgamma`, `hmono` видно в сигнатуре.
Индексная последовательность `gamma : ℕ → ℝ` выбрана, чтобы связь `i ≤ j`
была разрешима и чтобы гипотеза монотонности читалась буквально.

Почему гипотезы такие:
* `hC0 : 0 < C0` — без положительной базовой способности антитонность
  становится равенством нулю и утверждение вырождается;
* `htau : 0 < tau` и `hd : 0 ≤ d` — ровно те же, что у парной
  `stationary_anti_mono` (положительность знаменателя);
* `hgamma : ∀ i, 0 ≤ gamma i` — у парной леммы требуется `0 ≤ gamma` для
  МЕНЬШЕГО индекса; поскольку цепочка начинается с `gamma 0` и растёт,
  достаточно потребовать неотрицательность всех членов, иначе у внутренних
  пар нечем закрыть гипотезу.
* `hmono : ∀ i j, i ≤ j → gamma i ≤ gamma j` — сама «лестница».
-/

/-- `C*` по монотонной цепочке `gamma` антитонно: растёт `gamma` — падает `C*`,
    на любой длине цепочки. -/
theorem stationary_anti_mono_ladder (C0 tau d : ℝ) (gamma : ℕ → ℝ)
    (hC0 : 0 < C0) (htau : 0 < tau) (hd : 0 ≤ d)
    (hgamma : ∀ i, 0 ≤ gamma i)
    (hmono : ∀ i j : ℕ, i ≤ j → gamma i ≤ gamma j) :
    ∀ n i j : ℕ, i ≤ j → j ≤ n →
      stationaryCapacity C0 tau (gamma j) d
        ≤ stationaryCapacity C0 tau (gamma i) d := by
  intro n i j hij hjn
  -- переписываем через `k = j - i`, чтобы рекурсия шла от хвоста к голове
  set k := j - i with hk
  have hik : i + k = j := by omega
  -- основная рекурсия: `C*(gamma (i+k)) ≤ C*(gamma i)` для всех `k ≤ n - i`
  have hrec : ∀ k : ℕ, i + k ≤ n →
      stationaryCapacity C0 tau (gamma (i + k)) d
        ≤ stationaryCapacity C0 tau (gamma i) d := by
    intro k
    induction k with
    | zero =>
      intro _
      simp
    | succ m ih =>
      intro hle
      have hle' : i + m ≤ n := by omega
      have hprev := ih hle'
      -- пара `gamma (i+m) ≤ gamma (i+m+1)`; транзитивность через шаг рекурсии
      have hstep : stationaryCapacity C0 tau (gamma (i + m + 1)) d
          ≤ stationaryCapacity C0 tau (gamma (i + m)) d :=
        stationary_anti_mono C0 tau (gamma (i + m)) (gamma (i + m + 1)) d
          hC0 htau (hgamma _) hd (hmono (i + m) (i + m + 1) (Nat.le_succ _))
      calc
        stationaryCapacity C0 tau (gamma (i + Nat.succ m)) d
            ≤ stationaryCapacity C0 tau (gamma (i + m)) d := hstep
        _ ≤ stationaryCapacity C0 tau (gamma i) d := hprev
  rw [← hik]
  exact hrec k (by omega)

end Medium
