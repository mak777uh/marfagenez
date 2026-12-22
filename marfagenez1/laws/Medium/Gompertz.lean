import Mathlib

/-!
# Гомпертц и Макегам: время удвоения опасности и постоянная разность

Формализация `F-020` (`docs/FORMULA-ROUND2-F-020.md`).

## Запись

    Гомпертц:  μ(x) = R · e^(αx)        удвоение примерно каждые 8 лет
    Макегам:   μ(x) = μ₀ + R · e^(αx)   начальная + возрастная компонента
    Плато:     при исчерпании избыточности μ выходит на уровень архитектуры

## Что доказывается

**Время удвоения опасности.** `μ_G(x+t)/μ_G(x) = e^(αt)`, требование
удвоения даёт `e^(αt) = 2`, откуда `t_d = ln 2/α`.

**`t_d` НЕ зависит от `R`.** Это время удвоения ОПАСНОСТИ, а не средней
жизни и не времени удвоения популяции — и не масштаба смертности.

**Макегам: разность постоянна.** `μ_M − μ_G = μ₀` при общих `R`, `α`.

**Макегам растит относительную опасность медленнее.** При `μ₀ > 0`
отношение `μ_M(x+t)/μ_M(x)` меньше, чем у Гомпертца: постоянная компонента
размывает удвоение.

## Чего здесь нет

* Плато — задано архитектурой, не следствие уравнений (документ сам так говорит).
* Гомпертц как модель смертности — здесь только алгебра.
-/

namespace Medium

open Real

/-! ## Определения -/

/-- **Гомпертц**: опасность смертности экспоненциально растёт с возрастом. -/
noncomputable def gompertz (R α x : ℝ) : ℝ := R * Real.exp (α * x)

/-- **Макегам**: постоянная компонента плюс гомпертцовская. -/
noncomputable def makeham (μ₀ R α x : ℝ) : ℝ := μ₀ + R * Real.exp (α * x)

/-! ## Время удвоения -/

/-- **`gompertz_ratio`**: отношение опасностей через `t` не зависит от `R`.

    μ_G(x+t)/μ_G(x) = e^(αt)

Масштаб `R` сокращается: он задаёт УРОВЕНЬ, но не СКОРОСТЬ роста. -/
theorem gompertz_ratio {R α x t : ℝ} (hR : R ≠ 0) (he : 0 < Real.exp (α * x)) :
    gompertz R α (x + t) / gompertz R α x = Real.exp (α * t) := by
  unfold gompertz
  rw [mul_add, Real.exp_add]
  field_simp

/-- **`doubling_time`**: `t_d = ln 2/α` даёт РОВНО удвоение опасности.

    μ_G(x + ln2/α) = 2 · μ_G(x) -/
theorem doubling_time {R α x : ℝ} (hα : α ≠ 0) :
    gompertz R α (x + Real.log 2 / α) = 2 * gompertz R α x := by
  unfold gompertz
  rw [mul_add]
  have harg : α * (Real.log 2 / α) = Real.log 2 := by
    field_simp
  rw [harg, Real.exp_add, Real.exp_log (by norm_num : (0 : ℝ) < 2)]
  ring

/-- **`doubling_time_independent_of_R`**: `t_d` не зависит от масштаба `R`.

Для любых двух масштабов время удвоения одно и то же — оно определяется
только `α`. -/
theorem doubling_time_independent_of_R {α x : ℝ} (hα : α ≠ 0) (R₁ R₂ : ℝ) :
    gompertz R₁ α (x + Real.log 2 / α) = 2 * gompertz R₁ α x ∧
    gompertz R₂ α (x + Real.log 2 / α) = 2 * gompertz R₂ α x :=
  ⟨doubling_time hα, doubling_time hα⟩

/-- **`alpha_for_eight_years`**: «удвоение каждые 8 лет» означает `α = ln2/8`.

НЕ свободный параметр: подстановка `t_d = 8` в `t_d = ln2/α` однозначно
задаёт `α`. -/
theorem alpha_for_eight_years :
    Real.log 2 / (Real.log 2 / 8) = 8 := by
  have h : Real.log 2 ≠ 0 := by
    have := Real.log_pos (by norm_num : (1 : ℝ) < 2)
    linarith
  field_simp

/-! ## Макегам -/

/-- **`makeham_minus_gompertz`**: `μ_M(x) − μ_G(x) = μ₀` при общих `R`, `α`.

Константа НЕ возрастная: сдвигает всю кривую вверх, не меняя наклона. -/
theorem makeham_minus_gompertz (μ₀ R α x : ℝ) :
    makeham μ₀ R α x - gompertz R α x = μ₀ := by
  unfold makeham gompertz
  ring

/-- **`makeham_doubling_slower`**: у Макегама отношение опасностей через
интервал МЕНЬШЕ, чем у Гомпертца при `μ₀ > 0`.

    (μ₀ + R e^{α(x+t)}) / (μ₀ + R e^{αx}) < e^{αt}

Содержательное различие: постоянная компонента **размывает** удвоение.
Опасность растёт так же по абсолютной величине, но относительный рост
слабее. -/
theorem makeham_doubling_slower {μ₀ R α x t : ℝ} (hμ₀ : 0 < μ₀) (hR : 0 < R)
    (he : 0 < Real.exp (α * x)) (het : 1 < Real.exp (α * t)) :
    makeham μ₀ R α (x + t) / makeham μ₀ R α x < Real.exp (α * t) := by
  unfold makeham
  rw [mul_add, Real.exp_add]
  set ex := Real.exp (α * x)
  set et := Real.exp (α * t)
  have hden : 0 < μ₀ + R * ex := by positivity
  -- (μ₀ + R ex et) / (μ₀ + R ex) < et  <=>  μ₀ + R ex et < et(μ₀ + R ex)
  rw [div_lt_iff₀ hden]
  nlinarith [mul_pos hμ₀ (sub_pos.mpr het), mul_pos hR he, he, het]

end Medium
