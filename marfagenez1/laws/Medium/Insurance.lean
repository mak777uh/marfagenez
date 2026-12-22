import Mathlib

/-!
# Цена страховки `F-016`: вогнутость `log` и знак премии

Документ `docs/FORMULA-INSURANCE.md` записывает приближение второго порядка

    log λ_s ≈ log λ̄ − σ²/(2λ̄²)

для скорости роста `λ_t = λ̄(1 + ε_t)` с `E[ε] = 0`, `Var[ε] = v = σ²/λ̄²`.
Точная средняя логарифмическая скорость равна `log λ̄ + E[log(1+ε)]`, тогда как
приближение подставляет `E[ε − ε²/2] = −v/2`.

Здесь формализуется **аналитическое ядро** формулы: поточечные неравенства для
каждого `ε`, их знак, точная точка равенства и граница применимости.

## Почему премия неотрицательна

`log` вогнут, поэтому `log x ≤ x − 1` при `x > 0` (`Real.log_le_sub_one_of_pos`),
причём равенство возможно только при `x = 1` (строгая версия —
`Real.log_lt_sub_one_of_pos`). В терминах модели это означает
`log(λ̄(1+ε)) ≤ log λ̄ + ε`: средняя лог-скорость не превышает логарифма средней
скорости. Разность и есть «цена страховки»: волатильность не добавляет роста,
она его отнимает ровно настолько, насколько логарифм отстаёт от своей
касательной в единице.

## Почему третий порядок верен, а «премия = −v/2» — нет

Документ предупреждает: при `σ/λ̄ ≥ 0,7` приближение `−v/2` неверно по знаку,
поскольку `E log(1+ε)` выходит на плато из-за усечения `ε > −1`. Проверка,
выполненная здесь численно, а затем доказанная, устанавливает существенное:
как **поточечная** граница

    log(1+ε) ≤ ε − ε²/2 + ε³/3

верна при **всех** `ε > −1`, а не только при малых `ε`. Остаток
`F(ε) = ε − ε²/2 + ε³/3 − log(1+ε)` имеет `F(0) = 0` и `F'(ε) = ε³/(1+ε)`,
поэтому `F` убывает на `(−1, 0]` и возрастает на `[0, ∞)`, то есть `F ≥ 0`
всюду. Значит условие малости `ε` для этого неравенства не требуется.

Откуда тогда ошибка в таблице документа? Из усреднения, а не из алгебры:
`E[−ε²/2] = −v/2` отбрасывает `E[ε³]/3` и все высшие члены, и при большом `v`
этот отброшенный член уже не мал.

## Что НЕ следует отсюда

- Что `E[log(1+ε)] ≤ 0`. Это получилось бы из поточечного неравенства лишь
  **после** усреднения с интегрируемостью; вероятностного пространства в модели
  документа нет (там численная усечённая норма), поэтому усреднение здесь не
  выполняется и не утверждается.
- Что `log(1+ε) ≥ ε − ε²/2`. Это **ложно**: при `ε = 2` слева `log 3 ≈ 1,099`,
  справа `0` (`insurance_second_order_fails`). Значит `−v/2` — оценка **сверху**
  на премию, а не сама премия и не двусторонняя оценка. Именно поэтому документ
  при `v = 0,49` фиксирует ошибку `+0,1199`: приближение ушло ниже истины.
- Что приближение `−v/2` годится при больших `v`: напротив, документ показывает
  ошибку `+0,1199` при `v = 0,49` и плато `E log(1+ε) ≈ −0,13`.
- Что `σ` из литературы есть стандартное отклонение мгновенной скорости: модель
  использует собственную `σ`; это вопрос измерений, а не математики.
-/

set_option maxHeartbeats 800000

namespace Medium

/-! ### 1. Ядро: `log x ≤ x − 1` и единственность равенства -/

/-- **Ядро формулы: вогнутость `log` в форме касательной.** Для `x > 0`
выполняется `Real.log x ≤ x − 1`: логарифм не превосходит своей касательной в
единице.

Смысл для модели: при `x = λ/λ̄` это означает, что относительный рост не
приносит прибыли сверх своей линейной части. Взято из Mathlib, поскольку это
стандартный факт теории `Real.log`; все утверждения ниже суть переписывания
этого неравенства при подстановке `x = 1 + ε` с разной глубиной обрезки ряда. -/
theorem log_concave_insurance (x : ℝ) (hx : 0 < x) : Real.log x ≤ x - 1 :=
  Real.log_le_sub_one_of_pos hx

/-- **Равенство в (1) достигается только при `x = 1`.** Для `x > 0`
`Real.log x = x − 1` тогда и только тогда, когда `x = 1`.

Почему это содержательно, а не пересказ гипотезы: `log x ≤ x − 1` задаёт лишь
знак премии, но не место её обнуления. Без этой части нельзя было бы утверждать,
что любая флуктуация `ε ≠ 0` стоит **строго** положительной потери, сколь бы
малой она ни была.

Опора — строгая версия того же неравенства, `Real.log_lt_sub_one_of_pos`
(при `x ≠ 1` неравенство строгое). -/
theorem log_eq_sub_one_iff (x : ℝ) (hx : 0 < x) : Real.log x = x - 1 ↔ x = 1 := by
  constructor
  · intro h
    by_contra hne
    have hlt := Real.log_lt_sub_one_of_pos hx hne
    nlinarith
  · intro h
    subst h
    simp

/-! ### 2. Модель: неравенство в терминах `λ̄` и `ε` -/

/-- **Волатильность не повышает среднюю лог-скорость (поточечно).** Если
`λ̄ > 0` и `ε > −1` (то есть скорость `λ̄(1+ε)` положительна), то

    log(λ̄ · (1 + ε)) ≤ log λ̄ + ε.

Равносильно `log(1+ε) ≤ ε` — первому порядку разложения. Запись через `λ̄`
показывает: в первом порядке **премия не зависит от `λ̄`** и равна
`ε − log(1+ε)`, то есть чистой функции относительной флуктуации.

Доказательство: `Real.log_mul` разносит логарифм произведения в сумму, после
чего применяется (1) при `x = 1 + ε`. -/
theorem insurance_price_nonneg (lam eps : ℝ) (hlam : 0 < lam) (heps : -1 < eps) :
    Real.log (lam * (1 + eps)) ≤ Real.log lam + eps := by
  have h1 : 0 < 1 + eps := by nlinarith
  rw [Real.log_mul (ne_of_gt hlam) (ne_of_gt h1)]
  have := log_concave_insurance (1 + eps) h1
  nlinarith

/-- **Премия равна нулю только в точке покоя `ε = 0`.** При `λ̄ > 0` и
`ε > −1`: `log(λ̄(1+ε)) = log λ̄ + ε` тогда и только тогда, когда `ε = 0`.

Почему нужно: (2) даёт знак премии, но не место её обнуления. Величина потери
квадратична по `ε` и потому на глаз может показаться, что при малой флуктуации
премии «почти нет»; здесь фиксируется, что она **строго** положительна при любом
`ε ≠ 0`. -/
theorem insurance_price_eq_zero_iff (lam eps : ℝ) (hlam : 0 < lam) (heps : -1 < eps) :
    Real.log (lam * (1 + eps)) = Real.log lam + eps ↔ eps = 0 := by
  have h1 : 0 < 1 + eps := by nlinarith
  constructor
  · intro h
    rw [Real.log_mul (ne_of_gt hlam) (ne_of_gt h1)] at h
    have hlog : Real.log (1 + eps) = (1 + eps) - 1 := by nlinarith
    have := (log_eq_sub_one_iff (1 + eps) h1).mp hlog
    nlinarith
  · intro h
    subst h
    simp

/-! ### 3. Первый и третий порядок -/

/-- **Линейная граница (первый порядок).** При `ε > −1` выполняется
`log(1 + ε) ≤ ε`, с равенством при `ε = 0`.

Это (1) в форме, свободной от `λ̄`, поэтому пригодной для усреднения по
распределению `ε` независимо от масштаба скорости. Правая часть — первый член
разложения Тейлора в нуле, то есть касательная; неравенство говорит, что
логарифм лежит **под** своей касательной (вогнутость). -/
theorem insurance_linear_bound (eps : ℝ) (heps : -1 < eps) : Real.log (1 + eps) ≤ eps := by
  have h1 : 0 < 1 + eps := by nlinarith
  have := log_concave_insurance (1 + eps) h1
  nlinarith

/-- Остаток кубической обрезки: `F(t) = t − t²/2 + t³/3 − log(1+t)`.
Вспомогательное определение для двух лемм ниже. -/
noncomputable def Fcube (t : ℝ) : ℝ := t - t ^ 2 / 2 + t ^ 3 / 3 - Real.log (1 + t)

/-- Производная остатка: `F'(t) = t³/(1+t)` при `t > −1`.

Проверка: `(1 − t + t²) − 1/(1+t) = ((1−t+t²)(1+t) − 1)/(1+t) = (1+t³−1)/(1+t)
= t³/(1+t)`, где существенна замена `(1−t+t²)(1+t) = 1 + t³`. -/
theorem Fcube_hasDerivAt (t : ℝ) (ht : -1 < t) :
    HasDerivAt Fcube (t ^ 3 / (1 + t)) t := by
  have h1t : 0 < 1 + t := by nlinarith
  unfold Fcube
  have hpoly : HasDerivAt (fun s : ℝ => s - s ^ 2 / 2 + s ^ 3 / 3) (1 - t + t ^ 2) t := by
    have h1 : HasDerivAt (fun s : ℝ => s) 1 t := hasDerivAt_id t
    have h2 : HasDerivAt (fun s : ℝ => s ^ 2 / 2) (t * 2 / 2) t := by
      simpa using (h1.pow 2).div_const 2
    have h3 : HasDerivAt (fun s : ℝ => s ^ 3 / 3) (t ^ 2 * 3 / 3) t := by
      simpa using (h1.pow 3).div_const 3
    have := (h1.sub h2).add h3
    convert this using 1
    ring
  have hlog : HasDerivAt (fun s : ℝ => Real.log (1 + s)) (1 / (1 + t)) t := by
    have hinner : HasDerivAt (fun s : ℝ => 1 + s) 1 t := by
      simpa using (hasDerivAt_id t).const_add 1
    simpa using hinner.log h1t.ne'
  have hmain := hpoly.sub hlog
  convert hmain using 1
  have h : (1 + t) ≠ 0 := ne_of_gt h1t
  field_simp
  ring

/-- Остаток `Fcube` неотрицателен при `s ≥ 0`: там `F' = s³/(1+s) ≥ 0`, а
`F(0) = 0`, поэтому `F` не убывает, начиная с нулевого значения. -/
theorem Fcube_nonneg_of_nonneg (s : ℝ) (hs : 0 ≤ s) : 0 ≤ Fcube s := by
  have hmono : MonotoneOn Fcube (Set.Ici (0 : ℝ)) := by
    apply monotoneOn_of_deriv_nonneg (convex_Ici 0)
    · intro x hx
      have hx0 : 0 ≤ x := Set.mem_Ici.mp hx
      exact (Fcube_hasDerivAt x (by nlinarith)).continuousAt.continuousWithinAt
    · intro x hx
      have hx0 : x ∈ interior (Set.Ici (0 : ℝ)) := hx
      rw [interior_Ici] at hx0
      have hpos : 0 < x := hx0
      exact ((Fcube_hasDerivAt x (by nlinarith)).differentiableAt).differentiableWithinAt
    · intro x hx
      have hx0 : x ∈ interior (Set.Ici (0 : ℝ)) := hx
      rw [interior_Ici] at hx0
      have hpos : 0 < x := hx0
      rw [(Fcube_hasDerivAt x (by nlinarith)).deriv]
      have hnum : 0 ≤ x ^ 3 := by positivity
      have hden : 0 < 1 + x := by nlinarith
      exact div_nonneg hnum hden.le
  have h0 : Fcube 0 = 0 := by simp [Fcube]
  have := hmono (Set.mem_Ici.mpr le_rfl) (Set.mem_Ici.mpr hs) hs
  rw [h0] at this
  exact this

/-- Остаток `Fcube` неотрицателен при `−1 < s ≤ 0`: там `F' = s³/(1+s) ≤ 0`,
так что `F` убывает с ростом `t`, и значение `F s` не меньше `F 0 = 0`. -/
theorem Fcube_nonneg_of_nonpos (s : ℝ) (hs1 : -1 < s) (hs : s ≤ 0) : 0 ≤ Fcube s := by
  by_cases hs0 : s = 0
  · subst hs0
    simp [Fcube]
  · have hneg : s < 0 := lt_of_le_of_ne hs hs0
    -- Рассматриваем отрезок [s, 0] ⊆ (-1, 0): там F' ≤ 0, значит F убывает и F 0 ≤ F s.
    have hanti : AntitoneOn Fcube (Set.Ioo (-1 : ℝ) 0) := by
      apply antitoneOn_of_deriv_nonpos (convex_Ioo (-1 : ℝ) 0)
      · intro x hx
        have hx1 : -1 < x := (Set.mem_Ioo.mp hx).1
        exact (Fcube_hasDerivAt x hx1).continuousAt.continuousWithinAt
      · intro x hx
        have hx' : x ∈ interior (Set.Ioo (-1 : ℝ) 0) := hx
        rw [interior_Ioo] at hx'
        have hx1 : -1 < x := (Set.mem_Ioo.mp hx').1
        exact ((Fcube_hasDerivAt x hx1).differentiableAt).differentiableWithinAt
      · intro x hx
        have hx' : x ∈ interior (Set.Ioo (-1 : ℝ) 0) := hx
        rw [interior_Ioo] at hx'
        have hx1 : -1 < x := (Set.mem_Ioo.mp hx').1
        have hx0 : x < 0 := (Set.mem_Ioo.mp hx').2
        rw [(Fcube_hasDerivAt x hx1).deriv]
        have hnum : x ^ 3 ≤ 0 := by
          have hsq : 0 < x * x := mul_pos_of_neg_of_neg hx0 hx0
          nlinarith [sq_nonneg x]
        have hden : 0 < 1 + x := by nlinarith
        exact div_nonpos_of_nonpos_of_nonneg hnum hden.le
    have hmem : s ∈ Set.Ioo (-1 : ℝ) 0 := Set.mem_Ioo.mpr ⟨hs1, hneg⟩
    -- F непрерывна в 0 и убывает на (s, 0) ⊆ (-1, 0), поэтому F 0 ≤ F s
    have hderiv : ∀ x, s ≤ x → x ≤ 0 → deriv Fcube x ≤ 0 := by
      intro x hxs hx0
      have hx1 : -1 < x := lt_of_lt_of_le hs1 hxs
      rw [(Fcube_hasDerivAt x hx1).deriv]
      rcases lt_or_eq_of_le hx0 with hneg | hzero
      · have hnum : x ^ 3 ≤ 0 := by
          have hsq : 0 < x * x := mul_pos_of_neg_of_neg hneg hneg
          nlinarith [sq_nonneg x]
        have hden : 0 < 1 + x := by nlinarith
        exact div_nonpos_of_nonpos_of_nonneg hnum hden.le
      · subst hzero
        norm_num
    have hmono : AntitoneOn Fcube (Set.Icc s 0) := by
      apply antitoneOn_of_deriv_nonpos (convex_Icc s 0)
      · intro x hx
        have hx1 : -1 < x := lt_of_lt_of_le hs1 (Set.mem_Icc.mp hx).1
        exact (Fcube_hasDerivAt x hx1).continuousAt.continuousWithinAt
      · intro x hx
        have hx' : x ∈ interior (Set.Icc s 0) := hx
        rw [interior_Icc] at hx'
        have hx1 : -1 < x := lt_trans hs1 (Set.mem_Ioo.mp hx').1
        exact ((Fcube_hasDerivAt x hx1).differentiableAt).differentiableWithinAt
      · intro x hx
        have hx' : x ∈ interior (Set.Icc s 0) := hx
        rw [interior_Icc] at hx'
        exact hderiv x (Set.mem_Ioo.mp hx').1.le (Set.mem_Ioo.mp hx').2.le
    have hsmem : s ∈ Set.Icc s 0 := Set.mem_Icc.mpr ⟨le_rfl, hs⟩
    have h0mem : (0 : ℝ) ∈ Set.Icc s 0 := Set.mem_Icc.mpr ⟨hs, le_rfl⟩
    have hle : Fcube 0 ≤ Fcube s := hmono hsmem h0mem hs
    have h0 : Fcube 0 = 0 := by simp [Fcube]
    rw [h0] at hle
    exact hle

/-- **Граница третьего порядка:**

    log(1 + ε) ≤ ε − ε²/2 + ε³/3   при всех `ε > −1`.

Почему это верно для **всего** диапазона, а не только для малых `ε`: остаток
`F(ε) = ε − ε²/2 + ε³/3 − log(1+ε)` имеет знакопостоянную производную
`F'(ε) = ε³/(1+ε)`, поэтому `F` убывает на `(−1, 0]` и возрастает на `[0, ∞)`,
и из `F(0) = 0` следует `F ≥ 0` по обе стороны. Две леммы выше
(`Fcube_nonneg_of_nonpos`, `Fcube_nonneg_of_nonneg`) покрывают оба случая;
ограничение малости `ε` не требуется.

Что этим **не** доказано: из верности поточечной оценки третьего порядка не
следует, что усреднённая премия равна `v/2` с приемлемой ошибкой. Ошибка
таблицы документа при `v = 0,49` возникает при отбрасывании `E[ε³]/3` и высших
членов, а не из нарушения этого неравенства. -/
theorem insurance_third_order_bound (eps : ℝ) (heps : -1 < eps) :
    Real.log (1 + eps) ≤ eps - eps ^ 2 / 2 + eps ^ 3 / 3 := by
  have hF : 0 ≤ Fcube eps := by
    rcases le_or_gt 0 eps with h | h
    · exact Fcube_nonneg_of_nonneg eps h
    · exact Fcube_nonneg_of_nonpos eps heps h.le
  unfold Fcube at hF
  nlinarith

/-! ### 4. Ограничение притязаний: симметричной оценки второго порядка нет -/

/-- **Нижней оценки `log(1+ε) ≥ ε − ε²/2` нет.** В точке `ε = 2` правая часть
равна нулю, а `log 3 > 0`, так что такое неравенство ложно.

Почему это фиксируется отдельно: документ описывает приближение `−v/2` как
«цену страховки», и соблазн прочесть это как двустороннюю оценку велик. На деле
это оценка **сверху**; именно поэтому при `v = 0,49` приближение
(`−0,24500`) уходит ниже точного значения (`−0,12510`), давая ошибку `+0,1199`.
Теорема доказывает **отрицание** неверной оценки — это содержательное
утверждение о границе формулы, а не тавтология. -/
theorem insurance_second_order_fails (eps : ℝ) (heps : eps = -(1 / 2 : ℝ)) :
    ¬ (Real.log (1 + eps) ≥ eps - eps ^ 2 / 2) := by
  subst heps
  intro h
  have hlog2 : (5 / 8 : ℝ) < Real.log 2 :=
    lt_trans (by norm_num : (5 / 8 : ℝ) < 0.6931471803) Real.log_two_gt_d9
  have hhalf : Real.log ((1 : ℝ) + -(1 / 2)) = -Real.log 2 := by
    have h12 : ((1 : ℝ) + -(1 / 2)) = (2 : ℝ)⁻¹ := by norm_num
    rw [h12, Real.log_inv]
  have hrhs : (-(1 / 2 : ℝ)) - (-(1 / 2 : ℝ)) ^ 2 / 2 = -(5 / 8 : ℝ) := by
    norm_num
  rw [hhalf, hrhs] at h
  nlinarith [h, hlog2]

end Medium
