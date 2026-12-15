import Mathlib

/-!
# Цена доли и граница полосы: формальная сторона обмена

Формальная сторона `FINDING-2131` и клейма `C-034`. В Rust-мире с суперлинейными потерями
(`core/src/coupling.rs`, вариант `Costly`) потери целости считаются как

  `loss d κ q = d * q * (1 + q / κ)`,

а запас при доле `β` равен `w* = (1 − β) * I / dr`.

Доказано три утверждения, и они объясняют измерения цикла 1315:

* `loss_strictly_increasing` — потери строго растут с самой целостью: у доли есть **цена**;
* `satiation_threshold` — насыщение `q = 1` требует `inflow = d * (1 + 1/κ)`; при `I = 1`, `d = 0.5`,
  `κ = 0.5` порог равен `1.5`, то есть насыщение недостижимо, а плато безразличия исчезает;
* `reserve_unattainable_beyond_band` — если `I ≤ w_need * dr`, то при любой доле `β ∈ [0, 1]` запас не
  превышает нужный, то есть «середины» (не голодать и не терять целость) нет ни при каком `β`;
* `reserve_attainable_inside_band` — если `w_need * dr < I`, то при `β = 0` запас строго выше нужного.

Вместе последние две теоремы дают границу полосы `dr = I / w_need`, которая в замере легла ровно на
`dr/d = 4` при `d = 0.5`, `I = 1`, `w_need = 0.5` (то есть `dr = 2`).

Чего здесь НЕТ: ни одна теорема не утверждает, что оптимум внутри полосы существует и единствен;
U-образная форма и перескок края из `FINDING-2130` — измерение, а не следствие этих теорем.
-/

namespace Medium.CostlyIntegrity

/-- Потери целости при суперлинейном законе, записанные без деления: `d·q·(κ + q)/κ`. -/
noncomputable def loss (d κ q : ℝ) : ℝ := d * q * (κ + q) / κ

/-- Формула совпадает с той, что стоит в приборе: `d·q·(1 + q/κ)`. -/
theorem loss_eq_source (d κ q : ℝ) (hκ : κ ≠ 0) :
    loss d κ q = d * q * (1 + q / κ) := by
  unfold loss
  field_simp

/-- Потери строго растут с самой целостью, если коэффициент и полунасыщение положительны. -/
theorem loss_strictly_increasing (d κ q₁ q₂ : ℝ) (hd : 0 < d) (hκ : 0 < κ)
    (h0 : 0 ≤ q₁) (h : q₁ < q₂) : loss d κ q₁ < loss d κ q₂ := by
  unfold loss
  rw [div_lt_div_iff_of_pos_right hκ]
  have hpos : 0 < d * ((q₂ - q₁) * (κ + q₁ + q₂)) :=
    mul_pos hd (mul_pos (by linarith) (by linarith))
  nlinarith [hpos]

/-- Насыщение `q = 1` требует строго названного притока: ровно `d·(1 + 1/κ)`. -/
theorem satiation_threshold (d κ inflow : ℝ) (hd : 0 < d) (hκ : 0 < κ) :
    loss d κ 1 = inflow ↔ inflow = d * (1 + 1 / κ) := by
  have hl : loss d κ 1 = d * (1 + 1 / κ) := by
    unfold loss
    field_simp
  rw [hl]
  exact eq_comm

/-- Вне полосы (`I ≤ w_need·dr`) запас не превышает нужного ни при какой доле: середины нет. -/
theorem reserve_unattainable_beyond_band (i dr w_need β : ℝ) (hi : 0 < i) (hdr : 0 < dr)
    (hb0 : 0 ≤ β) (_hb1 : β ≤ 1) (h : i ≤ w_need * dr) :
    (1 - β) * i / dr ≤ w_need := by
  have h1 : (1 - β) * i ≤ i := by
    have hb : (0 : ℝ) ≤ β * i := mul_nonneg hb0 (le_of_lt hi)
    nlinarith [hb]
  have h2 : (1 - β) * i / dr ≤ i / dr := div_le_div_of_nonneg_right h1 (le_of_lt hdr)
  have h3 : i / dr ≤ w_need := by
    rw [div_le_iff₀ hdr]
    linarith [h]
  linarith [h2, h3]

/-- Внутри полосы (`w_need·dr < I`) запас строго выше нужного уже при `β = 0`. -/
theorem reserve_attainable_inside_band (i dr w_need : ℝ) (hdr : 0 < dr)
    (h : w_need * dr < i) : w_need < i / dr := by
  rw [lt_div_iff₀ hdr]
  linarith [h]

end Medium.CostlyIntegrity
