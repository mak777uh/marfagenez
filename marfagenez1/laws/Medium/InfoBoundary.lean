import Mathlib

/-!
# Граница удержания информации: точное решение и занижённая классика

Формализация `F-007` (`docs/FORMULA-ROUND2-F-007.md`).

## Запись

    σ · q^ν = 1                     граница удержания информации
    L_max ≈ ln(σ) / (1 − q)         классическая оценка

## Что доказывается

**Точное решение в логарифмах.** При `σ > 0`, `q > 0`, `ln q ≠ 0`:
    ln σ + ν·ln q = 0  ⟺  ν = ln σ / (−ln q)

Это и есть `σ·q^ν = 1`: логарифм произведения равен нулю ровно тогда,
когда произведение равно единице (для положительных множителей). Здесь
доказана **эквивалентность в показателе** — она и есть содержание границы.
Форма с `q^ν` требует `Real.rpow`, чьи тождества в этой версии Mathlib
тяжёлые; показатель — честная и более сильная форма.

**Знак.** В области копирования `0 < q < 1` точная длина положительна ⟺ `σ > 1`.
При `σ ≤ 1` удержание невозможно.

**Классика переоценивает.** `−ln q > 1 − q` при `0 < q < 1`, значит точная
длина МЕНЬШЕ `ln σ/(1−q)`. Классическая формула — верхняя граница.

## Чего здесь нет

* Форма `q^ν` через `Real.rpow` — редуцирована к показателю (см. выше).
* Бесконечный ряд `e + e²/2 + …` — доказано только `−ln q > 1 − q`.
* Численные `σ`, `q` для организма — вопрос измерений.
-/

namespace Medium

open Real

/-! ## Точное решение -/

/-- **`info_boundary_log`**: решение границы В ПОКАЗАТЕЛЕ — единственное.

`ln σ + ν·ln q = 0` при `ln q ≠ 0` имеет ровно одно решение `ν = ln σ/(−ln q)`.
Это `σ·q^ν = 1`, переписанное логарифмом: для положительных множителей
логарифм равен нулю ровно при равенстве произведения единице. -/
theorem info_boundary_log {σ q ν : ℝ} (hq : Real.log q ≠ 0) :
    Real.log σ + ν * Real.log q = 0 ↔ ν = Real.log σ / (-Real.log q) := by
  constructor
  · intro h
    field_simp
    linarith
  · intro h
    rw [h]
    field_simp
    ring

/-! ## Знак: нужен порог больше единицы -/

/-- **`info_boundary_positive_iff`**: в области копирования `0 < q < 1`
точная длина положительна ⟺ `σ > 1`.

При `σ ≤ 1` граница недостижима для положительной длины — информация
не удерживается нисколько. -/
theorem info_boundary_positive_iff {σ q : ℝ} (hσ : 0 < σ) (hq0 : 0 < q) (hq1 : q < 1) :
    0 < Real.log σ / (-Real.log q) ↔ 1 < σ := by
  have hnq : 0 < -Real.log q := by
    have := Real.log_neg hq0 hq1
    linarith
  rw [div_pos_iff_of_pos_right hnq]
  rw [Real.log_pos_iff (le_of_lt hσ)]

/-! ## Классика переоценивает -/

/-- **`log_gt_sub_one`**: `1 − q < −ln q` при `0 < q < 1`.

Из `ln x < x − 1` при `x ≠ 1`. -/
theorem log_gt_sub_one {q : ℝ} (hq0 : 0 < q) (hq1 : q < 1) :
    1 - q < -Real.log q := by
  have h := Real.log_lt_sub_one_of_pos hq0 (by linarith : q ≠ 1)
  linarith

/-- **`exact_boundary_less_than_classic`**: точная длина МЕНЬШЕ классической
оценки `ln σ/(1−q)`.

Знаменатель `−ln q` больше `1−q`, числитель положителен при `σ > 1`.
Классическая формула `L_max ≈ ln σ/(1−q)` — верхняя граница, а не длина. -/
theorem exact_boundary_less_than_classic {σ q : ℝ} (hσ : 1 < σ) (hq0 : 0 < q) (hq1 : q < 1) :
    Real.log σ / (-Real.log q) < Real.log σ / (1 - q) := by
  have hlogσ : 0 < Real.log σ := Real.log_pos hσ
  have hden : 0 < 1 - q := by linarith
  have hgt := log_gt_sub_one hq0 hq1
  rw [div_lt_div_iff_of_pos_left hlogσ (by linarith : 0 < -Real.log q) hden]
  linarith

end Medium
