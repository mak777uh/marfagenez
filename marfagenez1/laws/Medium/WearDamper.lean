import Mathlib

/-!
# Демпфер износа: границы множителя памяти

Формальная сторона `FINDING-2126` и клейма `C-030`. В Rust-мире с пластичностью эффективный износ
считается как

  `decay_eff = decay * (1 / 2 + 1 / 2 * slow_fullness)`,   `slow_fullness ∈ [0, 1]`,

где `slow_fullness` — медленная переменная второго времени: средняя сохранность границы, обновляемая
как `slow += memory_rate * (integrity - slow)` (`core/src/production.rs`, шаги 4–5).

Здесь доказано ровно то, что делает её **демпфером**, и ничего сверх:

* `wear_never_exceeds_full` — память не может увеличить износ выше полного `decay`;
* `wear_never_below_half` — и не может опустить его ниже половины;
* `factor_monotone` — чем ниже сохранность в памяти, тем меньше износ: множитель монотонен;
* `fresh_memory_is_full_wear` — при `slow = 1` множитель равен единице, то есть мир без истории
  изнашивается в полную силу.

Чего здесь НЕТ: ни одна теорема не утверждает, что демпфер **полезен** для жизни мира — измеренный
выигрыш `2.0 %` при равной массе (`FINDING-2126`) есть свойство множителя, а не приспособленность, и
вопрос пользы назван отдельно (`Q-29`).
-/

namespace Medium.WearDamper

/-- Множитель памяти при сохранности `slow ∈ [0, 1]`. -/
noncomputable def factor (slow : ℝ) : ℝ := 1 / 2 + 1 / 2 * slow

/-- Множитель лежит в `[1/2, 1]`: демпфер не может усилить износ и не может убрать его полностью. -/
theorem factor_bounds (slow : ℝ) (h0 : 0 ≤ slow) (h1 : slow ≤ 1) :
    1 / 2 ≤ factor slow ∧ factor slow ≤ 1 := by
  constructor <;> unfold factor <;> linarith

/-- Память не увеличивает износ сверх полного. -/
theorem wear_never_exceeds_full (decay slow : ℝ) (hd : 0 ≤ decay) (h0 : 0 ≤ slow) (h1 : slow ≤ 1) :
    decay * factor slow ≤ decay := by
  have h := (factor_bounds slow h0 h1).2
  nlinarith

/-- Память не опускает износ ниже половины полного. -/
theorem wear_never_below_half (decay slow : ℝ) (hd : 0 ≤ decay) (h0 : 0 ≤ slow) (h1 : slow ≤ 1) :
    decay / 2 ≤ decay * factor slow := by
  have h := (factor_bounds slow h0 h1).1
  nlinarith

/-- Множитель монотонен по сохранности: ниже сохранность в памяти — меньше износ. -/
theorem factor_monotone (s₁ s₂ : ℝ) (h : s₁ ≤ s₂) : factor s₁ ≤ factor s₂ := by
  unfold factor
  linarith

/-- Свежая память (`slow = 1`) даёт полный износ: мир без истории не имеет скидки. -/
theorem fresh_memory_is_full_wear (decay : ℝ) : decay * factor 1 = decay := by
  unfold factor
  ring

end Medium.WearDamper
