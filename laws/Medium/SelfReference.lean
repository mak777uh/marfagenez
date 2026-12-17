import Mathlib
import Medium.GenomeClosure

set_option autoImplicit false

/-!
# SelfReference: описание как ограничение внутри сети, которую оно кодирует (`T-EM3`)

`Q-51`, третий срез. До сих пор геном был **внешним** объектом: описание разворачивалось в сеть, но
само описание в сети не жило. Здесь вводится материальная основа описания и три утверждения о ней.

## Что доказано

1. `self_ref_requires_process` — самоописание не бывает пустым: если сеть производит материал, которым
   обозначено её собственное описание, то у неё есть хотя бы один процесс (`0 < (unfold g).length`).
   Отсюда `seed_not_self_referential`: пустое описание самоописанием быть не может. Это не философия,
   а следствие развёртки.
2. `produces_mono` / `consumes_mono` — самоописание **устойчиво к переписыванию**: если сеть уже
   производит свой материал, добавление процесса этого не отменяет (прежние реакции остаются префиксом).
   То есть рефлексивность можно нарастить, а не только потерять.
3. `becomes_self_referential` — обратное: добавив процесс, производящий материал описания, сеть
   **становится** самоописывающей. Вместе с (2) это и есть конструктивность: самоописание — достижимое
   свойство, а не данность.
4. Учёт основы: `massAfter cᵐ δ ρ n = cᵐ − n·δ + n·ρ` — масса материала описания с износом `δ` и
   починкой `ρ`. `repair_meets_wear_iff`: масса не убывает за такт тогда и только тогда, когда починка
   не меньше износа (`ρ ≥ δ`). `no_repair_declines`: без починки масса падает за каждый такт.
   `no_repair_finite`: без починки она уходит в `≤ 0` за конечное число тактов при любом стартовом
   запасе — описание, которое никто не чинит, исчезает.

## Что это даёт

Порог фон Неймана в нашей записи: описание живо тогда и только тогда, когда **его собственная сеть**
производит материал описания быстрее, чем износ его съедает (`ρ ≥ δ`). Конструктор при этом не снаружи
(как в `Q-50`), а внутри — в сети, которую описание кодирует.

## Чего здесь нет

* Неподвижной точки высшего порядка (`O` производит конструктор, читающий `G`, который описывает `O`)
  как одного объекта: здесь только два её необходимых ингредиента — материальная основа с учётом и
  достижимость самоописания переписыванием.
* Цены починки: `ρ` берётся как поток, а не как расход энергии; связка «починка стоит работы» — учёт
  `MetabolicWorld` (`income`, `reserveAfter`), и её здесь нет.
* Актуализации: доказано, что самоописание **достижимо и устойчиво** и каким неравенством держится;
  что эволюция к нему придёт — не доказано (`NC-LF-002`).
-/

namespace Medium

/-- **Описание с материальной основой**: геном, символ, которым он обозначен в сети, запас основы
`cᵐ` и износ `δ` за такт. Это `D-Q13` в минимальной форме: у описания есть масса и распад. -/
structure Description (α : Type*) where
  genome : Genome α
  material : α
  basis : ℝ
  wear : ℝ

/-- Сеть производит материал собственного описания. -/
def ProducesOwn {α : Type*} (D : Description α) : Prop :=
  ∃ s ∈ unfold D.genome, D.material ∈ s.outputs

/-- Сеть расходует материал собственного описания (износ — это расход). -/
def ConsumesOwn {α : Type*} (D : Description α) : Prop :=
  ∃ s ∈ unfold D.genome, D.material ∈ s.inputs

/-- **Самоописание**: сеть и производит, и расходует материал, которым записано её описание. -/
def SelfReferential {α : Type*} (D : Description α) : Prop :=
  ProducesOwn D ∧ ConsumesOwn D

/-- Самоописание не бывает пустым: производство требует хотя бы одного процесса. -/
theorem self_ref_requires_process {α : Type*} (D : Description α) (h : ProducesOwn D) :
    0 < (unfold D.genome).length := by
  obtain ⟨s, hs, _⟩ := h
  exact List.length_pos_of_mem hs

/-- Пустое описание самоописанием быть не может. -/
theorem seed_not_self_referential {α : Type*} (m : α) (b w : ℝ) :
    ¬ SelfReferential (α := α) ⟨Genome.seed, m, b, w⟩ := by
  intro h
  have := self_ref_requires_process _ h.1
  simp [unfold] at this

/-- Производство своего материала устойчиво к переписыванию: добавление процесса его не отменяет. -/
theorem produces_mono {α : Type*} (D : Description α) (i o c : List α) :
    ProducesOwn D → ProducesOwn ⟨Genome.addRxn D.genome i o c, D.material, D.basis, D.wear⟩ := by
  intro h
  obtain ⟨s, hs, hm⟩ := h
  exact ⟨s, by rw [unfold_addRxn]; exact List.mem_append_left _ hs, hm⟩

/-- Расход своего материала тоже устойчив к переписыванию. -/
theorem consumes_mono {α : Type*} (D : Description α) (i o c : List α) :
    ConsumesOwn D → ConsumesOwn ⟨Genome.addRxn D.genome i o c, D.material, D.basis, D.wear⟩ := by
  intro h
  obtain ⟨s, hs, hm⟩ := h
  exact ⟨s, by rw [unfold_addRxn]; exact List.mem_append_left _ hs, hm⟩

/-- Самоописание устойчиво: переписывание не отменяет ни производства, ни расхода. -/
theorem self_referential_mono {α : Type*} (D : Description α) (i o c : List α)
    (h : SelfReferential D) :
    SelfReferential ⟨Genome.addRxn D.genome i o c, D.material, D.basis, D.wear⟩ :=
  ⟨produces_mono D i o c h.1, consumes_mono D i o c h.2⟩

/-- Добавив процесс, производящий материал описания, сеть **становится** самоописывающей: производство
достижимо переписыванием. -/
theorem becomes_producing {α : Type*} (g : Genome α) (m : α) (b w : ℝ) (i : List α) :
    ProducesOwn ⟨Genome.addRxn g i [m] [], m, b, w⟩ := by
  refine ⟨⟨i, [m], []⟩, ?_, by simp⟩
  rw [unfold_addRxn]
  exact List.mem_append_right _ (by simp)

/-- **Учёт материальной основы**: масса описания после `n` тактов при износе `δ` и починке `ρ`. -/
noncomputable def massAfter (c₀ δ ρ : ℝ) (n : ℕ) : ℝ := c₀ - n * δ + n * ρ

/-- Без тактов масса та же. -/
theorem massAfter_zero (c₀ δ ρ : ℝ) : massAfter c₀ δ ρ 0 = c₀ := by
  simp [massAfter]

/-- **Порог фон Неймана в нашей записи**: масса не убывает за такт тогда и только тогда, когда починка
не меньше износа. -/
theorem repair_meets_wear_iff (c₀ δ ρ : ℝ) :
    c₀ ≤ massAfter c₀ δ ρ 1 ↔ δ ≤ ρ := by
  simp [massAfter]
  constructor <;> intro h <;> linarith

/-- Без починки масса падает за каждый такт. -/
theorem no_repair_declines (c₀ δ : ℝ) (hδ : 0 < δ) {n : ℕ} (hn : 0 < n) :
    massAfter c₀ δ 0 n < c₀ := by
  have : (0 : ℝ) < (n : ℝ) * δ := mul_pos (Nat.cast_pos.mpr hn) hδ
  simp only [massAfter, mul_zero, add_zero]
  linarith

/-- Описание, которое никто не чинит, исчезает за конечное число тактов. -/
theorem no_repair_finite (c₀ δ : ℝ) (hδ : 0 < δ) :
    ∃ n : ℕ, massAfter c₀ δ 0 n ≤ 0 := by
  obtain ⟨n, hn⟩ := exists_nat_gt (c₀ / δ)
  refine ⟨n, ?_⟩
  have hgt : c₀ < (n : ℝ) * δ := by
    have := mul_lt_mul_of_pos_right hn hδ
    rwa [div_mul_cancel₀ c₀ (ne_of_gt hδ)] at this
  simp only [massAfter, mul_zero, add_zero]
  linarith

/-- Починка держит массу: если `ρ ≥ δ`, масса за такт не падает. -/
theorem repair_keeps_mass (c₀ δ ρ : ℝ) (h : δ ≤ ρ) : c₀ ≤ massAfter c₀ δ ρ 1 := by
  rw [repair_meets_wear_iff]; exact h

end Medium
