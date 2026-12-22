import Mathlib
import Medium.SelfReference
import Medium.MetabolicWorld

set_option autoImplicit false

/-!
# RepairEconomy: починка описания платится проверенным извлечением (`Q-50` × `T-EM3`)

`Q-51`/`Q-50`, смыкание. `SelfReference` доказал, что описание держится неравенством `ρ ≥ δ` (починка
не меньше износа), но починка была **кинематикой**: `ρ` брался из воздуха. `MetabolicWorld` доказал, что
доход платит только оракул за проверенное извлечение. Здесь два учёта смыкаются: починка стоит работы
(`κ·ρ` за такт), и тогда «описание живо» превращается в проверяемое условие на поток.

## Что доказано

1. `sustainable_implies` — если масса описания не убывает **и** резерв не убывает, то одновременно
   `δ ≤ ρ` (починка кроет износ) и `maint + κ·ρ ≤ income` (доход кроет содержание и починку).
2. `repair_feasible_iff` — **главное**: при `0 < n` устойчивая починка существует **тогда и только
   тогда**, когда `maint + κ·δ ≤ income`. В одну сторону — арифметика из (1); в другую — свидетель
   `ρ = δ`: масса ровно та же, резерв не убывает. То есть порог не «достаточное условие», а эквивалентность.
3. `repair_rate_bound` — починка ограничена сверху: `ρ ≤ (income − maint)/κ`. Больше износа починить
   нельзя, не заплатив.
4. `no_free_repair` — при `income = 0` и `0 < maint + κ·δ` устойчивой починки не существует: описание
   без дохода обречено, и это не «плохо настроенный прибор», а отрицание эквивалентности.
5. `no_repair_without_verified` — **композиция с `MetabolicWorld`**: если ни одно событие не проверено
   (`payout s ok p = 0`), то пары `(ρ, …)`, сохраняющей массу описания и резерв, не существует. Доход,
   который платят сами себе, починку не оплачивает.

## Чего здесь нет

* Что конкретный поток даёт такой доход: `payout` — предикат оракула, его качество здесь не измеряется
  (`NC-LF-001`).
* Распределения починки во времени (когда именно тратить): здесь суммарный за такт, а не политика.
* Динамики отбора: доказано, что **допускает** сохранение; что эволюция найдёт такую политику — нет
  (`NC-LF-002`).
- Стоимости самой проверки: оракул в `MetabolicWorld` бесплатен по построению; цена верификации —
  отдельный вопрос, и без него нельзя заявлять «жизнь на данных выгодна».
-/

namespace Medium

/-- Резерв с починкой: доход за такт, содержание за такт и цена починки `κ·ρ` за такт. -/
noncomputable def reserveRepair (E maint income κ ρ : ℝ) (n : ℕ) : ℝ :=
  E + n * income - n * maint - n * κ * ρ

/-- Масса описания не убывает ⟹ починка кроет износ; резерв не убывает ⟹ доход кроет содержание с
починкой. Оба вывода — арифметика, а не пожелание. -/
theorem sustainable_implies (c₀ δ ρ E maint income κ : ℝ) {n : ℕ} (hn : 0 < n)
    (hmass : c₀ ≤ massAfter c₀ δ ρ n) (hres : E ≤ reserveRepair E maint income κ ρ n) :
    δ ≤ ρ ∧ maint + κ * ρ ≤ income := by
  have hnpos : (0 : ℝ) < (n : ℝ) := Nat.cast_pos.mpr hn
  have hmass' : c₀ ≤ c₀ - n * δ + n * ρ := by simpa [massAfter] using hmass
  have hres' : E ≤ E + n * income - n * maint - n * κ * ρ := by
    simpa [reserveRepair] using hres
  constructor
  · nlinarith [hnpos]
  · nlinarith [hnpos]

/-- **Порог жизни описания**: устойчивая починка существует тогда и только тогда, когда проверенный
доход покрывает содержание и износ, умноженный на цену починки. -/
theorem repair_feasible_iff (c₀ δ E maint income κ : ℝ) {n : ℕ} (hn : 0 < n) (hκ : 0 ≤ κ) :
    (∃ ρ, c₀ ≤ massAfter c₀ δ ρ n ∧ E ≤ reserveRepair E maint income κ ρ n) ↔
      maint + κ * δ ≤ income := by
  constructor
  · rintro ⟨ρ, hmass, hres⟩
    have := sustainable_implies c₀ δ ρ E maint income κ hn hmass hres
    nlinarith [this.1, this.2, hκ, mul_le_mul_of_nonneg_left this.1 hκ]
  · intro h
    refine ⟨δ, ?_, ?_⟩
    · simp [massAfter]
    · have : E + (n : ℝ) * income - (n : ℝ) * maint - (n : ℝ) * κ * δ
          = E + (n : ℝ) * (income - maint - κ * δ) := by ring
      simp only [reserveRepair]
      rw [this]
      have hnn : (0 : ℝ) ≤ (n : ℝ) := le_of_lt (Nat.cast_pos.mpr hn)
      nlinarith [mul_nonneg hnn (by linarith : (0 : ℝ) ≤ income - maint - κ * δ)]

/-- Починка ограничена доходом: больше, чем позволяет проверенное извлечение, починить нельзя. -/
theorem repair_rate_bound (c₀ δ ρ E maint income κ : ℝ) {n : ℕ} (hn : 0 < n) (hκ : 0 < κ)
    (hmass : c₀ ≤ massAfter c₀ δ ρ n) (hres : E ≤ reserveRepair E maint income κ ρ n) :
    ρ ≤ (income - maint) / κ := by
  have h := sustainable_implies c₀ δ ρ E maint income κ hn hmass hres
  rw [le_div_iff₀ hκ]
  nlinarith [h.2]

/-- Без дохода устойчивой починки нет: при `income = 0` описание обречено. -/
theorem no_free_repair (c₀ δ E maint κ : ℝ) {n : ℕ} (hn : 0 < n) (hδ : 0 < δ) (hκ : 0 < κ)
    (h : 0 < maint + κ * δ) :
    ¬ ∃ ρ, c₀ ≤ massAfter c₀ δ ρ n ∧ E ≤ reserveRepair E maint 0 κ ρ n := by
  intro hex
  have hiff := (repair_feasible_iff c₀ δ E maint 0 κ hn (le_of_lt hκ)).1 hex
  nlinarith [h, hiff]

/-- **Композиция с оракулом**: если ни одно событие не проверено, починку оплатить нечем — масса
описания и резерв не могут не убывать одновременно. -/
theorem no_repair_without_verified {ι : Type*} {s : Finset ι} {ok : ι → Prop} [DecidablePred ok]
    {p c₀ δ E maint κ : ℝ} (hnone : ∀ e ∈ s, ¬ ok e) (hs : 0 < s.card)
    (hδ : 0 < δ) (hκ : 0 < κ) (hm : 0 < maint) :
    ¬ ∃ ρ, c₀ ≤ massAfter c₀ δ ρ s.card ∧ E ≤ reserveRepair E maint (payout s ok p) κ ρ s.card := by
  intro hex
  have hpay : payout s ok p = 0 := payout_zero_of_none hnone
  have hiff := (repair_feasible_iff c₀ δ E maint (payout s ok p) κ hs (le_of_lt hκ)).1 hex
  rw [hpay] at hiff
  nlinarith [hδ, hκ, hm, hiff]

/-- Обратная сторона композиции: если проверенное извлечение покрывает `maint + κ·δ`, описание **можно**
держать — свидетель `ρ = δ`. Это не обещание, что доход будет, а точное «сколько нужно». -/
theorem repair_paid_by_verified {ι : Type*} {s : Finset ι} (p : ℝ) {c₀ δ E maint κ : ℝ}
    (hs : 0 < s.card) (hκ : 0 ≤ κ) (h : maint + κ * δ ≤ payout s (fun _ : ι => True) p) :
    ∃ ρ, c₀ ≤ massAfter c₀ δ ρ s.card ∧
      E ≤ reserveRepair E maint (payout s (fun _ : ι => True) p) κ ρ s.card :=
  (repair_feasible_iff c₀ δ E maint (payout s (fun _ : ι => True) p) κ hs hκ).2 h

end Medium
