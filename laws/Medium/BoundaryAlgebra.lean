import Mathlib

/-!
# Алгебра закона границы: то, чего не было в `Boundary.lean`

Дополнение к `laws/Medium/Boundary.lean` (предложение 93 кодера).

## Чего не хватало

`Boundary.lean` формализует только три теоремы: монотонность по богатству,
строгую монотонность и отсутствие границы при равенстве. Не формализована
**алгебраическая структура** закона: как компонуются шаги, складываются
вклады, переставляются темпы.

## Что доказывается здесь

`growth r t = r · t` (богатство на темп) — мультипликативная модель.

1. **`growth_additive_in_rate`**: два шага подряд дают то же, что сумма темпов.
2. **`growth_additive_in_richness`**: среда из двух вкладов даёт сумму вкладов.
3. **`growth_monotone_rate`**: монотонность по темпу.
4. **`growth_monotone_richness`**: монотонность по богатству (для `ℝ`).
5. **`growth_transitive`**: композиция двух границ даёт границу.
6. **`growth_compose_strict`**: строгое по богатству + слабое по темпу даёт
   строгое.
7. **`growth_swap`**: `growth (r·s) t = growth r (s·t)` — симметрия.

## Почему это алгебра, а не тавтология

Каждое свойство — отдельное уравнение, которое могло бы не выполняться.
При законе `growth r t = r + t` свойство (1) нарушилось бы. Здесь показано,
какие наблюдаемые следствия имеет мультипликативность.
-/

namespace Medium

/-- **Рост населения**: богатство, умноженное на темп. Та же модель, что в
`Boundary.lean`, но над `ℝ` — для алгебры нужна аддитивность. -/
def growthR (r t : ℝ) : ℝ := r * t

/-! ## Аддитивность -/

/-- **`growth_additive_in_rate`**: `growth r (t₁ + t₂) = growth r t₁ + growth r t₂`. -/
theorem growth_additive_in_rate (r t₁ t₂ : ℝ) :
    growthR r (t₁ + t₂) = growthR r t₁ + growthR r t₂ := by
  unfold growthR
  ring

/-- **`growth_additive_in_richness`**: `growth (r₁+r₂) t = growth r₁ t + growth r₂ t`. -/
theorem growth_additive_in_richness (r₁ r₂ t : ℝ) :
    growthR (r₁ + r₂) t = growthR r₁ t + growthR r₂ t := by
  unfold growthR
  ring

/-! ## Монотонность -/

/-- **`growth_monotone_rate`**: рост монотонен по темпу при неотрицательном
богатстве. -/
theorem growth_monotone_rate {r t₁ t₂ : ℝ} (hr : 0 ≤ r) (h : t₁ ≤ t₂) :
    growthR r t₁ ≤ growthR r t₂ := by
  unfold growthR
  exact mul_le_mul_of_nonneg_left h hr

/-- **`growth_monotone_richness`**: рост монотонен по богатству при
неотрицательном темпе. -/
theorem growth_monotone_richness {r₁ r₂ t : ℝ} (hr : r₁ ≤ r₂) (ht : 0 ≤ t) :
    growthR r₁ t ≤ growthR r₂ t := by
  unfold growthR
  exact mul_le_mul_of_nonneg_right hr ht

/-! ## Транзитивность -/

/-- **`growth_transitive`**: `r₁ ≤ r₂ ≤ r₃` даёт `growth r₁ t ≤ growth r₃ t`. -/
theorem growth_transitive {r₁ r₂ r₃ t : ℝ} (h₁ : r₁ ≤ r₂) (h₂ : r₂ ≤ r₃) (ht : 0 ≤ t) :
    growthR r₁ t ≤ growthR r₃ t :=
  growth_monotone_richness (le_trans h₁ h₂) ht

/-! ## Композиция строгого и слабого -/

/-- **`growth_compose_strict`**: строгое по богатству вместе со слабым по
темпу даёт СТРОГОЕ неравенство.

    r₁ < r₂, 0 < t₁, t₁ ≤ t₂  ⇒  growth r₁ t₁ < growth r₂ t₂ -/
theorem growth_compose_strict {r₁ r₂ t₁ t₂ : ℝ} (hr0 : 0 ≤ r₁) (hr : r₁ < r₂)
    (ht1 : 0 < t₁) (ht : t₁ ≤ t₂) : growthR r₁ t₁ < growthR r₂ t₂ := by
  unfold growthR
  have h1 : r₁ * t₁ < r₂ * t₁ := mul_lt_mul_of_pos_right hr ht1
  -- r₂ > 0: r₁ >= 0 и r₁ < r₂. Без 0 <= r₁ теорема ЛОЖНА:
  -- при r₁ = -5, r₂ = -4, t₁ = t₂ = 1 вышло бы -5 < -4, что верно,
  -- но при t₂ > t₁ и r₂ < 0 неравенство по темпу переворачивается.
  have hr2 : 0 < r₂ := by linarith
  have h2 : r₂ * t₁ ≤ r₂ * t₂ := mul_le_mul_of_nonneg_left ht (le_of_lt hr2)
  linarith

/-! ## Перестановка -/

/-- **`growth_swap`**: `growth (r·s) t = growth r (s·t)` — симметрия
множителей. При аддитивном законе нарушилось бы. -/
theorem growth_swap (r s t : ℝ) : growthR (r * s) t = growthR r (s * t) := by
  unfold growthR
  ring

end Medium
