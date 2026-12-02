import Mathlib
import Medium.InfoBoundary

/-!
# Порог ошибок Эйгена: точная граница и малошумная форма

Формализация `F-017` (`docs/FORMULA-ROUND2-F-017.md`).

## Запись

    σ · q^ν > 1        граница удержания
    точная:      μ_c = 1 − exp(−ln σ / ν)
    малошумная:  μ_c ≈ ln σ / ν

## Что доказывается

**Точная граница.** На границе `σ·q^ν = 1`, логарифмируя: `ln σ + ν·ln q = 0`,
откуда `q_c = exp(−ln σ/ν)` и `μ_c = 1 − exp(−ln σ/ν)`.

**Точная МЕНЬШЕ малошумной.** `1 − e^{−a} < a` при `a > 0`, значит
`μ_c(точно) < ln σ/ν`. Приближение **завышает** допустимую ошибку —
разрешает геному быть неточнее, чем можно.

**Связь с F-007.** Оба — следствия одного `ln(1−μ) < −μ`, доказанного в
`Medium.log_gt_sub_one` (`InfoBoundary.lean`). `F-007`: оценка ДЛИНЫ
завышена; `F-017`: оценка ОШИБКИ завышена. Одно неравенство, две стороны.

## Чего здесь нет

* Динамики Эйгена (собственные значения матрицы репликации) — рабочая
  граница `σq^ν > 1` помечена в документе как «property модели».
* Численных `σ`, `ν` для организма.
-/

namespace Medium

open Real

/-! ## Вспомогательное: 1 − e^{-a} < a -/

/-- **`one_sub_exp_neg_lt`**: `1 − e^{−a} < a` при `a > 0`.

Доказательство через уже проверенное `log_gt_sub_one` с `q = e^{−a}`:
`1 − e^{−a} < −ln(e^{−a}) = a`. Одно неравенство `ln x < x − 1`,
применённое к `x = e^{−a}`. -/
theorem one_sub_exp_neg_lt {a : ℝ} (ha : 0 < a) : 1 - Real.exp (-a) < a := by
  have hq0 : 0 < Real.exp (-a) := Real.exp_pos _
  have hq1 : Real.exp (-a) < 1 := by
    rw [Real.exp_lt_one_iff]
    linarith
  have h := log_gt_sub_one hq0 hq1
  -- h : 1 - exp(-a) < -log(exp(-a)); log(exp(-a)) = -a
  rw [Real.log_exp] at h
  linarith

/-! ## Точная граница -/

/-- **`eigen_boundary_q`**: при границе `σ·q^ν = 1` критическая `q` равна
`exp(−ln σ/ν)`. Следует из `ln σ + ν·ln q = 0`. -/
theorem eigen_boundary_q {σ ν : ℝ} (hν : 0 < ν) :
    Real.log σ + ν * Real.log (Real.exp (-(Real.log σ) / ν)) = 0 := by
  rw [Real.log_exp]
  field_simp
  ring

/-- **Точная критическая ошибка на основание**: `μ_c = 1 − exp(−ln σ/ν)`. -/
noncomputable def muCritical (σ ν : ℝ) : ℝ := 1 - Real.exp (-(Real.log σ) / ν)

/-! ## Точная меньше малошумной -/

/-- **`mu_exact_less_than_approx`**: точная критическая ошибка МЕНЬШЕ
малошумной оценки `ln σ/ν`.

Приближение `μ_c ≈ ln σ/ν` завышает допустимую ошибку — разрешает геному
быть неточнее, чем можно. Точная граница строже. -/
theorem mu_exact_less_than_approx {σ ν : ℝ} (hσ : 1 < σ) (hν : 0 < ν) :
    muCritical σ ν < Real.log σ / ν := by
  unfold muCritical
  have hlogσ : 0 < Real.log σ := Real.log_pos hσ
  have ha : 0 < Real.log σ / ν := div_pos hlogσ hν
  have h := one_sub_exp_neg_lt ha
  -- у нас в определении exp(-(log σ)/ν), а неравенство дано для exp(-a) с a = ln σ/ν
  convert h using 2
  rw [neg_div]

/-- **`mu_exact_positive`**: точная ошибка положительна — нулевая ошибка
не требуется, граница не ноль. -/
theorem mu_exact_positive {σ ν : ℝ} (hσ : 1 < σ) (hν : 0 < ν) :
    0 < muCritical σ ν := by
  unfold muCritical
  have hlogσ : 0 < Real.log σ := Real.log_pos hσ
  have ha : 0 < Real.log σ / ν := div_pos hlogσ hν
  have hneg : -(Real.log σ) / ν < 0 := by
    rw [neg_div]
    linarith
  have hexp : Real.exp (-(Real.log σ) / ν) < 1 := by
    rw [Real.exp_lt_one_iff]
    exact hneg
  linarith

end Medium
