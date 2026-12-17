import Mathlib

set_option autoImplicit false

/-!
# MetabolicWorld: учёт как экземпляр, событийное время, оракул вне границы

`Q-50`. Внешние пакеты 16–17.12 предлагали «метаболизм данных» и «нейро-метаболизм» как новые линии.
Здесь доказывается та часть, которая не зависит от субстрата: учёт организма сводится к четырём
величинам — резерв `E`, содержание за такт `m`, приток за проверенное извлечение `income`, износ `δ`
за такт, — и три утверждения о них:

* **Событийное время.** Такт есть событие данных: `wearAfter δ n = δ·n`. Нет событий — нет тактов —
  нет износа (`pause_no_wear`), и резерв не меняется (`pause_reserve`). Пауза точна.
* **Оракул вне границы.** Доход платится по предикату `ok` (проверено), а не по заявке организма.
  Доход по проверке равен `(проверенных)·p` (`payout_eq_filter_card`), поэтому оплата по заявке
  «всё проверено» — это `s.card·p` при любой правде (`claim_blind_to_truth`), а разрыв заявки и
  проверки равен `(непроверенных)·p` (`claimed_minus_verified`). Это и есть формальное «организм не
  может заплатить себе сам».
* **Жизнь без дохода конечна.** При `0 < m` и `income = 0` резерв падает за каждый такт
  (`unpaid_drains`) и уходит в неположительное за конечное число тактов при любом стартовом резерве
  (`no_income_life_bounded`).

## Что это даёт и чего не даёт

Даёт: CCN-учёт, поток данных и нейро-обвязка (база + адаптеры) — **экземпляры** одной схемы, поэтому
приложения не требуют переписывать учёт, а требуют подставить свои `ok`, `m`, `δ`
(`docs/plans/SPEC-METABOLIC-001.md`).

Не даёт: что конкретный поток или модель полезны (приложение, позже); что проверка `ok` дешёвая и
полная (свойство оракула, не учёта); сохранение массы при производстве (`Q-43`) и порог ошибок
копирования (`D-Q12`) — отдельные вопросы.
-/

namespace Medium

open Finset

/-- Доход за интервал событий: платит оракул, `ok e` — извлечение проверено. -/
noncomputable def payout {ι : Type*} (s : Finset ι) (ok : ι → Prop) [DecidablePred ok]
    (p : ℝ) : ℝ :=
  s.sum (fun e => if ok e then p else 0)

/-- Доход по проверке — это `(проверенных) · p`: непроверенные не платят вовсе. -/
theorem payout_eq_filter_card {ι : Type*} (s : Finset ι) (ok : ι → Prop) [DecidablePred ok]
    (p : ℝ) : payout s ok p = ((s.filter ok).card : ℝ) * p := by
  rw [payout, ← Finset.sum_filter]
  simp [Finset.sum_const, nsmul_eq_mul]

/-- Оплата по заявке «всё проверено» равна `s.card · p` при любой правде о проверке. -/
theorem claim_blind_to_truth {ι : Type*} (s : Finset ι) (p : ℝ) :
    payout s (fun _ => True) p = (s.card : ℝ) * p := by
  rw [payout_eq_filter_card]
  simp

/-- Доход монотонен по проверенности при неотрицательной цене. -/
theorem payout_mono {ι : Type*} {s : Finset ι} {ok₁ ok₂ : ι → Prop}
    [DecidablePred ok₁] [DecidablePred ok₂] {p : ℝ} (hp : 0 ≤ p)
    (h : ∀ e ∈ s, ok₁ e → ok₂ e) : payout s ok₁ p ≤ payout s ok₂ p := by
  rw [payout_eq_filter_card, payout_eq_filter_card]
  have hsub : s.filter ok₁ ⊆ s.filter ok₂ := by
    intro e he
    simp only [Finset.mem_filter] at he ⊢
    exact ⟨he.1, h e he.1 he.2⟩
  have hcard : (s.filter ok₁).card ≤ (s.filter ok₂).card := Finset.card_le_card hsub
  have hcast : ((s.filter ok₁).card : ℝ) ≤ ((s.filter ok₂).card : ℝ) := by exact_mod_cast hcard
  exact mul_le_mul_of_nonneg_right hcast hp

/-- Ничего не проверено — дохода нет вовсе. -/
theorem payout_zero_of_none {ι : Type*} {s : Finset ι} {ok : ι → Prop} [DecidablePred ok]
    {p : ℝ} (h : ∀ e ∈ s, ¬ ok e) : payout s ok p = 0 := by
  rw [payout_eq_filter_card]
  have : s.filter ok = ∅ := by
    refine Finset.filter_eq_empty_iff.mpr ?_
    intro e he hok
    exact h e he hok
  simp [this]

/-- Разрыв заявки и проверки равен `(непроверенных) · p` — это и есть цена непроверенного. -/
theorem claimed_minus_verified {ι : Type*} {s : Finset ι} {ok : ι → Prop} [DecidablePred ok]
    {p : ℝ} :
    payout s (fun _ : ι => True) p - payout s ok p
      = ((s.filter (fun e => ¬ ok e)).card : ℝ) * p := by
  rw [claim_blind_to_truth, payout_eq_filter_card]
  have hcard := Finset.card_filter_add_card_filter_not (s := s) (p := ok)
  have hcast : ((s.filter ok).card : ℝ) + ((s.filter fun e => ¬ ok e).card : ℝ)
      = (s.card : ℝ) := by exact_mod_cast hcard
  have hsub : ((s.filter fun e => ¬ ok e).card : ℝ) * p
      = (s.card : ℝ) * p - ((s.filter ok).card : ℝ) * p := by
    rw [← hcast]; ring
  exact hsub.symm

/-- Износ за интервал: `δ` на каждое событие. -/
noncomputable def wearAfter (δ : ℝ) (n : ℕ) : ℝ := δ * n

/-- Резерв после `n` тактов: содержание платится за такт, приток приходит за такт. -/
noncomputable def reserveAfter (E maint income : ℝ) (n : ℕ) : ℝ := E - n * maint + n * income

/-- Событийное время: нет событий — нет износа. -/
theorem pause_no_wear (δ : ℝ) : wearAfter δ 0 = 0 := by
  simp [wearAfter]

/-- Событийное время: нет событий — резерв тот же (пауза точна). -/
theorem pause_reserve (E maint income : ℝ) : reserveAfter E maint income 0 = E := by
  simp [reserveAfter]

/-- Износ не убывает с числом событий (при `δ > 0`): пауза короче — износ меньше. -/
theorem wear_mono {δ : ℝ} (hδ : 0 < δ) {n k : ℕ} (h : n ≤ k) :
    wearAfter δ n ≤ wearAfter δ k := by
  have hnk : (n : ℝ) ≤ (k : ℝ) := by exact_mod_cast h
  exact mul_le_mul_of_nonneg_left hnk (le_of_lt hδ)

/-- Жизнь без дохода тратит резерв: за `n > 0` тактов он строго ниже. -/
theorem unpaid_drains (E maint : ℝ) (hm : 0 < maint) {n : ℕ} (hn : 0 < n) :
    reserveAfter E maint 0 n < E := by
  have hpos : (0 : ℝ) < (n : ℝ) * maint := mul_pos (Nat.cast_pos.mpr hn) hm
  simp only [reserveAfter, mul_zero, add_zero]
  linarith

/-- Жизнь без дохода конечна при любом стартовом резерве. -/
theorem no_income_life_bounded (E maint : ℝ) (hm : 0 < maint) :
    ∃ n : ℕ, reserveAfter E maint 0 n ≤ 0 := by
  obtain ⟨n, hn⟩ := exists_nat_gt (E / maint)
  refine ⟨n, ?_⟩
  have hgt : E < (n : ℝ) * maint := by
    have := mul_lt_mul_of_pos_right hn hm
    rwa [div_mul_cancel₀ E (ne_of_gt hm)] at this
  simp only [reserveAfter, mul_zero, add_zero]
  linarith

end Medium
