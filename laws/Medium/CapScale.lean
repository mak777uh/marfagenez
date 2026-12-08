import Mathlib
set_option autoImplicit false
namespace Medium

/-! ## CapScale: CAP-скейлинг закона хвоста D-Q7m

ИЗМЕРЕННАЯ ОБЛАСТЬ ПРИМЕНИМОСТИ асимптоты I(CAP,g) = κ·CAP — CAP ≥ 400:
дрейф оси CAP гейта на паре {400,800} = 0.178% < MDE 0.4781%, на CAP=200 —
переходный режим (LAW_FAILS_ALONG_CAP, drift 0.9371%; held-out κ смещён +0.96%).
Плотный скан C(CAP) по CAP=100..1600: γ(CAP) = C/CAP монотонно сходится к
γ_∞ ≈ 0.5632, κ_∞ ≈ 1.0726–1.0728 — FINDING-MATH-TC-CAP-dense, prereg sha256
de8770c0. -/
/-- Гибель на шаг: `hd beta gamma p = beta*p + gamma*p^2` — p-часть
лог-показателя, масштабируемая горизонтом CAP (D-Q7m: lnP = a0 − CAP·hd(p),
коэффициенты закона B = CAP·beta, C = CAP·gamma). Замороженные (gb=0.4,
d=0.001): beta = B/CAP = 0.0148/0.0153/0.0152, gamma = C/CAP =
0.5691/0.5648/0.5638 на CAP = 200/400/800 — жёсткость ∝ CAP, поправки
0.2-0.6% на CAP ≥ 400 (MqQ1 9/9, MqQ2 5/5); на CAP=200 поправка +0.96% —
переходный режим, асимптотика держится с CAP ≥ 400 (FINDING-MATH-TC-CAP-dense). -/
def hd (beta gamma p : ℝ) : ℝ := beta * p + gamma * p ^ 2

/-- Закон хвоста с CAP-структурой: `horSurv a0 beta gamma CAP p =
exp (a0 − CAP*(beta*p + gamma*p^2))`. Горизонт CAP — МНОЖИТЕЛЬ жёсткости
(D-Q7m): квадратичная форма по p сохраняется на всех горизонтах, B, C ∝ CAP.
a0 НЕ скейлится и растёт с CAP (+0.264/+0.386/+0.612 на 200/400/800) —
лог-поправка переходного режима, одно-модовая модель неполна (NOT-CLAIMED). -/
noncomputable def horSurv (a0 beta gamma CAP p : ℝ) : ℝ :=
  Real.exp (a0 - CAP * (beta * p + gamma * p ^ 2))

/-- При beta ≥ 0, gamma > 0 и p > 0 гибель на шаг строго положительна. -/
theorem hd_pos (beta gamma p : ℝ) (hp : 0 < p) (hgamma : 0 < gamma)
    (hbeta : 0 ≤ beta) : 0 < hd beta gamma p := by
  have hgp : 0 < gamma * p ^ 2 := mul_pos hgamma (pow_pos hp 2)
  have hbp : 0 ≤ beta * p := mul_nonneg hbeta (le_of_lt hp)
  unfold hd
  linarith

theorem horSurv_pos (a0 beta gamma CAP p : ℝ) : 0 < horSurv a0 beta gamma CAP p := by
  unfold horSurv
  exact Real.exp_pos _

/-- Монотонность анзаца (D-Q7m): при положительной гибели на шаг выживание СТРОГО
убывает с горизонтом: длинная жизнь — меньше шансов дожить, при той же
кривой по p. Это следствие формы horSurv (exp с отрицательным CAP-множителем),
а не отдельное измерение; форма закона по p на разных горизонтах — эмпирика
D-Q7m/DQ-CAP20. -/
theorem horSurv_mono_CAP (a0 beta gamma CAP1 CAP2 p : ℝ)
    (hpos : 0 < hd beta gamma p) (hCAP : CAP1 < CAP2) :
    horSurv a0 beta gamma CAP2 p < horSurv a0 beta gamma CAP1 p := by
  unfold horSurv
  refine Real.exp_lt_exp.mpr ?_
  rw [show beta * p + gamma * p ^ 2 = hd beta gamma p from rfl]
  have h2 : CAP1 * hd beta gamma p < CAP2 * hd beta gamma p :=
    mul_lt_mul_of_pos_right hCAP hpos
  linarith

/-- Следствие анзаца (ring-раскрытие скобок, P-050): horSurv с CAP-структурой =
квадратичный закон хвоста (TailLaw) с коэффициентами B = CAP·beta,
C = CAP·gamma. Линейность коэффициентов по CAP — тождество формы анзаца,
а не теорема о мире; эмпирически B,C ∝ CAP держится асимптотически
(CAP ≥ 400, FINDING-MATH-TC-CAP-dense). -/
theorem scale_split (a0 beta gamma CAP p : ℝ) :
    horSurv a0 beta gamma CAP p
      = Real.exp (a0 - (CAP * beta) * p - (CAP * gamma) * p ^ 2) := by
  unfold horSurv
  exact congrArg Real.exp (by ring)

/-- Лог-наклон по p при фиксированном горизонте: средняя гибель на шаг
между p1 и p2 равна (beta + gamma*(p1+p2))*(p2−p1), помноженная на CAP. -/
theorem ln_slope (a0 beta gamma CAP p1 p2 : ℝ) :
    Real.log (horSurv a0 beta gamma CAP p2 / horSurv a0 beta gamma CAP p1)
      = -CAP * ((beta + gamma * (p1 + p2)) * (p2 - p1)) := by
  unfold horSurv
  rw [Real.log_div (Real.exp_ne_zero _) (Real.exp_ne_zero _), Real.log_exp, Real.log_exp]
  ring

/-- Скейлинг-инвариант при удвоении горизонта (CAP → 2·CAP): если
B, C ∝ CAP (scale_split), то C·B² растёт в 2³ = 8 раз: жёсткость хвоста
кубична по горизонту. Инвариант C·B² ≈ 430 (TailLaw) — свойство ИМЕННО
CAP = 400, между горизонтами не переносится. -/
theorem cb2_doubling (B C : ℝ) : (2 * C) * (2 * B) ^ 2 = 8 * (C * B ^ 2) := by
  ring

/-- Числовой мост D-Q7m (норм_чис): B800/2 = 12.172515/2 = 6.0863 против
замороженного B400 = 6.120862 — расхождение ≤ 0.05 (−0.57%): линейность B
по CAP на замороженных фитах. -/
theorem b_half : (6.070862:ℝ) ≤ 12.172515 / 2 ∧ 12.172515 / 2 ≤ (6.170862:ℝ) := by
  constructor <;> norm_num

/-- Числовой мост D-Q7m: C800/2 = 225.5238 против C400 = 225.9256 —
расхождение ≤ 0.5 (−0.18%): линейность C по CAP. -/
theorem c_half : (225.425592:ℝ) ≤ 451.047651 / 2 ∧ 451.047651 / 2 ≤ (226.425592:ℝ) := by
  constructor <;> norm_num

/-- Числовой мост D-Q7m: инвариант жёсткости на ШАГ gamma·beta² =
(C/CAP)·(B/CAP)² ∈ [1.30e-4, 1.33e-4] на CAP = 400: 1.3225e-4. -/
theorem gb2_cap400 : (0.0001305:ℝ) ≤ 0.56481398 * (0.015302155:ℝ) ^ 2
    ∧ 0.56481398 * (0.015302155:ℝ) ^ 2 ≤ (0.000134:ℝ) := by
  constructor <;> norm_num

/-- Числовой мост D-Q7m: gamma·beta² на CAP = 800: 1.3054e-4 — в том же
окне [1.30e-4, 1.33e-4], что и CAP = 400: инвариант жёсткости на шаг
(в пределах лог-поправки переходного режима). -/
theorem gb2_cap800 : (0.0001305:ℝ) ≤ 0.56380956 * (0.01521564:ℝ) ^ 2
    ∧ 0.56380956 * (0.01521564:ℝ) ^ 2 ≤ (0.000134:ℝ) := by
  constructor <;> norm_num

/-- Числовой мост D-Q7m: gamma·beta² на CAP = 200: 1.2529e-4 — ВНЕ окна
больших горизонтов [1.30e-4, 1.33e-4]: переходный режим малых CAP,
одно-модовая модель там неполна (замороженный фит CAP200: B=2.967556,
C=113.822507; maxrel фита 0.36% против 0.12% на 400/800). -/
theorem gb2_cap200_trans : (0.000124:ℝ) ≤ 0.569112535 * (0.014837778:ℝ) ^ 2
    ∧ 0.569112535 * (0.014837778:ℝ) ^ 2 ≤ (0.000126:ℝ) := by
  constructor <;> norm_num

#print axioms hd_pos
#print axioms horSurv_pos
#print axioms horSurv_mono_CAP
#print axioms scale_split
#print axioms ln_slope
#print axioms cb2_doubling
#print axioms b_half
#print axioms c_half
#print axioms gb2_cap400
#print axioms gb2_cap800
#print axioms gb2_cap200_trans
end Medium
