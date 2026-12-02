import Mathlib

/-!
# MonitorGap — мониторинг против формы (D-Q7k)

Гэп гауссовых ступеней PjQ2 (D-Q7j) расщеплён в D-Q7k точно и без свободных
параметров тождеством

  P_ex - P_bm2 = ФОРМА + МОНИТОРИНГ,
  ФОРМА = P_ex - P_gd (точный закон против гаусса с теми же моментами),
  МОНИТОРИНГ = P_gd - P_bm2 (per-step проверка против непрерывного барьера).

Замороженный итог (21 ячейка, predictions_dq7k.json): ФОРМА +0.0006 (0.3%),
МОНИТОРИНГ +0.2049 (99.7%); DkQ1 21/21 PASS, z от -1.64 до +1.73.

Формализованы структурные ядра:

- биномасса закона на равномерной сетке (машина C-GD): неотрицательность при
  монотонном CDF, телескопическая сумма = масса в полосе, kept >= 1 - eps;
- мониторинг как множество проверяемых моментов: выживание монотонно по
  множеству проверок; per-step — худший дискретный мониторинг; значение в
  НЕпроверяемый момент не влияет (вылазка вне проверок прощается — ядро
  механизма D-Q7k); условия строгого разрыва (атом вылазки);
- тождество разложения, доминирование мониторинга (>= 99% => форма <= 1%);
- числовые якоря: 455/473 >= 19/20 (якорь p = 0.09), 2/685 <= 1/100 (21 ячейка).

Вариант для laws/Medium: import-строка убирается при интеграции.
-/

set_option autoImplicit false

namespace Medium

open MeasureTheory

/-! ## Часть 1: биномасса на сетке (машина C-GD) -/

/-- Ячейка `j` равномерной сетки с шагом `h`: масса закона с CDF `F` в отрезке
[((j - K) - 1/2)h, ((j - K) + 1/2)h]; `j = 0..2K` покрывает полосу +-K*h
(в теории D-Q7k: гауссовы приращения N(mu_eff, sd_eff^2), h = 0.001, K = 1500). -/
noncomputable def gaussBin (F : ℝ → ℝ) (h : ℝ) (K : ℕ) (j : ℕ) : ℝ :=
  F (((j : ℝ) + 1/2 - (K : ℝ)) * h) - F (((j : ℝ) - 1/2 - (K : ℝ)) * h)

/-- Биномасса неотрицательна при монотонном CDF и положительном шаге. -/
theorem gaussBin_nonneg (F : ℝ → ℝ) (h : ℝ) (K j : ℕ) (hF : Monotone F) (hpos : 0 < h) :
    0 ≤ gaussBin F h K j := by
  have hle : ((j : ℝ) - 1/2 - (K : ℝ)) * h ≤ ((j : ℝ) + 1/2 - (K : ℝ)) * h := by
    have h1 : (j : ℝ) - 1/2 - (K : ℝ) ≤ (j : ℝ) + 1/2 - (K : ℝ) := by linarith
    exact mul_le_mul_of_nonneg_right h1 (le_of_lt hpos)
  exact sub_nonneg.mpr (hF hle)

/-- Телескоп по range (свой: сумма последовательных разностей). -/
theorem telescope_range (g : ℕ → ℝ) (n : ℕ) :
    ∑ i ∈ Finset.range n, (g (i + 1) - g i) = g n - g 0 := by
  induction n with
  | zero => simp
  | succ n ih =>
      rw [Finset.sum_range_succ]
      linarith

/-- Телескоп: сумма биномасс по полосе = масса закона в [-(K+1/2)h, (K+1/2)h]
(kept-проверка теории D-Q7k; для гауссианы при umax = (K+1/2)h >= 10 sigma
хвост < 1e-23, kept = 1.00000000). -/
theorem gaussBin_sum (F : ℝ → ℝ) (h : ℝ) (K : ℕ) :
    ∑ j ∈ Finset.range (2 * K + 1), gaussBin F h K j
      = F (((K : ℝ) + 1/2) * h) - F (-((K : ℝ) + 1/2) * h) := by
  set f : ℕ → ℝ := fun i => F (((i : ℝ) - 1/2 - (K : ℝ)) * h) with hf
  have key : ∀ j, gaussBin F h K j = f (j + 1) - f j := by
    intro j
    simp only [gaussBin, hf]
    have e : (((j + 1 : ℕ) : ℝ) - 1/2 - (K : ℝ)) * h = ((j : ℝ) + 1/2 - (K : ℝ)) * h := by
      push_cast; ring
    rw [e]
  simp only [key]
  rw [telescope_range]
  have e1 : f (2 * K + 1) = F (((K : ℝ) + 1/2) * h) := by
    simp only [hf]
    have e : (((2 * K + 1 : ℕ) : ℝ) - 1/2 - (K : ℝ)) * h = ((K : ℝ) + 1/2) * h := by
      push_cast; ring
    rw [e]
  have e2 : f 0 = F (-((K : ℝ) + 1/2) * h) := by
    simp only [hf]
    have e : (((0 : ℕ) : ℝ) - 1/2 - (K : ℝ)) * h = -((K : ℝ) + 1/2) * h := by
      push_cast; ring
    rw [e]
  rw [e1, e2]

/-- Полнота дискретизации (kept >= 1 - eps): хвосты CDF за границей полосы
ограничивают потерю массы суммой хвостов. -/
theorem kept_bound (F : ℝ → ℝ) (h : ℝ) (K : ℕ) (ε : ℝ)
    (t1 : F (-((K : ℝ) + 1/2) * h) ≤ ε / 2)
    (t2 : 1 - ε / 2 ≤ F (((K : ℝ) + 1/2) * h)) :
    1 - ε ≤ ∑ j ∈ Finset.range (2 * K + 1), gaussBin F h K j := by
  rw [gaussBin_sum]
  linarith

/-! ## Часть 2: мониторинг как множество проверок -/

/-- Событие выживания при мониторинге `S`: траектория `X` находится в полосе `A`
во все ПРОВЕРЯЕМЫЕ моменты (per-step: S = каждый шаг; непрерывный барьер C-BM2 —
предел измельчения S). -/
def survEvent {Ω : Type*} (X : ℕ → Ω → ℝ) (A : Set ℝ) (S : Finset ℕ) : Set Ω :=
  ⋂ k ∈ S, X k ⁻¹' A

theorem mem_survEvent {Ω : Type*} (X : ℕ → Ω → ℝ) (A : Set ℝ) (S : Finset ℕ) (ω : Ω) :
    ω ∈ survEvent X A S ↔ ∀ k ∈ S, X k ω ∈ A := by
  simp [survEvent]

/-- Ядро D-Q7k: расширенный мониторинг сужает событие выживания. -/
theorem survEvent_mono {Ω : Type*} (X : ℕ → Ω → ℝ) (A : Set ℝ) (S S' : Finset ℕ)
    (hss : S ⊆ S') : survEvent X A S' ⊆ survEvent X A S := by
  intro ω hω
  rw [mem_survEvent] at hω ⊢
  exact fun k hk => hω k (hss hk)

theorem measurableSet_survEvent {Ω : Type*} [MeasurableSpace Ω] (X : ℕ → Ω → ℝ) (A : Set ℝ)
    (S : Finset ℕ) (hm : ∀ k, Measurable (X k)) (hA : MeasurableSet A) :
    MeasurableSet (survEvent X A S) :=
  Set.Finite.measurableSet_biInter (Finset.finite_toSet S) (fun k _ => hm k hA)

/-- Выживание монотонно по мониторингу: кто проверяется чаще — выживает меньше
(непрерывный барьер = предел измельчения проверок => минимум выживания; в D-Q7k
именно это дало 99.7% гэпа гауссовых ступеней PjQ2). -/
theorem surv_mono {Ω : Type*} [MeasurableSpace Ω] (μ : Measure Ω) (X : ℕ → Ω → ℝ) (A : Set ℝ)
    (S S' : Finset ℕ) (hss : S ⊆ S') :
    μ (survEvent X A S') ≤ μ (survEvent X A S) :=
  measure_mono (survEvent_mono X A S S' hss)

/-- Per-step — худший дискретный мониторинг: проверка КАЖДОГО шага оставляет
не больше выживания, чем проверка каждого второго (дискретная тень механизма
D-Q7k: измельчение проверок убивает вылазки, которые per-step прощает). -/
theorem perstep_kills_more {Ω : Type*} [MeasurableSpace Ω] (μ : Measure Ω) (X : ℕ → Ω → ℝ)
    (A : Set ℝ) (N : ℕ) :
    μ (survEvent X A (Finset.range (N + 1)))
      ≤ μ (survEvent X A (Finset.filter (fun k => k % 2 = 0) (Finset.range (N + 1)))) :=
  measure_mono (survEvent_mono X A _ _ (Finset.filter_subset _ _))

/-- Вылазка в НЕпроверяемый момент не влияет на выживание: замена траектории
в непроверяемом индексе не меняет событие выживания (per-step прощает вылазки
короче шага — то, чего не прощает непрерывный барьер C-BM2). -/
theorem survEvent_update_unchecked {Ω : Type*} (X : ℕ → Ω → ℝ) (A : Set ℝ) (S : Finset ℕ)
    (k : ℕ) (hk : k ∉ S) (g : Ω → ℝ) :
    survEvent (Function.update X k g) A S = survEvent X A S := by
  ext ω
  simp only [mem_survEvent]
  constructor
  · intro h k' hk'
    have hne : k' ≠ k := by intro c; subst c; exact hk hk'
    have hx := h k' hk'
    rw [Function.update_of_ne hne] at hx
    exact hx
  · intro h k' hk'
    have hne : k' ≠ k := by intro c; subst c; exact hk hk'
    rw [Function.update_of_ne hne]
    exact h k' hk'

/-- Строгий разрыв мониторинга: атом вылазки положительной меры (вылазка в момент,
проверяемый только finer-мониторингом) даёт строгое неравенство выживаний. -/
theorem monitor_gap_strict {Ω : Type*} [MeasurableSpace Ω] (μ : Measure Ω) (X : ℕ → Ω → ℝ)
    (A : Set ℝ)
    (S S' : Finset ℕ) (hss : S ⊆ S')
    (B : Set Ω) (hBm : MeasurableSet B)
    (hB : B ⊆ survEvent X A S \ survEvent X A S') (hpos : 0 < μ B) :
    μ (survEvent X A S') < μ (survEvent X A S) := by
  have sub1 : survEvent X A S' ⊆ survEvent X A S := survEvent_mono X A S S' hss
  have hdisj : Disjoint (survEvent X A S') B := by
    rw [Set.disjoint_iff]
    intro x hx
    exact absurd hx.1 ((hB hx.2).2)
  have hU : survEvent X A S' ∪ B ⊆ survEvent X A S :=
    Set.union_subset sub1 (fun x hx => (hB hx).1)
  -- calc доказывает ВЕРХНЮЮ оценку μ(S) ≥ μ(S')+B; цель — строгое неравенство в другую
  -- сторону. Поэтому have, а не calc: из ≥ и hpos : 0 < μ B следует строгое >.
  -- linarith в этом окружении СЛОМАН (AGENTS.md), берём nlinarith.
  have hge : μ (survEvent X A S) ≥ μ (survEvent X A S' ∪ B) := measure_mono hU
  have hsum : μ (survEvent X A S' ∪ B) = μ (survEvent X A S') + μ B :=
    measure_union hdisj hBm
  rw [hsum] at hge
  exact lt_of_le_of_lt (lt_add_of_pos_right _ hpos) hge

/-! ## Часть 3: тождество разложения D-Q7k -/

/-- Вклад ФОРМЫ закона приращения: точный закон против гаусса с теми же моментами
при одинаковом per-step мониторинге (D-Q7k: +0.0006 по 21 ячейке, 0.3% гэпа). -/
def shapeC (Pex Pgd : ℝ) : ℝ := Pex - Pgd

/-- Вклад МОНИТОРИНГА: per-step проверка против непрерывного барьера при
одинаковом гауссовом законе (D-Q7k: +0.2049 по 21 ячейке, 99.7% гэпа). -/
def monC (Pgd Pbm2 : ℝ) : ℝ := Pgd - Pbm2

/-- Тождество разложения: гэп гауссовой ступени = ФОРМА + МОНИТОРИНГ. -/
theorem decomp_identity (Pex Pgd Pbm2 : ℝ) :
    shapeC Pex Pgd + monC Pgd Pbm2 = Pex - Pbm2 := by
  simp only [shapeC, monC]
  ring

/-- Доминирование мониторинга: если МОНИТОРИНГ >= 99% гэпа, то ФОРМА <= 1% гэпа
(замороженный итог D-Q7k: 99.7% против 0.3%). -/
theorem monitoring_dominates (Pex Pgd Pbm2 : ℝ)
    (hmon : 99 / 100 * (Pex - Pbm2) ≤ monC Pgd Pbm2) :
    shapeC Pex Pgd ≤ 1 / 100 * (Pex - Pbm2) := by
  have e : shapeC Pex Pgd = (Pex - Pbm2) - monC Pgd Pbm2 := by
    simp only [shapeC, monC]
    ring
  have e2 : (Pex - Pbm2) - 99 / 100 * (Pex - Pbm2) = 1 / 100 * (Pex - Pbm2) := by ring
  rw [e]
  linarith

/-! ## Часть 4: числовые якоря D-Q7k -/

/-- Якорь p = 0.09 (заморозка D-Q7k): мон = 0.02275, тот = 0.02365,
доля мониторинга 2275/2365 = 455/473 >= 95%. -/
theorem anchor_mon_share : (19 : ℚ) / 20 ≤ 455 / 473 := by norm_num

/-- Сумма по 21 ячейке: доля формы 0.0006/0.2055 = 6/2055 = 2/685 <= 1%. -/
theorem shape_share_21cells : (2 : ℚ) / 685 ≤ 1 / 100 := by norm_num


#print axioms gaussBin_sum
#print axioms kept_bound
#print axioms surv_mono
#print axioms perstep_kills_more
#print axioms survEvent_update_unchecked
#print axioms monitor_gap_strict
#print axioms decomp_identity
#print axioms monitoring_dominates
#print axioms anchor_mon_share
#print axioms shape_share_21cells
end Medium
