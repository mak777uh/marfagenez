import Mathlib
import Medium.Organization

set_option autoImplicit false

/-!
# GenomeAlgebra: конструктивный геном — алгебра описаний, а не сдвиг числа

`Q-51`, первый срез. Сейчас наследуется скаляр `g` (`C-039`: в фиксированном пространстве рост
насыщается за ~20 поколений). Здесь вводится **описание конструкции** и доказывается, что оно
конструктивно (мутация — переписывание, а не сдвиг параметра) и что у описания есть **граница**:
при фиксированном алфавите число форм конечно, сколько бы реакций мы ни добавляли.

## Что доказано

1. `unfold` детерминирован; добавление реакции не убирает прежние (`unfold_addRxn`,
   `length_le_addRxn`); слияние описаний есть конкатенация сетей (`unfold_concat`).
2. `duplicate` даёт **резервный производитель**: в развёртке появляется вторая копия уже
   существующей реакции (`unfold_duplicate`).
3. Синтаксис **неограничен**: для любого `n` есть описание с не менее чем `n` реакциями
   (`capacity_syntax`). Это теорема о пространстве описаний, а не о жизни.
4. Мутация — переписывание (`Step`, `seed_rewrites_to`), и шаги, меняющие число параметров,
   в алгебру не входят: добавление и дублирование меняют длину развёртки строго
   (`add_step_length`, `dup_step_length`), поэтому «сдвиг числа» не является ни одним из шагов.
5. **Граница ёмкости (главное).** При фиксированном алфавите `α` кандидатов в живые множества
   ровно `2^|α|` (`living_forms_card`), поэтому любая последовательность из `2^|α|+1` кандидатов
   повторяется (`living_forms_repeat`); для алфавита CCN из шести молекул это `64`
   (`ccn_alphabet_candidates`). Значит неограниченная живая сложность **невозможна** на
   фиксированном алфавите: конструктивный геном обязан расширять алфавит (добавлять процессы со
   своими ограничениями), а не только переставлять реакции внутри него.

## Чего здесь нет

* Замыкания под переписыванием на уровне **организаций** (`T-EM1`): здесь только синтаксис сетей;
  организации считает `Medium.Organization` (`closed_union_networks`), смыкание — остаток `Q-51`.
* Самореференции `G` как ограничения внутри кодируемой сети (`T-EM3`): нужен учёт
  `Medium.MetabolicWorld` (`cᵐ_G`, `δ_G`, починка описания).
* Динамики: ни отбора, ни мутационного давления. Модуль говорит, что **допускает** описание и где
  его предел; что эволюция найдёт формы — не доказано (`NC-LF-002`).
-/

namespace Medium

/-! ## Реакция и описание -/

/-- Реакция как **данные** описания: входы, выходы, катализаторы. Не ссылка в фиксированном списке,
а значение — поэтому описание переносимо между сетями. -/
structure RxnSpec (α : Type*) where
  inputs : List α
  outputs : List α
  catalysts : List α

instance {α : Type*} : Inhabited (RxnSpec α) := ⟨⟨[], [], []⟩⟩

/-- **Конструктивный геном**: описание сети, а не число. `seed` — пустая сеть; `addRxn` добавляет
процесс; `duplicate` повторяет `k`-ю реакцию (резервный производитель); `concat` сливает две
организации. -/
inductive Genome (α : Type*) where
  | seed : Genome α
  | addRxn (g : Genome α) (inputs outputs catalysts : List α) : Genome α
  | duplicate (g : Genome α) (k : ℕ) : Genome α
  | concat (g h : Genome α) : Genome α

/-- **Развёртка описания в сеть**: детерминированная функция, а не отношение. -/
def unfold {α : Type*} : Genome α → List (RxnSpec α)
  | .seed => []
  | .addRxn g i o c => unfold g ++ [⟨i, o, c⟩]
  | .duplicate g k => unfold g ++ [(unfold g).getD k default]
  | .concat g h => unfold g ++ unfold h

/-! ## Конструктивность: мутация — переписывание -/

/-- Добавление реакции не убирает прежние: прежняя развёртка — префикс новой. -/
theorem unfold_addRxn {α : Type*} (g : Genome α) (i o c : List α) :
    unfold (Genome.addRxn g i o c) = unfold g ++ [⟨i, o, c⟩] := rfl

/-- Слияние описаний есть объединение сетей, а не новая сеть. -/
theorem unfold_concat {α : Type*} (g h : Genome α) :
    unfold (Genome.concat g h) = unfold g ++ unfold h := rfl

/-- Длина развёртки после добавления реакции ровно на единицу больше. -/
theorem length_addRxn {α : Type*} (g : Genome α) (i o c : List α) :
    (unfold (Genome.addRxn g i o c)).length = (unfold g).length + 1 := by
  simp [unfold_addRxn]

/-- Добавление реакции не сокращает описание. -/
theorem length_le_addRxn {α : Type*} (g : Genome α) (i o c : List α) :
    (unfold g).length ≤ (unfold (Genome.addRxn g i o c)).length := by
  rw [length_addRxn]; omega

/-- Резервный производитель: дубликат появляется, прежние реакции остаются. -/
theorem unfold_duplicate {α : Type*} (g : Genome α) (k : ℕ) :
    unfold (Genome.duplicate g k) = unfold g ++ [(unfold g).getD k default] := rfl

/-- Длина развёртки после дублирования на единицу больше. -/
theorem length_duplicate {α : Type*} (g : Genome α) (k : ℕ) :
    (unfold (Genome.duplicate g k)).length = (unfold g).length + 1 := by
  simp [unfold_duplicate]

/-! ## Ёмкость синтаксиса: описаний неограниченно много -/

/-- Для любого `n` есть описание с не менее чем `n` реакциями. -/
theorem capacity_syntax {α : Type*} (n : ℕ) :
    ∃ g : Genome α, n ≤ (unfold g).length := by
  induction n with
  | zero => exact ⟨Genome.seed, by simp [unfold]⟩
  | succ n ih =>
      obtain ⟨g, hg⟩ := ih
      refine ⟨Genome.addRxn g [] [] [], ?_⟩
      rw [length_addRxn]; omega

/-- **Шаг переписывания** описания: добавление процесса, дублирование (резерв) или слияние. -/
inductive Step {α : Type*} : Genome α → Genome α → Prop where
  | add (g : Genome α) (i o c : List α) : Step g (Genome.addRxn g i o c)
  | dup (g : Genome α) (k : ℕ) : Step g (Genome.duplicate g k)
  | concatL (g h : Genome α) : Step g (Genome.concat g h)

/-- Шаг-добавление меняет длину развёртки строго. -/
theorem add_step_length {α : Type*} {g h : Genome α} (i o c : List α)
    (hh : h = Genome.addRxn g i o c) :
    (unfold h).length = (unfold g).length + 1 := by
  subst hh; exact length_addRxn g i o c

/-- Шаг-дублирование меняет длину развёртки строго. -/
theorem dup_step_length {α : Type*} {g h : Genome α} (k : ℕ)
    (hh : h = Genome.duplicate g k) :
    (unfold h).length = (unfold g).length + 1 := by
  subst hh; exact length_duplicate g k

/-- Из `seed` цепочкой переписываний достигается любое описание. -/
theorem seed_rewrites_to {α : Type*} (g : Genome α) :
    Relation.ReflTransGen (Step (α := α)) Genome.seed g := by
  induction g with
  | seed => exact Relation.ReflTransGen.refl
  | addRxn g i o c ih => exact ih.tail (Step.add g i o c)
  | duplicate g k ih => exact ih.tail (Step.dup g k)
  | concat g h ihg _ => exact ihg.tail (Step.concatL g h)

/-- Слияние с пустым описанием не меняет развёртку — проверка, что `concat` не «теряет» реакции. -/
theorem concat_seed {α : Type*} (g : Genome α) :
    unfold (Genome.concat g Genome.seed) = unfold g := by
  simp [unfold_concat, unfold]

/-! ## Граница: при фиксированном алфавите форм конечное число -/

/-- Кандидатов в живые множества над алфавитом `α` ровно `2^|α|`. -/
theorem living_forms_card (α : Type*) [Fintype α] [DecidableEq α] :
    Fintype.card (Finset α) = 2 ^ Fintype.card α :=
  Fintype.card_finset

/-- Поэтому любая последовательность из `2^|α| + 1` кандидатов повторяется: неограниченной новизны
на фиксированном алфавите не бывает. -/
theorem living_forms_repeat (α : Type*) [Fintype α] [DecidableEq α]
    (f : Fin (2 ^ Fintype.card α + 1) → Finset α) :
    ∃ i j, i ≠ j ∧ f i = f j := by
  refine Fintype.exists_ne_map_eq_of_card_lt f ?_
  rw [living_forms_card]
  simp

/-- Алфавит CCN конечен: перечисление `COT.mols` покрывает все молекулы. Это данные примера, а
не постулат о мире: шесть молекул заданы конструктором `Mol` в `Medium.Organization`. -/
instance ccnMolFintype : Fintype COT.Mol :=
  Fintype.ofList COT.mols (by
    intro x
    cases x <;> simp [COT.mols])

/-- Алфавит CCN из шести молекул: кандидатов в живые множества ровно `64`. -/
theorem ccn_alphabet_candidates :
    Fintype.card (Finset COT.Mol) = 64 := by
  rw [living_forms_card]
  decide

end Medium
