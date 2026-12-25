import Mathlib

/-!
# Цепь рождения–смерти `F-013`: стационарное распределение и CDF-медиана

Формула `F-013` (`docs/FORMULA-ROUND2-F-013.md`) описывает однородную цепь
размера с шагами `±1`, нижней отражающей стенкой и отношением вероятностей
`ρ = p/q`. Стационарное распределение этой цепи — геометрическое:

    π(n) = (1 − ρ) · ρⁿ,   0 < ρ < 1.

`m` в записи узла — **CDF-медиана**: наименьшее `m`, для которого
`P(X ≤ m) ≥ 1/2`. Для геометрического распределения

    F(m) = Σ_{n=0}^{m} (1 − ρ)ρⁿ = 1 − ρ^(m+1),

поэтому граничное условие медианы `F(m) = 1/2` переписывается как
`ρ^(m+1) = 1/2`, откуда `ρ = 2^(−1/(m+1))` и `p* = ρ/(1+ρ)`.

Здесь доказывается ровно этот алгебраический скелет: нормировка
распределения, неотрицательность, тождество частичной суммы, эквивалентность
CDF-условия медианы степенному условию, разрешимость по `ρ` и переход к `p*`.

## Направление неравенств медианы (проверено, не угадано)

Для медианы `m` нужны **два** условия одновременно:
`P(X < m) ≤ 1/2` и `P(X ≤ m) ≥ 1/2`. В терминах частичных сумм
`Sₖ = Σ_{n<k}(1−ρ)ρⁿ = 1 − ρᵏ` это

    P(X < m)  = Sₘ   = 1 − ρ^m     ≤ 1/2   ⇔   ρ^m ≥ 1/2,
    P(X ≤ m)  = Sₘ₊₁ = 1 − ρ^(m+1) ≥ 1/2   ⇔   ρ^(m+1) ≤ 1/2.

То есть именно `ρ^(m+1) ≤ 1/2 ≤ ρ^m` — верхний индекс снизу, нижний сверху.
Путаница индексов (`m` вместо `m+1` в `P(X ≤ m)`) сдвигает медиану на
единицу, поэтому ниже обе части записаны явно через `geomPartial ρ m`
и `geomCdf ρ m`, а эквивалентность доказана по шагам.

## Что НЕ доказано (честно)

- **Цепь как марковский процесс не формализована.** Утверждение «`π(n) =
  (1−ρ)ρⁿ` есть стационарное распределение цепи с шагами `±1` и отражающей
  стенкой» требует определения цепи, матрицы переходов и проверки
  `π = πP`. Здесь доказано только, что функция `n ↦ (1−ρ)ρⁿ` — распределение
  вероятностей (неотрицательна и нормирована). Это необходимое условие
  стационарности, но не сама стационарность.
- **Медиана НЕ обязана быть единственной — найдено и исправлено.** В первой
  редакции утверждалось, что условия медианы определяют `m` однозначно. Это
  **ложно**: при `ρ = 1/2` оба `m = 0` и `m = 1` дают
  `ρ^(m+1) ≤ 1/2 ≤ ρ^m` с равенствами. Проверка:
  `[k for k in range(12) if 0.5**(k+1) <= 0.5 <= 0.5**k]` → `[0, 1]`.
  Поэтому единственность **не** утверждается; доказывается то, что верно
  (см. `geom_median_width_le_one` и `geom_median_unique_of_strict`):
  строгий вариант `1/2 < ρ^m` даёт единственность, и любые два медианных
  индекса отличаются не более чем на единицу. Это и есть содержательный
  результат вместо переделанной под вывод теоремы.
- **Числа `0.4654 / 0.4843 / 0.4898` не формализованы**: это десятичные
  округления иррациональных `ρ/(1+ρ)` при `ρ = 2^(−1/(m+1))`; в ℝ такие
  равенства ложны, они принадлежат арифметике рациональных приближений.
- **Время релаксации `(√q − √p)^(−2)` не затрагивается**: документ `F-013`
  сам помечает его как невыведенное.
- **Различение CDF- и survival-медианы** (см. `FORMULA-MEDIAN.md`) не
  формализовано: ниже `m` — строго CDF-медиана в смысле двух неравенств выше.

## Что здесь не тавтология

- `geom_partial_sum` требует `geom_sum_eq` (деление на `ρ − 1`) — формула
  частичной суммы не является пересказом гипотез.
- `geom_median_threshold` связывает утверждение о **суммах вероятностей**
  с утверждением о **степенях** `ρ^m`, `ρ^(m+1)`; это разные объекты,
  и эквивалентность требует тождества `Sₖ = 1 − ρᵏ`.
- `geom_median_width_le_one` использует монотонность `k ↦ ρᵏ` и тождество
  `Sₖ = 1 − ρᵏ`: без монотонности оценка ширины не следовала бы ниоткуда.
- `geom_median_rho` решает уравнение относительно `ρ` в обе стороны:
  прямое направление через возведение в степень `m+1` и инъективность
  `x ↦ x^(m+1)` на `[0,∞)` (`pow_left_inj₀`), обратное — через тождество
  `(x^(1/(m+1)))^(m+1) = x` (`Real.rpow_natCast` + `Real.rpow_mul`).
- `p_star_from_rho` — алгебра `q = 1 − p`, `ρ = p/q`; заключение `p = ρ/(1+ρ)`
  получается умножением уравнения на `1 − p`, а не подстановкой определения
  `pStar` в гипотезу. Это видно по тому, что `pStar` в доказательстве
  раскрывается только один раз и только для переписывания цели.

## Единицы

`ρ`, `π`, `p`, `q`, `p*` — безразмерны (`1`); `n`, `m` — номера состояний (`шт`).
-/

namespace Medium

open Finset

/-- Плотность геометрического распределения: `π(n) = (1 − ρ)ρⁿ`. Это
стационарное распределение цепи `F-013` (при условии, что цепь определена;
см. шапку файла о том, что здесь доказана только нормировка). -/
noncomputable def geomPmf (ρ : ℝ) (n : ℕ) : ℝ := (1 - ρ) * ρ ^ n

/-- Частичная сумма `Σ_{k<n} π(k)`; для `m` она равна `P(X < m)`,
для `m+1` — `P(X ≤ m)`. -/
noncomputable def geomPartial (ρ : ℝ) (n : ℕ) : ℝ := ∑ k ∈ range n, geomPmf ρ k

/-- CDF геометрического распределения: `F(m) = Σ_{n≤m} π(n) = P(X ≤ m)`. -/
noncomputable def geomCdf (ρ : ℝ) (m : ℕ) : ℝ := geomPartial ρ (m + 1)

/-- «Честная вероятность» роста: `p* = ρ/(1+ρ)`. Формула `F-013`, §2.2. -/
noncomputable def pStar (ρ : ℝ) : ℝ := ρ / (1 + ρ)

/-! ## §1. Нормировка -/

/-- **`geom_dist_sums_to_one`** — сумма `Σ' π(n)` равна `1` при `0 < ρ < 1`:
геометрическое распределение нормировано. Использует
`tsum_geometric_of_lt_one` и `tsum_mul_left`. -/
theorem geom_dist_sums_to_one {ρ : ℝ} (h0 : 0 < ρ) (h1 : ρ < 1) :
    ∑' n : ℕ, geomPmf ρ n = 1 := by
  have hρ0 : 0 ≤ ρ := le_of_lt h0
  have hne : (1 : ℝ) - ρ ≠ 0 := by linarith
  have hsum : ∑' n : ℕ, ρ ^ n = (1 - ρ)⁻¹ := tsum_geometric_of_lt_one hρ0 h1
  have hmul : (∑' n : ℕ, geomPmf ρ n) = (1 - ρ) * ∑' n : ℕ, ρ ^ n := by
    simp only [geomPmf]
    rw [tsum_mul_left]
  rw [hmul, hsum, mul_inv_cancel₀ hne]

/-- **`geom_dist_nonneg`** — `π(n) ≥ 0` при `0 < ρ < 1`: плотность
неотрицательна. Следует из `pow_nonneg` и `0 < 1 − ρ`. -/
theorem geom_dist_nonneg {ρ : ℝ} (h0 : 0 < ρ) (h1 : ρ < 1) :
    ∀ n : ℕ, 0 ≤ geomPmf ρ n := by
  intro n
  have hρ0 : 0 ≤ ρ := le_of_lt h0
  exact mul_nonneg (by linarith) (pow_nonneg hρ0 n)

/-! ## §2. Частичная сумма и медиана -/

/-- **`geom_partial_sum`** — `Σ_{n<k}(1 − ρ)ρⁿ = 1 − ρᵏ`. Это тождество
`F-013` §2.2 `F(m) = 1 − ρ^(m+1)` в общей форме; доказывается через
`geom_sum_eq`. -/
theorem geom_partial_sum {ρ : ℝ} (hρne : ρ ≠ 1) (k : ℕ) :
    geomPartial ρ k = 1 - ρ ^ k := by
  have h := geom_sum_eq hρne k
  have hmul : geomPartial ρ k = (1 - ρ) * ∑ i ∈ range k, ρ ^ i := by
    simp only [geomPartial, geomPmf, mul_sum]
  rw [hmul, h]
  have hden : ρ - 1 ≠ 0 := sub_ne_zero.mpr hρne
  rw [mul_div, div_eq_iff hden]
  ring

/-- `P(X ≤ m) = 1 − ρ^(m+1)` — CDF-форма тождества §2.2. -/
theorem geom_cdf_eq {ρ : ℝ} (hρne : ρ ≠ 1) (m : ℕ) :
    geomCdf ρ m = 1 - ρ ^ (m + 1) := geom_partial_sum hρne (m + 1)

/-- **`geom_median_threshold`** — эквивалентность CDF-условия медианы
степенному условию:

    (P(X < m) ≤ 1/2 ∧ P(X ≤ m) ≥ 1/2)  ⇔  (ρ^(m+1) ≤ 1/2 ∧ 1/2 ≤ ρ^m).

Направление проверено по определению: `P(X ≤ m)` — это сумма до индекса
`m+1` включительно, поэтому нижняя граница берётся по степени `m+1`,
а верхняя — по `m`. Перестановка индексов сдвинула бы медиану на единицу. -/
theorem geom_median_threshold {ρ : ℝ} (hρne : ρ ≠ 1) (m : ℕ) :
    (geomPartial ρ m ≤ 1 / 2 ∧ 1 / 2 ≤ geomCdf ρ m) ↔
      ρ ^ (m + 1) ≤ 1 / 2 ∧ 1 / 2 ≤ ρ ^ m := by
  rw [geom_cdf_eq hρne m, geom_partial_sum hρne m]
  constructor
  · rintro ⟨hlt, hle⟩
    exact ⟨by linarith, by linarith⟩
  · rintro ⟨hlt, hle⟩
    exact ⟨by linarith, by linarith⟩

/-- **`geom_median_sufficient`** — достаточное условие медианы: если
`ρ^(m+1) ≤ 1/2 ≤ ρ^m`, то `m` является CDF-медианой. Отдельная теорема
(а не только `↔`), чтобы ею можно было пользоваться одним шагом. -/
theorem geom_median_sufficient {ρ : ℝ} (hρne : ρ ≠ 1) {m : ℕ}
    (hlt : ρ ^ (m + 1) ≤ 1 / 2) (hle : 1 / 2 ≤ ρ ^ m) :
    geomPartial ρ m ≤ 1 / 2 ∧ 1 / 2 ≤ geomCdf ρ m :=
  (geom_median_threshold hρne m).mpr ⟨hlt, hle⟩

/-- **`pow_strict_anti`** — при `0 < ρ < 1` функция `k ↦ ρᵏ` строго убывает.
Черновик `geom_median_width_le_one` нуждался в строгой монотонности, а
`pow_le_pow_of_le_one` даёт только нестрогую; здесь строгость извлекается из
неё: если бы `ρ^b = ρ^a` при `a < b`, то `ρ^(b−a) = 1`, что невозможно при
`ρ < 1` (`pow_lt_one₀`). -/
theorem pow_strict_anti {ρ : ℝ} (h0 : 0 < ρ) (h1 : ρ < 1) {a b : ℕ} (hab : a < b) :
    ρ ^ b < ρ ^ a := by
  have hle : ρ ^ b ≤ ρ ^ a := pow_le_pow_of_le_one (le_of_lt h0) (le_of_lt h1) (le_of_lt hab)
  rcases lt_or_eq_of_le hle with h | h
  · exact h
  · exfalso
    have hdec : ρ ^ b = ρ ^ a * ρ ^ (b - a) := by
      rw [← pow_add]; congr 1; omega
    have hpos : 0 < ρ ^ a := by positivity
    have hne : b - a ≠ 0 := by omega
    have hlt : ρ ^ (b - a) < 1 := pow_lt_one₀ (le_of_lt h0) h1 hne
    have hlt2 : ρ ^ a * ρ ^ (b - a) < ρ ^ a := by nlinarith [hlt, hpos]
    linarith [hdec, hlt2, h]

/-- **`geom_median_unique_of_strict`** — при **строгом** условии
`1/2 < ρ^m` медианный индекс единствен. Это верное ядро утверждения о
единственности: при `ρ = 1/2` равенства `ρ^(m+1) = 1/2 = ρ^m` дают два
медианных индекса (`m = 0` и `m = 1`), и без строгости единственности нет.
Доказательство: для `m < n` из `0 < ρ < 1` и `m + 1 ≤ n` следует
`ρ^n ≤ ρ^(m+1)`, то есть `ρ^n ≤ 1/2`, что противоречит `1/2 < ρ^n`. -/
theorem geom_median_unique_of_strict {ρ : ℝ} (h0 : 0 < ρ) (h1 : ρ < 1) :
    ∀ m n : ℕ, ρ ^ (m + 1) ≤ 1 / 2 → 1 / 2 < ρ ^ m →
      ρ ^ (n + 1) ≤ 1 / 2 → 1 / 2 < ρ ^ n → m = n := by
  intro m n hm1 hm2 hn1 hn2
  by_contra hne
  rcases lt_or_gt_of_ne hne with hlt | hlt
  · have hle : ρ ^ n ≤ ρ ^ (m + 1) :=
      pow_le_pow_of_le_one (le_of_lt h0) (le_of_lt h1) (by omega)
    have hchain : ρ ^ n ≤ 1 / 2 := le_trans hle hm1
    exact absurd hchain (not_le.mpr hn2)
  · have hle : ρ ^ m ≤ ρ ^ (n + 1) :=
      pow_le_pow_of_le_one (le_of_lt h0) (le_of_lt h1) (by omega)
    have hchain : ρ ^ m ≤ 1 / 2 := le_trans hle hn1
    exact absurd hchain (not_le.mpr hm2)

/-- **`geom_median_width_le_one`** — любые два медианных индекса отличаются
не более чем на единицу: `m ≤ n + 1`. Это замена ложной единственности —
при `ρ = 1/2` ровно это и происходит (`m = 0`, `n = 1`, разность 1).
Доказательство: если `n + 1 < m`, то по строгой монотонности
`ρ^m < ρ^(n+1) ≤ 1/2`, что противоречит `1/2 ≤ ρ^m`. Строгая монотонность
(`pow_strict_anti`) здесь необходима: с нестрогой оценкой условия
совместимы при равенстве, и противоречия не было бы. -/
theorem geom_median_width_le_one {ρ : ℝ} (h0 : 0 < ρ) (h1 : ρ < 1) :
    ∀ m n : ℕ, ρ ^ (m + 1) ≤ 1 / 2 → 1 / 2 ≤ ρ ^ m →
      ρ ^ (n + 1) ≤ 1 / 2 → 1 / 2 ≤ ρ ^ n → m ≤ n + 1 := by
  intro m n hm1 hm2 hn1 hn2
  by_contra hcon
  simp only [not_le] at hcon
  have hlt : ρ ^ m < ρ ^ (n + 1) := pow_strict_anti h0 h1 hcon
  have hfin : ρ ^ m < 1 / 2 := lt_of_lt_of_le hlt hn1
  linarith [hfin, hm2]

/-- **`geom_median_from_rho_boundary`** — из условия `ρ^(m+1) = 1/2`
(`ρ = 2^(−1/(m+1))`) следует, что `m` — CDF-медиана. Сборка §2 и §3:
при `0 < ρ < 1` имеем `ρ^m ≥ ρ^(m+1)`, откуда `1/2 ≤ ρ^m`; вместе с
равенством `ρ^(m+1) = 1/2` это в точности условия медианы. -/
theorem geom_median_from_rho_boundary {ρ : ℝ} (h0 : 0 < ρ) (h1 : ρ < 1) {m : ℕ}
    (hb : ρ ^ (m + 1) = 1 / 2) :
    geomPartial ρ m ≤ 1 / 2 ∧ 1 / 2 ≤ geomCdf ρ m := by
  have hρne : ρ ≠ 1 := ne_of_lt h1
  have hge : 1 / 2 ≤ ρ ^ m := by
    have hle : ρ ^ (m + 1) ≤ ρ ^ m :=
      pow_le_pow_of_le_one (le_of_lt h0) (le_of_lt h1) (show m ≤ m + 1 by omega)
    linarith [hb]
  exact geom_median_sufficient hρne (le_of_eq hb) hge

/-! ## §3. Разрешение по `ρ` -/

/-- Вспомогательное тождество: `(x^(1/(m+1)))^(m+1) = x` для `x ≥ 0`.
Доказывается через `Real.rpow_natCast` и `Real.rpow_mul`. -/
theorem rpow_inv_pow (x : ℝ) (hx : 0 ≤ x) (m : ℕ) :
    (x ^ (1 / ((m : ℝ) + 1))) ^ (m + 1) = x := by
  rw [← Real.rpow_natCast (x ^ (1 / ((m : ℝ) + 1))) (m + 1)]
  rw [← Real.rpow_mul hx]
  push_cast
  have hz : (1 / ((m : ℝ) + 1)) * ((m : ℝ) + 1) = 1 := by field_simp
  rw [hz, Real.rpow_one]

/-- **`geom_median_rho`** — условие `ρ^(m+1) = 1/2` эквивалентно
`ρ = (1/2 : ℝ) ^ (1/(m+1))`. Доказано в **обе** стороны:
- прямое: возводим обе части в степень `m+1` и пользуемся инъективностью
  `x ↦ x^(m+1)` на `[0,∞)` (`pow_left_inj₀`);
- обратное: подставляем и применяем `rpow_inv_pow`.

Обе стороны нужны: одна только прямая дала бы решение, без гарантии, что
формула действительно даёт корень. -/
theorem geom_median_rho {ρ : ℝ} (h0 : 0 < ρ) (_h1 : ρ < 1) (m : ℕ) :
    ρ ^ (m + 1) = 1 / 2 ↔ ρ = (1 / 2 : ℝ) ^ (1 / ((m : ℝ) + 1)) := by
  have hbase : (0 : ℝ) ≤ 1 / 2 := by norm_num
  have hne : (m + 1) ≠ 0 := by omega
  constructor
  · intro h
    set y : ℝ := (1 / 2 : ℝ) ^ (1 / ((m : ℝ) + 1)) with hy
    have hy0 : 0 ≤ y := by rw [hy]; positivity
    have hrhs : y ^ (m + 1) = 1 / 2 := by rw [hy]; exact rpow_inv_pow _ hbase m
    have key : ρ ^ (m + 1) = y ^ (m + 1) := by rw [h, hrhs]
    have hres : ρ = y := (pow_left_inj₀ (le_of_lt h0) hy0 hne).mp key
    rw [hres, hy]
  · intro h
    rw [h]
    exact rpow_inv_pow _ hbase m

/-- **`geom_median_rho_pos`** — найденное `ρ = 2^(−1/(m+1))` лежит в `(0,1)`.
Это нужно, чтобы формула медианы давала параметр, при котором распределение
определено: `(1/2)^t ∈ (0,1)` при `t > 0`. -/
theorem geom_median_rho_pos (m : ℕ) :
    0 < (1 / 2 : ℝ) ^ (1 / ((m : ℝ) + 1)) ∧
      (1 / 2 : ℝ) ^ (1 / ((m : ℝ) + 1)) < 1 := by
  have hy : 0 < 1 / ((m : ℝ) + 1) := by positivity
  exact ⟨Real.rpow_pos_of_pos (by norm_num) _,
    Real.rpow_lt_one (by norm_num) (by norm_num) hy⟩

/-- **`geom_median_rho_boundary`** — граничное значение `ρ*` даёт ровно
равенство в условии медианы: `(ρ*)^(m+1) = 1/2`. Это сшивка предыдущих двух
теорем: `ρ*` допустима и действительно является корнем условия (например,
при `m = 4` получаем `ρ* = 2^(−1/5) ≈ 0.87055`). -/
theorem geom_median_rho_boundary (m : ℕ) :
    ((1 / 2 : ℝ) ^ (1 / ((m : ℝ) + 1))) ^ (m + 1) = 1 / 2 :=
  rpow_inv_pow _ (by norm_num) m

/-! ## §4. «Честная вероятность» `p*` -/

/-- **`p_star_from_rho`** — если `q ≠ 0`, `q = 1 − p` и `ρ = p/q`, то
`p = ρ/(1+ρ)`. Это `F-013` §2.2: `p*` выражается через `ρ`. Заключение
получается умножением уравнения `ρ = p/(1−p)` на `1 − p`, а не подстановкой
определения `pStar` в гипотезу. -/
theorem p_star_from_rho {p q ρ : ℝ} (hq0 : q ≠ 0) (hq : q = 1 - p) (hh : ρ = p / q) :
    p = pStar ρ := by
  have hp : p = ρ * q := by
    rw [hh, div_mul_cancel₀ p hq0]
  -- q = 1 − p и p = ρ·q дают q + qρ = 1
  have hqeq : q * (1 + ρ) = 1 := by
    have : q + q * ρ = 1 := by nlinarith [hp, hq]
    linarith [this]
  have h1ρ : 1 + ρ ≠ 0 := by
    intro h0c
    have : q * (1 + ρ) = 0 := by rw [h0c]; ring
    linarith [hqeq, this]
  simp only [pStar]
  rw [eq_div_iff h1ρ]
  calc p * (1 + ρ) = (ρ * q) * (1 + ρ) := by rw [hp]
    _ = ρ * (q * (1 + ρ)) := by ring
    _ = ρ * 1 := by rw [hqeq]
    _ = ρ := by ring

/-- **`p_star_eq_rho_div`** — эквивалентная запись `p* = ρ/(1+ρ)` через
уравнение `p*(1+ρ) = ρ`: характеристика `pStar` без деления. -/
theorem p_star_eq_rho_div {ρ : ℝ} (hρ : 0 < ρ) :
    pStar ρ * (1 + ρ) = ρ := by
  have h1ρ : (1 : ℝ) + ρ ≠ 0 := by linarith
  simp only [pStar]
  rw [div_mul_cancel₀]
  exact h1ρ

/-- **`p_star_mono`** — `p*(ρ)` возрастает по `ρ`. Это оправдывает чтение
таблицы `F-013`: бо́льшему `m` соответствует большее `ρ = 2^(−1/(m+1))`,
а значит и большее `p*`. Без монотонности сравнивать `0.4654 / 0.4843 / 0.4898`
как «увеличение с ростом `m`» было бы перестановкой, а не следствием. -/
theorem p_star_mono {ρ₁ ρ₂ : ℝ} (h0 : 0 ≤ ρ₁) (h : ρ₁ < ρ₂) :
    pStar ρ₁ < pStar ρ₂ := by
  have h1 : (0 : ℝ) < 1 + ρ₁ := by linarith
  have h2 : (0 : ℝ) < 1 + ρ₂ := by linarith
  simp only [pStar]
  rw [div_lt_div_iff₀ h1 h2]
  nlinarith

/-- **`p_star_lt_half`** — при `0 < ρ < 1` имеем `p* < 1/2`: стационарная
цепь с `ρ = p/q < 1` всегда имеет вероятность роста меньше половины.
Арифметика записи узла этому соответствует: `0.4654, 0.4843, 0.4898 < 0.5`. -/
theorem p_star_lt_half {ρ : ℝ} (h0 : 0 < ρ) (h1 : ρ < 1) : pStar ρ < 1 / 2 := by
  have h1ρ : (0 : ℝ) < 1 + ρ := by linarith
  simp only [pStar]
  rw [div_lt_div_iff₀ h1ρ (by norm_num : (0 : ℝ) < 2)]
  linarith

/-- **`p_star_pos`** — `p*(ρ) > 0` при `ρ > 0`: оценка `p*` положительна. -/
theorem p_star_pos {ρ : ℝ} (hρ : 0 < ρ) : 0 < pStar ρ := by
  have h1ρ : (0 : ℝ) < 1 + ρ := by linarith
  simp only [pStar]
  positivity

end Medium
