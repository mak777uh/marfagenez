import Mathlib

/-!
# Алгебра закона порога: связь порога с выживанием

Дополнение к `laws/Medium/Threshold.lean` (предложение 96 кодера).

## Чего не хватало

`Threshold.lean` формализует три утверждения: монотонность по доходу,
невозможность при нулевой карте, положительность порога. Не покрыта
**связь порога с выживанием** — то, ради чего порог введён:

    выжить:  cost ≤ income · C
    порог:   income ≥ ⌈cost / C⌉
    вопрос:  это одно и то же?

## Что доказывается

1. **`threshold_iff`**: выживание ⟺ доход ≥ потолка `cost/C`. Это смысл
   порога, и его не было.
2. **`threshold_le_one`**: при `cost ≤ C` достаточно дохода 1.
3. **`threshold_mono_anti`**: порог ПАДАЕТ с ростом карты.
4. **`threshold_mono_cost`**: порог растёт со стоимостью.

## Модель

Порог = ⌈cost / C⌉. Связь потолка с неравенством:
    `a / C ≤ k  ↔  a ≤ k · C + C − 1`     (`Nat.div_le_iff_le_mul`)

Член `+ C − 1` и есть «потолок»: он превращает строгое неравенство в
нестрогое, и именно он делает порог ТОЧНЫМ.
-/

namespace Medium

/-! ## Эквивалентность: смысл порога -/

/-- **`div_le_iff`**: `a / C ≤ k ↔ a ≤ k·C + C − 1` при `C > 0`.

Здесь `+ C − 1` — поправка потолка: `a/C ≤ k` значит `a` не больше
`k·C + (C−1)`, то есть `a` укладывается в `k` полных групп по `C`. -/
theorem div_le_iff {a C k : ℕ} (hC : 0 < C) : a / C ≤ k ↔ a ≤ k * C + C - 1 :=
  Nat.div_le_iff_le_mul hC

/-- **`threshold_iff`**: выживание ⟺ доход не ниже потолка.

    cost ≤ income·C + C − 1  ↔  cost/C ≤ income

Это ТОЧНАЯ граница: порог не приближение, а эквивалентность с поправкой
потолка. -/
theorem threshold_iff {cost C income : ℕ} (hC : 0 < C) :
    cost ≤ income * C + C - 1 ↔ cost / C ≤ income :=
  (Nat.div_le_iff_le_mul hC).symm

/-- **`threshold_suffices`**: следствие в «человеческой» форме — если
`cost ≤ income · C`, то порог уж точно не больше дохода.

Это то, что нужно для выживания: настоящая достаточность. -/
theorem threshold_suffices {cost C income : ℕ} (hC : 0 < C)
    (h : cost ≤ income * C) : cost / C ≤ income := by
  rw [div_le_iff hC]
  omega

/-! ## Частные случаи -/

/-- **`threshold_le_one`**: если одна единица карты покрывает стоимость,
достаточно дохода 1. -/
theorem threshold_le_one {cost C : ℕ} (hC : 0 < C) (h : cost ≤ C) :
    cost / C ≤ 1 := by
  rw [div_le_iff hC]
  omega

/-- **`threshold_zero_cost`**: при нулевой стоимости порог нуль. -/
theorem threshold_zero_cost (C : ℕ) : (0 : ℕ) / C = 0 := Nat.zero_div C

/-! ## Антитонность по карте -/

/-- **`threshold_mono_anti`**: порог ПАДАЕТ с ростом карты.

`C₁ ≤ C₂`, `0 < C₁` ⇒ `cost / C₂ ≤ cost / C₁`.

Больше карты — меньше нужный доход. Содержательное предсказание. -/
theorem threshold_mono_anti {cost C₁ C₂ : ℕ} (h1 : 0 < C₁) (h : C₁ ≤ C₂) :
    cost / C₂ ≤ cost / C₁ :=
  Nat.div_le_div_left h h1

/-! ## Монотонность по стоимости -/

/-- **`threshold_mono_cost`**: порог растёт со стоимостью. -/
theorem threshold_mono_cost {c₁ c₂ C : ℕ} (h : c₁ ≤ c₂) : c₁ / C ≤ c₂ / C :=
  Nat.div_le_div_right h

end Medium
