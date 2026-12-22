import Mathlib

/-!
# Цена границы: инвариант стационарности и его сторона

Формальная сторона инварианта шапки `L-BOUNDARY-PRICE-1` и клейма `C-021`. В мире
`core/src/closure_dyn.rs` поток замены границы приходит как `flow`, а потеря за шаг есть
`decay * capacity`. Тогда за шаг

  `mass' = mass - decay * mass + flow`,

и стационарность ровно одна: `flow = decay * capacity`.

Доказано ровно это и ничего больше:

* `stationary_iff_replacement` — масса стоит тогда и только тогда, когда поток равен износу;
* `below_stationary_decreases` — ниже этой цены масса строго падает;
* `above_stationary_increases` — выше строго растёт.

Чего здесь НЕТ и быть не может: измеренное в `FINDING-2118` переключение лежит на 17.5 %
**выше** этого инварианта (`1.175 * capacity * decay`), и никакая теорема этого зазора не
объясняет — зазор принадлежит дискретному миру с порогом `q_min`, а не алгебре баланса.
Инвариант необходим, но не достаточен; так он и назван в шапке модуля с 15.12.
-/

namespace Medium.BoundaryPrice

/-- Масса границы стоит на месте тогда и только тогда, когда поток замены равен износу. -/
theorem stationary_iff_replacement (mass decay flow : ℝ) :
    mass - decay * mass + flow = mass ↔ flow = decay * mass := by
  constructor <;> intro h <;> linarith

/-- При полной целости стационарный поток равен `decay * capacity`: это и есть инвариант шапки. -/
theorem replacement_at_full_integrity (capacity decay : ℝ) :
    capacity - decay * capacity + decay * capacity = capacity := by ring

/-- Ниже стационарной цены масса строго падает. -/
theorem below_stationary_decreases (mass decay flow : ℝ) (hm : 0 < mass)
    (h : flow < decay * mass) : mass - decay * mass + flow < mass := by linarith

/-- Выше стационарной цены масса строго растёт. -/
theorem above_stationary_increases (mass decay flow : ℝ) (hm : 0 < mass)
    (h : decay * mass < flow) : mass < mass - decay * mass + flow := by linarith

end Medium.BoundaryPrice
