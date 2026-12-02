import Mathlib

/-!
# Правило κ: распределение энергии и предел при PAL → 1

Формализация `F-005` (`docs/FORMULA-KAPPA.md`).

## Запись

    E = κ·E  на поддержание сомы  +  (1−κ)·E  на рост и размножение,   κ = 1/PAL

## Что доказывается

`PAL → 1` (лежачий режим) даёт остаток `1 − κ → 0`: вся энергия идёт на
поддержание, роста нет. Это единственная проверка, где запись ведёт себя
правильно без оговорок.

## Ограничение (честное)

Формула помечена `postulated` — «нет определения». Поэтому здесь доказаны
только свойства **алгебры правила κ**:
  * `κ·E + (1−κ)·E = E` — разделение полное, ничего не теряется;
  * `PAL = 1 ⇒ κ = 1 ⇒ остаток 0` — лежачий режим;
  * `PAL > 1 ⇒ 0 < κ < 1` — работает только при активности;
  * `κ` убывает по `PAL` — чем активнее, тем меньше доля на поддержание.

**Что НЕ доказано:** что `κ = 1/PAL` верно для организма. Это `postulated`,
и документ сам показывает, что «остаток» в реальности — активность, а не рост.
Формализация алгебры не превращает постулат в факт.
-/

namespace Medium

/-! ## Определения -/

/-- **Правило κ**: доля энергии на поддержание обратна уровню активности. -/
noncomputable def energyShare (pal : ℝ) : ℝ := 1 / pal

/-- **Остаток**: доля энергии на рост и размножение. -/
noncomputable def growthShare (pal : ℝ) : ℝ := 1 - energyShare pal

/-! ## Полнота разделения -/

/-- **`kappa_split_complete`**: части складываются в целое при любом разбиении.

Какова бы ни была доля κ, «κ·E на одно + (1−κ)·E на другое» даёт ровно E.
Это проверка того, что правило ничего не теряет и не создаёт. -/
theorem kappa_split_complete (κ E : ℝ) : κ * E + (1 - κ) * E = E := by
  ring

/-! ## Предел при PAL → 1 -/

/-- **`kappa_at_one`**: в лежачем режиме (`PAL = 1`) вся энергия идёт на
поддержание: `κ = 1`. Это единственная проверка, где запись ведёт себя
правильно без оговорок (документ `F-005`). -/
theorem kappa_at_one : energyShare 1 = 1 := by
  unfold energyShare
  norm_num

/-- **`remainder_at_one_is_zero`**: следствие — остаток на рост РОВНО нуль.
В лежачем режиме роста нет. -/
theorem remainder_at_one_is_zero : growthShare 1 = 0 := by
  unfold growthShare energyShare
  norm_num

/-! ## Работает только при активности -/

/-- **`kappa_between_zero_and_one`**: при `PAL > 1` доля на поддержание строго
между 0 и 1 — есть и поддержание, и остаток.

Это ограничение применимости: запись осмысленна только для активного
организма. -/
theorem kappa_between_zero_and_one {pal : ℝ} (h : 1 < pal) :
    0 < energyShare pal ∧ energyShare pal < 1 := by
  unfold energyShare
  constructor
  · exact div_pos one_pos (by linarith)
  · rw [div_lt_one (by linarith)]
    linarith

/-- **`remainder_positive_of_active`**: при `PAL > 1` остаток положителен —
есть на что расти. Именно это нарушается в лежачем режиме. -/
theorem remainder_positive_of_active {pal : ℝ} (h : 1 < pal) :
    0 < growthShare pal := by
  unfold growthShare energyShare
  rw [sub_pos, div_lt_one (by linarith)]
  linarith

/-! ## Монотонность -/

/-- **`kappa_strictAntiOn`**: `κ` строго убывает по PAL. Чем активнее
организм, тем МЕНЬШУЮ долю энергии он тратит на поддержание.

Это согласуется с таблицей `F-005`: у лыжниц (PAL 3.4) κ = 0.294, у
среднего взрослого (PAL 1.7) κ = 0.588. -/
theorem kappa_strictAntiOn {pal₁ pal₂ : ℝ} (h1 : 0 < pal₁) (h : pal₁ < pal₂) :
    energyShare pal₂ < energyShare pal₁ := by
  unfold energyShare
  -- 1/pal2 < 1/pal1 при 0 < pal1 < pal2: one_div_lt_one_div даёт обратное отношение
  rw [one_div_lt_one_div (by linarith) h1]
  exact h

end Medium
