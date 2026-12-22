import Medium.Participation

set_option autoImplicit false

/-!
# Invasion: порог вторжения из участия — и поправка коэффициента `σ`

Внешний разбор 16.12 (M4) предложил сомкнуть `Participation.lean` с линией наследования: среда следующего
шага задана составом стада (`s* = inflow/(inflow + herd)`), значит «кто может войти» — тоже следствие состава,
а не отдельная гипотеза. Здесь это доказывается и, что важнее, **поправляется**: в пакете порог записан как
`herd < inflow·(p/u − 1/σ)`, а из уравнений следует `herd < σ·inflow·(p/u − 1/σ)`. Разница ровно в множителе
`σ`; при `σ = 1` (как в примере пакета `P_crit = 75 = 5·(16 − 1)`) оба выражения совпадают, поэтому ошибка не
была видна. Правильная граница — та самая точка, которую уже доказывает `Participation.herd_threshold`.

## Что доказано

* `margin` — доход минус поддержание: `σ·p·s*(herd) − u`;
* `invasion_iff` — `0 < margin ⟺ herd < σ·inflow·(p/u − 1/σ)`: **порог вторжения**;
* `threshold_is_boundary` — в этой точке маржа ровно нулевая (композиция с `herd_threshold`);
* `invasion_monotone_in_p` — больший признак вторгается легче при том же стаде;
* `cheaper_entry_needs_smaller_herd` — больший признак входит при более низком стаде.

## Чего здесь НЕТ (граница применимости)

* Вторжение ⇏ вытеснение: динамики рождений/смертей в формулировке нет, поэтому «эволюционно устойчивый край»
  не доказывается — только условие входа;
* `p` и `u` постоянны, мутации признака нет: каноническое уравнение adaptive dynamics не выводится;
* среда взята в стационаре (`s*`), переходных процессов нет;
* связь с `LineageBand` (полоса `g`) — следующий шаг (`Q-52`), здесь только звено «состав → порог».
-/

namespace Medium.Invasion

open Medium.Participation

/-- Маржа мутанта: доход при полноте, заданной стадом, минус цена поддержания. -/
noncomputable def margin (σ p u inflow herd : ℝ) : ℝ := σ * p * fullness inflow herd - u

/-- **Порог вторжения.** Мутант с признаком `p` и ценой `u` входит в стадо `herd` тогда и только тогда,
когда стадо ниже `σ·inflow·(p/u − 1/σ)`. -/
theorem invasion_iff {σ p u inflow herd : ℝ} (hσ : 0 < σ) (hp : 0 < p) (hu : 0 < u)
    (hin : 0 < inflow) (hh : 0 ≤ herd) :
    0 < margin σ p u inflow herd ↔ herd < σ * (inflow * (p / u - 1 / σ)) := by
  have hden : 0 < inflow + herd := by linarith
  have hsu : 0 < σ * u := mul_pos hσ hu
  -- точка порога, умноженная на σ·u, в точности очищает знаменатель
  have hclean : σ * (inflow * (p / u - 1 / σ)) * (σ * u) = σ * (inflow * (σ * p - u)) := by
    field_simp
  -- «стадо ниже порога» равносильно умноженной форме (без деления на u)
  have hscaled : herd < σ * (inflow * (p / u - 1 / σ))
      ↔ herd * (σ * u) < σ * (inflow * (p / u - 1 / σ)) * (σ * u) := by
    constructor
    · intro h
      exact mul_lt_mul_of_pos_right h hsu
    · intro h
      by_contra hle
      simp only [not_lt] at hle
      have hge := mul_le_mul_of_nonneg_right hle (le_of_lt hsu)
      exact absurd h (not_lt.mpr hge)
  have hvalue : margin σ p u inflow herd = σ * p * inflow / (inflow + herd) - u := by
    unfold margin fullness
    congr 1
    ring
  rw [hvalue, sub_pos, lt_div_iff₀ hden]
  constructor
  · intro h
    refine hscaled.mpr ?_
    rw [hclean]
    nlinarith [h, hσ, hu]
  · intro h
    have hB : herd * (σ * u) < σ * (inflow * (p / u - 1 / σ)) * (σ * u) := hscaled.mp h
    rw [hclean] at hB
    nlinarith [hB, hσ, hu]

/-- **Граница вторжения — это точка `Participation.herd_threshold`:** там маржа ровно нулевая,
то есть «порог» из участия и «порог» из вторжения — одно и то же число. -/
theorem threshold_is_boundary {σ p u inflow : ℝ} (hσ : 0 < σ) (hp : 0 < p) (hu : 0 < u)
    (hin : 0 < inflow) :
    margin σ p u inflow (σ * (inflow * (p / u - 1 / σ))) = 0 := by
  unfold margin
  rw [herd_threshold σ inflow p u hσ hp hin hu]
  ring

/-- **Больший признак вторгается легче:** при том же стаде доход строго растёт с `p`. -/
theorem invasion_monotone_in_p {σ inflow herd p₁ p₂ : ℝ} (hσ : 0 < σ) (hin : 0 < inflow)
    (hh : 0 ≤ herd) (h : p₁ < p₂) :
    σ * p₁ * fullness inflow herd < σ * p₂ * fullness inflow herd := by
  have hs : 0 < fullness inflow herd := (fullness_between_zero_and_one inflow herd hin hh).1
  have hpos : 0 < σ * fullness inflow herd := mul_pos hσ hs
  have e1 : σ * p₁ * fullness inflow herd = p₁ * (σ * fullness inflow herd) := by ring
  have e2 : σ * p₂ * fullness inflow herd = p₂ * (σ * fullness inflow herd) := by ring
  rw [e1, e2]
  exact mul_lt_mul_of_pos_right h hpos

/-- **Состав задаёт, кто войдёт:** при большем стаде маржа строго ниже — вход дороже. -/
theorem cheaper_entry_needs_smaller_herd {σ p u inflow herd₁ herd₂ : ℝ} (hσ : 0 < σ) (hp : 0 < p)
    (hin : 0 < inflow) (h1 : 0 ≤ herd₁) (h12 : herd₁ < herd₂) :
    margin σ p u inflow herd₂ < margin σ p u inflow herd₁ := by
  have hmono : σ * p * fullness inflow herd₂ < σ * p * fullness inflow herd₁ :=
    herd_sets_the_condition σ p inflow herd₁ herd₂ hσ hp hin h1 h12
  unfold margin
  linarith

end Medium.Invasion
