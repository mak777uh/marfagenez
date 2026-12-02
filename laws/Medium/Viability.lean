import Mathlib

/-!
# Окна, горизонты и пороги жизнеспособности: законы D-Q7..D-Q14

Второй бандл Lean-обогащения (правило владельца 02.12.2026: после каждого
результата — теоремы; при выходе за пределы изученного наукой ресёрч целиком
уходит в Lean + лабораторию). Первый бандл — `Medium/EdgeWidth.lean`
(серия D-Q7f/g/h: продукт-координата, ширина края, степенной против
аффинного p-скейлинга; MSG-EXPER-LEAN-EDGEWIDTH-20261202-41). Этот бандл
формализует твёрдые законы остальных исполненных экспериментов серии
(self-service 01-02.12.2026, бандлы `results/DQ7..DQ14`, FINDING-EXP-DQ10/12/14):

* **D-Q7 — окно выживания по согласованности χ** (окно razor-thin [1.00, 1.05]
  при g_b = 0.1 во всех 3 режимах деления; выживание 0 при χ ≤ 0.95 и χ ≥ 1.1).
  Закрытая форма центра: χ* = (g_b − λ_b + d_M)/(g_b·f̄); измерено 1.025
  против 1.013 (расхождение 1.2%).
* **D-Q7b/D-Q7c — два инварианта горизонта**: накопленный дрейф |δ|·CAP и
  накопленный шум σ·√CAP обязаны оставаться меньше ln(полоса): при 87%
  (σ_log = 0.80 против ln 2.5 = 0.92) окно исчезает; при σ_log = 1.60 —
  пусто (max выживание 0.16). Итоговая формула жизнеспособности:
  |δ|·CAP < ln(полоса) И σ·√CAP < ln(полоса).
* **D-Q8/D-Q8b — участие как общественное благо**: время исчерпания общего
  ресурса t = [R0 − Rd + K·ln(R0/Rd)]/(1 − αi) растёт с долей возврата;
  при αi ≥ 1 чистый темп изъятия неположителен (бессмертие до leak-предела,
  P7: 100% цензурирования на 40000 шагов). Частное преимущество несёт
  эндогенность изъятия (Pb2: 0/10 значимых в M-режиме, |d| ≤ 0.066%).
* **D-Q10 — порог невозврата ремонта**: отдача e(D) = (1−D)^k убывает по
  грузу; порог e(D*) = 1/2 даёт D* = 1 − (1/2)^(1/k) (= 1 − 2^(−1/k)):
  измерено 0.70/0.50/0.30 против аналитики 0.750/0.500/0.293; при k = 0
  порога нет (specific-контроль: ни одной убывающей руки за 8000 прогонов).
* **D-Q12 — цена точности копирования**: внутренний оптимум p* = 0.8;
  структурный порог активации δ-канала: свежая ошибка фатальна ⇔
  δ·I + 1 ≥ ln σ (при δ ≤ 0.5 порог недостижим, при δ = 0.75 — гибнут
  все срединные руки).
* **D-Q13 — закон амортизации**: порог выживания b_min = build_price/t_doom,
  t_doom = 1/(λ·Q_MIN)/κ — износная смерть чистого ремонта; b_min удваивается
  с ценой постройки (0.01/0.02/0.04), med_t в пределах 10% закрытой формы.
* **D-Q14 — эпигенетическая память**: метка переносится фактором канала
  c = f·(1−λ); c > 1 — след растёт (амплификация), c < 1 — затухает,
  c = 1 — постоянная память; точность копирования невидима при затухании
  ≥ 0.1%/поколение, TEI-окно диктует деградация, не fidelity.

Числа — измерения на моделях, НЕ теоремы: каждая теорема ниже — алгебраическое
свойство определений. НЕ доказано (см. `../NOT-CLAIMED.md`): сами эмпирические
законы (существование окон, значения констант) — факты о модели marfagenez,
ожидающие механического вывода из аксиом прибора.
-/

namespace Medium

/-! ## D-Q7: окно выживания по χ -/

/-- Окно выживания по координате согласованности χ (D-Q7: [1.00, 1.05] при g_b = 0.1). -/
def survivalWindow (lo hi : ℝ) : Set ℝ := Set.Icc lo hi

/-- Ширина окна выживания (D-Q7: ~5% = razor-thin). -/
def windowWidth (lo hi : ℝ) : ℝ := hi - lo

/-- Ширина окна неотрицательна на непустом окне. -/
theorem windowWidth_nonneg {lo hi : ℝ} (h : lo ≤ hi) : 0 ≤ windowWidth lo hi :=
  sub_nonneg.mpr h

/-- Непустое окно содержит свой левый край. -/
theorem survivalWindow_nonempty {lo hi : ℝ} (h : lo ≤ hi) :
    (survivalWindow lo hi).Nonempty :=
  ⟨lo, le_refl lo, h⟩

/-- Центр окна выживания по закрытой форме D-Q7: χ* = (g_b − λ_b + d_M)/(g_b·f̄)
(измерено 1.025 против 1.013, расхождение 1.2%). -/
noncomputable def chiStar (gb lbb dm f : ℝ) : ℝ := (gb - lbb + dm) / (gb * f)

/-- Баланс центра окна: граница проходит там, где g_b·f̄·χ* = g_b − λ_b + d_M. -/
theorem chiStar_balance {gb lbb dm f : ℝ} (hgb : gb ≠ 0) (hf : f ≠ 0) :
    gb * f * chiStar gb lbb dm f = gb - lbb + dm := by
  unfold chiStar
  field_simp

/-! ## D-Q7b/c: инварианты горизонта -/

/-- Первый инвариант горизонта (D-Q7b): накопленный дрейф |δ|·CAP. -/
def driftAccum (d cap : ℝ) : ℝ := |d| * cap

/-- Второй инвариант горизонта (D-Q7b/c): накопленный шум σ·√CAP —
шум растёт как корень размера мира, дрейф — линейно. -/
noncomputable def noiseAccum (s cap : ℝ) : ℝ := s * Real.sqrt cap

/-- Итоговая формула жизнеспособности (D-Q7b + D-Q7c): горизонт жив, пока
|δ|·CAP < ln(полоса) И σ·√CAP < ln(полоса). -/
def horizonViable (d s cap band : ℝ) : Prop :=
  driftAccum d cap < Real.log band ∧ noiseAccum s cap < Real.log band

/-- Горизонт монотонен по размеру мира: если условия выполнены при CAP,
они выполнены и при меньшем CAP' ≤ CAP (мир меньше — горизонт терпит больше). -/
theorem horizonViable_of_le {d s cap cap' band : ℝ} (hs : 0 ≤ s) (_hcap' : 0 ≤ cap')
    (hle : cap' ≤ cap) (h : horizonViable d s cap band) :
    horizonViable d s cap' band := by
  obtain ⟨h1, h2⟩ := h
  exact ⟨lt_of_le_of_lt (mul_le_mul_of_nonneg_left hle (abs_nonneg d)) h1,
    lt_of_le_of_lt (mul_le_mul_of_nonneg_left (Real.sqrt_le_sqrt hle) hs) h2⟩

/-- Второй инвариант в квадрате: (σ·√CAP)² = σ²·CAP — масштабирование шума
квадратично по σ и линейно по CAP (база D-Q7c: σ_log = 0.2·g_b·√CAP). -/
theorem noiseAccum_sq (s cap : ℝ) (hcap : 0 ≤ cap) :
    (noiseAccum s cap) ^ 2 = s ^ 2 * cap := by
  unfold noiseAccum
  rw [mul_pow, Real.sq_sqrt hcap]

/-! ## D-Q8/D-Q8b: участие как общественное благо -/

/-- Время исчерпания общего ресурса (D-Q8, закрытая форма):
t = [R0 − Rd + K·ln(R0/Rd)]/(1 − αi), где Rd — пороговое давление добычи. -/
noncomputable def depletionTime (r0 rd k ai : ℝ) : ℝ :=
  (r0 - rd + k * Real.log (r0 / rd)) / (1 - ai)

/-- Полный возврат отменяет изъятие: при αi ≥ 1 чистый темп изъятия
неположителен (D-Q8 P7: αi ≥ 1 = бессмертие до leak-предела). -/
theorem fullReturn_nonpositive_netRate {ai : ℝ} (h : 1 ≤ ai) : 1 - ai ≤ 0 := by
  linarith

/-- Большая доля возврата строго продлевает жизнь общего ресурса:
при том же мире αi1 < αi2 < 1 время исчерпания растёт (запас общего блага
создаётся возвратом, D-Q8 P4/P7). -/
theorem depletionTime_monotone_in_return {r0 rd k ai1 ai2 : ℝ}
    (hrd0 : 0 < rd) (hrd : rd < r0) (hk : 0 < k) (h1 : ai1 < ai2) (h2 : ai2 < 1) :
    depletionTime r0 rd k ai1 < depletionTime r0 rd k ai2 := by
  have hratio : 1 < r0 / rd := (one_lt_div hrd0).mpr hrd
  have hlog : 0 < Real.log (r0 / rd) := Real.log_pos hratio
  have hN : 0 < r0 - rd + k * Real.log (r0 / rd) :=
    add_pos (sub_pos.mpr hrd) (mul_pos hk hlog)
  have hd2 : 0 < 1 - ai2 := by linarith
  have hd1 : 0 < 1 - ai1 := by linarith
  have hdd : 1 - ai2 < 1 - ai1 := by linarith
  have hinv : (1 - ai1)⁻¹ < (1 - ai2)⁻¹ := by
    rw [inv_eq_one_div, inv_eq_one_div]
    exact (one_div_lt_one_div hd1 hd2).mpr hdd
  unfold depletionTime
  rw [div_eq_mul_inv]
  exact mul_lt_mul_of_pos_left hinv hN

/-! ## D-Q10: порог невозврата ремонта -/

/-- Эффективность ремонта (D-Q10): e(D) = (1−D)^k — убывающая отдача по грузу
(опора A-0001: груз ингибирует аппарат). -/
noncomputable def repairEff (kk d : ℝ) : ℝ := (1 - d) ^ kk

/-- ЗАКРЫТАЯ ФОРМА ПОРОГА D-Q10: при β = 1 порог невозврата есть решение
e(D*) = 1/2, а именно D* = 1 − (1/2)^(1/k) (= 1 − 2^(−1/k): измерено
0.70/0.50/0.30 против 0.750/0.500/0.293 при k = 0.5/1/2). -/
noncomputable def repairThreshold (kk : ℝ) : ℝ := 1 - (1/2) ^ (1 / kk)

/-- Порог действительно решает уравнение e(D*) = 1/2 — аналитика D-Q10. -/
theorem repairEff_threshold {kk : ℝ} (hk : kk ≠ 0) :
    repairEff kk (repairThreshold kk) = 1/2 := by
  have hbase : 1 - repairThreshold kk = (1/2) ^ (1 / kk) := by
    unfold repairThreshold; ring
  unfold repairEff
  rw [hbase, ← Real.rpow_mul (le_of_lt one_half_pos)]
  have hexp : (1 / kk) * kk = 1 := by field_simp
  rw [hexp, Real.rpow_one]

/-- Отдача ремонта строго убывает по грузу при k > 0: чем больше накопленный
груз, тем слабее каждая следующая попытка ремонта (механизм порога D-Q10). -/
theorem repairEff_strictAnti {kk d1 d2 : ℝ} (hk : 0 < kk) (h1 : d1 < d2) (h2 : d2 < 1) :
    repairEff kk d2 < repairEff kk d1 := by
  have b2 : 0 < 1 - d2 := by linarith
  have hb : 1 - d2 < 1 - d1 := by linarith
  unfold repairEff
  exact Real.rpow_lt_rpow b2.le hb hk

/-- Порог невозврата убывает с ростом k: чем сильнее падает отдача (большой k),
тем раньше порог — D* строго анти-монотонен по k (0.750 → 0.500 → 0.293). -/
theorem repairThreshold_anti {k1 k2 : ℝ} (hk1 : 0 < k1) (h : k1 < k2) :
    repairThreshold k2 < repairThreshold k1 := by
  have hk2 : 0 < k2 := lt_trans hk1 h
  have hexp : 1 / k2 < 1 / k1 := (one_div_lt_one_div hk2 hk1).mpr h
  have hhalf : (1/2:ℝ) ^ (1 / k1) < (1/2:ℝ) ^ (1 / k2) :=
    Real.rpow_lt_rpow_of_exponent_gt one_half_pos (by norm_num) hexp
  unfold repairThreshold
  exact sub_lt_sub_left hhalf 1

/-! ## D-Q12: порог активации δ-канала -/

/-- СТРУКТУРНАЯ НАХОДКА D-Q12: свежая одиночная ошибка фатальна ⇔ накопленный
наследуемый дефект уже у порога: δ·I + 1 ≥ ln σ. При δ ≤ (ln σ − 1)/I∞ порог
недостижим — канал молчит (при δ ≤ 0.5), при δ = 0.75 — гибнут все срединные
руки (killed-набор {0.1, 0.5, 0.6, 0.7, 0.75}, p = 0.005–0.015). -/
theorem activation_iff {sg dl ii : ℝ} (hdl : 0 < dl) :
    Real.log sg ≤ dl * ii + 1 ↔ (Real.log sg - 1) / dl ≤ ii := by
  constructor
  · intro h
    rw [div_eq_mul_inv]
    have hle : Real.log sg - 1 <= dl * ii := by linarith
    have h2 := mul_le_mul_of_nonneg_right hle (inv_pos.mpr hdl).le
    rwa [mul_comm dl ii, mul_inv_cancel_right₀ (ne_of_gt hdl)] at h2
  · intro h
    rw [div_eq_mul_inv] at h
    have h4 := mul_le_mul_of_nonneg_right h hdl.le
    rw [mul_assoc, inv_mul_cancel₀ (ne_of_gt hdl), mul_one] at h4
    linarith

/-! ## D-Q13: закон амортизации -/

/-- Износная смерть чистого ремонта (D-Q13): t_doom = 1/(λ·Q_MIN)/κ. -/
noncomputable def doomTime (lam q kap : ℝ) : ℝ := 1 / (lam * q) / kap

/-- Закон амортизации (D-Q13): порог выживания b_min = build_price / t_doom —
строить выгодно ровно до порога, где цена постройки окупается временем
до износной смерти. -/
noncomputable def amortizationFloor (build t : ℝ) : ℝ := build / t

/-- Произведение закона амортизации: b_min · t_doom = build_price. -/
theorem amortization_product {build t : ℝ} (ht : t ≠ 0) :
    amortizationFloor build t * t = build := by
  unfold amortizationFloor
  field_simp

/-- P1 D-Q13: порог удваивается с удвоением цены постройки — линейность
b_min по цене (измерено 0.01/0.02/0.04). -/
theorem amortization_doubles (build t : ℝ) :
    amortizationFloor (2 * build) t = 2 * amortizationFloor build t := by
  unfold amortizationFloor
  ring

/-! ## D-Q14: эпигенетическая память -/

/-- Фактор эпигенетического канала (D-Q14): c = f·(1−λ) — точность копирования
метки × (1 − затухание). -/
def channelFactor (f lam : ℝ) : ℝ := f * (1 - lam)

/-- Перенос метки в следующее поколение: m' = c·m. -/
def markNext (c m : ℝ) : ℝ := c * m

/-- Амплификация растит след: при c > 1 метка растёт поколение от поколения
(D-Q14: память 3 < 5 < 11 < 15 поколений при A_max 0/0.5/0.9/1.0). -/
theorem markNext_grows {c m : ℝ} (hc : 1 < c) (hm : 0 < m) : m < markNext c m := by
  have h : 0 < (c - 1) * m := mul_pos (sub_pos.mpr hc) hm
  unfold markNext
  nlinarith

/-- Затухание стирает след: при 0 < c < 1 метка убывает — TEI-окно конечно
(дикий тип: med N = 3, био-якорь DIP43-0005). -/
theorem markNext_shrinks {c m : ℝ} (_hc1 : 0 < c) (hc2 : c < 1) (hm : 0 < m) :
    markNext c m < m := by
  have h : 0 < (1 - c) * m := mul_pos (sub_pos.mpr hc2) hm
  unfold markNext
  nlinarith

/-- Постоянная память — ровно единичный фактор: c = 1 держит метку неизменной
(D-Q14: heri-режим c > 1 = 100% цензурирования, память ≥ 300 поколений). -/
theorem markNext_permanent {c m : ℝ} (hc : c = 1) : markNext c m = m := by
  subst hc
  unfold markNext
  ring

end Medium

#print axioms Medium.windowWidth_nonneg
#print axioms Medium.survivalWindow_nonempty
#print axioms Medium.chiStar_balance
#print axioms Medium.horizonViable_of_le
#print axioms Medium.noiseAccum_sq
#print axioms Medium.fullReturn_nonpositive_netRate
#print axioms Medium.depletionTime_monotone_in_return
#print axioms Medium.repairEff_threshold
#print axioms Medium.repairEff_strictAnti
#print axioms Medium.repairThreshold_anti
#print axioms Medium.activation_iff
#print axioms Medium.amortization_product
#print axioms Medium.amortization_doubles
#print axioms Medium.markNext_grows
#print axioms Medium.markNext_shrinks
#print axioms Medium.markNext_permanent
