import Mathlib
set_option autoImplicit false
namespace Medium

/-! ## TailLaw: квадратичный закон хвоста D-Q7l (асимптотика P(p)) -/
/-- Локальный показатель гибели: `kappa B C p = B + 2*C*p`. Замороженный закон
D-Q7l (gb=0.4): каппа растёт ЛИНЕЙНО с давлением p (эмпирика: 48.7 → 85.9 на
[0.09, 0.18]); «экспоненциальный распад» (постоянная каппа) опровергнут
измерениями D-Q7l (LlQ1 11/11, LlQ2 4/4). Форма закона феноменологическая:
выведена на DP-теории и подтверждена out-of-sample, из первых принципов не
выведена (NOT-CLAIMED: глубже p=0.17 не измерено). -/
def kappa (B C p : ℝ) : ℝ := B + 2 * C * p

/-- Квадратичный закон хвоста D-Q7l: `quadSurv A B C p = exp (A − B*p − C*p²)`.
Замороженные коэффициенты (gb=0.4, d=0.001, фит по теории [0.10, 0.15]):
A = 0.385916, B = 6.120862, C = 225.925592. -/
noncomputable def quadSurv (A B C p : ℝ) : ℝ := Real.exp (A - B * p - C * p ^ 2)

/-- При C > 0 локальный показатель каппа строго растёт по p: прирост каппы
между p1 и p2 равен 2*C*(p2 − p1). -/
theorem kappa_diff (B C p1 p2 : ℝ) :
    kappa B C p2 - kappa B C p1 = 2 * C * (p2 - p1) := by
  unfold kappa
  ring

theorem kappa_lt (B C p1 p2 : ℝ) (hC : 0 < C) (hp : p1 < p2) :
    kappa B C p1 < kappa B C p2 := by
  have h2 : (0:ℝ) < 2 * C := mul_pos two_pos hC
  have h3 : (0:ℝ) < 2 * C * (p2 - p1) := mul_pos h2 (sub_pos.mpr hp)
  have h4 : kappa B C p2 - kappa B C p1 = 2 * C * (p2 - p1) := kappa_diff B C p1 p2
  linarith

/-- Строгая монотонность каппы: хвост P(p) СУПЕРэкспоненциален (D-Q7l). -/
theorem kappa_strictMono (B C : ℝ) (hC : 0 < C) : StrictMono (kappa B C) := by
  intro p1 p2 hp
  exact kappa_lt B C p1 p2 hC hp

theorem quadSurv_pos (A B C p : ℝ) : 0 < quadSurv A B C p := by
  unfold quadSurv
  exact Real.exp_pos _

/-- Лог-наклон хвоста между двумя давлениями: ln(P(p2)/P(p1)) =
−(B + C*(p1+p2))*(p2 − p1); средняя каппа на отрезке. -/
theorem quad_log_slope (A B C p1 p2 : ℝ) :
    Real.log (quadSurv A B C p2 / quadSurv A B C p1)
      = -(B + C * (p1 + p2)) * (p2 - p1) := by
  unfold quadSurv
  rw [Real.log_div (Real.exp_ne_zero _) (Real.exp_ne_zero _), Real.log_exp, Real.log_exp]
  ring

/-- СУПЕРэкспоненциальная граница хвоста: доля выживших падает от p1 к p2 не
медленнее, чем exp(−каппа(p1)*(p2 − p1)) — с ЛОКАЛЬНЫМ показателем в начальной
точке. Следствие анзаца quadSurv (P-050); на измеренной области p ∈ [0.09, 0.18]
оно опровергает «экспоненциальный распад» D-Q7l: при C > 0 хвост убывает
быстрее любой экспоненты с фиксированным показателем. -/
theorem superexp_bound (A B C p1 p2 : ℝ) (hC : 0 < C) (hp : p1 ≤ p2) :
    quadSurv A B C p2 / quadSurv A B C p1
      ≤ Real.exp (-(kappa B C p1) * (p2 - p1)) := by
  have hdp : (0:ℝ) ≤ p2 - p1 := sub_nonneg.mpr hp
  have hC2 : (0:ℝ) ≤ C * (p2 - p1) * (p2 - p1) :=
    mul_nonneg (mul_nonneg (le_of_lt hC) hdp) hdp
  unfold quadSurv
  rw [← Real.exp_sub]
  refine Real.exp_le_exp.mpr ?_
  rw [show kappa B C p1 = B + 2 * C * p1 from rfl]
  have hkey : (A - B * p2 - C * p2 ^ 2) - (A - B * p1 - C * p1 ^ 2)
      - (-(B + 2 * C * p1) * (p2 - p1)) = -C * (p2 - p1) * (p2 - p1) := by ring
  linarith

/-- Строгая версия: при p1 < p2 и C > 0 хвост убывает СТРОГО быстрее
локальной экспоненты (добавка C*(p2 − p1)² > 0). -/
theorem superexp_strict (A B C p1 p2 : ℝ) (hC : 0 < C) (hp : p1 < p2) :
    quadSurv A B C p2 / quadSurv A B C p1
      < Real.exp (-(kappa B C p1) * (p2 - p1)) := by
  have hdp : (0:ℝ) < p2 - p1 := sub_pos.mpr hp
  have hC2 : (0:ℝ) < C * (p2 - p1) * (p2 - p1) :=
    mul_pos (mul_pos hC hdp) hdp
  unfold quadSurv
  rw [← Real.exp_sub]
  refine Real.exp_lt_exp.mpr ?_
  rw [show kappa B C p1 = B + 2 * C * p1 from rfl]
  have hkey : (A - B * p2 - C * p2 ^ 2) - (A - B * p1 - C * p1 ^ 2)
      - (-(B + 2 * C * p1) * (p2 - p1)) = -C * (p2 - p1) * (p2 - p1) := by ring
  nlinarith

/-- Числовой мост D-Q7l (gb=0.2): жёсткость хвоста C*B² внутри [428, 432]
(B_model = 0.98 + gb = 1.18; замороженный фит C = 307.873053). Инвариант
C·B² ≈ 430 по трём колонкам gb (измеренный разброс 0.366% — дрейф оси g
гейта MATH-TC, не ≤ 0.3%) — жёсткость хвоста
управляется сжатием шума: C ∝ 1/B², как и var_eff ∝ p²/B². -/
theorem cb2_gb02 : (428:ℝ) ≤ 307.873053 * (1.18:ℝ) ^ 2
    ∧ 307.873053 * (1.18:ℝ) ^ 2 ≤ (432:ℝ) := by
  constructor <;> norm_num

/-- Числовой мост D-Q7l (gb=0.4): C = 225.925592, B_model = 1.38. -/
theorem cb2_gb04 : (428:ℝ) ≤ 225.925592 * (1.38:ℝ) ^ 2
    ∧ 225.925592 * (1.38:ℝ) ^ 2 ≤ (432:ℝ) := by
  constructor <;> norm_num

/-- Числовой мост D-Q7l (gb=0.8): C = 135.473549, B_model = 1.78. -/
theorem cb2_gb08 : (428:ℝ) ≤ 135.473549 * (1.78:ℝ) ^ 2
    ∧ 135.473549 * (1.78:ℝ) ^ 2 ≤ (432:ℝ) := by
  constructor <;> norm_num

/-- Замороженный эндпоинт каппы (gb=0.4), левый край диапазона:
каппа(0.09) = 6.120862 + 2*C*0.09 ∈ [46, 47] (точное значение 46.787). -/
theorem kappa_frozen_lo : (46:ℝ) ≤ 6.120862 + 2 * 225.925592 * 0.09
    ∧ 6.120862 + 2 * 225.925592 * 0.09 ≤ (47:ℝ) := by
  constructor <;> norm_num

/-- Замороженный эндпоинт каппы (gb=0.4), правый край диапазона:
каппа(0.18) = 6.120862 + 2*C*0.18 ∈ [87, 88] (точное значение 87.454) —
рост ~40 на [0.09, 0.18]; измеренные локальные наклоны 48.7..85.9 согласованы. -/
theorem kappa_frozen_hi : (87:ℝ) ≤ 6.120862 + 2 * 225.925592 * 0.18
    ∧ 6.120862 + 2 * 225.925592 * 0.18 ≤ (88:ℝ) := by
  constructor <;> norm_num

#print axioms kappa_diff
#print axioms kappa_lt
#print axioms kappa_strictMono
#print axioms quadSurv_pos
#print axioms quad_log_slope
#print axioms superexp_bound
#print axioms superexp_strict
#print axioms cb2_gb02
#print axioms cb2_gb04
#print axioms cb2_gb08
#print axioms kappa_frozen_lo
#print axioms kappa_frozen_hi
end Medium
