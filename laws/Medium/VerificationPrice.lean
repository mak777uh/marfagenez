import Mathlib
import Medium.RepairEconomy

set_option autoImplicit false

/-!
# VerificationPrice: цена проверки — сколько проверок за такт организм может себе позволить (`Q-59`)

`MetabolicWorld` доказал, что доход платит только оракул, но оракул там **бесплатен по построению**.
`RepairEconomy` доказал, что починка описания требует `maint + κ·δ ≤ income`. Здесь вводится цена
проверки, и обе линии смыкаются в один проверяемый бюджет.

## Что доказано

Учёт: `n` событий за такт, из них `c` проверено, `v` — подтверждено (то есть `ok`), цена проверки `γ` за
событие, цена подтверждённого извлечения `p`. Тогда
`netIncome c v p γ = v·p − c·γ`.

1. `netIncome_mono_verified` / `netIncome_antitone_checked` — чистый доход растёт с числом подтверждённых
   и падает с числом проверенных (при `γ > 0`).
2. `checks_affordable_iff` — **главное**: жизнь с проверками возможна тогда и только тогда, когда
   `maint + κ·δ + γ·c ≤ v·p`. То есть каждая проверка стоит в бюджете жизни ровно `γ`.
3. `max_checks` — при `γ > 0` число проверок ограничено: `c ≤ (v·p − (maint + κ·δ)) / γ`. Это и есть
   «сколько проверок за такт организм может себе позволить» — число, а не принцип.
4. `no_checks_without_structure` — если подтверждённого извлечения не больше, чем нужно на жизнь без
   проверок (`v·p ≤ maint + κ·δ`), то проверять нечего: бюджет `0`.
5. `verify_cost_kills_empty_stream` — на пустом потоке (`v = 0`) проверка — чистый расход, и жизнь
   невозможна при `maint + κ·δ > 0`.
6. `life_with_verification_iff` — смыкание с `RepairEconomy`: устойчивая починка **и** оплаченные
   проверки существуют одновременно тогда и только тогда, когда `maint + κ·δ + γ·c ≤ v·p`.

## Чего здесь нет

* Вероятности обнаружения: проверка либо есть, либо нет; что она ловит не всё — модели нет, поэтому
  «`γ` за проверку» — цена детерминированного контроля, а не статистического.
* Выбора, **что** проверять: `c` из `n` берётся как число, а не как политика отбора. Отбор проверок —
  следующий вопрос, и он требует распределения, которого здесь нет.
* Рыночной цены извлечения: `p` задано, а не выведено из задачи потребителя (`NC-LF-001`).
-/

namespace Medium

/-- Чистый доход за такт: платят за подтверждённое (`v·p`), платят **за проверку** (`c·γ`). -/
noncomputable def netIncome (c v p γ : ℝ) : ℝ := v * p - c * γ

/-- Чистый доход растёт с числом подтверждённых событий. -/
theorem netIncome_mono_verified (c p γ : ℝ) (hp : 0 < p) {v₁ v₂ : ℝ} (h : v₁ ≤ v₂) :
    netIncome c v₁ p γ ≤ netIncome c v₂ p γ := by
  simp only [netIncome]
  nlinarith

/-- Чистый доход падает с числом проверенных событий: проверка стоит. -/
theorem netIncome_antitone_checked (v p γ : ℝ) (hγ : 0 < γ) {c₁ c₂ : ℝ} (h : c₁ ≤ c₂) :
    netIncome c₂ v p γ ≤ netIncome c₁ v p γ := by
  simp only [netIncome]
  nlinarith

/-- **Бюджет жизни с проверками**: каждая проверка стоит в нём ровно `γ`. -/
theorem checks_affordable_iff (c v p γ maint κ δ E c₀ : ℝ) {n : ℕ} (hn : 0 < n) (hκ : 0 ≤ κ) :
    (∃ ρ, c₀ ≤ massAfter c₀ δ ρ n ∧ E ≤ reserveRepair E maint (netIncome c v p γ) κ ρ n) ↔
      maint + κ * δ + γ * c ≤ v * p := by
  rw [repair_feasible_iff c₀ δ E maint (netIncome c v p γ) κ hn hκ]
  simp only [netIncome]
  constructor <;> intro h <;> linarith

/-- **Сколько проверок за такт можно себе позволить** при положительной цене проверки. -/
theorem max_checks (c v p γ maint κ δ E c₀ : ℝ) {n : ℕ} (hn : 0 < n) (hκ : 0 ≤ κ) (hγ : 0 < γ)
    (hlife : ∃ ρ, c₀ ≤ massAfter c₀ δ ρ n ∧
      E ≤ reserveRepair E maint (netIncome c v p γ) κ ρ n) :
    c ≤ (v * p - (maint + κ * δ)) / γ := by
  have h := (checks_affordable_iff c v p γ maint κ δ E c₀ hn hκ).1 hlife
  rw [le_div_iff₀ hγ]
  nlinarith

/-- Если подтверждённого извлечения хватает только на жизнь без проверок, бюджет проверок равен нулю. -/
theorem no_checks_without_structure (v p γ maint κ δ : ℝ) (hγ : 0 < γ)
    (hs : v * p ≤ maint + κ * δ) :
    ¬ ∃ c : ℝ, 0 < c ∧ maint + κ * δ + γ * c ≤ v * p := by
  rintro ⟨c, hc, h⟩
  nlinarith

/-- На пустом потоке проверка — чистый расход: подтверждать нечего, платить за проверку надо. -/
theorem verify_cost_kills_empty_stream (c p γ maint κ δ : ℝ) (hγ : 0 < γ) (hc : 0 < c)
    (hδ : 0 < δ) (hm : 0 < maint + κ * δ) :
    ¬ (maint + κ * δ + γ * c ≤ (0 : ℝ) * p) := by
  intro h
  nlinarith

/-- **Смыкание с `RepairEconomy`**: устойчивая починка и оплаченные проверки существуют одновременно
тогда и только тогда, когда доход за такт покрывает содержание, износ с ценой починки и проверки. -/
theorem life_with_verification_iff (c v p γ maint κ δ E c₀ : ℝ) {n : ℕ} (hn : 0 < n) (hκ : 0 ≤ κ) :
    (∃ ρ, c₀ ≤ massAfter c₀ δ ρ n ∧ E ≤ reserveRepair E maint (netIncome c v p γ) κ ρ n) ↔
      maint + κ * δ + γ * c ≤ v * p :=
  checks_affordable_iff c v p γ maint κ δ E c₀ hn hκ

/-- Бюджет проверок в явном виде, без квантора существования: если жизнь оплачена с `c` проверками,
то `c` не больше частного. -/
theorem checks_bound_from_income (c v p γ maint κ δ : ℝ) (hγ : 0 < γ)
    (h : maint + κ * δ + γ * c ≤ v * p) : c ≤ (v * p - (maint + κ * δ)) / γ := by
  rw [le_div_iff₀ hγ]
  nlinarith

/-- Рост числа проверок при том же бюджете требует роста подтверждённого извлечения: бюджет — один. -/
theorem more_checks_need_more_income (c₁ c₂ v p γ maint κ δ : ℝ)
    (h : maint + κ * δ + γ * c₂ ≤ v * p) (hc : c₁ ≤ c₂) (hγ : 0 < γ) :
    maint + κ * δ + γ * c₁ ≤ v * p := by
  nlinarith

end Medium
