import Mathlib

set_option autoImplicit false

/-!
# HeredityCeiling: починка описания поднимает потолок сложности, самоописание — опускает

Вопрос `Q-58` (продление `D-Q12`). В `D-Q12` уже есть `μ(p)` (доля ошибок как функция бюджета
proofreading), внутренний `p*(δ)` и quasispecies-якорь `μ·L ≈ ln σ`. Здесь делается следующий шаг:
в замыкание входит **починка самого описания** `G`, и из этого выводится условие роста сложности
`μ·L < repair_G`, а для самореферентного описания — строго более низкий потолок.

## Часть 1: потолок без самоописания

`errFlux μ L = μ·L` — поток ошибок на описание длины `L`; `maintainable μ r L` — починка мощности
`r` его покрывает; `ceiling μ r = r/μ` — сколько символов починка способна удержать.

* `maintainable_iff_le_ceiling` — удержание равносильно `L ≤ ceiling μ r` (то есть `μ·L ≤ r`);
* `no_repair_only_empty` — без починки удерживается только пустое описание;
* `error_free_unbounded` — при `μ = 0` потолка нет вовсе;
* `ceiling_mono_repair` — больше починки, длиннее описание;
* `ceiling_antitone_error` — больше ошибок, короче описание;
* `growable_iff_slack` — рост на один символ возможен ровно тогда, когда запас `r − μ·L` не меньше `μ`.

## Часть 2: самоописание опускает потолок

Самореферентное описание обязано кодировать и **свою машинерию починки** с ценой `κ` на символ,
поэтому поток ошибок становится `(μ + κ)·L`, а потолок — `selfCeiling μ κ r = r/(μ + κ)`.

* `self_maintainable_iff` — удержание самоописания равносильно `L ≤ selfCeiling μ κ r`;
* `self_ceiling_lt` — при `κ > 0` потолок самоописания **строго ниже** обычного;
* `self_share_lost` — потерянная доля потолка равна `κ/(μ + κ)` и не зависит от `r`;
* `faithful_gt_inv_iff` — quasispecies-якорь: доля верных копий `exp(−μ·L)` держится выше `σ⁻¹` ровно
  тогда, когда `μ·L < ln σ`.

Числовой свидетель (измеренных прогонов здесь нет, это арифметика модели): при `μ = 0.02`, `κ = 0.005`,
`r = 1.2` обычный потолок `60`, самоописательный `48`, потерянная доля `1/5`; описание длины `50`
удерживается без самоописания и **не** удерживается с ним.

## Что это даёт и чего не даёт

Даёт: условие роста сложности `μ·L < repair_G` стало теоремой (`Q-58`), и назван строгий штраф
самореференции — `κ/(μ + κ)` потолка, что связывает `Q-58` с `D-Q13` (геном, кодирующий свою починку).

Не даёт: переноса на биохимию полимераз (`NC-LF-004`); того, что эволюция **найдёт** длинные описания
(ёмкость, не актуализация, `NC-LF-002`); оптимальности `p*(δ)` — это предмет прогона в кампании,
здесь только потолок.
-/

namespace Medium.Heredity

noncomputable section

/-- Поток ошибок на описание длины `L` при доле ошибочных символов `μ`. -/
def errFlux (μ L : ℝ) : ℝ := μ * L

/-- Потолок длины: сколько символов починка мощности `r` способна удержать. -/
def ceiling (μ r : ℝ) : ℝ := r / μ

/-- Описание длины `L` удерживается, если поток ошибок покрыт мощностью починки. -/
def maintainable (μ r L : ℝ) : Prop := errFlux μ L ≤ r

/-- Поток ошибок самоописания: символ платит и за себя, и за свою починку. -/
def selfFlux (μ κ L : ℝ) : ℝ := (μ + κ) * L

/-- Потолок самоописания: длина, которую удерживает починка, если описание кодирует и её. -/
def selfCeiling (μ κ r : ℝ) : ℝ := r / (μ + κ)

/-- Удержание самоописания. -/
def selfMaintainable (μ κ r L : ℝ) : Prop := selfFlux μ κ L ≤ r

/-- Доля верных копий после копирования описания длины `L` (quasispecies `Q = exp(−μ·L)`). -/
def faithful (μ L : ℝ) : ℝ := Real.exp (-(μ * L))

/-- Удержание равносильно «длина не выше потолка». -/
theorem maintainable_iff_le_ceiling {μ r L : ℝ} (hμ : 0 < μ) :
    maintainable μ r L ↔ L ≤ ceiling μ r := by
  unfold maintainable errFlux ceiling
  rw [mul_comm μ L, le_div_iff₀ hμ]

/-- Без починки удерживается только пустое описание. -/
theorem no_repair_only_empty {μ L : ℝ} (hμ : 0 < μ) (hL : 0 ≤ L) :
    maintainable μ 0 L ↔ L = 0 := by
  unfold maintainable errFlux
  constructor
  · intro h
    have h0 : μ * L = 0 := le_antisymm h (by positivity)
    exact (mul_eq_zero.mp h0).resolve_left (ne_of_gt hμ)
  · intro h
    rw [h, mul_zero]

/-- При `μ = 0` потолка нет вовсе: удерживается любая длина. -/
theorem error_free_unbounded {r : ℝ} (hr : 0 ≤ r) : ∀ L : ℝ, maintainable 0 r L := by
  intro L
  unfold maintainable errFlux
  simpa using hr

/-- Больше починки — длиннее удерживаемое описание. -/
theorem ceiling_mono_repair {μ r₁ r₂ : ℝ} (hμ : 0 < μ) (h : r₁ ≤ r₂) :
    ceiling μ r₁ ≤ ceiling μ r₂ := by
  unfold ceiling
  exact div_le_div_of_nonneg_right h (le_of_lt hμ)

/-- Больше ошибок — короче удерживаемое описание. -/
theorem ceiling_antitone_error {μ₁ μ₂ r : ℝ} (hr : 0 < r) (h₁ : 0 < μ₁) (h : μ₁ ≤ μ₂) :
    ceiling μ₂ r ≤ ceiling μ₁ r := by
  unfold ceiling
  exact div_le_div_of_nonneg_left (le_of_lt hr) h₁ h

/-- Рост на один символ возможен ровно тогда, когда запас не меньше цены символа. -/
theorem growable_iff_slack {μ r L : ℝ} :
    maintainable μ r (L + 1) ↔ μ ≤ r - μ * L := by
  unfold maintainable errFlux
  constructor <;> intro h <;> nlinarith

/-- Удержание самоописания равносильно «длина не выше потолка самоописания». -/
theorem self_maintainable_iff {μ κ r L : ℝ} (h : 0 < μ + κ) :
    selfMaintainable μ κ r L ↔ L ≤ selfCeiling μ κ r := by
  unfold selfMaintainable selfFlux selfCeiling
  rw [le_div_iff₀ h, mul_comm (μ + κ) L]

/-- Самоописание опускает потолок строго, если починка сама чего-то стоит. -/
theorem self_ceiling_lt {μ κ r : ℝ} (hμ : 0 < μ) (hκ : 0 < κ) (hr : 0 < r) :
    selfCeiling μ κ r < ceiling μ r := by
  unfold selfCeiling ceiling
  exact div_lt_div_of_pos_left hr hμ (by linarith)

/-- Потерянная доля потолка равна `κ/(μ + κ)`: она не зависит от мощности починки `r`. -/
theorem self_share_lost {μ κ r : ℝ} (hμ : 0 < μ) (hκ : 0 < κ) (hr : 0 < r) :
    (ceiling μ r - selfCeiling μ κ r) / ceiling μ r = κ / (μ + κ) := by
  have h1 : μ ≠ 0 := ne_of_gt hμ
  have h2 : μ + κ ≠ 0 := ne_of_gt (by linarith : (0:ℝ) < μ + κ)
  have h3 : r ≠ 0 := ne_of_gt hr
  unfold ceiling selfCeiling
  rw [div_sub_div _ _ h1 h2]
  field_simp
  ring

/-- Quasispecies-якорь: верная копия держится выше `σ⁻¹` ровно тогда, когда `μ·L < ln σ`. -/
theorem faithful_gt_inv_iff {σ μ L : ℝ} (hσ : 0 < σ) :
    σ⁻¹ < faithful μ L ↔ μ * L < Real.log σ := by
  unfold faithful
  have hpos : (0:ℝ) < σ⁻¹ := inv_pos.mpr hσ
  have hexp : (0:ℝ) < Real.exp (-(μ * L)) := Real.exp_pos _
  rw [← Real.log_lt_log_iff hpos hexp, Real.log_inv, Real.log_exp]
  constructor <;> intro h <;> linarith

/-- Числа модели: обычный потолок `60`, потолок самоописания `48` при `μ = 0.02`, `κ = 0.005`, `r = 1.2`. -/
theorem witness_ceilings :
    ceiling (0.02) (1.2) = 60 ∧ selfCeiling (0.02) (0.005) (1.2) = 48 := by
  constructor
  · unfold ceiling
    norm_num
  · unfold selfCeiling
    norm_num

/-- То же число с другой стороны: потерянная доля потолка равна `1/5`. -/
theorem witness_share_lost :
    (ceiling (0.02) (1.2) - selfCeiling (0.02) (0.005) (1.2)) / ceiling (0.02) (1.2) = 1 / 5 := by
  unfold ceiling selfCeiling
  norm_num

/-- Описание длины `50` удерживается без самоописания и **не** удерживается с ним. -/
theorem witness_self_shrinks :
    maintainable (0.02) (1.2) 50 ∧ ¬ selfMaintainable (0.02) (0.005) (1.2) 50 := by
  constructor
  · unfold maintainable errFlux; norm_num
  · unfold selfMaintainable selfFlux; norm_num

end

end Medium.Heredity
