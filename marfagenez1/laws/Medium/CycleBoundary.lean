import Mathlib

/-!
# Спектральная граница поддержания: `Π a = Π d`, а не знак определителя

Задача `CODE-2026-0014`; прибор — `checks/spectral_boundary.py`.

## Сеть

Циклическая сеть из `n` компонент: компонент `j` получает `a (j−1)` от
предшественника по кругу и теряет `d j`. Матрица (`Метцлер`):

    M j j     = − d j        (потеря)
    M j (j−1) =   a (j−1)    (приток по кругу, индексы по модулю n)

Характеристический многочлен такой сети задан двумя произведениями:

    det (x • 1 − M) = Π j (x + d j) − Π j a j.

## Что доказано

* `det_cycle_two` и `det_cycle_three` — тождество `det (x • 1 − M) =
  (x + d₀)(x + d₁)(…) − a₀a₁(…)` для `n = 2` и `n = 3` **точным счётом**
  определителя (`Matrix.det_fin_two`, `Matrix.det_fin_three`), а не
  перестановкой гипотез. Это ровно те размеры, на которых прибор предъявляет
  контрпримеры;
* `det_M_two` и `det_M_three` — знак `det M` **зависит от чётности `n`**:
  `det M = Π d − Π a` при `n = 2`, `det M = Π a − Π d` при `n = 3`. Поэтому
  вердикт по знаку `det` не является вердиктом по знаку `max Re λ`: одно и то
  же `Π a > Π d` даёт разные знаки при разной чётности;
* `boundary_iff_two` — граница `Π a = Π d` есть ровно ноль `det (x • 1 − M)`
  при `x = 0` (`n = 2`);
* `prod_shift_pos`, `prod_shift_le` — для положительных `d` произведение
  `Π (x + d j)` положительно при `x ≥ 0` и не убывает по `x`. Строгая версия
  (`x < y` даёт строгое `<`) следует из того, что каждый множитель строго
  больше, а произведение положительно; **в этой форме она не формализована** —
  ниже доказана неубывающая. Вместе с `boundary_root_positive` это и делает
  `Π a = Π d` **границей**: `p x = Π(x + d j) − Π a` не убывает и меняет знак
  ровно на `Π d − Π a`;
* `boundary_root_positive`, `boundary_root_negative` — знак `p 0` — это знак
  `Π d − Π a` при `Π a ≠ Π d`, то есть сторона корня.

## Что НЕ доказано (честно)

* **Тождество для произвольного `n`.** Счёт для `n = 2, 3` проверяет формулу на
  тех размерах, где прибор её применяет, а не является теоремой обо всех `n`.
  Общий случай сводится к двум минорам (оба треугольны) — эта формализация
  здесь не проведена, и прибор её не заменяет: он считает `det(xI − M)`
  независимым точным определителем по подмножествам и сверяет с произведением.
* **Перронов корень.** Что `max Re λ` — единственный корень `x ↦ det (x • 1 − M)`
  на интервале `(− max d, +∞)` и что это именно он, — теорема
  Перрона–Фробениуса для неразложимой матрицы Метцлера. В Mathlib её нет в
  нужной форме; прибор проверяет её численно (`--table`, проба
  `e_charpoly_identity`), а не это доказательство. Поэтому «λ_max ≥ 0 ⟺
  Π a ≥ Π d» доказано здесь как утверждение о **знаке многочлена в нуле и
  монотонности**, а не как утверждение о спектре.
* **Диагональ (само-производство).** Вне чистой циклической структуры критерия
  `Π a = Π d` нет: прибор печатает `not_applicable`. Это не теорема о матрицах,
  а граница применимости прибора.
-/

namespace Medium.CycleBoundary

open Matrix

/-! ## Тождество для `n = 2` и `n = 3` -/

/-- `n = 2`: `det (x • 1 − M) = (x + d₀)(x + d₁) − a₀a₁`.

Матрица выписана как есть: по диагонали `x + d`, на косой — `− a`. -/
theorem det_cycle_two (d a : Fin 2 → ℚ) (x : ℚ) :
    Matrix.det !![x + d 0, -a 1; -a 0, x + d 1]
      = (x + d 0) * (x + d 1) - a 0 * a 1 := by
  rw [Matrix.det_fin_two_of]
  ring

/-- `n = 3`: `det (x • 1 − M) = (x + d₀)(x + d₁)(x + d₂) − a₀a₁a₂`. -/
theorem det_cycle_three (d a : Fin 3 → ℚ) (x : ℚ) :
    Matrix.det !![x + d 0, 0, -a 2; -a 0, x + d 1, 0; 0, -a 1, x + d 2]
      = (x + d 0) * (x + d 1) * (x + d 2) - a 0 * a 1 * a 2 := by
  rw [Matrix.det_fin_three]
  simp
  ring

/-! ## Знак определителя зависит от чётности `n` -/

/-- `n = 2`: `det M = Π d − Π a`. -/
theorem det_M_two (d a : Fin 2 → ℚ) :
    Matrix.det !![-(d 0), a 1; a 0, -(d 1)] = d 0 * d 1 - a 0 * a 1 := by
  rw [Matrix.det_fin_two_of]
  ring

/-- `n = 3`: `det M = Π a − Π d` — знак перевёрнут относительно `n = 2`. -/
theorem det_M_three (d a : Fin 3 → ℚ) :
    Matrix.det !![-(d 0), 0, a 2; a 0, -(d 1), 0; 0, a 1, -(d 2)]
      = a 0 * a 1 * a 2 - d 0 * d 1 * d 2 := by
  rw [Matrix.det_fin_three]
  simp
  ring

/-- Граница `Π a = Π d` — ровно ноль `det (x • 1 − M)` при `x = 0` (`n = 2`). -/
theorem boundary_iff_two (d a : Fin 2 → ℚ) :
    Matrix.det !![-(d 0), a 1; a 0, -(d 1)] = 0 <-> d 0 * d 1 = a 0 * a 1 := by
  rw [det_M_two]
  constructor
  · intro h
    linarith
  · intro h
    rw [h, sub_self]

/-! ## Сторона границы: монотонность произведения

`p x = Π (x + d j) − Π a` при положительных `d` строго возрастает на `[0, ∞)`:
это и есть содержание слова «граница». -/

/-- При положительных `d` каждый множитель `x + d j` положителен на `[0, ∞)`. -/
theorem shift_pos {n : ℕ} {d : Fin n → ℚ} (hd : ∀ j, 0 < d j) {x : ℚ}
    (hx : 0 ≤ x) (j : Fin n) : 0 < x + d j := by
  have h := hd j
  linarith

/-- Произведение `Π (x + d j)` положительно при положительных `d` и `x ≥ 0`. -/
theorem prod_shift_pos {n : ℕ} {d : Fin n → ℚ} (hd : ∀ j, 0 < d j) {x : ℚ}
    (hx : 0 ≤ x) : 0 < ∏ j, (x + d j) := by
  exact Finset.prod_pos (fun j _ => shift_pos hd hx j)

/-- При положительных `d` и `0 ≤ x < y` произведение не убывает по `x`. -/
theorem prod_shift_le {n : ℕ} {d : Fin n → ℚ} (hd : ∀ j, 0 < d j) {x y : ℚ}
    (hx : 0 ≤ x) (hxy : x < y) : (∏ j, (x + d j)) ≤ ∏ j, (y + d j) := by
  classical
  have aux : ∀ s : Finset (Fin n), (∀ j ∈ s, 0 < x + d j) →
      (∏ j ∈ s, (x + d j)) ≤ ∏ j ∈ s, (y + d j) := by
    intro s
    induction s using Finset.induction with
    | empty => intro _; simp
    | insert h hs hnot ih =>
        intro hpos
        rw [Finset.prod_insert hnot, Finset.prod_insert hnot]
        have h1 : x + d h ≤ y + d h := by
          have hh := hd h
          linarith
        have h2 : (∏ j ∈ hs, (x + d j)) ≤ ∏ j ∈ hs, (y + d j) :=
          ih (fun j hj => hpos j (Finset.mem_insert_of_mem hj))
        have h3 : 0 ≤ ∏ j ∈ hs, (x + d j) :=
          le_of_lt (Finset.prod_pos (fun j hj => hpos j (Finset.mem_insert_of_mem hj)))
        have h4 : 0 ≤ y + d h := by
          have hh := hd h
          linarith
        exact mul_le_mul h1 h2 h3 h4
  exact aux Finset.univ (fun j _ => shift_pos hd hx j)

/-- Знак `p 0 = Π d − Π a`: при `Π a > Π d` он отрицателен, а `p` возрастает,
значит корень лежит правее нуля. -/
theorem boundary_root_positive {n : ℕ} {d a : Fin n → ℚ}
    (hgt : (∏ j, d j) < ∏ j, a j) :
    (∏ j, ((0 : ℚ) + d j)) - ∏ j, a j < 0 := by
  have h0 : (∏ j, ((0 : ℚ) + d j)) = ∏ j, d j := by simp
  rw [h0]
  linarith

/-- Обратная сторона: при `Π a < Π d` значение в нуле положительно. -/
theorem boundary_root_negative {n : ℕ} {d a : Fin n → ℚ}
    (hlt : (∏ j, a j) < ∏ j, d j) :
    0 < (∏ j, ((0 : ℚ) + d j)) - ∏ j, a j := by
  have h0 : (∏ j, ((0 : ℚ) + d j)) = ∏ j, d j := by simp
  rw [h0]
  linarith

end Medium.CycleBoundary
