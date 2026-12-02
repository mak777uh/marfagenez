/-
# Накопленный риск и моменты времени жизни (F-001)

Формула F-001 вводит не «вероятность смерти», а **накопленный риск**

    H(t) = ∫₀ᵗ μ(s) ds,      μ(t) = μ₀ + λ·δ·t

и правило: смерть наступает в момент T, когда H(T) = 1. Тогда

    S(t) = exp(−H(t))

— доля живых к моменту t.

Главное, что нужно зафиксировать формально: **H(T) = 1 — это не среднее время
жизни.** Для постоянного риска (λ = 0) момент H = 1 равен 1/μ₀, и вероятность
дожить до него равна exp(−1) ≈ 0.3679, то есть это 63.2-й процентиль. Медиана
равна ln 2 / μ₀ и меньше. Среднее тоже равно 1/μ₀, но это совпадение постоянного
риска: при λ > 0 момент H = 1 и среднее расходятся.

Модель: μ₀ ≥ 0 — базовый риск, λ·δ ≥ 0 — линейный рост риска со временем.
Единицы: μ — 1/время, H — безразмерно, t — время.

Связь с F-004 и F-021: F-001 задаёт, *когда* форма перестаёт существовать;
F-004 — при каком масштабе она ещё платёжеспособна; F-021 — как делится поток
при нехватке. Это разные механизмы, и отождествлять их по именам переменных
нельзя.
-/
import Mathlib

open MeasureTheory

namespace Medium

noncomputable section

/-- Накопленный риск `H(t) = μ₀·t + λ·δ·t²/2`. -/
def cumHazard (mu0 lam delta t : ℝ) : ℝ :=
  mu0 * t + lam * delta * t ^ 2 / 2

/-- Доля живых к моменту `t`: `S(t) = exp(−H(t))`. -/
def survival (mu0 lam delta t : ℝ) : ℝ :=
  Real.exp (-(cumHazard mu0 lam delta t))

@[simp] theorem cumHazard_zero (mu0 lam delta : ℝ) : cumHazard mu0 lam delta 0 = 0 := by
  simp [cumHazard]

@[simp] theorem survival_zero (mu0 lam delta : ℝ) : survival mu0 lam delta 0 = 1 := by
  simp [survival]

theorem survival_pos (mu0 lam delta t : ℝ) : 0 < survival mu0 lam delta t :=
  Real.exp_pos _

theorem survival_le_one (mu0 lam delta t : ℝ) (h0 : 0 ≤ mu0) (hl : 0 ≤ lam * delta)
    (ht : 0 ≤ t) : survival mu0 lam delta t ≤ 1 := by
  unfold survival
  apply Real.exp_le_one_iff.mpr
  unfold cumHazard
  have : 0 ≤ lam * delta * t ^ 2 / 2 := by positivity
  nlinarith

/-- При неотрицательном риске накопленный риск не убывает. -/
theorem cumHazard_mono (mu0 lam delta : ℝ) (h0 : 0 ≤ mu0) (hl : 0 ≤ lam * delta) :
    MonotoneOn (cumHazard mu0 lam delta) (Set.Ici (0 : ℝ)) := by
  intro a ha b hb hab
  rw [Set.mem_Ici] at ha hb
  have hfac : cumHazard mu0 lam delta b - cumHazard mu0 lam delta a
      = (b - a) * (mu0 + lam * delta * (a + b) / 2) := by
    unfold cumHazard; ring
  have hsum : 0 ≤ (a + b) / 2 := by linarith
  have hprod : 0 ≤ lam * delta * ((a + b) / 2) := mul_nonneg hl hsum
  have hnonneg : 0 ≤ (b - a) * (mu0 + lam * delta * (a + b) / 2) := by
    apply mul_nonneg (by linarith)
    nlinarith
  linarith

/-- Доля живых не возрастает: смерть необратима в этой модели. -/
theorem survival_antitone (mu0 lam delta : ℝ) (h0 : 0 ≤ mu0) (hl : 0 ≤ lam * delta) :
    AntitoneOn (survival mu0 lam delta) (Set.Ici (0 : ℝ)) := by
  intro a ha b hb hab
  rw [Set.mem_Ici] at ha hb
  unfold survival
  apply Real.exp_le_exp.mpr
  have := cumHazard_mono mu0 lam delta h0 hl ha hb hab
  linarith

/-- Для постоянного риска момент `H = 1` равен `1/μ₀`. -/
theorem hazard_one_time {mu0 : ℝ} (h : 0 < mu0) :
    cumHazard mu0 0 0 (1 / mu0) = 1 := by
  unfold cumHazard
  field_simp
  ring

/-- В этот момент жива доля `exp(−1) ≈ 0.3679`, то есть умерли 63.2 %. -/
theorem survival_at_hazard_one {mu0 : ℝ} (h : 0 < mu0) :
    survival mu0 0 0 (1 / mu0) = Real.exp (-1) := by
  unfold survival
  rw [hazard_one_time h]

/-- Медиана времени жизни при постоянном риске: `ln 2 / μ₀`. -/
theorem median_time {mu0 : ℝ} (h : 0 < mu0) :
    survival mu0 0 0 (Real.log 2 / mu0) = 1 / 2 := by
  unfold survival cumHazard
  have hmul : mu0 * (Real.log 2 / mu0) = Real.log 2 := by field_simp
  rw [hmul]
  simp only [zero_mul, zero_div, add_zero]
  rw [Real.exp_neg, Real.exp_log (by norm_num : (0 : ℝ) < 2)]
  norm_num

/-- Медиана строго меньше момента `H = 1`: `ln 2 < 1`. -/
theorem median_lt_hazard_one {mu0 : ℝ} (h : 0 < mu0) :
    Real.log 2 / mu0 < 1 / mu0 := by
  have hlt : Real.log 2 < 1 := by
    have h2 := Real.log_lt_sub_one_of_pos (by norm_num : (0 : ℝ) < 2) (by norm_num)
    linarith
  exact div_lt_div_of_pos_right hlt h

/-- Среднее время жизни при постоянном риске: `∫₀^∞ S(t) dt = 1/μ₀`. -/
theorem mean_lifetime {mu0 : ℝ} (h : 0 < mu0) :
    ∫ t in Set.Ioi (0 : ℝ), survival mu0 0 0 t = 1 / mu0 := by
  have hfun : (fun t => survival mu0 0 0 t) = fun t => Real.exp ((-mu0) * t) := by
    funext t; unfold survival cumHazard; ring_nf
  rw [hfun, integral_exp_mul_Ioi (by linarith), mul_zero, Real.exp_zero]
  field_simp

/-- Совпадение момента `H = 1` со средним — свойство постоянного риска, а
не общий факт: и то и другое равно `1/μ₀`. -/
theorem hazard_one_time_eq_mean {mu0 : ℝ} (h : 0 < mu0) :
    1 / mu0 = ∫ t in Set.Ioi (0 : ℝ), survival mu0 0 0 t := by
  rw [mean_lifetime h]

end

end Medium
