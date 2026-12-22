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

## Две половины и почему их две

Запись выше требует **двух** вещей: (а) катализатор каждой реакции доступен
(RA) и (б) все реагенты строятся из пищи (F-generated). До наряда RAF-STRICT
в Lean была формализована только (а) — `IsRAF` ниже, — а `checks/organization.py`
считал обе (`RA` и `F_generated`). Расхождение закрыто не правкой документа, а
предикатом `IsRAFStrong` = `FGenerated` (б) `∧ Catalysed` (а), и теоремами о
том, что он **строго** сильнее: `rafStrong_implies_raf` (прямо),
`rafGhost_weak_not_strong` (обратное ложно).

## Что доказывается

1. **`closure_includes_food`**: `F ⊆ closure F R 0` — пища доступна всегда.
2. **`closure_step_mono`**: шаг замыкания монотонен по доступному множеству.
3. **`closure_mono`**: если `R₁ ⊆ R₂` на каждой реакции, то замыкание `R₁`
   вложено в замыкание `R₂` — большая сеть порождает не меньше.
4. **`closure_le_succ`**: замыкание не сужается с итерациями.
5. **`raf_condition_persists`**: катализатор, доступный на шаге `n`, доступен
   и на всех больших шагах — RAF-условие устойчиво.
6. **`not_mem_closure`**: молекулу, которой нет в пище и которую не производит
   ни одна реакция, замыкание не содержит ни на каком шаге.
7. **`closure_mono_le`**: замыкание монотонно по номеру шага.
8. **`rafStrong_implies_raf`**: сильный предикат влечёт слабый (`IsRAF`).
9. **`rafStrong_at_common_step`**: при равномерном свидетеле генерации обе
   половины сильного предиката выполняются на **одном** шаге.
10. **`rafGhost_weak_not_strong`** (**главная**): сеть `rafGhost`, где катализ
    есть, а замыкания нет, — слабо RAF и **не** сильно RAF. Обратное
    включение ложно, и это не «недоказанность», а контрпример.
11. **`raf_catalysis_without_closure`**: у той же сети каталитическая половина
    выполнена, генеративная — нет (механизм строгости назван).
12. **`rafNoCatalyst_closed_without_catalysis`**: обратный контроль —
    генерация есть, катализа нет; сильный предикат терпит именно на катализе.
13. **`raf_halves_combinations`** (сводка): реализуются три комбинации половин,
    а четвёртая (`strong ∧ ¬weak`) невозможна — сильный предикат строго вложен
    в слабый, а не «независим» от него.

## Чего здесь нет

* Алгоритма поиска максимального RAF (это вычислительная задача).
* Эквивалентности поточечной и равномерной генерации **без** конечности `R'`:
  `FGenerated` взята поточечной (дословно как `F_generated` в
  `checks/organization.py`), а слияние шагов доказано при равномерном
  свидетеле (`rafStrong_at_common_step`). На всех контрольных сетях файла
  набор реакций конечен, и обе формы совпадают.
* Сетей `Organization.lean` (`rafNet`, `rafNoInflow`, `unionNet`) — это словарь
  организации (чужой наряд), он здесь не импортируется: контрольные сети ниже
  построены в словаре этого файла и повторяют его идею (`rafCore` — ядро
  `a ⇄ b`, `rafNoCatalyst` — снятый катализатор).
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

theorem closure_mono_le_add (F : Set Mol) (R : Set (Reaction Mol)) (n : ℕ) :
    ∀ k, closure F R n ⊆ closure F R (n + k)
  | 0 => subset_rfl
  | k + 1 => (closure_mono_le_add F R n k).trans (closure_le_succ F R (n + k))

/-- **`closure_mono_le`**: замыкание монотонно по номеру шага — из
`n ≤ m` следует `closure F R n ⊆ closure F R m`. -/
theorem closure_mono_le (F : Set Mol) (R : Set (Reaction Mol))
    {n m : ℕ} (h : n ≤ m) : closure F R n ⊆ closure F R m := by
  obtain ⟨k, rfl⟩ := Nat.le.dest h
  exact closure_mono_le_add F R n k

/-! ## Чего замыкание не содержит -/

/-- **`not_mem_closure`**: молекула, которой нет в пище и которую не производит
ни одна реакция набора, не входит в замыкание **ни на каком** шаге.

Это инструмент отрицательных контролей: `ghost` ниже не появляется никогда, и
именно на нём ломаются генеративная и каталитическая половины. -/
theorem not_mem_closure {F : Set Mol} {R : Set (Reaction Mol)} {g : Mol}
    (hgF : g ∉ F) (hgR : ∀ r ∈ R, r.product ≠ g) : ∀ n, g ∉ closure F R n
  | 0 => hgF
  | n + 1 => by
    intro hmem
    rcases hmem with hmem | ⟨r, hr, hprod, _⟩
    · exact not_mem_closure hgF hgR n hmem
    · exact hgR r hr hprod

/-! ## RAF -/

/-- **RAF-подмножество**: катализатор каждой реакции доступен в замыкании
этого подмножества на шаге `n`.

Это **только каталитическая половина** (RA у Hordijk–Steel). Вторая половина —
`ReactantClosed`/`FGenerated` ниже; вместе они дают `IsRAFStrong`. -/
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

/-! ## Вторая половина: замыкание по реагентам (F-generated)

`docs/FORMULA-RAF.md:10-11,32` обещает «все реагенты r строятся из F» =
`reactants ⊆ замыкание(R', F)`. В `IsRAF` этого нет — есть только катализатор.
Ниже половина введена отдельным предикатом, чтобы её можно было проверять
порознь (как `F_generated` в `checks/organization.py`).
-/

/-- **Замыкание по реагентам на шаге `n`**: у каждой реакции подмножества все
реагенты уже лежат в замыкании `R'` из пищи на этом шаге. -/
def ReactantClosed (F : Set Mol) (R' : Set (Reaction Mol)) (n : ℕ) : Prop :=
  ∀ r ∈ R', r.reactants ⊆ closure F R' n

/-- **F-порождённость** (вторая половина, дословно как `F_generated` прибора):
для каждой реакции подмножества все её реагенты попадают в замыкание на
некотором шаге — то есть `inputs(r) ⊆ F(R)`.

Поточечная форма выбрана намеренно: `checks/organization.py` считает
неподвижную точку `F(R)` и проверяет `inputs ⊆ F(R)` по каждой реакции, а не
требует одного общего шага. Для конечного `R'` формы совпадают (см. шапку). -/
def FGenerated (F : Set Mol) (R' : Set (Reaction Mol)) : Prop :=
  ∀ r ∈ R', ∃ n, r.reactants ⊆ closure F R' n

/-- Равномерная (одношаговая) форма F-порождённости: один шаг на все реакции. -/
def UniformClosed (F : Set Mol) (R' : Set (Reaction Mol)) : Prop :=
  ∃ n, ReactantClosed F R' n

/-- **`uniformClosed_implies_fGenerated`**: равномерный свидетель даёт
поточечную F-порождённость. -/
theorem uniformClosed_implies_fGenerated {F : Set Mol} {R' : Set (Reaction Mol)}
    (h : UniformClosed F R') : FGenerated F R' := by
  obtain ⟨n, hn⟩ := h
  exact fun r hr => ⟨n, hn r hr⟩

/-- **Каталитическая половина** (RA), на каком-то шаге: ровно `∃ n, IsRAF … n`,
то есть «достаточно существования хоть одного шага» из `raf_condition_persists`. -/
def Catalysed (F : Set Mol) (R' : Set (Reaction Mol))
    (cat : Reaction Mol → Mol) : Prop :=
  ∃ n, IsRAF F R' cat n

/-- **Сильный RAF** (Hordijk–Steel дословно, обе половины): все реагенты
строятся из пищи **и** каждая реакция катализируется молекулой из замыкания.

Это и есть формализация записи `docs/FORMULA-RAF.md:10-11`; прежний `IsRAF`
держал только второй конъюнкт. -/
def IsRAFStrong (F : Set Mol) (R' : Set (Reaction Mol))
    (cat : Reaction Mol → Mol) : Prop :=
  FGenerated F R' ∧ Catalysed F R' cat

/-! ## Сильный влечёт слабый -/

/-- **`rafStrong_implies_raf`**: сильный RAF влечёт слабый (`Catalysed`, то есть
`∃ n, IsRAF … n`).

Доказательство — проекция второго конъюнкта, и это не случайность: сильный
предикат **определён** как конъюнкция, в которой слабый стоит целиком. Теорема
фиксирует направление, чтобы обратное можно было опровергать контрпримером, а не
сомнением. -/
theorem rafStrong_implies_raf {F : Set Mol} {R' : Set (Reaction Mol)}
    {cat : Reaction Mol → Mol} (h : IsRAFStrong F R' cat) : Catalysed F R' cat :=
  h.2

/-- **`rafStrong_at_common_step`**: при равномерном свидетеле генерации обе
половины сильного предиката выполняются на **одном** шаге — замыкание только
растёт, поэтому свидетели сливаются.

Смысл: определение не зависит от того, на каком шаге смотреть каждую половину,
если генерация свидетеля равномерна (конечные сети). -/
theorem rafStrong_at_common_step {F : Set Mol} {R' : Set (Reaction Mol)}
    {cat : Reaction Mol → Mol} (hgen : UniformClosed F R') (hcat : Catalysed F R' cat) :
    ∃ n, ReactantClosed F R' n ∧ IsRAF F R' cat n := by
  obtain ⟨n₁, h₁⟩ := hgen
  obtain ⟨n₂, h₂⟩ := hcat
  refine ⟨n₁ + n₂, ?_, ?_⟩
  · intro r hr
    exact fun x hx => closure_mono_le F R' (by omega) (h₁ r hr hx)
  · intro r hr
    exact closure_mono_le F R' (by omega) (h₂ r hr)

/-! ## Контрольные сети (словарь этого файла)

Молекулы: пища, две молекулы цикла `a ⇄ b` и `ghost` — молекула, которой в
сети **нет**: её не производит ни одна реакция. `ghost` не экзотика, а ровно то
место, где две половины расходятся.
-/

/-- Молекулы контрольных сетей. -/
inductive RafMol where
  /-- Пища: единственное, что дано извне. -/
  | food
  /-- Первая молекула цикла `a ⇄ b`. -/
  | a
  /-- Вторая молекула цикла `a ⇄ b`. -/
  | b
  /-- Молекула, которой в сети нет: её не производит ни одна реакция. -/
  | ghost
  deriving DecidableEq, Repr

/-- Пища контрольных сетей: только `food`. -/
def rafFood : Set RafMol := {RafMol.food}

/-! ### `rafCore`: обе половины выполнены

`food → a` (кат. `a`), `a → b` (кат. `b`), `b → a` (кат. `a`) — цикл
`a ⇄ b` под притоком пищи. Та же сеть, что `rafNet` в
`laws/Medium/Organization.lean`, записанная предикатами. -/

/-- `food → a`. -/
def c1 : Reaction RafMol := { reactants := {RafMol.food}, product := RafMol.a }

/-- `a → b`. -/
def c2 : Reaction RafMol := { reactants := {RafMol.a}, product := RafMol.b }

/-- `b → a` — замыкает цикл `a ⇄ b`. -/
def c3 : Reaction RafMol := { reactants := {RafMol.b}, product := RafMol.a }

/-- **Сеть `rafCore`**: приток + автокаталитическое ядро. -/
def rafCore : Set (Reaction RafMol) := { r | r = c1 ∨ r = c2 ∨ r = c3 }

/-- Катализаторы `rafCore`: `a`, `b`, `a` (по продукту реакции). -/
def coreCat (r : Reaction RafMol) : RafMol :=
  if r.product = RafMol.b then RafMol.b else RafMol.a

theorem c1_mem : c1 ∈ rafCore := Or.inl rfl

theorem c2_mem : c2 ∈ rafCore := Or.inr (Or.inl rfl)

theorem c3_mem : c3 ∈ rafCore := Or.inr (Or.inr rfl)

/-- Пища в замыкании `rafCore` на любом шаге. -/
theorem core_food_mem (n : ℕ) : RafMol.food ∈ closure rafFood rafCore n :=
  closure_mono_le rafFood rafCore (Nat.zero_le n) (by show RafMol.food ∈ rafFood; simp [rafFood])

/-- `a` появляется на шаге 1: реакция `c1` включена уже пищей. -/
theorem core_a_mem_one : RafMol.a ∈ closure rafFood rafCore 1 := by
  show RafMol.a ∈ closureStep (closure rafFood rafCore 0) rafCore
  refine Or.inr ⟨c1, c1_mem, rfl, ?_⟩
  intro x hx
  show x ∈ rafFood
  simpa [c1, rafFood] using hx

/-- `a` в замыкании на шаге 2 (шаг 1 вложен в шаг 2). -/
theorem core_a_mem_two : RafMol.a ∈ closure rafFood rafCore 2 :=
  closure_le_succ rafFood rafCore 1 core_a_mem_one

/-- `b` появляется на шаге 2: `c2` включается, когда появился `a`. -/
theorem core_b_mem_two : RafMol.b ∈ closure rafFood rafCore 2 := by
  show RafMol.b ∈ closureStep (closure rafFood rafCore 1) rafCore
  refine Or.inr ⟨c2, c2_mem, rfl, ?_⟩
  intro x hx
  have hxa : x = RafMol.a := by simpa [c2] using hx
  subst hxa
  exact core_a_mem_one

/-- **Генерация `rafCore`**: на шаге 2 все реагенты всех трёх реакций на месте. -/
theorem core_reactantClosed : ReactantClosed rafFood rafCore 2 := by
  intro r hr
  rcases hr with rfl | rfl | rfl
  · intro x hx
    have hxf : x = RafMol.food := by simpa [c1] using hx
    subst hxf
    exact core_food_mem 2
  · intro x hx
    have hxa : x = RafMol.a := by simpa [c2] using hx
    subst hxa
    exact core_a_mem_two
  · intro x hx
    have hxb : x = RafMol.b := by simpa [c3] using hx
    subst hxb
    exact core_b_mem_two

/-- **Катализ `rafCore`**: на шаге 2 каждый катализатор в замыкании. -/
theorem core_catalysed : Catalysed rafFood rafCore coreCat := by
  refine ⟨2, ?_⟩
  intro r hr
  rcases hr with rfl | rfl | rfl
  · simpa [coreCat, c1] using core_a_mem_two
  · simpa [coreCat, c2] using core_b_mem_two
  · simpa [coreCat, c3] using core_a_mem_two

/-- **`rafCore_isStrong`**: обе половины выполнены — сильный RAF. -/
theorem rafCore_isStrong : IsRAFStrong rafFood rafCore coreCat :=
  ⟨uniformClosed_implies_fGenerated ⟨2, core_reactantClosed⟩, core_catalysed⟩

/-- **`rafCore_both_halves_one_step`**: у `rafCore` обе половины выполняются на
одном шаге `n = 2` — слияние свидетелей работает на конкретной сети. -/
theorem rafCore_both_halves_one_step :
    ∃ n, ReactantClosed rafFood rafCore n ∧ IsRAF rafFood rafCore coreCat n :=
  rafStrong_at_common_step ⟨2, core_reactantClosed⟩ core_catalysed

/-! ### `rafGhost`: катализ есть, замыкания нет

`food → a` (кат. `a`), `a + ghost → b` (кат. `a`). Реакция `g2` включается
только если доступен `ghost`, а `ghost` не производит ни одна реакция.
Катализатор `a` при этом доступен — **каталитическая половина выполнена,
генеративная нет**. -/

/-- `food → a`. -/
def g1 : Reaction RafMol := { reactants := {RafMol.food}, product := RafMol.a }

/-- `a + ghost → b`: `ghost` в сети не производится. -/
def g2 : Reaction RafMol := { reactants := {RafMol.a, RafMol.ghost}, product := RafMol.b }

/-- **Сеть `rafGhost`**: слабо RAF, но не сильно. -/
def rafGhost : Set (Reaction RafMol) := { r | r = g1 ∨ r = g2 }

/-- Катализаторы `rafGhost`: обе реакции катализируются доступным `a`. -/
def ghostCat (_ : Reaction RafMol) : RafMol := RafMol.a

theorem g1_mem : g1 ∈ rafGhost := Or.inl rfl

theorem g2_mem : g2 ∈ rafGhost := Or.inr rfl

/-- `ghost` не производится ни одной реакцией `rafGhost`. -/
theorem ghost_not_produced : ∀ r ∈ rafGhost, r.product ≠ RafMol.ghost := by
  intro r hr
  rcases hr with rfl | rfl
  · simp [g1]
  · simp [g2]

/-- **`ghost_not_mem_ghost`**: `ghost` не входит в замыкание `rafGhost` никогда. -/
theorem ghost_not_mem_ghost (n : ℕ) : RafMol.ghost ∉ closure rafFood rafGhost n :=
  not_mem_closure (by simp [rafFood]) ghost_not_produced n

/-- `a` в замыкании `rafGhost` на шаге 1. -/
theorem ghost_a_mem_one : RafMol.a ∈ closure rafFood rafGhost 1 := by
  show RafMol.a ∈ closureStep (closure rafFood rafGhost 0) rafGhost
  refine Or.inr ⟨g1, g1_mem, rfl, ?_⟩
  intro x hx
  show x ∈ rafFood
  simpa [g1, rafFood] using hx

/-- **`rafGhost_catalysed`**: каталитическая половина выполнена на шаге 1. -/
theorem rafGhost_catalysed : Catalysed rafFood rafGhost ghostCat := by
  refine ⟨1, ?_⟩
  intro r hr
  rcases hr with rfl | rfl
  · simpa [ghostCat] using ghost_a_mem_one
  · simpa [ghostCat] using ghost_a_mem_one

/-- **`rafGhost_not_generated`**: генеративная половина ложна — реакция `g2`
требует `ghost`, которого нет ни на каком шаге. -/
theorem rafGhost_not_generated : ¬ FGenerated rafFood rafGhost := by
  intro h
  obtain ⟨n, hn⟩ := h g2 g2_mem
  exact ghost_not_mem_ghost n (hn (by simp [g2]))

/-- **`rafGhost_weak_not_strong`** (**главная теорема строгости**): сеть
`rafGhost` слабо RAF (катализ есть) и **не** сильно RAF (замыкания нет).

Значит `IsRAF` — строго слабее `IsRAFStrong`: обратное включение не теорема, а
ложь на конкретной сети. Именно этого расхождения не хватало до наряда
RAF-STRICT: слабый предикат пропускал сеть, которую прибор
(`checks/organization.py`, `RAF = RA ∧ F_generated`) отвергает. -/
theorem rafGhost_weak_not_strong :
    Catalysed rafFood rafGhost ghostCat ∧ ¬ IsRAFStrong rafFood rafGhost ghostCat :=
  ⟨rafGhost_catalysed, fun hstrong => rafGhost_not_generated hstrong.1⟩

/-- **`raf_catalysis_without_closure`**: механизм строгости назван — катализ
выполнен, замыкание нет. Это и есть «сеть, где катализатор есть, а реагенты из
пищи не строятся». -/
theorem raf_catalysis_without_closure :
    Catalysed rafFood rafGhost ghostCat ∧ ¬ FGenerated rafFood rafGhost :=
  ⟨rafGhost_catalysed, rafGhost_not_generated⟩

/-! ### `rafNoCatalyst`: замыкание есть, катализа нет

`food → a` (кат. `a`), `a → b` (**кат. `ghost`**) — контроль «снятый
катализатор», как `rafNoCatalyst` в `checks/organization.py`. Генерация
выполнена полностью, катализатор второй реакции недостижим. -/

/-- `food → a`. -/
def d1 : Reaction RafMol := { reactants := {RafMol.food}, product := RafMol.a }

/-- `a → b` с катализатором `ghost` — то есть без достижимого катализатора. -/
def d2 : Reaction RafMol := { reactants := {RafMol.a}, product := RafMol.b }

/-- **Сеть `rafNoCatalyst`**: генерация есть, катализа нет. -/
def rafNoCatalyst : Set (Reaction RafMol) := { r | r = d1 ∨ r = d2 }

/-- Катализаторы `rafNoCatalyst`: `a` для первой реакции, `ghost` для второй. -/
def noCatCat (r : Reaction RafMol) : RafMol :=
  if r.product = RafMol.b then RafMol.ghost else RafMol.a

theorem d1_mem : d1 ∈ rafNoCatalyst := Or.inl rfl

theorem d2_mem : d2 ∈ rafNoCatalyst := Or.inr rfl

/-- `ghost` не производится ни одной реакцией `rafNoCatalyst`. -/
theorem nochat_ghost_not_produced : ∀ r ∈ rafNoCatalyst, r.product ≠ RafMol.ghost := by
  intro r hr
  rcases hr with rfl | rfl
  · simp [d1]
  · simp [d2]

/-- `ghost` не входит в замыкание `rafNoCatalyst` ни на каком шаге. -/
theorem nochat_ghost_not_mem (n : ℕ) :
    RafMol.ghost ∉ closure rafFood rafNoCatalyst n :=
  not_mem_closure (by simp [rafFood]) nochat_ghost_not_produced n

/-- Пища в замыкании `rafNoCatalyst` на любом шаге. -/
theorem nochat_food_mem (n : ℕ) : RafMol.food ∈ closure rafFood rafNoCatalyst n :=
  closure_mono_le rafFood rafNoCatalyst (Nat.zero_le n)
    (by show RafMol.food ∈ rafFood; simp [rafFood])

/-- `a` в замыкании `rafNoCatalyst` на шаге 1. -/
theorem nochat_a_mem_one : RafMol.a ∈ closure rafFood rafNoCatalyst 1 := by
  show RafMol.a ∈ closureStep (closure rafFood rafNoCatalyst 0) rafNoCatalyst
  refine Or.inr ⟨d1, d1_mem, rfl, ?_⟩
  intro x hx
  show x ∈ rafFood
  simpa [d1, rafFood] using hx

/-- `b` в замыкании `rafNoCatalyst` на шаге 2. -/
theorem nochat_b_mem_two : RafMol.b ∈ closure rafFood rafNoCatalyst 2 := by
  show RafMol.b ∈ closureStep (closure rafFood rafNoCatalyst 1) rafNoCatalyst
  refine Or.inr ⟨d2, d2_mem, rfl, ?_⟩
  intro x hx
  have hxa : x = RafMol.a := by simpa [d2] using hx
  subst hxa
  exact nochat_a_mem_one

/-- **`rafNoCatalyst_generated`**: генеративная половина выполнена. -/
theorem rafNoCatalyst_generated : FGenerated rafFood rafNoCatalyst := by
  refine uniformClosed_implies_fGenerated ⟨2, ?_⟩
  intro r hr
  rcases hr with rfl | rfl
  · intro x hx
    have hxf : x = RafMol.food := by simpa [d1] using hx
    subst hxf
    exact nochat_food_mem 2
  · intro x hx
    have hxa : x = RafMol.a := by simpa [d2] using hx
    subst hxa
    exact closure_le_succ rafFood rafNoCatalyst 1 nochat_a_mem_one

/-- **`rafNoCatalyst_not_catalysed`**: каталитическая половина ложна — у второй
реакции нет достижимого катализатора. -/
theorem rafNoCatalyst_not_catalysed : ¬ Catalysed rafFood rafNoCatalyst noCatCat := by
  intro h
  obtain ⟨n, hn⟩ := h
  have hmem : RafMol.ghost ∈ closure rafFood rafNoCatalyst n := by
    simpa [noCatCat, d2] using hn d2 d2_mem
  exact nochat_ghost_not_mem n hmem

/-- **`rafNoCatalyst_closed_without_catalysis`**: обратный контроль — генерация
есть, катализа нет; сильный предикат терпит именно на каталитической половине,
а не «на чём угодно». -/
theorem rafNoCatalyst_closed_without_catalysis :
    FGenerated rafFood rafNoCatalyst ∧ ¬ Catalysed rafFood rafNoCatalyst noCatCat :=
  ⟨rafNoCatalyst_generated, rafNoCatalyst_not_catalysed⟩

/-- **`rafNoCatalyst_not_strong`**: сеть без катализатора не сильно RAF. -/
theorem rafNoCatalyst_not_strong : ¬ IsRAFStrong rafFood rafNoCatalyst noCatCat :=
  fun h => rafNoCatalyst_not_catalysed h.2

/-! ## Сводка: сильный строго вложен в слабый -/

/-- **`raf_halves_combinations`** (сводка, по образцу
`organization_and_viability_independent` в `laws/Medium/OrganizationBridge.lean`,
но с честным итогом): реализуются **три** комбинации половин — (сильный ∧ слабый)
на `rafCore`, (слабый ∧ ¬сильный) на `rafGhost`, (¬слабый ∧ ¬сильный) на
`rafNoCatalyst`; четвёртая (`сильный ∧ ¬слабый`) **невозможна**, и это отдельный
конъюнкт.

Итог: `IsRAFStrong` **строго** сильнее `IsRAF` — вложение одностороннее и
собственное. Слово «независимы» здесь было бы неправдой: сильный предикат
содержит слабый целиком, поэтому «оба направления реализуются» ложно по
построению, а не по недоказанности. -/
theorem raf_halves_combinations :
    (∃ (R' : Set (Reaction RafMol)) (cat : Reaction RafMol → RafMol),
        IsRAFStrong rafFood R' cat ∧ Catalysed rafFood R' cat) ∧
      (∃ (R' : Set (Reaction RafMol)) (cat : Reaction RafMol → RafMol),
        ¬ IsRAFStrong rafFood R' cat ∧ Catalysed rafFood R' cat) ∧
        (∃ (R' : Set (Reaction RafMol)) (cat : Reaction RafMol → RafMol),
          ¬ IsRAFStrong rafFood R' cat ∧ ¬ Catalysed rafFood R' cat) ∧
          (∀ (R' : Set (Reaction RafMol)) (cat : Reaction RafMol → RafMol),
            IsRAFStrong rafFood R' cat → Catalysed rafFood R' cat) := by
  refine ⟨⟨rafCore, coreCat, rafCore_isStrong, rafStrong_implies_raf rafCore_isStrong⟩,
    ⟨rafGhost, ghostCat, rafGhost_weak_not_strong.2, rafGhost_weak_not_strong.1⟩,
    ⟨rafNoCatalyst, noCatCat, rafNoCatalyst_not_strong, rafNoCatalyst_not_catalysed⟩, ?_⟩
  intro R' cat
  exact rafStrong_implies_raf

end Medium
