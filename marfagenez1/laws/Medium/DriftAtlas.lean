import Mathlib
set_option autoImplicit false

namespace Medium

-- D-Q7o: сеточно-сходящийся атлас якорей дрейфа c(gb) (verdicts_dq7o.json, sha256 74099499...).
-- Якорь c(gb,h) = H(gb, 0.01, h)·1e-4, rate-итерация нормированным ядром (GH-320, FFT).
-- Все числовые мосты записаны в целочисленном масштабе 10^15 (значения атласа в 1e-7):
--   c(0.2): h125=2.685961e-7, h0625=2.534923e-7;  c(0.4): 2.557262e-7, 2.551031e-7;
--   c(0.8): 2.550735e-7, 2.546259e-7;  δ²/4: 2.498242e-7 / 2.498452e-7 / 2.498754e-7.
-- Пороги заморожены: O1 5% (две последние сетки), O2(а) max/min ≤ 1.5, O2(б) 15% от δ²/4.

-- O1, gb=0.4: |c(h125) − c(h0625)| ≤ 5% от c(h125) — сходимость достигнута.
--   c(h0625) ∈ [c(h125) − 0.05·c(h125), c(h125) + 0.05·c(h125)]
theorem atlas_converged_04 :
    (242939890:ℝ) ≤ 255103100 ∧ 255103100 ≤ 268512510 := by
  constructor <;> norm_num

-- O1, gb=0.8: сходимость достигнута.
theorem atlas_converged_08 :
    (242319825:ℝ) ≤ 254625900 ∧ 254625900 ≤ 267827175 := by
  constructor <;> norm_num

-- O1, gb=0.2: порог 5% ПРЕВЫШЕН (пограничный FAIL атласа, фиксируем формально):
--   0.05·c(h125) ≤ c(h125) − c(h0625), т.е. |Δc|/c(h125) ≥ 5%.
theorem atlas_border_02 :
    (13429805:ℝ) ≤ 15103800 := by
  norm_num

-- O2(а): инвариантность по gb: max c* ≤ 1.5 · min c* (2·max ≤ 3·min в целых).
theorem atlas_spread :
    (2:ℝ) * 255103100 ≤ 3 * 253492300 := by
  norm_num

-- O2(б): BM-инвариант δ²/4 в допуске 15% для каждого gb:
--   c* ∈ [δ²/4 − 0.15·δ²/4, δ²/4 + 0.15·δ²/4].
theorem invariant_tol_02 :
    (212350570:ℝ) ≤ 253492300 ∧ 253492300 ≤ 287297830 := by
  constructor <;> norm_num

theorem invariant_tol_04 :
    (212368420:ℝ) ≤ 255103100 ∧ 255103100 ≤ 287321980 := by
  constructor <;> norm_num

theorem invariant_tol_08 :
    (212394090:ℝ) ≤ 254625900 ∧ 254625900 ≤ 287356710 := by
  constructor <;> norm_num

-- Даже НЕсошедшийся якорь gb=0.2 (грубая сетка h=0.000125) лежит в допуске 15% от δ²/4:
-- пограничная недосходимость не выбивает инвариант из сеточного допуска.
theorem anchor_border_within_15_02 :
    (212350570:ℝ) ≤ 268596100 ∧ 268596100 ≤ 287297830 := by
  constructor <;> norm_num

-- Общая связка: сеточный остаток + отклонение инварианта складываются в суммарный допуск.
-- |x − c| ≤ g (линейка дрожит), |c − z| ≤ t (инвариант) ⇒ |x − z| ≤ g + t.
theorem abs_sub_le_add (x c z g t : ℝ) (h1 : |x - c| ≤ g) (h2 : |c - z| ≤ t) :
    |x - z| ≤ g + t := by
  rw [abs_le] at h1 h2 ⊢
  constructor <;> nlinarith [h1.1, h1.2, h2.1, h2.2]

#print axioms atlas_converged_04
#print axioms atlas_converged_08
#print axioms atlas_border_02
#print axioms atlas_spread
#print axioms invariant_tol_02
#print axioms invariant_tol_04
#print axioms invariant_tol_08
#print axioms anchor_border_within_15_02
#print axioms abs_sub_le_add

end Medium
