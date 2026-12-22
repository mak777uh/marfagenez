import Mathlib

/-!
# Замыкание ремонта: внутреннее восстановление необратимо, внешнее rescue — нет

Задача `CODE-2026-0012`; прибор — `checks/repair_polynomials.py`; ревизия
предрегистрации — `docs/REVISION-DQ9-prereg.md`.

## Что здесь доказывается

Предрегистрация `B-P1` (`research/closure-world/DESIGN.md` §13.9) объявляла
предсказанием числа `5/6, 13/12, 77/60`. Это сумма `Σ_{j=k}^{m} 1/j` при
`ρ = 0`, то есть **выключенная** петля «ремонт чинит ремонт»: предсказание,
которое не может провалиться. Настоящий первичный исход — **необратимость**:

    P(возврат выше порога | порог пересёкнут) = 0   при внутреннем замыкании,
    P(возврат выше порога | порог пересёкнут) > 0   при внешнем rescue.

Здесь доказано ровно это — на модели `k`-из-`m`, где состояние `n` — число
исправных ремонтных модулей, отказ уносит `n` в `n-1`, а восстановление
внутреннее разрешено только при `n ≥ k` (починить может только то, что ещё
выше порога):

* `internal_repair_unavailable` — при `n < k` внутреннее восстановление
  невозможно: правило возвращает `n`;
* `failure_keeps_below` — отказ уводит вниз и остаётся ниже `k`;
* `internal_never_returns` — **необратимость по индукции**: никакая конечная
  последовательность внутренних шагов не возвращает `n ≥ k`, если он уже
  `n < k`. Это и есть `P(возврат) = 0`, только без вероятностей: событие
  невозможно, значит его вероятность ноль;
* `rescue_returns` и `rescue_breaks_invariance` — при внешнем rescue возврат
  ВОЗМОЖЕН, инвариантность множества `{n < k}` ложна, контрпример приводится
  (`k = 2`, `n = 1`, rescue даёт `2`). Это и есть `P(возврат) > 0`: событие
  возможно, значит на ненулевом множестве исходов оно имеет ненулевую
  вероятность.

## Что НЕ доказано (честно)

* **Сами полиномы.** `E[T]·δ_R = Σ_{n=k}^{m} Σ_{j=n}^{m} r^{j-n}(n-1)!/j!` здесь
  не формализованы: это считает прибор точными дробями
  (`checks/repair_polynomials.py`), сверяя рекурсию, двойную сумму и решение
  линейной системы.
* **Вероятностная часть.** «`P(возврат) = 0`» доказано как невозможность
  события в детерминированной модели шага, а не как теорема о цепи Маркова:
  пространство исходов и распределение здесь не вводятся.
* **Стоимость и энергия.** Конкуренция ремонта с ремонтным модулем за один
  бюджет (то, из-за чего полиномы становятся нулевой моделью) не
  моделируется — это вопрос эксперимента, а не этого файла.
-/

namespace Medium.RepairAbsorbing

variable {k m : ℕ}

/-- Правило внутреннего шага: `n` — число исправных модулей; `true` — попытка
восстановления, `false` — отказ. Внутреннее восстановление разрешено только
при `n ≥ k`: порог `k` — минимальная исправность, при которой ремонт ещё
функционирует. -/
def stepInternal (k m n : ℕ) (repair : Bool) : ℕ :=
  if repair then (if k ≤ n then min (n + 1) m else n) else n - 1

/-- Внешний rescue: возвращает `n` на порог `k` независимо от того, чем он был
до этого. Это и есть «неописанный источник» из §13.7 `DESIGN.md`. -/
def stepRescue (k n : ℕ) : ℕ := max n k

/-- При `n < k` внутреннее восстановление не срабатывает: правило возвращает `n`. -/
theorem internal_repair_unavailable {n : ℕ} (hn : n < k) :
    stepInternal k m n true = n := by
  unfold stepInternal
  have hk : ¬ k ≤ n := by omega
  simp [hk]

/-- Отказ уводит вниз: из `n < k` получается `n - 1 < k`. -/
theorem failure_keeps_below {n : ℕ} (hn : n < k) :
    stepInternal k m n false < k := by
  unfold stepInternal
  simp
  omega

/-- Один внутренний шаг из `n < k` остаётся ниже `k` — в обе стороны развилки. -/
theorem internal_step_keeps_below {n : ℕ} (hn : n < k) (repair : Bool) :
    stepInternal k m n repair < k := by
  cases repair
  · exact failure_keeps_below hn
  · rw [internal_repair_unavailable hn]
    exact hn

/-- **Необратимость внутреннего замыкания.** Никакая конечная последовательность
внутренних шагов не поднимает `n` на порог `k` или выше, если он уже ниже:
событие «возврат выше порога» невозможно, значит `P(возврат) = 0`. -/
theorem internal_never_returns {n : ℕ} (hn : n < k) :
    ∀ steps : List Bool,
      steps.foldl (fun n repair => stepInternal k m n repair) n < k := by
  intro steps
  induction steps generalizing n with
  | nil => exact hn
  | cons head tail ih =>
      simp only [List.foldl_cons]
      exact ih (internal_step_keeps_below hn head)

/-- Внешний rescue возвращает на порог: `max n k ≥ k`. -/
theorem rescue_returns (n : ℕ) : k ≤ stepRescue k n := by
  unfold stepRescue
  exact le_max_right n k

/-- **Инвариантность множества `{n < k}` при rescue ложна**, и это не слова:
контрпример `k = 2`, `n = 1` — было ниже порога, стало ровно на пороге.
То есть при внешнем rescue `P(возврат) > 0`, а не ноль. -/
theorem rescue_breaks_invariance :
    ¬ ∀ n : ℕ, n < 2 → stepRescue 2 n < 2 := by
  intro hall
  have h := hall 1 (by decide)
  unfold stepRescue at h
  omega

end Medium.RepairAbsorbing
