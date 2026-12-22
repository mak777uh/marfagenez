import Mathlib

/-!
# Порог восстановления машинерии: замкнутая форма и её условие

Формальная сторона `FINDING-2121` и клейма `C-024`. В Rust-мире способность чинить
растёт как `cap_build * (1 - r) * surplus * r` у каждого узла ремонта и изнашивается
как `cap_wear * decay * S` на одном худшем узле. Баланс по узлам даёт

  `K < r * (1 - r)`,   `K = cap_wear * decay * S / (узлов * cap_build * surplus)`,

и критическое значение есть нижний корень `(1 - sqrt (1 - 4K)) / 2`.

Здесь доказано ровно это и ничего больше:

* `grow_exceeds_harm_iff` — избыток положителен тогда и только тогда, когда `K`
  меньше произведения `r * (1 - r)`; это тождество, а не приближение;
* `restoration_threshold_is_root` — объявленное `r_crit` обнуляет избыток;
* `threshold_mem_unit` — при `0 ≤ K ≤ 1/4` порог лежит в `[0, 1/2]`.

Чего здесь НЕТ: ни одна теорема не отождествляет арифметику `ℝ` с `f64` Rust, и
ни одна не утверждает, что дискретный шаг не умирает ниже порога — наоборот,
`FINDING-2122` показывает, что обрезка на нуле даёт второй, более низкий порог.
-/

namespace Medium.Machinery

/-- Рост превышает износ тогда и только тогда, когда `K < r * (1 - r)`.

Это тождество: правая часть есть `1/4 - (r - 1/2)^2`, поэтому неравенство
равносильно `(r - 1/2)^2 < 1/4 - K` без всяких предположений о знаках. -/
theorem grow_exceeds_harm_iff (K r : ℝ) :
    K < r * (1 - r) ↔ (r - 1 / 2) ^ 2 < 1 / 4 - K := by
  constructor <;> intro h <;> nlinarith

/-- Нижний корень `(1 - sqrt (1 - 4K)) / 2` обнуляет избыток: `r_crit * (1 - r_crit) = K`. -/
theorem restoration_threshold_is_root (K : ℝ) (hK : K ≤ 1 / 4) :
    ((1 - Real.sqrt (1 - 4 * K)) / 2) * (1 - (1 - Real.sqrt (1 - 4 * K)) / 2) = K := by
  set s := Real.sqrt (1 - 4 * K) with hs
  have h1 : (0 : ℝ) ≤ 1 - 4 * K := by linarith
  have h2 : s ^ 2 = 1 - 4 * K := by
    rw [hs]
    exact Real.sq_sqrt h1
  have h3 : ((1 - s) / 2) * (1 - (1 - s) / 2) = (1 - s ^ 2) / 4 := by ring
  rw [h3, h2]
  ring

/-- При `0 ≤ K ≤ 1/4` порог лежит в `[0, 1/2]`: восстановление начинается внутри единичного
отрезка, а не за его границей. -/
theorem threshold_mem_unit (K : ℝ) (hK0 : 0 ≤ K) (hK4 : K ≤ 1 / 4) :
    0 ≤ (1 - Real.sqrt (1 - 4 * K)) / 2 ∧ (1 - Real.sqrt (1 - 4 * K)) / 2 ≤ 1 / 2 := by
  have h1 : (0 : ℝ) ≤ 1 - 4 * K := by linarith
  have h2 : Real.sqrt (1 - 4 * K) ≤ 1 := by
    calc Real.sqrt (1 - 4 * K) ≤ Real.sqrt 1 := by
          apply Real.sqrt_le_sqrt
          linarith
      _ = 1 := Real.sqrt_one
  have h3 : (0 : ℝ) ≤ Real.sqrt (1 - 4 * K) := Real.sqrt_nonneg _
  constructor <;> linarith

end Medium.Machinery
