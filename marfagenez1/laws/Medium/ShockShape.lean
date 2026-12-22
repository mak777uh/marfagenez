import Mathlib

/-!
# ShockShape — форма закона удара в режиме вымирания (D-Q7j)

Механика подтверждена беспараметрическим выводом профиля вымирания P(p)
(предрегистрированный прогон D-Q7j: PjQ1 7/7 PASS, |z| ≤ 1.62; якоря D-Q7i
z = +1.07/+0.76/+0.19). Точный пер-шаговый шаг log m (run_f dq7e2):

  X = log(B + δ + p·n₂) − log(B + p·n₁),  B = 0.98 + gb,  p = m·gb,

n₁, n₂ — независимые N(0,1); деления невидимы (делят c и m_org поровну).
Гауссовы ступени (наивная M0 и гаусс с точными моментами) занижают выживание
в 1.2–2.3 раза (PjQ2, вердикт (б)): важна ФОРМА закона удара. Здесь формализованы
её структурные ядра:

- log-сжатие удара: двусторонняя оценка x/(B+x) ≤ log(B+x) − log B ≤ x/B;
- попарное сжатие шума: ±удар одной величины суммируется СТРОГО ниже нуля
  (exactNoise_pair: логарифм сжимает симметричные пары вниз);
- сжатие дрейфа: детерминированный шаг log(1+δ/B) строго меньше наивного δ/B
  (naive_overestimates_drift: M0 переоценивает дрейф — потому и хоронит раньше);
- управление σ: наивный per-step σ = p√2/B строго убывает с базой B = 0.98+gb
  (механизм PjQ3: при фиксированном p выживание растёт с gb);
- полоса выживания: log(2/5) < 0 < log 6, старт m₀ = 0.5 строго внутри,
  ширина полосы = log 15;
- численный мост: сжатый дрейф якоря (B=1.38, δ=0.001) log(1381/1380) ∈ [0.000724, 0.000725].

Файл предназначен для laws/Medium/ShockShape.lean (интеграция: main, протокол MSG-41/43):
здесь `import Medium` + `namespace Medium`; при интеграции import-строка убирается.
-/

namespace Medium

/-! ## Определения -/

/-- База знаменателя закона приращения: B = 1 + gb − LAM_B (run_f dq7e2, LAM_B = 0.02). -/
def baseB (gb : ℝ) : ℝ := 0.98 + gb

/-- Точный шумовой вклад одного гаусса в шаг log m: log(B + p·n) − log B. -/
noncomputable def exactNoise (B p n : ℝ) : ℝ := Real.log (B + p * n) - Real.log B

/-- Точный пер-шаговый шаг log m: log(B+δ+p·n₂) − log(B+p·n₁);
    n₁ — шум знаменателя (клетка c), n₂ — шум числителя (m_org), независимые N(0,1). -/
noncomputable def incLaw (B δ p n₁ n₂ : ℝ) : ℝ :=
  Real.log (B + δ + p * n₂) - Real.log (B + p * n₁)

/-- Наивная линеаризация M0 (D-Q7i): δ/B + (p/B)·(n₂ − n₁). -/
noncomputable def naiveStep (B δ p n₁ n₂ : ℝ) : ℝ := δ / B + p / B * (n₂ - n₁)

/-- Наивный per-step σ (M0): p·√2/B. -/
noncomputable def sigmaStep (p B : ℝ) : ℝ := p * Real.sqrt 2 / B

/-- Стены полосы выживания (dq7e2, режим C): m ∈ (0.2, 3.0) ⇒ log m ∈ (log 0.4, log 6). -/
noncomputable def stripLo : ℝ := Real.log (2 / 5)

noncomputable def stripHi : ℝ := Real.log 6

/-- Вспомогательное: из строгой положительности — неравенство нулю. -/
theorem pos_ne_zero {a : ℝ} (h : 0 < a) : a ≠ 0 := by
  intro c
  rw [c] at h
  exact lt_irrefl 0 h

/-! ## Двусторонняя оценка логарифма (ядро сжатия удара) -/

/-- Concavity: log(B+x) − log B ≤ x/B — правая сторона удара сжимается. -/
theorem logShock_upper (B x : ℝ) (hB : 0 < B) (hx : -B < x) :
    Real.log (B + x) - Real.log B ≤ x / B := by
  have hpos : 0 < 1 + x / B := by
    have h' : 0 < (B + x) / B := div_pos (by linarith) hB
    have hsplit : (B + x) / B = 1 + x / B := by field_simp
    rw [hsplit] at h'; exact h'
  have h1 : Real.log (1 + x / B) ≤ (1 + x / B) - 1 :=
    Real.log_le_sub_one_of_pos hpos
  have h2 : Real.log (B + x) - Real.log B = Real.log ((B + x) / B) :=
    (Real.log_div (pos_ne_zero (show 0 < B + x by linarith)) (pos_ne_zero hB)).symm
  have hsplit : (B + x) / B = 1 + x / B := by field_simp
  rw [h2, hsplit]
  linarith

/-- Строгая версия: при x ≠ 0 сжатие строгое. -/
theorem logShock_upper_strict (B x : ℝ) (hB : 0 < B) (hx : -B < x) (hx0 : x ≠ 0) :
    Real.log (B + x) - Real.log B < x / B := by
  have hpos : 0 < 1 + x / B := by
    have h' : 0 < (B + x) / B := div_pos (by linarith) hB
    have hsplit : (B + x) / B = 1 + x / B := by field_simp
    rw [hsplit] at h'; exact h'
  have hne : 1 + x / B ≠ 1 := by
    intro h
    have h1 : x / B = 0 := by linarith
    have hBne : B ≠ 0 := pos_ne_zero hB
    field_simp at h1
    ring_nf at h1
    exact hx0 h1
  have h1 : Real.log (1 + x / B) < (1 + x / B) - 1 :=
    Real.log_lt_sub_one_of_pos hpos hne
  have h2 : Real.log (B + x) - Real.log B = Real.log ((B + x) / B) :=
    (Real.log_div (pos_ne_zero (show 0 < B + x by linarith)) (pos_ne_zero hB)).symm
  have hsplit : (B + x) / B = 1 + x / B := by field_simp
  rw [h2, hsplit]
  linarith

/-! ## Нижняя граница логарифма через 1 − 1/y (общий якорь). -/
theorem log_ge_one_sub_inv (y : ℝ) (hy : 0 < y) : (1:ℝ) - 1 / y ≤ Real.log y := by
  have hinv : 0 < 1 / y := div_pos zero_lt_one hy
  have h1 : Real.log (1 / y) ≤ 1 / y - 1 := Real.log_le_sub_one_of_pos hinv
  have h2 : Real.log (1 / y) = -Real.log y := by
    rw [Real.log_div one_ne_zero (pos_ne_zero hy), Real.log_one, zero_sub]
  linarith

/-- Нижняя граница: x/(B+x) ≤ log(B+x) − log B — левый хвост тяжелее линейного. -/
theorem logShock_lower (B x : ℝ) (hB : 0 < B) (hx : -B < x) :
    x / (B + x) ≤ Real.log (B + x) - Real.log B := by
  have hBx : 0 < B + x := by linarith
  have hBne : B ≠ 0 := pos_ne_zero hB
  have h5 : (1:ℝ) - 1 / ((B + x) / B) ≤ Real.log ((B + x) / B) :=
    log_ge_one_sub_inv _ (div_pos hBx hB)
  have h6 : x / (B + x) = 1 - 1 / ((B + x) / B) := by
    rw [one_div_div, ← div_self (pos_ne_zero hBx), div_sub_div_same, add_sub_cancel_left]
  have h3 : Real.log (B + x) - Real.log B = Real.log ((B + x) / B) :=
    (Real.log_div (pos_ne_zero hBx) hBne).symm
  rw [h3]
  linarith

/-- Сводная двусторонняя оценка: t/(1+t) ≤ log(1+t) ≤ t (t > 0). -/
theorem log_add_one_bounds (t : ℝ) (ht : 0 < t) :
    t / (1 + t) ≤ Real.log (1 + t) ∧ Real.log (1 + t) ≤ t := by
  have hl := logShock_lower 1 t (by norm_num) (by linarith)
  have hu := logShock_upper 1 t (by norm_num) (by linarith)
  rw [Real.log_one] at hl hu
  simp only [sub_zero, div_one] at hl hu
  exact ⟨hl, hu⟩

/-! ## Попарное сжатие шума (главный структурный факт) -/

theorem exactNoise_zero (B p : ℝ) : exactNoise B p 0 = 0 := by
  unfold exactNoise
  rw [mul_zero, add_zero]
  exact sub_self _

/-- ±удар одной величины суммируется НЕ выше нуля: логарифм сжимает симметричные
    пары вниз (механизм занижения шума относительно наивного гаусса). -/
theorem exactNoise_pair (B p n : ℝ) (hB : 0 < B) (h : |p * n| < B) :
    exactNoise B p n + exactNoise B p (-n) ≤ 0 := by
  have hn2 : -B < p * n := (abs_lt.mp h).1
  have hn1 : p * n < B := (abs_lt.mp h).2
  have hpos1 : 0 < B + p * n := by linarith
  have hpos2 : 0 < B - p * n := by linarith
  have hprod : 0 < (B + p * n) * (B - p * n) := mul_pos hpos1 hpos2
  have hBB : 0 < B * B := mul_pos hB hB
  have hev : (B + p * n) * (B - p * n) = B * B - (p * n) * (p * n) := by ring
  have hstep1 : exactNoise B p n + exactNoise B p (-n)
      = Real.log (B + p * n) + Real.log (B - p * n) - (Real.log B + Real.log B) := by
    unfold exactNoise; ring
  have hstep2 : Real.log (B + p * n) + Real.log (B - p * n)
      = Real.log ((B + p * n) * (B - p * n)) :=
    (Real.log_mul (pos_ne_zero hpos1) (pos_ne_zero hpos2)).symm
  have hstep3 : Real.log B + Real.log B = Real.log (B * B) :=
    (Real.log_mul (pos_ne_zero hB) (pos_ne_zero hB)).symm
  have hstep4 : Real.log ((B + p * n) * (B - p * n)) - Real.log (B * B)
      = Real.log (((B + p * n) * (B - p * n)) / (B * B)) :=
    (Real.log_div (pos_ne_zero hprod) (pos_ne_zero hBB)).symm
  rw [hstep1, hstep2, hstep3, hstep4]
  have hle2 : ((B + p * n) * (B - p * n)) / (B * B) ≤ 1 := by
    rw [div_le_one hBB, hev]
    have hpn0 : 0 ≤ (p * n) * (p * n) := mul_self_nonneg _
    linarith [hpn0]
  have hfin := Real.log_le_log (div_pos hprod hBB) hle2
  rwa [Real.log_one] at hfin

/-- Строгая версия: ненулевая пара сжимается строго ниже нуля. -/
theorem exactNoise_pair_strict (B p n : ℝ) (hB : 0 < B) (h : |p * n| < B) (hn0 : p * n ≠ 0) :
    exactNoise B p n + exactNoise B p (-n) < 0 := by
  have hn2 : -B < p * n := (abs_lt.mp h).1
  have hn1 : p * n < B := (abs_lt.mp h).2
  have hpos1 : 0 < B + p * n := by linarith
  have hpos2 : 0 < B - p * n := by linarith
  have hprod : 0 < (B + p * n) * (B - p * n) := mul_pos hpos1 hpos2
  have hBB : 0 < B * B := mul_pos hB hB
  have hev : (B + p * n) * (B - p * n) = B * B - (p * n) * (p * n) := by ring
  have hpn2 : 0 < (p * n) * (p * n) := by
    have habs : 0 < |p * n| := abs_pos.mpr hn0
    have h2 : 0 < |p * n| * |p * n| := mul_pos habs habs
    rw [abs_mul_abs_self] at h2
    exact h2
  have hstep1 : exactNoise B p n + exactNoise B p (-n)
      = Real.log (B + p * n) + Real.log (B - p * n) - (Real.log B + Real.log B) := by
    unfold exactNoise; ring
  have hstep2 : Real.log (B + p * n) + Real.log (B - p * n)
      = Real.log ((B + p * n) * (B - p * n)) :=
    (Real.log_mul (pos_ne_zero hpos1) (pos_ne_zero hpos2)).symm
  have hstep3 : Real.log B + Real.log B = Real.log (B * B) :=
    (Real.log_mul (pos_ne_zero hB) (pos_ne_zero hB)).symm
  have hstep4 : Real.log ((B + p * n) * (B - p * n)) - Real.log (B * B)
      = Real.log (((B + p * n) * (B - p * n)) / (B * B)) :=
    (Real.log_div (pos_ne_zero hprod) (pos_ne_zero hBB)).symm
  rw [hstep1, hstep2, hstep3, hstep4]
  have hlt2 : ((B + p * n) * (B - p * n)) / (B * B) < 1 := by
    rw [div_lt_one hBB, hev]
    linarith
  have hfin := (Real.log_lt_log_iff (div_pos hprod hBB) zero_lt_one).mpr hlt2
  rwa [Real.log_one] at hfin

/-- Одностороннее сжатие: точный шумовой вклад не выше наивного линейного. -/
theorem exactNoise_upper (B p n : ℝ) (hB : 0 < B) (h : -B < p * n) :
    exactNoise B p n ≤ p / B * n := by
  have hu := logShock_upper B (p * n) hB h
  have hform : p / B * n = (p * n) / B := by field_simp
  unfold exactNoise
  rw [hform]
  exact hu

/-! ## Сжатие дрейфа -/

/-- Детерминированный шаг строго меньше наивного: log(1+δ/B) < δ/B. -/
theorem driftCompressed (B δ : ℝ) (hB : 0 < B) (hδ : 0 < δ) :
    Real.log (1 + δ / B) < δ / B := by
  have hpos : 0 < 1 + δ / B := by
    have h' : 0 < (B + δ) / B := div_pos (by linarith) hB
    have hsplit : (B + δ) / B = 1 + δ / B := by field_simp
    rw [hsplit] at h'; exact h'
  have hne : 1 + δ / B ≠ 1 := by
    intro h
    have h1 : δ / B = 0 := by linarith
    have hBne : B ≠ 0 := pos_ne_zero hB
    field_simp at h1
    ring_nf at h1
    exact absurd h1 (by linarith)
  have h1 := Real.log_lt_sub_one_of_pos hpos hne
  linarith

/-- Численный мост (якорь D-Q7j: gb = 0.4 ⇒ B = 1.38, δ = 0.001 ⇒ δ/B = 1/1380):
    сжатый дрейф log(1381/1380) лежит в [0.000724, 0.000725]. -/
theorem driftCompressed_num :
    (0.000724:ℝ) ≤ Real.log (1381 / 1380) ∧ Real.log (1381 / 1380) ≤ (0.000725:ℝ) := by
  obtain ⟨hl, hu⟩ := log_add_one_bounds (1 / 1380) (by norm_num)
  have h12 : (1:ℝ) + 1 / 1380 = 1381 / 1380 := by norm_num
  have h11 : (1 / 1380:ℝ) / (1 + 1 / 1380) = 1 / 1381 := by norm_num
  rw [h12] at hu
  rw [h11] at hl
  rw [h12] at hl
  have hn1 : (0.000724:ℝ) ≤ 1 / 1381 := by norm_num
  have hn2 : (1 / 1380:ℝ) ≤ 0.000725 := by norm_num
  constructor
  · linarith
  · linarith

/-! ## Точный шаг против наивного -/

/-- Детерминированный шаг (шум выключен): incLaw = log(1+δ/B). -/
theorem incLaw_zero_noise (B δ p : ℝ) (hB : 0 < B) (hδ : -B < δ) :
    incLaw B δ p 0 0 = Real.log (1 + δ / B) := by
  have hpos : 0 < B + δ := by linarith
  have e1 : B + δ + p * 0 = B + δ := by ring
  have e2 : B + p * 0 = B := by ring
  rw [incLaw, e1, e2]
  rw [← Real.log_div (pos_ne_zero hpos) (pos_ne_zero hB)]
  have hsplit : (B + δ) / B = 1 + δ / B := by field_simp
  rw [hsplit]

theorem naiveStep_zero (B δ p : ℝ) : naiveStep B δ p 0 0 = δ / B := by
  unfold naiveStep
  ring

/-- Наивная механика M0 ПЕРЕОЦЕНИВАЕТ дрейф (и потому занижает выживание в режиме C). -/
theorem naive_overestimates_drift (B δ p : ℝ) (hB : 0 < B) (hδ : 0 < δ) :
    incLaw B δ p 0 0 < naiveStep B δ p 0 0 := by
  rw [incLaw_zero_noise B δ p hB (by linarith), naiveStep_zero]
  exact driftCompressed B δ hB hδ

/-! ## Управление шумом: база B = 0.98 + gb (механизм PjQ3) -/

theorem baseB_pos (gb : ℝ) (h : -0.98 < gb) : 0 < baseB gb := by
  unfold baseB; linarith

theorem baseB_strictMono (gb₁ gb₂ : ℝ) (h : gb₁ < gb₂) : baseB gb₁ < baseB gb₂ := by
  unfold baseB; linarith

/-- Наивный per-step σ строго убывает с базой B. -/
theorem sigmaStep_anti_base (p B₁ B₂ : ℝ) (hp : 0 < p) (hB₁ : 0 < B₁) (_hB₂ : 0 < B₂)
    (h : B₁ < B₂) : sigmaStep p B₂ < sigmaStep p B₁ := by
  have hs : 0 < Real.sqrt 2 := Real.sqrt_pos.mpr (by norm_num)
  have ha : 0 < p * Real.sqrt 2 := mul_pos hp hs
  have hinv : 1 / B₂ < 1 / B₁ := one_div_lt_one_div_of_lt hB₁ h
  rw [one_div, one_div] at hinv
  unfold sigmaStep
  rw [div_eq_mul_inv, div_eq_mul_inv]
  exact mul_lt_mul_of_pos_left hinv ha

/-- Механизм PjQ3: при фиксированном p наивный σ строго убывает с gb
    (больше база — слабее тот же шум; эмпирика D-Q7j: P(0.12; 0.8) > P(0.12; 0.4) > P(0.12; 0.2)). -/
theorem sigmaStep_anti_gb (p gb₁ gb₂ : ℝ) (hp : 0 < p) (h1 : -0.98 < gb₁) (h : gb₁ < gb₂) :
    sigmaStep p (baseB gb₂) < sigmaStep p (baseB gb₁) :=
  sigmaStep_anti_base p (baseB gb₁) (baseB gb₂) hp (baseB_pos gb₁ h1)
    (baseB_pos gb₂ (by linarith)) (baseB_strictMono gb₁ gb₂ h)

theorem sigmaStep_linear_p (p₁ p₂ B : ℝ) (h : p₁ ≠ 0) (hB : B ≠ 0) :
    sigmaStep p₂ B = p₂ / p₁ * sigmaStep p₁ B := by
  unfold sigmaStep
  field_simp

/-! ## Полоса выживания -/

theorem stripLo_lt_zero : stripLo < 0 := by
  have h1 : (0:ℝ) < 2 / 5 := by norm_num
  unfold stripLo
  rw [← Real.log_one, Real.log_lt_log_iff h1 zero_lt_one]
  norm_num

theorem stripHi_pos : 0 < stripHi := by
  unfold stripHi
  exact Real.log_pos (by norm_num)

/-- Старт популяции (m₀ = 0.5, log m = 0) строго внутри полосы выживания. -/
theorem strip_start_inside : stripLo < 0 ∧ 0 < stripHi :=
  ⟨stripLo_lt_zero, stripHi_pos⟩

/-- Ширина полосы: log 6 − log(2/5) = log 15. -/
theorem strip_width : stripHi - stripLo = Real.log 15 := by
  unfold stripHi stripLo
  rw [← Real.log_div (by norm_num : (6:ℝ) ≠ 0) (by norm_num : (2 / 5 : ℝ) ≠ 0)]
  norm_num

#print axioms logShock_upper
#print axioms logShock_lower
#print axioms exactNoise_pair
#print axioms exactNoise_pair_strict
#print axioms driftCompressed
#print axioms driftCompressed_num
#print axioms naive_overestimates_drift
#print axioms sigmaStep_anti_gb
#print axioms strip_width

end Medium
