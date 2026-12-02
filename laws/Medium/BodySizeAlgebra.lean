import Mathlib

/-!
# Алгебра закона размера тела: чего не было в `BodySize.lean`

Дополнение к `laws/Medium/BodySize.lean` (предложение 97 кодера).

## Чего не хватало

`BodySize.lean` формализует четыре утверждения: монотонность по темпу,
строгую монотонность, нулевой темп, ограничение снизу базой. Модель:
`bodySize base rate grow = base + rate · grow`.

Не покрыта **алгебраическая структура** — то, чем закон отличается от любого
другого монотонного закона:

* аддитивность по росту (два периода роста складываются);
* аддитивность по базе (две базы складываются);
* аддитивность по темпу (два темпа складываются);
* композиция: рост на `g₁` потом на `g₂` равно росту на `g₁+g₂`.

Без этого нельзя сказать, ЧЕМ закон размера отличается от аддитивного:
при `bodySize = base + rate + grow` часть свойств нарушилась бы.

## Что доказывается

1. **`size_add_grow`**: `bodySize b r (g₁+g₂) = bodySize b r g₁ + r·g₂`.
   Рост за два периода = рост за первый + вклад второго.
2. **`size_add_base`**: `bodySize (b₁+b₂) r g = bodySize b₁ r g + b₂`.
   Две базы складываются.
3. **`size_add_rate`**: `bodySize b (r₁+r₂) g = bodySize b r₁ g + r₂·g`.
   Два темпа складываются (без базы, иначе двойной счёт).
4. **`size_compose`**: `bodySize (bodySize b r g₁) r g₂ = b + r·(g₁+g₂)`.
   Композиция двух ростов. Это проверка, что модель согласована: применять
   `bodySize` дважды эквивалентно одному разу с суммой темпов.
5. **`size_linear`**: размер линеен по темпу — `bodySize b r g = b + r·g`.
   Тривиально, но фиксирует, что все свойства выше СЛЕДСТВИЯ линейности.

## Почему это алгебра

Свойства (1)-(4) — уравнения, которые при другом законе нарушились бы.
Например, при `bodySize = base * rate * grow` аддитивность по росту НЕ
выполнялась бы. Значит эти теоремы проверяемы измерением.

## Чего здесь нет

* Численных значений `base`, `rate` — вопрос измерений.
* Ограничения сверху: модель линейна и не ограничена. В `F-` документах
  обсуждается плато — это ДРУГАЯ модель, и её здесь нет.
-/

namespace Medium

/-- **Размер тела**: база плюс темп на рост. Та же модель, что в
`BodySize.lean`, но над `ℝ` — для алгебры нужна аддитивность. -/
def bodySizeR (base rate grow : ℝ) : ℝ := base + rate * grow

/-! ## Аддитивность по росту -/

/-- **`size_add_grow`**: рост за два периода = рост за первый + вклад второго.

    bodySize b r (g₁+g₂) = bodySize b r g₁ + r·g₂

Это наблюдаемое следствие линейности по темпу. -/
theorem size_add_grow (b r g₁ g₂ : ℝ) :
    bodySizeR b r (g₁ + g₂) = bodySizeR b r g₁ + r * g₂ := by
  unfold bodySizeR
  ring

/-! ## Аддитивность по базе -/

/-- **`size_add_base`**: две базы складываются.

    bodySize (b₁+b₂) r g = bodySize b₁ r g + b₂ -/
theorem size_add_base (b₁ b₂ r g : ℝ) :
    bodySizeR (b₁ + b₂) r g = bodySizeR b₁ r g + b₂ := by
  unfold bodySizeR
  ring

/-! ## Аддитивность по темпу -/

/-- **`size_add_rate`**: два темпа складываются (без базы, иначе двойной счёт).

    bodySize b (r₁+r₂) g = bodySize b r₁ g + r₂·g -/
theorem size_add_rate (b r₁ r₂ g : ℝ) :
    bodySizeR b (r₁ + r₂) g = bodySizeR b r₁ g + r₂ * g := by
  unfold bodySizeR
  ring

/-! ## Композиция -/

/-- **`size_compose`**: применять `bodySize` дважды — то же, что один раз с
суммой темпов.

    bodySize (bodySize b r g₁) r g₂ = b + r·(g₁+g₂)

Это проверка согласованности модели: рост на `g₁`, потом на `g₂` даёт размер
как при одном росте на `g₁+g₂`. -/
theorem size_compose (b r g₁ g₂ : ℝ) :
    bodySizeR (bodySizeR b r g₁) r g₂ = b + r * (g₁ + g₂) := by
  unfold bodySizeR
  ring

/-! ## Линейность -/

/-- **`size_linear`**: размер линеен по темпу.

Все свойства выше — следствия этой линейности. -/
theorem size_linear (b r g : ℝ) : bodySizeR b r g = b + r * g := rfl

/-- **`size_zero_rate`**: при нулевом темпе размер равен базе.

Оценка снизу достигается: если не растёшь, остаёшься при базе. -/
theorem size_zero_rate (b g : ℝ) : bodySizeR b 0 g = b := by
  unfold bodySizeR
  ring

/-! ## Монотонность (перенос из `BodySize.lean` на `ℝ`) -/

/-- **`size_mono_rate`**: размер монотонен по темпу при положительном росте. -/
theorem size_mono_rate {b r₁ r₂ g : ℝ} (h : r₁ ≤ r₂) (hg : 0 ≤ g) :
    bodySizeR b r₁ g ≤ bodySizeR b r₂ g := by
  unfold bodySizeR
  have : r₁ * g ≤ r₂ * g := mul_le_mul_of_nonneg_right h hg
  linarith

/-- **`size_mono_grow`**: размер монотонен по росту при положительном темпе. -/
theorem size_mono_grow {b r g₁ g₂ : ℝ} (h : g₁ ≤ g₂) (hr : 0 ≤ r) :
    bodySizeR b r g₁ ≤ bodySizeR b r g₂ := by
  unfold bodySizeR
  have : r * g₁ ≤ r * g₂ := mul_le_mul_of_nonneg_left h hr
  linarith

end Medium
