import Medium.DriftRace
import Medium.EdgeWidth
import Medium.DriftAtlas
import Medium.DriftKernel
import Medium.MonitorGap
import Medium.TailLaw
import Medium.CapScale
import Medium.ShockShape

set_option autoImplicit false

namespace Medium

/-!
# Dq7Chain — цепочка DQ7I→N в Lean: ширина гонки, мониторинг, показатель хвоста

Задача T7 (`docs/audit/2026-12-02-PLAN.md`). Шесть модулей об одной
диффузионной гонке (`DriftRace`, `EdgeWidth`, `DriftAtlas`, `DriftKernel`,
`MonitorGap`, `TailLaw`) до сих пор были одиночками: их никто не импортировал,
то есть каждое утверждение жило само по себе, без единой склейки. Здесь они
сшиты — и сшиты утверждениями, которых до сих пор не было, а не
переименованием существующих определений.

## Часть 1. Ширина гонки как координата закона хвоста (`DriftRace` × `TailLaw`)

`DriftRace.driftRaceWidth zq p = zq·√2/10·p` — ширина ЛИНЕЙНА по шумовому
масштабу `p`; `TailLaw.quadSurv A B C p = exp (A − B·p − C·p²)` — квадратичный
закон хвоста по тому же `p`. Пока это два модуля об одной величине с разных
сторон. Подстановка ширины в закон хвоста (`quadSurv_width`) даёт закон хвоста
в КООРДИНАТЕ ШИРИНЫ: показатель остаётся квадратичным, коэффициенты
`B_w = 10·B/(zq·√2)`, `C_w = 50·C/zq²`. Локальный показатель в единицах ширины
(`kappa_width_scale`) равен `10/(zq·√2)` наблюдаемого, жёсткость хвоста `C·B²`
(инвариант D-Q7l ≈ 430, `TailLaw.cb2_gb04`) переезжает в ширину множителем
`2500/zq⁴` (`cb2_width_invariant`), а сверхэкспоненциальность
(`TailLaw.superexp_strict`) переносится дословно (`superexp_width`), потому что
показатель на единицу ширины и приращение ширины сокращаются ровно.

Это композиция, а не переименование: правая часть `quadSurv_width` не
встречается ни в одном из шести модулей, и держится она ровно на том, что `w`
ЛИНЕЙНО по `p` с ИЗВЕСТНЫМ коэффициентом.

## Часть 2. Семантика мониторинга и горизонт (`MonitorGap` × `CapScale` × `TailLaw`)

`MonitorGap` определяет выживание как «траектория в полосе во все ПРОВЕРЯЕМЫЕ
моменты» и доказывает, что измельчение проверок только сужает событие
(`surv_mono`). Отсюда следует, что внутри горизонта из N шагов худший
мониторинг — пошаговый (`perstep_worst_in_horizon`): любой набор проверок
внутри `range (N+1)` оставляет не меньше выживания, чем проверка каждого шага.

`CapScale.horSurv a0 β γ CAP p = exp (a0 − CAP·(β·p + γ·p²))` пишет горизонт
МНОЖИТЕЛЕМ. T6 (`TailCapComposition`) показал, что из-за этого «B, C ∝ CAP» —
определение β и γ, а не закон, и назвал недостающее: горизонт как ЧИСЛО ШАГОВ.
Вот эта арифметика (`checks_horizon`): N проверяемых шагов с одинаковой
пер-шаговой выживаемостью `exp (−hd β γ p)` дают ровно `horSurv 0 β γ N p` —
горизонт получается СЧЁТОМ шагов, а не свободным множителем. Подстановка в
`TailLaw` (`checks_quadratic`) даёт квадратичный показатель
`0 − N·β·p − N·γ·p²`; он убывает с числом проверок (`checks_mono`), как и
должно по `MonitorGap.surv_mono` и `CapScale.horSurv_mono_CAP`.

## Часть 3. Единицы шума: ширина, σ шага, жёсткость хвоста (`ShockShape` × `DriftKernel` × `TailLaw`)

`ShockShape.sigmaStep p B = p·√2/B` — наивный пер-шаговый σ. Его квадрат
(`sigmaStep_sq`) равен ровно `2p²/B²` — ведущему порядку `var_eff` из
`DriftKernel` (`var_bridge_*`): шкалы двух модулей совпадают, и «дисперсия» в
ядре — это квадрат σ из формы шага. Ширина гонки в единицах σ
(`width_sigma_ratio`) равна `zq·B/10` σ — постоянная доля. Квадратичный член
лог-показателя хвоста в этих единицах (`tailQuad_in_stepVar`) равен
`(C·B²/2)·σ²`: при замороженном `C·B² ≈ 430` это `215·σ²`
(`tail_stiffness_half`). Так инвариант D-Q7l перестаёт быть числом из фита и
становится множителем при пер-шаговой дисперсии.

## Часть 4. Сшивка численных шкал (`DriftAtlas` × `DriftKernel`)

`DriftAtlas.abs_sub_le_add` и общая у двух модулей шкала `10^15`: якорь атласа
(`invariant_tol_04`) и ядро дрейфа (`invariant_bridge_04`) лежат вокруг одного
`δ²/4`, значит расходятся не больше чем на сумму допусков
(`atlas_kernel_bridge_04`). Содержания о мире здесь нет — это сшивка шкал,
записанная честно как сшивка шкал.

## Чего НЕ доказано и какое определение для этого нужно

«Полная» композиция «ширина гонки + семантика мониторинга ⇒ квадратичный
показатель хвоста» НЕ доказана, и подгонять её нельзя. Не хватает одного
определения, которого в репозитории нет:

  `barrierHazard (p h : ℝ) : ℝ` — вероятность пережить ОДИН проверяемый шаг
  при шумовом масштабе `p` и расстоянии до стены `h`, то есть закон первого
  прохода для той же froz-динамики dq7e2, из которой выведена ширина
  `driftRaceWidth`.

С ним композиция была бы: `w = zq·√2/10·p` (ширина) → расстояние до стены
`h` выражено через `w` (геометрия края) → `hd β γ p = −log (barrierHazard p h)`
→ `checks_quadratic`. Сейчас отсутствует среднее звено: ни `MonitorGap` (там
мониторинг — множество моментов и мера события, без функции гибели), ни
`DriftRace` (там ширина без барьера), ни `TailLaw` (там показатель без
механики) не связывают ширину с гибелью. Поэтому `hd` в `CapScale` остаётся
СВОБОДНЫМ (β, γ — параметры фита), и `checks_quadratic` доказывает арифметику
перехода «N шагов → квадратичный показатель», а не происхождение γ из ширины.
Эта честная дырка и есть результат части 2: она названа, а не закрашена.
-/

/-! ## Часть 1: ширина гонки как координата закона хвоста -/

/-- ЗАКОН ХВОСТА В КООРДИНАТЕ ШИРИНЫ. Квадратичный закон `TailLaw.quadSurv`
от шумового масштаба `p` — это тот же закон от ШИРИНЫ гонки
`DriftRace.driftRaceWidth zq p`: показатель остаётся квадратичным, коэффициенты
пересчитываются как `B_w = 10·B/(zq·√2)` и `C_w = 50·C/zq²`. Координата ширины
— линейная функция `p`, поэтому степень по `p` равна степени по `w`, а
константы переводятся. -/
theorem quadSurv_width (A B C zq p : ℝ) (hzq : zq ≠ 0) :
    quadSurv A B C p
      = Real.exp (A - (10 * B / (zq * Real.sqrt 2)) * driftRaceWidth zq p
          - (50 * C / zq ^ 2) * driftRaceWidth zq p ^ 2) := by
  have hs : Real.sqrt 2 ^ 2 = 2 := Real.sq_sqrt (by norm_num)
  have hsne : Real.sqrt 2 ≠ 0 := by positivity
  unfold quadSurv driftRaceWidth
  congr 1
  field_simp
  ring_nf
  rw [hs]
  ring

/-- Локальный показатель гибели в единицах ШИРИНЫ: `kappa` от ширины равен
`10/(zq·√2)` наблюдаемого `kappa` от `p` — то есть жёсткость на единицу
ширины отличается от жёсткости на единицу шумового масштаба постоянным
множителем (при `zq ≈ 0.6745` это 10.49). -/
theorem kappa_width_scale (B C zq p : ℝ) (hzq : zq ≠ 0) :
    kappa (10 * B / (zq * Real.sqrt 2)) (50 * C / zq ^ 2) (driftRaceWidth zq p)
      = 10 / (zq * Real.sqrt 2) * kappa B C p := by
  have hs : Real.sqrt 2 ^ 2 = 2 := Real.sq_sqrt (by norm_num)
  have hsne : Real.sqrt 2 ≠ 0 := by positivity
  unfold kappa driftRaceWidth
  field_simp
  ring_nf
  rw [hs]
  ring

/-- Жёсткость хвоста `C·B²` (инвариант D-Q7l ≈ 430, `TailLaw.cb2_gb04`) в
координате ширины: `C_w·B_w² = (2500/zq⁴)·C·B²`. Инвариант НЕ сохраняется
числом при смене координаты — он домножается на постоянную `2500/zq⁴`
(`≈ 1.2·10^4` при `zq ≈ 0.6745`); сохраняется его нормировка на `zq⁴`. -/
theorem cb2_width_invariant (B C zq : ℝ) (hzq : zq ≠ 0) :
    (50 * C / zq ^ 2) * (10 * B / (zq * Real.sqrt 2)) ^ 2
      = 2500 / zq ^ 4 * (C * B ^ 2) := by
  have hs : Real.sqrt 2 ^ 2 = 2 := Real.sq_sqrt (by norm_num)
  have hsne : Real.sqrt 2 ≠ 0 := by positivity
  field_simp
  ring_nf
  rw [hs]
  ring

/-- СВЕРХЭКСПОНЕНЦИАЛЬНОСТЬ В КООРДИНАТЕ ШИРИНЫ. Хвост падает от `w₁` к `w₂`
СТРОГО быстрее локальной экспоненты с показателем на единицу ширины
(`kappa B_w C_w w₁`): перенос `TailLaw.superexp_strict` в ширину проходит
дословно, потому что `kappa(_w)(w₁)·(w₂ − w₁) = kappa(p₁)·(p₂ − p₁)`. -/
theorem superexp_width (A B C zq p₁ p₂ : ℝ) (hzq : 0 < zq) (hC : 0 < C)
    (hp : p₁ < p₂) :
    quadSurv A B C p₂ / quadSurv A B C p₁
      < Real.exp (-(kappa (10 * B / (zq * Real.sqrt 2)) (50 * C / zq ^ 2)
              (driftRaceWidth zq p₁))
            * (driftRaceWidth zq p₂ - driftRaceWidth zq p₁)) := by
  have hzqne : zq ≠ 0 := ne_of_gt hzq
  have hk := kappa_width_scale B C zq p₁ hzqne
  have hw : driftRaceWidth zq p₂ - driftRaceWidth zq p₁
      = zq * Real.sqrt 2 / 10 * (p₂ - p₁) := by
    unfold driftRaceWidth
    ring
  have hcancel : (10 / (zq * Real.sqrt 2)) * (zq * Real.sqrt 2 / 10 * (p₂ - p₁))
      = p₂ - p₁ := by
    have h1 : (10 / (zq * Real.sqrt 2)) * (zq * Real.sqrt 2 / 10) = 1 := by
      field_simp
    rw [← mul_assoc, h1, one_mul]
  have harg : -((10 / (zq * Real.sqrt 2)) * kappa B C p₁)
        * (zq * Real.sqrt 2 / 10 * (p₂ - p₁))
      = -(kappa B C p₁ * (p₂ - p₁)) := by
    rw [show -((10 / (zq * Real.sqrt 2)) * kappa B C p₁)
          * (zq * Real.sqrt 2 / 10 * (p₂ - p₁))
        = -(kappa B C p₁
            * ((10 / (zq * Real.sqrt 2)) * (zq * Real.sqrt 2 / 10 * (p₂ - p₁)))) by ring,
      hcancel]
  rw [hw, hk, harg]
  simpa [neg_mul] using superexp_strict A B C p₁ p₂ hC hp

/-- Изолиния продукт-закона (`EdgeWidth.productCoord`) — изолиния ширины гонки:
если две точки лежат на одной линии `m·g_b = p`, то ширина у них одна и та же.
Склейка двух определений ширины: «граница выживания проходит по изолинии
произведения» (D-Q7d-v2/D-Q7e, `EdgeWidth.isoProduct_unique_gb`) и «ширина
зависит только от произведения» (`DriftRace.noiseProduct`). -/
theorem width_invariant_on_iso (zq p m gb₁ gb₂ : ℝ) (hm : m ≠ 0)
    (h₁ : productCoord m gb₁ = p) (h₂ : productCoord m gb₂ = p) :
    driftRaceWidth zq (noiseProduct m gb₁) = driftRaceWidth zq (noiseProduct m gb₂) := by
  have hg : gb₁ = gb₂ := isoProduct_unique_gb hm h₁ h₂
  rw [hg]

/-- Ниже излома модель `DriftRace.kinkWidth` (C2, `p ≤ 0.02`) есть ровно
аффинная модель `EdgeWidth.affineWidth` с НУЛЕВОЙ полкой: `w = 0.09457·p`.
Склейка двух моделей ширины из разных файлов и одновременно проверка
D-Q7h PhA2: полка `a ≈ 0.00052` в этой ветви отсутствует по построению. -/
theorem kinkWidth_below_affine (p : ℝ) (h : p ≤ 0.02) :
    kinkWidth p = affineWidth 0 0.09457 p := by
  rw [kinkWidth_low p h]
  unfold affineWidth
  ring

/-! ## Часть 3: единицы шума — σ шага, ширина, жёсткость хвоста -/

/-- Квадрат наивного пер-шагового σ (`ShockShape.sigmaStep`) равен ровно
`2p²/B²` — ведущему порядку `var_eff` из `DriftKernel` (`var_bridge_02/04/08`).
Это и есть стык шкал: «дисперсия» в ядре дрейфа — квадрат σ из формы шага. -/
theorem sigmaStep_sq (p B : ℝ) (hB : B ≠ 0) : sigmaStep p B ^ 2 = 2 * p ^ 2 / B ^ 2 := by
  have hs : Real.sqrt 2 ^ 2 = 2 := Real.sq_sqrt (by norm_num)
  have hsne : Real.sqrt 2 ≠ 0 := by positivity
  unfold sigmaStep
  field_simp
  ring_nf
  rw [hs]

/-- Ширина гонки в единицах пер-шагового σ: `w/σ = zq·B/10` — ПОСТОЯННАЯ доля
σ, зависящая только от квантиля `zq` и базы `B`. Две шкалы шума, которыми
пользуются `DriftRace` (ширина) и `ShockShape` (σ шага), — одна шкала с
известным коэффициентом; это позволяет переносить показатель хвоста из `p` в σ
и обратно. -/
theorem width_sigma_ratio (zq p B : ℝ) (hp : p ≠ 0) (hB : B ≠ 0) :
    driftRaceWidth zq p / sigmaStep p B = zq * B / 10 := by
  have hs : Real.sqrt 2 ≠ 0 := by positivity
  unfold driftRaceWidth sigmaStep
  field_simp

/-- Квадратичный член лог-показателя хвоста (`TailLaw`, `C·p²`) в единицах
пер-шаговой дисперсии: `C·p² = (C·B²/2)·σ²`. Жёсткость хвоста — множитель при
дисперсии шага, а не отдельное число: `C·B²/2` и есть та величина, которая в
`TailLaw` ходит как инвариант ≈ 430/2. -/
theorem tailQuad_in_stepVar (B C p : ℝ) (hB : B ≠ 0) :
    C * p ^ 2 = (C * B ^ 2 / 2) * sigmaStep p B ^ 2 := by
  rw [sigmaStep_sq p B hB]
  field_simp

/-- Числовой мост: при замороженном `gb = 0.4` (`B = 1.38`, `C = 225.925592`,
`TailLaw.cb2_gb04`) множитель при пер-шаговой дисперсии `C·B²/2` лежит в
[214, 216] — то есть пер-шаговый вклад квадратичного члена показателя равен
`215·σ²`, а не «430 неизвестно чего». -/
theorem tail_stiffness_half :
    (214 : ℝ) ≤ 225.925592 * (1.38 : ℝ) ^ 2 / 2
      ∧ 225.925592 * (1.38 : ℝ) ^ 2 / 2 ≤ (216 : ℝ) := by
  constructor <;> norm_num

/-- Лог-сжатие дрейфа при ПАРАМЕТРИЧЕСКОЙ базе: `log (1 + δ/B) ≤ δ/B` для
`B = ShockShape.baseB gb = 0.98 + gb` (`δ = 0.001`). В `DriftKernel` то же
неравенство заморожено для трёх баз (`drift_leading_02/04/08`, `B = 1.18/1.38/1.78`);
здесь оно следует из `DriftKernel.log_le_add_one` для любой `gb > −0.98`. -/
theorem baseB_log_bound (gb : ℝ) (hgb : -0.98 < gb) :
    Real.log (1 + 0.001 / baseB gb) ≤ 0.001 / baseB gb := by
  have hB : 0 < baseB gb := baseB_pos gb hgb
  have hx : -1 < 0.001 / baseB gb := by
    have : 0 < 0.001 / baseB gb := div_pos (by norm_num) hB
    linarith
  exact log_le_add_one hx

/-! ## Часть 2: семантика мониторинга и горизонт -/

/-- Пошаговый мониторинг — ХУДШИЙ внутри горизонта: любой набор проверок внутри
`range (N+1)` оставляет не меньше выживания, чем проверка каждого шага. Прямое
следствие `MonitorGap.surv_mono` (измельчение проверок сужает событие
выживания): «худший случай» D-Q7k — это и есть per-step. -/
theorem perstep_worst_in_horizon {Ω : Type*} [MeasurableSpace Ω] (μ : MeasureTheory.Measure Ω)
    (X : ℕ → Ω → ℝ) (A : Set ℝ) (N : ℕ) (S : Finset ℕ) (hS : S ⊆ Finset.range (N + 1)) :
    μ (survEvent X A (Finset.range (N + 1))) ≤ μ (survEvent X A S) :=
  surv_mono μ X A S (Finset.range (N + 1)) hS

/-- ГОРИЗОНТ КАК ЧИСЛО ШАГОВ (то определение, которого не хватало T6). N
проверяемых шагов с ОДИНАКОВОЙ пер-шаговой выживаемостью `exp (−hd β γ p)`
дают ровно `CapScale.horSurv` с горизонтом `N`: горизонт получается счётом
шагов (произведением пер-шаговых выживаемостей), а не свободным множителем в
определении. -/
theorem checks_horizon (beta gamma p : ℝ) (N : ℕ) :
    (Real.exp (-(hd beta gamma p))) ^ N = horSurv 0 beta gamma (N : ℝ) p := by
  induction N with
  | zero => simp [horSurv]
  | succ n ih =>
      rw [pow_succ, ih]
      unfold horSurv
      rw [← Real.exp_add]
      congr 1
      push_cast
      unfold hd
      ring

/-- КВАДРАТИЧНЫЙ ПОКАЗАТЕЛЬ ХВОСТА ИЗ СЕМАНТИКИ МОНИТОРИНГА: N проверяемых
шагов при квадратичной пер-шаговой гибели `hd β γ p = β·p + γ·p²` дают ЗАКОН
ХВОСТА `TailLaw.quadSurv` с коэффициентами `N·β`, `N·γ` и нулевой константой
`A = 0` по ОБЕИМ переменным. Это и есть композиция «число проверок ⇒
квадратичный показатель»: `quadSurv` берётся из `TailLaw`, `hd` из `CapScale`,
а смысл `N` — из `MonitorGap` (`perstep_worst_in_horizon`). -/
theorem checks_quadratic (beta gamma p : ℝ) (N : ℕ) :
    (Real.exp (-(hd beta gamma p))) ^ N
      = quadSurv 0 ((N : ℝ) * beta) ((N : ℝ) * gamma) p := by
  rw [checks_horizon]
  unfold horSurv quadSurv
  congr 1
  ring

/-- Больше проверок — меньше выживания: при положительной пер-шаговой гибели
`exp (−hd) ∈ (0, 1)` и добавление шагов только уменьшает выживание. Это
дискретный (`ℕ`-индексный) аналог `CapScale.horSurv_mono_CAP` и одновременно
числовое направление `MonitorGap.surv_mono`: мониторинг и горизонт уменьшают
выживание одинаково. -/
theorem checks_mono (beta gamma p : ℝ) (hpos : 0 < hd beta gamma p) {N₁ N₂ : ℕ}
    (h : N₁ ≤ N₂) :
    (Real.exp (-(hd beta gamma p))) ^ N₂ ≤ (Real.exp (-(hd beta gamma p))) ^ N₁ := by
  have hq0 : (0 : ℝ) ≤ Real.exp (-(hd beta gamma p)) := (Real.exp_pos _).le
  have hq1 : Real.exp (-(hd beta gamma p)) ≤ 1 := by
    have hle : Real.exp (-(hd beta gamma p)) ≤ Real.exp 0 :=
      Real.exp_le_exp.mpr (by linarith)
    simpa using hle
  exact pow_le_pow_of_le_one hq0 hq1 h

/-! ## Часть 4: сшивка численных шкал атласа и ядра -/

/-- Якорь атласа (`DriftAtlas`) и ядро дрейфа (`DriftKernel`) в одной шкале
`10^15` расходятся не больше чем на СУММУ допусков: `|c_bm − c*| ≤ 250002 +
37631580`. Доказано ровно тем треугольным неравенством, которое лежит в
`DriftAtlas.abs_sub_le_add` (`|x−c| ≤ g`, `|c−z| ≤ t ⇒ |x−z| ≤ g+t`), на
числах `DriftKernel.invariant_bridge_04` (`c_bm = 249993362` против `δ²/4`) и
`DriftAtlas.invariant_tol_04` (`c* = 255103100` против `δ²/4`, допуск 15%).
Содержания о мире здесь нет: это сшивка двух численных шкал. -/
theorem atlas_kernel_bridge_04 :
    |(249993362 : ℝ) - 255103100| ≤ 250002 + 37631580 := by
  have h1 : |(249993362 : ℝ) - 250000000| ≤ 250002 := by
    rw [abs_le]
    constructor <;> norm_num
  have h2 : |(250000000 : ℝ) - 255103100| ≤ 37631580 := by
    rw [abs_le]
    constructor <;> norm_num
  exact abs_sub_le_add 249993362 250000000 255103100 250002 37631580 h1 h2

#print axioms quadSurv_width
#print axioms kappa_width_scale
#print axioms cb2_width_invariant
#print axioms superexp_width
#print axioms width_invariant_on_iso
#print axioms kinkWidth_below_affine
#print axioms sigmaStep_sq
#print axioms width_sigma_ratio
#print axioms tailQuad_in_stepVar
#print axioms tail_stiffness_half
#print axioms baseB_log_bound
#print axioms perstep_worst_in_horizon
#print axioms checks_horizon
#print axioms checks_quadratic
#print axioms checks_mono
#print axioms atlas_kernel_bridge_04

end Medium
