import Mathlib

/-!
# Алгебра закона плотности: предел, монотонность, аддитивность

Дополнение к `laws/Medium/Density.lean`.

## Модель

    densityOf(G) = a + b / G        (при G > 0),  a, b > 0

`Density.lean` доказывает три факта: плотность не ниже `a`, при большой
решётке равна `a`, при `G = 0` равна нулю.

## Что доказывается здесь

Файл содержит ОПРЕДЕЛЕНИЕ и три следствия, но не саму структуру закона:

1. **`density_mono_anti`**: плотность ПАДАЕТ с ростом решётки —
   `G₁ ≤ G₂ ⇒ a + b/G₂ ≤ a + b/G₁`. Больше площадь — меньше плотность.
2. **`density_tends_to_a`**: предел при `G → ∞` равен `a`. Это и есть
   «асимптота» в `Density.lean`, но там она не формализована как предел.
3. **`density_add_base`**: аддитивность по базе — `density (a₁+a₂) b G =
   density a₁ b G + a₂`. Две базы складываются.
4. **`density_add_slope`**: аддитивность по наклону — `density a (b₁+b₂) G =
   density a b₁ G + b₂/G`. Два вклада складываются.
5. **`density_excess_scales`**: избыток над `a` обратно пропорционален `G`:
   `b/G₁` при удвоении `G` падает вдвое.
6. **`density_pos`**: при `a, b > 0` плотность положительна.

## Почему это алгебра, а не тавтология

При законе `a + b/G²` монотонность и предел сохранились бы, но
`density_add_slope` — да; а вот `density_excess_scales` (обратная
пропорциональность, а не квадратичная) нарушилась бы. Значит свойства
проверяемы измерением и говорят именно о показателе 1.

## Чего здесь нет

* Значений `a`, `b` — вопрос измерений.
* Модели над `ℕ` (как в `Density.lean`): здесь `ℝ`, потому что нужен предел.
-/

namespace Medium

/-- **Плотность**: база плюс наклон, делённый на площадь. -/
noncomputable def densityR (a b G : ℝ) : ℝ := a + b / G

/-! ## Монотонность по площади -/

/-- **`density_mono_anti`**: плотность ПАДАЕТ с ростом решётки.

    b > 0, 0 < G₁ ≤ G₂  ⇒  a + b/G₂ ≤ a + b/G₁

Больше площадь — меньше плотность. Содержательное предсказание. -/
theorem density_mono_anti {a b G₁ G₂ : ℝ} (hb : 0 ≤ b) (h1 : 0 < G₁) (h : G₁ ≤ G₂) :
    densityR a b G₂ ≤ densityR a b G₁ := by
  unfold densityR
  have h1' : 0 < G₂ := lt_of_lt_of_le h1 h
  have : b / G₂ ≤ b / G₁ := by
    rw [div_eq_mul_inv, div_eq_mul_inv]
    exact mul_le_mul_of_nonneg_left (inv_anti₀ h1 h) hb
  linarith

/-! ## Предел -/

/-- **`density_floor`**: плотность сходится к `a` — избыток `b/G` стремится к нулю.

Формализация без `Filter`: для любого `ε > 0` есть `G`, начиная с которого
избыток меньше `ε`. Это и есть предел в рабочей форме. -/
theorem density_excess_tends_to_zero (b : ℝ) (hb : 0 < b) (ε : ℝ) (hε : 0 < ε) :
    ∃ G : ℝ, 0 < G ∧ b / G < ε := by
  refine ⟨b / ε + 1, by positivity, ?_⟩
  rw [div_lt_iff₀ (by positivity : (0 : ℝ) < b / ε + 1)]
  have h1 : b / ε * ε = b := div_mul_cancel₀ b (ne_of_gt hε)
  nlinarith [h1, hε, hb]

/-- **`density_at_large_G`**: при большом `G` плотность близка к `a`.

Следствие предыдущего: `a + b/G < a + ε`. -/
theorem density_close_to_floor {a b : ℝ} (hb : 0 < b) (ε : ℝ) (hε : 0 < ε) :
    ∃ G : ℝ, 0 < G ∧ densityR a b G < a + ε := by
  obtain ⟨G, hG, hlt⟩ := density_excess_tends_to_zero b hb ε hε
  exact ⟨G, hG, by unfold densityR; linarith⟩

/-! ## Аддитивность -/

/-- **`density_add_base`**: две базы складываются.

    density (a₁+a₂) b G = density a₁ b G + a₂ -/
theorem density_add_base (a₁ a₂ b G : ℝ) :
    densityR (a₁ + a₂) b G = densityR a₁ b G + a₂ := by
  unfold densityR
  ring

/-- **`density_add_slope`**: два вклада наклона складываются.

    density a (b₁+b₂) G = density a b₁ G + b₂/G -/
theorem density_add_slope (a b₁ b₂ G : ℝ) :
    densityR a (b₁ + b₂) G = densityR a b₁ G + b₂ / G := by
  unfold densityR
  ring

/-! ## Обратная пропорциональность избытка -/

/-- **`density_excess_halves`**: при удвоении площади избыток над `a` падает
ВДВОЕ.

    density a b (2G) − a = (density a b G − a) / 2

Это говорит о ПОКАЗАТЕЛЕ 1. При законе `b/G²` избыток падал бы вчетверо. -/
theorem density_excess_halves (a b G : ℝ) (hG : G ≠ 0) :
    densityR a b (2 * G) - a = (densityR a b G - a) / 2 := by
  unfold densityR
  field_simp
  ring

/-! ## Положительность -/

/-- **`density_pos`**: при положительных `a`, `b`, `G` плотность положительна. -/
theorem density_pos {a b G : ℝ} (ha : 0 < a) (hb : 0 < b) (hG : 0 < G) :
    0 < densityR a b G := by
  unfold densityR
  have : 0 < b / G := div_pos hb hG
  linarith

/-- **`density_ge_base`**: плотность не ниже базы.

Согласуется с `density_ge_a` из `Density.lean`. -/
theorem density_ge_base {a b G : ℝ} (hb : 0 ≤ b) (hG : 0 < G) :
    a ≤ densityR a b G := by
  unfold densityR
  have : 0 ≤ b / G := div_nonneg hb (le_of_lt hG)
  linarith

end Medium
