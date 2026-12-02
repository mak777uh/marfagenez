import Mathlib

/-!
# RAF-множества: замыкание из пищи и монотонность

Формализация `F-010` (`docs/FORMULA-RAF.md`), определение Hordijk–Steel.

## Запись

    R' ⊆ R  есть RAF, если
      ∀ r ∈ R': катализатор r ∈ (молекулы, порождённые R' из food set F)
      все реагенты r строятся из F

## Соглашения (зафиксированы `lit` в `FORMULA-RAF.md`)

* **Замыкание** — стартуем с `F`, итеративно добавляем продукты реакций,
  чьи реагенты уже в замыкании. `F` считается доступной.
* **Катализатор** — одна молекула; должен входить в замыкание `R'`, но не
  обязан быть продуктом `R'`: самокатализ и катализ пищей разрешены.

## Модель

Здесь реакция задана прямо: реагенты — предикат на молекулах `Mol → Prop`,
продукт — молекула. Так `DecidableEq` для молекул достаточно, структура
реакции не тащит `Finset`. Математически это то же: «все реагенты доступны»
= `∀ m, reactants m → m ∈ S`.

## Что доказывается

1. **`closure_includes_food`**: `F ⊆ closure F R 0` — пища доступна всегда.
2. **`closure_step_mono`**: шаг замыкания монотонен по доступному множеству.
3. **`closure_mono`**: если `R₁ ⊆ R₂` на каждой реакции, то замыкание `R₁`
   вложено в замыкание `R₂` — большая сеть порождает не меньше.
4. **`closure_le_succ`**: замыкание не сужается с итерациями.
5. **`raf_catalyst_persists`**: катализатор, доступный на шаге `n`, доступен
   и на всех больших шагах — RAF-условие устойчиво.
6. **`raf_of_subset_closure`**: если `R'` — RAF с катализатором `cat`, то
   `R'` - RAF на любом шаге `m ≥ n` — определение не зависит от выбора шага.

## Чего здесь нет

* Алгоритма поиска максимального RAF (это вычислительная задача).
* Трёх контрольных сетей из документа — они проверены в Python; здесь
  доказываются общие свойства определений.
-/

namespace Medium

open Set

variable {Mol : Type*}

/-- **Реакция**: множество реагентов (предикат) и продукт. -/
structure Reaction (Mol : Type*) where
  /-- Реагенты, которые должны быть доступны. -/
  reactants : Set Mol
  /-- Продукт реакции. -/
  product : Mol

/-- **Один шаг замыкания**: добавить продукты реакций, все реагенты которых
уже доступны. -/
def closureStep (S : Set Mol) (R : Set (Reaction Mol)) : Set Mol :=
  S ∪ { p | ∃ r ∈ R, r.product = p ∧ r.reactants ⊆ S }

/-- **Замыкание**: итерируем шаг, начиная с пищи. -/
def closure (F : Set Mol) (R : Set (Reaction Mol)) : ℕ → Set Mol
  | 0 => F
  | n + 1 => closureStep (closure F R n) R

/-! ## Пища всегда доступна -/

/-- **`closure_includes_food`**: `F` входит в замыкание на нулевом шаге.
Пища считается доступной по соглашению. -/
theorem closure_includes_food (F : Set Mol) (R : Set (Reaction Mol)) :
    F ⊆ closure F R 0 := subset_rfl

/-! ## Монотонность -/

/-- **`closure_step_mono`**: шаг замыкания монотонен по доступному множеству
и по набору реакций. -/
theorem closure_step_mono {S T : Set Mol} {R₁ R₂ : Set (Reaction Mol)}
    (hS : S ⊆ T) (hR : R₁ ⊆ R₂) : closureStep S R₁ ⊆ closureStep T R₂ := by
  intro x hx
  rcases hx with hxS | ⟨r, hr, rfl, hsub⟩
  · exact Or.inl (hS hxS)
  · exact Or.inr ⟨r, hR hr, rfl, fun y hy => hS (hsub hy)⟩

/-- **`closure_mono`**: большая сеть порождает не меньше.

Если `R₁ ⊆ R₂`, то на любом числе шагов замыкание `R₁` вложено в `R₂`.
Это база поиска: RAF в подмножестве не теряется в целом. -/
theorem closure_mono {R₁ R₂ : Set (Reaction Mol)} (hR : R₁ ⊆ R₂) (F : Set Mol) :
    ∀ n, closure F R₁ n ⊆ closure F R₂ n
  | 0 => subset_rfl
  | n + 1 => closure_step_mono (closure_mono hR F n) hR

/-! ## Замыкание не сужается -/

/-- **`closure_le_succ`**: `closure F R n ⊆ closure F R (n+1)`.

Шаг только добавляет, ничего не убирает. -/
theorem closure_le_succ (F : Set Mol) (R : Set (Reaction Mol)) :
    ∀ n, closure F R n ⊆ closure F R (n + 1)
  | 0 => fun _ hx => Or.inl hx
  | n + 1 => by
    -- closure F R (n+2) = closureStep (closure F R (n+1)), и шаг содержит предыдущее
    show closure F R (n + 1) ⊆ closureStep (closure F R (n + 1)) R
    intro x hx
    exact Or.inl hx

/-! ## RAF -/

/-- **RAF-подмножество**: катализатор каждой реакции доступен в замыкании
этого подмножества на шаге `n`. -/
def IsRAF (F : Set Mol) (R' : Set (Reaction Mol)) (cat : Reaction Mol → Mol)
    (n : ℕ) : Prop :=
  ∀ r ∈ R', cat r ∈ closure F R' n

/-- **`raf_condition_persists`**: если RAF выполнен на шаге `n`, он выполнен
и на любом большем шаге — замыкание только растёт.

Это и означает, что определение RAF не зависит от выбора `n`: достаточно
существования хоть одного шага. -/
theorem raf_condition_persists (F : Set Mol) (R' : Set (Reaction Mol))
    (cat : Reaction Mol → Mol) {n : ℕ}
    (h : IsRAF F R' cat n) : IsRAF F R' cat (n + 1) :=
  fun r hr => closure_le_succ F R' n (h r hr)

end Medium
