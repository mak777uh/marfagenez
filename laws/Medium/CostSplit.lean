import Mathlib

/-!
# Цена роста против цены удержания: размерностное различение

Формализация `F-027` (`docs/FORMULA-COST-SPLIT.md`).

**Статус в документе:** `postulated` — «разбиение издержек принято как модель».

## Запись

    рост площади:   dA/dt = k_inc·[липид]_вне − γ·A          (L-073)
    наше:  цена УДЕРЖАНИЯ c·d·q_min  ≠  цена РОСТА k_inc·[липид]

## Что доказывается

Скорость (`м²/с`) масштабируется при смене единицы времени, площадь (`м²`) —
нет. Значит величины РАЗНОЙ размерности, и их нельзя уравнять или сложить
как числа.

Это то, чего документ не смог показать записью: «сравнивать их знаком ≠
можно только как разные величины, но не как бюджеты одной размерности».
Теперь показано формально.

## Оговорка

Формула `postulated`. Доказано размерностное различение, не истинность модели.
-/

namespace Medium

/-! ## Базовый факт: сокращение ненулевого множителя -/

/-- **`mul_eq_mul_right`**: `a·c = b·c` при `c ≠ 0` даёт `a = b`. -/
theorem mul_eq_mul_right {a b c : ℝ} (hc : c ≠ 0) (h : a * c = b * c) : a = b := by
  have hsub : (a - b) * c = 0 := by
    rw [sub_mul, h, sub_self]
  have : a - b = 0 := by
    rcases mul_eq_zero.mp hsub with h' | h'
    · exact h'
    · exact absurd h' hc
  linarith

/-! ## Скорость масштабируется, площадь нет -/

/-- **`rate_scales_with_time`**: скорость умножается на `lam` при пересчёте
единицы времени. При `lam ≠ 1` и ненулевой скорости значение меняется. -/
theorem rate_scales_with_time {lam v : ℝ} (h : lam ≠ 1) (hv : v ≠ 0) :
    lam * v ≠ v := by
  intro heq
  have h2 : lam * v = 1 * v := by rw [one_mul]; exact heq
  exact h (mul_eq_mul_right hv h2)

/-- **`area_unchanged`**: площадь при пересчёте времени не меняется. -/
theorem area_unchanged (S : ℝ) : 1 * S = S := one_mul S

/-! ## Размерности -/

/-- **`dimensions_differ`**: «скорость = площадь» не может быть физическим
равенством.

Если `v = S` верно в одних единицах, то после пересчёта времени `lam`
скорость стала `lam·v`, а площадь осталась `S`. Для физического равенства
должно быть `lam·v = S` при ЛЮБОМ `lam`, но при `lam ≠ 1` и `v ≠ 0` это
неверно. -/
theorem dimensions_differ {v S lam : ℝ} (hv : v ≠ 0) (h : v = S) (hlam : lam ≠ 1)
    (heq : lam * v = S) : False := by
  -- heq : lam * S = S, h : v = S, значит lam * v = v
  rw [← h] at heq
  have h2 : lam * v = 1 * v := by rw [one_mul]; exact heq
  exact hlam (mul_eq_mul_right hv h2)

/-- **`cannot_add_sum_varies`**: сумма «скорость + площадь» зависит от единицы
времени, значит не является физической величиной. -/
theorem cannot_add_sum_varies {v S lam1 lam2 : ℝ} (hv : v ≠ 0) (hne : lam1 ≠ lam2) :
    lam1 * v + S ≠ lam2 * v + S := by
  intro heq
  have h2 : lam1 * v = lam2 * v := by linarith
  exact hne (mul_eq_mul_right hv h2)

/-- **`cost_split_differs`**: нельзя одновременно иметь `rate = area` и
`lam·rate = area` при `lam ≠ 1` и `rate ≠ 0`.

Это форма утверждения «рост и удержание — разные бюджеты»: удержание не
пересчитывается при смене единицы времени, а рост пересчитывается, поэтому
одно и то же число не может быть обоими. -/
theorem cost_split_differs {rate area lam : ℝ} (hrate : rate ≠ 0) (hlam : lam ≠ 1) :
    ¬ (rate = area ∧ lam * rate = area) := by
  intro ⟨h1, h2⟩
  rw [← h1] at h2
  have h3 : lam * rate = 1 * rate := by rw [one_mul]; exact h2
  exact hlam (mul_eq_mul_right hrate h3)

end Medium
