import Mathlib

/-!
# Алгебра закона периода: чего не было в `Period.lean`

Дополнение к `laws/Medium/Period.lean` (предложение 99 кодера).

## Чего не хватало

`Period.lean` формализует четыре утверждения: больший лаг даёт больший период,
период не меньше лага, нулевой лаг даёт нулевой период, отношение периодов.
Модель: `periodOf k tau = k · tau`.

Не покрыта **алгебраическая структура** — то, чем умножение отличается от
любой монотонной функции:

* аддитивность по лагу (`k₁+k₂` даёт сумму периодов);
* аддитивность по шагу (`tau₁+tau₂`);
* композиция (два периода подряд);
* симметрия (порядок лага и шага не важен).

Без этого нельзя сказать, ЧЕМ закон периода отличается от аддитивного:
при `periodOf = k + tau` часть свойств нарушилась бы.

## Что доказывается

1. **`period_add_lag`**: `periodOf (k₁+k₂) tau = periodOf k₁ tau + periodOf k₂ tau`.
   Два интервала подряд = сумма периодов.
2. **`period_add_step`**: `periodOf k (tau₁+tau₂) = periodOf k tau₁ + periodOf k tau₂`.
3. **`period_compose`**: `periodOf (periodOf k₁ tau₁) ...` — не имеет смысла
   (тип), поэтому композиция формулируется как ассоциативность произведения:
   два шага по `tau` при лаге `k` дают `2·k·tau`.
4. **`period_swap`**: `periodOf k tau = periodOf tau k` — симметрия
   множителей. Лаг и шаг меняются местами без изменения периода.
5. **`period_one_lag`**: период при лаге 1 равен шагу — единица измерения.

## Почему это алгебра

Свойства (1)-(2) — уравнения, которые при законе `k + tau` нарушились бы.
Значит они проверяемы измерением, а не тавтологичны.

## Чего здесь нет

* Численных значений `k`, `tau` — вопрос измерений.
* Единицы измерения периода: в `Period.lean` это `Nat`; здесь `ℝ`, чтобы
  работала алгебра (аддитивность требует поля).
-/

namespace Medium

/-- **Период**: лаг, умноженный на шаг. Та же модель, что в `Period.lean`,
но над `ℝ` — для алгебры нужна аддитивность. -/
def periodR (lag step : ℝ) : ℝ := lag * step

/-! ## Аддитивность по лагу -/

/-- **`period_add_lag`**: два интервала подряд дают сумму периодов.

    periodOf (k₁+k₂) τ = periodOf k₁ τ + periodOf k₂ τ

Наблюдаемое следствие мультипликативности: интервал `k₁+k₂` шагов покрывает
то же время, что `k₁` и `k₂` по отдельности. -/
theorem period_add_lag (k₁ k₂ τ : ℝ) :
    periodR (k₁ + k₂) τ = periodR k₁ τ + periodR k₂ τ := by
  unfold periodR
  ring

/-! ## Аддитивность по шагу -/

/-- **`period_add_step`**: два шага складываются.

    periodOf k (τ₁+τ₂) = periodOf k τ₁ + periodOf k τ₂ -/
theorem period_add_step (k τ₁ τ₂ : ℝ) :
    periodR k (τ₁ + τ₂) = periodR k τ₁ + periodR k τ₂ := by
  unfold periodR
  ring

/-! ## Симметрия -/

/-- **`period_swap`**: лаг и шаг меняются местами без изменения периода.

    periodOf k τ = periodOf τ k

Два интервала по `τ` при лаге `k` — то же время, что `τ` интервалов по `k`.
Это симметрия множителей; при законе `k + τ` её не было бы. -/
theorem period_swap (k τ : ℝ) : periodR k τ = periodR τ k := by
  unfold periodR
  ring

/-! ## Единичный лаг и ассоциативность -/

/-- **`period_one_lag`**: период при лаге 1 равен шагу. Единица измерения. -/
theorem period_one_lag (τ : ℝ) : periodR 1 τ = τ := by
  unfold periodR
  ring

/-- **`period_assoc`**: два шага по `τ` при лаге `k` дают `2·k·τ` — то есть
удвоенный период. Композиция двух одинаковых периодов.

    periodR k (2·τ) = 2 · periodR k τ -/
theorem period_doubles (k τ : ℝ) : periodR k (2 * τ) = 2 * periodR k τ := by
  unfold periodR
  ring

/-- **`period_scales`**: период масштабируется по любому множителю.

    periodR (c·k) τ = c · periodR k τ -/
theorem period_scales (c k τ : ℝ) : periodR (c * k) τ = c * periodR k τ := by
  unfold periodR
  ring

/-! ## Монотонность (перенос из `Period.lean` на `ℝ`) -/

/-- **`period_mono_lag`**: период монотонен по лагу при положительном шаге. -/
theorem period_mono_lag {k₁ k₂ τ : ℝ} (h : k₁ ≤ k₂) (hτ : 0 ≤ τ) :
    periodR k₁ τ ≤ periodR k₂ τ := by
  unfold periodR
  exact mul_le_mul_of_nonneg_right h hτ

/-- **`period_mono_step`**: период монотонен по шагу при положительном лаге. -/
theorem period_mono_step {τ₁ τ₂ k : ℝ} (h : τ₁ ≤ τ₂) (hk : 0 ≤ k) :
    periodR k τ₁ ≤ periodR k τ₂ := by
  unfold periodR
  exact mul_le_mul_of_nonneg_left h hk

/-- **`period_nonneg`**: при неотрицательных лаге и шаге период неотрицателен. -/
theorem period_nonneg {k τ : ℝ} (hk : 0 ≤ k) (hτ : 0 ≤ τ) : 0 ≤ periodR k τ :=
  mul_nonneg hk hτ

end Medium
