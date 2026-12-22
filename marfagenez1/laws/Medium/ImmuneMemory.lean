import Mathlib

set_option autoImplicit false

/-!
# ImmuneMemory: память негативных контролей монотонна, а робастность не равна безопасности

Вопрос `Q-57`. Здесь формализуется то, что лаборатория уже делает руками (гейты и негативные
контроли), и то, чего она **не** имеет права из этого выводить.

## Часть 1: память

`NegMemory` — это пара множеств: `known` (классы, о которых мы знаем, что они бывают) и `tested`
(классы, для которых есть негативный контроль). Долг — `known \ tested`.

* `memory_mono` — добавление проверки не удаляет уже проверенное (память только растёт);
* `debt_not_increasing` — добавление проверки известного класса не увеличивает долг;
* `debt_strict` — если класс был в долге, долг строго уменьшается на единицу;
* `exclusion_claim_refutable` — утверждение «все известные классы проверены» опровергается
  **одним** свидетелем. Отсюда правило лаборатории: `bounded`-негатив (конечный набор плеч) не
  читается как измеренное исключение (`NC-LF-003`).

## Часть 2: робастность

`robustAt w r I g` — «точка `g` выживает при износе `w`» (`w ≤ ρ·g·I`, нижний край полосы из
`LineageBand`). Тогда:

* `robustAt_mono_stress` — робастность монотонна по стрессу: пережил больший износ — переживёт
  меньший;
* `canalization_not_security` — **канализация не безопасность**: точка, устойчивая к привычному
  стрессу, погибает при выросшем, хотя всё ещё лежит в допустимой полосе;
* `cryptic_release` — **криптическая вариация**: две точки, неразличимые по выживанию в старом
  стрессе, расходятся в новом — «нейтральное волокно» высвобождается;
* `fiber_width_shrinks` — ширина нейтрального волокна по признаку сжимается ровно на
  `(wNew − wOld)/(ρ·I)`: это выведенное число, а не метафора.

Числа измеренного случая (`FINDING-2154`, `FINDING-2155`) проверены отдельно: `g = 0.2282`
устойчива при `w = 0.10` и погибает при `w = 0.13` при `ρ = 1`, `I = 0.5`; сжатие волокна `0.06`.

## Что это даёт и чего не даёт

Даёт: монотонность памяти и различение «робастность к привычному / безопасность под новым» стали
теоремами, а не оговорками, и цена сжатия волокна — числом.

Не даёт: ничего о **вероятностях** обнаружения (теория множеств, а не меры); ничего о
**адверсарии**, который целенаправленно ищет непроверенный класс — формализовано только то, что
такой класс существует, если он есть в `known`; ничего о **невзламываемости** (`NC-LF-003`).
Статика не различает путь: множество выживающих зависит только от конечного износа, поэтому
разница «резкий скачок против плавного сдвига» — динамика, её надо измерять (прогон), а не выводить.
-/

namespace Medium

/-- Память негативных контролей: известные классы и проверенные классы. -/
structure NegMemory where
  /-- Классы, о которых известно, что они бывают. -/
  known : Finset Nat
  /-- Классы, для которых есть негативный контроль. -/
  tested : Finset Nat

/-- **Память только растёт.** Добавление проверки не удаляет уже проверенное. -/
theorem memory_mono (m : NegMemory) (k : Nat) : m.tested ⊆ insert k m.tested := by
  intro x hx
  exact Finset.mem_insert_of_mem hx

/-- **Долг не увеличивается.** Проверка известного класса не расширяет множество непроверенных. -/
theorem debt_not_increasing (m : NegMemory) (k : Nat) :
    (m.known \ insert k m.tested).card ≤ (m.known \ m.tested).card := by
  apply Finset.card_le_card
  intro x hx
  rw [Finset.mem_sdiff] at hx ⊢
  exact ⟨hx.1, fun h => hx.2 (Finset.mem_insert_of_mem h)⟩

/-- **Долг строго уменьшается**, если проверен класс, который был в долге. -/
theorem debt_strict (m : NegMemory) (k : Nat) (hk : k ∈ m.known) (hkt : k ∉ m.tested) :
    (m.known \ insert k m.tested).card < (m.known \ m.tested).card := by
  have hset : m.known \ insert k m.tested = (m.known \ m.tested).erase k := by
    ext x
    by_cases hxk : x = k
    · subst hxk
      simp [Finset.mem_sdiff, hkt]
    · simp [Finset.mem_sdiff, Finset.mem_erase, Finset.mem_insert, hxk]
  rw [hset]
  exact Finset.card_erase_lt_of_mem (Finset.mem_sdiff.mpr ⟨hk, hkt⟩)

/-- **`bounded`-негатив не равен исключению.** Утверждение «все известные классы проверены»
опровергается одним непроверенным классом; конечный набор плеч такого утверждения не даёт. -/
theorem exclusion_claim_refutable (m : NegMemory) (k : Nat) (hk : k ∈ m.known)
    (hkt : k ∉ m.tested) : ¬ (∀ x, x ∈ m.known → x ∈ m.tested) := by
  intro h
  exact hkt (h k hk)

/-- Робастность при износе `w`: точка `g` выживает (`w ≤ ρ·g·I`) — нижний край полосы. -/
def robustAt (w r I g : ℝ) : Prop := w ≤ r * g * I

/-- **Робастность монотонна по стрессу:** пережил больший износ — переживёт меньший. -/
theorem robustAt_mono_stress {wOld wNew r I g : ℝ} (h : wOld ≤ wNew)
    (hnew : robustAt wNew r I g) : robustAt wOld r I g := le_trans h hnew

/-- **Канализация не безопасность.** Точка, устойчивая к привычному износу `wOld`, может погибнуть
при выросшем `wNew`, оставаясь в допустимой полосе по признаку. -/
theorem canalization_not_security {wOld wNew r I g : ℝ}
    (hlo : robustAt wOld r I g) (hhi : r * g * I < wNew) :
    robustAt wOld r I g ∧ ¬ robustAt wNew r I g :=
  ⟨hlo, fun h => absurd h (not_le.mpr hhi)⟩

/-- **Криптическая вариация.** Две точки, неразличимые по выживанию в старом стрессе, расходятся в
новом: одна гибнет, вторая нет. Нейтральное волокно высвобождается под новым стрессом. -/
theorem cryptic_release {wOld wNew r I g₁ g₂ : ℝ}
    (h1 : robustAt wOld r I g₁) (h2 : robustAt wOld r I g₂)
    (hhi : r * g₁ * I < wNew) (hlo : robustAt wNew r I g₂) :
    robustAt wOld r I g₁ ∧ robustAt wOld r I g₂ ∧ ¬ robustAt wNew r I g₁ ∧ robustAt wNew r I g₂ :=
  ⟨h1, h2, fun h => absurd h (not_le.mpr hhi), hlo⟩

/-- **Ширина нейтрального волокна сжимается** ровно на `(wNew − wOld)/(ρ·I)`. -/
theorem fiber_width_shrinks {wOld wNew r I : ℝ} (hrI : r * I ≠ 0) :
    wNew / (r * I) - wOld / (r * I) = (wNew - wOld) / (r * I) := by
  field_simp

/-- Измеренный случай (`FINDING-2155`): `g = 0.2282` устойчива при `w = 0.10` и погибает при
`w = 0.13` при `ρ = 1`, `I = 0.5` — то есть «привычное» пережито, «новое» нет. -/
example : robustAt (0.10 : ℝ) 1 (0.5 : ℝ) (0.2282 : ℝ) ∧
    ¬ robustAt (0.13 : ℝ) 1 (0.5 : ℝ) (0.2282 : ℝ) := by
  constructor <;> norm_num [robustAt]

/-- Сжатие волокна при этом сдвиге — `0.06` по признаку: выведенное число, а не описание. -/
example : (0.13 : ℝ) / (1 * 0.5) - (0.10 : ℝ) / (1 * 0.5) = 0.06 := by
  norm_num

end Medium
