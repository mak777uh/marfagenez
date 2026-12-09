/-!
# Организация как предикат: `Closed ∧ SelfMaintaining` (chemical organization theory)

Формализация определений Dittrich & Speroni di Fenizio (arXiv q-bio/0501016v1, 12.01.2005;
Bull. Math. Biol. 69(4):1199–1231, 2007) — `L-042`, линия принята `Q-028` (27.11).
Цитаты ниже дословные, из `docs/audit/COT-2026-12-08.md` §2: аудит читал полные тексты, а не
аннотации, поэтому словарь берём оттуда, а не переизобретаем.

**Зачем файл.** У проекта есть цена замыкания (`Medium/Compartment.lean`) и измеренный отказ
«замкнутость ≠ жизнеспособность» (плечо C), но не было **определения организации как
предиката**: `grep` по `laws/Medium` и `laws/Legacy` не находил ни `Organization`, ни
`SelfMaintaining`. Цель «слона» («система сама себя поддерживает») оставалась прозой. Здесь у
неё появляется мишень — предикат, который считается машиной, а не пересказывается.

## Словарь (дословно)

`Definition 2`: «A set C ⊆ M is **closed**, if for all reactions (A → B) ∈ R, with A a
multiset of elements in C (A ∈ PM(C)), B is also a multiset of elements in C».

`Definition 4`: «A set of molecules S ⊆ M is called **self-maintaining**, if all molecules
s ∈ S that are used-up within S are also produced within that set S».

`Definition 5`: «**A semi-organization.** O ⊆ M is a set of molecules that is closed and
self-maintaining». Здесь это `Organization`.

## Соглашения (и почему они не меняют смысл определений)

* **Множество молекул — `List Mol`.** Оба определения спрашивают только «принадлежит ли
  молекула», поэтому кратности для них не важны: `Closed` и `SelfMaintaining` инвариантны
  относительно нормализации носителя (`closed_support`, `selfmaintaining_support`).
  Стехиометрия (мультимножества, матрица `M`) нужна только для `MassMaintaining`.
* **Катализатор обязан присутствовать**, но не расходуется: в `A ∈ PM(C)` катализатор входит
  в число реагентов, поэтому `Enabled` требует его наличия в `C`; в `inputs` он не входит и
  потому не «используется» в смысле `Definition 4`.
* **Пища — тоже реакции.** Поступление из среды задаётся реакцией с пустым входом (`inflow`):
  в COT среда моделируется именно так. Без этого «пища не производится внутри» было бы
  свойством сети, а не множества, и случай с притоком было бы нечем записать.
* **Две половины — пропозициональные, третья — вычислимая.** `Closed`, `SelfMaintaining`,
  `Organization` записаны как `Prop` (то, что доказывается), рядом лежат `Bool`-зеркала
  (`closedB`, …) и леммы `*_iff_*`, через которые зарегистрированы `Decidable`-инстансы: без
  этого `decide` не умеет решать ограниченные кванторы по переменному списку. То есть
  «доказано» и «посчитано» — одно определение, а не два.

## Что здесь доказывается (и что этим опровергается)

Монотонность: замыкание **не** монотонно по расширению множества — расширение включает новые
реакции (`enabled_mono`), и они выносят продукты наружу (`closed_not_monotone_in_set`). Истинная
монотонность замыкания — по сети: убрать реакции (`closed_antitone_reactions`) или слить две
сети, замкнутые по одному и тому же `C` (`closed_union_networks`). Отсюда же следует, почему
решётка организаций строится через замыкание объединения, а не через объединение
(`union_not_organization` против `union_join_is_closure`).

Ещё: разделимость свойств с конкретным контрпримером «замкнуто, но не самоподдерживается»
(`closed_not_selfmaintaining`), идемпотентность нормализации и **не**-идемпотентность одного
раунда продуктов (`support_idem`, `step_not_idempotent`), разрешимость на конкретных сетях
(`decide`: `raf_organization` против `raf_without_food_not_organization`), негативный контроль
на катализатор (`raf_catalyst_dropped_rejects`) и пустая пища (`food_net_only_inert`,
`organization_empty`, `mass_maintaining_empty`).

**Чего сознательно нет.**

* **`MassMaintaining` как решение.** `Definition 6` («there exists a flux vector v ∈ Rn» с
  условиями `f = Mv ≥ 0`) — это линейная программа: разрешимость требует LP, а не
  определения. Определение ниже записано целиком (потоки, баланс, носитель), но **LP не
  решается** и их `Theorem 1` («semi-organization ⇒ organization в каталитической сети») здесь
  нет. Потоки целочисленные (`Int`): вещественных без Mathlib нет, поэтому ослаблен носитель
  потока, а не структура условий. Доказан только тривиальный случай — пустая пища.
* **Непрерывной динамики** (концентрации, кинетики): в COT их нет вовсе (аудит §1: «вхождений
  `price` — 0, `rate constant` — 0»), а у нас они живут в Rust-движке, не в этом файле.
* **Решётки организаций** (`Definition 12`) как прибора: аудит §5 её отклонил — числа она не
  даёт. Здесь доказано ровно то, из-за чего join обязан быть замыканием, а не объединением.
-/

namespace Medium
namespace COT

/-! ## Алфавит, молекулы, сеть -/

/-- **Молекула**: конечный алфавит примера. `Fintype` не нужен — все перечисления заданы
списками явно, поэтому файл остаётся в core Lean. -/
inductive Mol where
  | food
  | a
  | b
  | c
  | d
  | e
  deriving DecidableEq, Repr

/-- Все молекулы алфавита — «мир» примера, по нему нормируется носитель множества. -/
def mols : List Mol := [Mol.food, Mol.a, Mol.b, Mol.c, Mol.d, Mol.e]

/-- **Кратность** молекулы в списке (мультимножество): нужна только для баланса потоков. -/
def mult (m : Mol) (l : List Mol) : Nat := (l.filter (fun x => decide (x = m))).length

/-- **Реакция** `A → B` с катализаторами: входы расходуются, выходы производятся,
катализаторы обязаны присутствовать (в определении Dittrich они входят в `A ∈ PM(C)`). -/
structure Rxn where
  inputs : List Mol
  outputs : List Mol
  catalysts : List Mol
  deriving Repr

/-- **Конечная сеть**: список реакций. Сеть не «работает» сама по себе — работают реакции,
включённые в конкретном множестве молекул. -/
structure Net where
  rxn : List Rxn
  deriving Repr

/-! ## Сети примеров (конкретные данные, а не постулаты) -/

/-- Приток из среды: пища производится «из ничего» — так COT моделирует вход. -/
def inflow : Rxn := { inputs := [], outputs := [Mol.food], catalysts := [] }

/-- RAF-шаг 1: пища → `a`, катализатор `a` (рефлексивный автокатализ). -/
def raf1 : Rxn := { inputs := [Mol.food], outputs := [Mol.a], catalysts := [Mol.a] }

/-- RAF-шаг 2: `a` → `b`, катализатор `b`. -/
def raf2 : Rxn := { inputs := [Mol.a], outputs := [Mol.b], catalysts := [Mol.b] }

/-- RAF-шаг 3: `b` → `a`, катализатор `a` — замыкает цикл `a ⇄ b`. -/
def raf3 : Rxn := { inputs := [Mol.b], outputs := [Mol.a], catalysts := [Mol.a] }

/-- **RAF-подобная сеть**: приток + автокаталитическое ядро `a ⇄ b`. -/
def rafNet : Net := { rxn := [inflow, raf1, raf2, raf3] }

/-- Та же сеть без притока: «пища не приходит» — замкнутость сохраняется, самоподдержание нет. -/
def rafNoInflow : Net := { rxn := [raf1, raf2, raf3] }

/-- Та же сеть с **удалённым катализатором** `raf3` (негативный контроль: катализатор нужен). -/
def rafNoCatalyst : Net := { rxn := [inflow, raf1, raf2, { raf3 with catalysts := [] }] }

/-- `∅ → a`, катализатор `a` (самокаталитическое рождение). -/
def uni1 : Rxn := { inputs := [], outputs := [Mol.a], catalysts := [Mol.a] }

/-- `∅ → b`, катализатор `b`. -/
def uni2 : Rxn := { inputs := [], outputs := [Mol.b], catalysts := [Mol.b] }

/-- `a + b → c` — реакция, включающаяся **только** в объединении. -/
def uni3 : Rxn := { inputs := [Mol.a, Mol.b], outputs := [Mol.c], catalysts := [] }

/-- **Сеть объединения**: две организации `[a]` и `[b]`, объединение которых ломается. -/
def unionNet : Net := { rxn := [uni1, uni2, uni3] }

/-- `a → d` — первая ступень цепочки. -/
def ch1 : Rxn := { inputs := [Mol.a], outputs := [Mol.d], catalysts := [] }

/-- `a + d → e` — вторая ступень: включается только после первого раунда. -/
def ch2 : Rxn := { inputs := [Mol.a, Mol.d], outputs := [Mol.e], catalysts := [] }

/-- **Сеть цепочки**: показывает, что один раунд продуктов — не замыкание. -/
def chainNet : Net := { rxn := [ch1, ch2] }

/-- `food → a` без катализатора. -/
def fd1 : Rxn := { inputs := [Mol.food], outputs := [Mol.a], catalysts := [] }

/-- `a → b` без катализатора. -/
def fd2 : Rxn := { inputs := [Mol.a], outputs := [Mol.b], catalysts := [] }

/-- **Сеть без притока и без катализа**: всё, что живёт, обязано есть пищу, которой нет. -/
def foodNet : Net := { rxn := [fd1, fd2] }

/-- Все восемь подмножеств алфавита `{food, a, b}` — полный перебор для `decide`. -/
def subsets : List (List Mol) :=
  [[], [Mol.food], [Mol.a], [Mol.b], [Mol.food, Mol.a], [Mol.food, Mol.b],
   [Mol.a, Mol.b], [Mol.food, Mol.a, Mol.b]]

/-! ## `Definition 2`, `Definition 4`, `Definition 5` -/

/-- **Реакция, включённая в `C`** (её `A ∈ PM(C)`): все входы и все катализаторы в `C`. -/
def Rxn.Enabled (C : List Mol) (r : Rxn) : Prop :=
  (∀ m ∈ r.inputs, m ∈ C) ∧ (∀ m ∈ r.catalysts, m ∈ C)

/-- **`Closed` (`Definition 2`)**: ничего вне `C` не производится реакциями, работающими
внутри `C`. «B is also a multiset of elements in C» — поштучно: каждый продукт лежит в `C`. -/
def Closed (N : Net) (C : List Mol) : Prop :=
  ∀ r ∈ N.rxn, r.Enabled C → ∀ m ∈ r.outputs, m ∈ C

/-- **Расход внутри `C`**: молекула потребляется реакцией, включённой в `C`. -/
def UsedUp (N : Net) (C : List Mol) (m : Mol) : Prop :=
  ∃ r ∈ N.rxn, r.Enabled C ∧ m ∈ r.inputs

/-- **Производство внутри `C`**: молекула производится реакцией, включённой в `C`. -/
def Produced (N : Net) (C : List Mol) (m : Mol) : Prop :=
  ∃ r ∈ N.rxn, r.Enabled C ∧ m ∈ r.outputs

/-- **`SelfMaintaining` (`Definition 4`)**: «all molecules s ∈ S that are used-up within S are
also produced within that set S» — каждая расходуемая внутри компонента производится внутри. -/
def SelfMaintaining (N : Net) (C : List Mol) : Prop :=
  ∀ m, m ∈ C → UsedUp N C m → Produced N C m

/-- **`Organization` (`Definition 5`)**: замкнутое и самоподдерживающееся множество. Две
половины намеренно не слиты в одну формулу: `organization_closed` и
`organization_selfmaintaining` берут их по отдельности, а `closed_not_selfmaintaining`
показывает, что без второй половины предикат описывает не то. -/
def Organization (N : Net) (C : List Mol) : Prop :=
  Closed N C ∧ SelfMaintaining N C

/-- Сумма целых без Mathlib (`List.sum` требует классов, которых в core может не быть). -/
def isum : List Int → Int
  | [] => 0
  | x :: xs => x + isum xs

/-- **`MassMaintaining` (`Definition 6`)**: «A set of molecules C ⊆ M is called
mass-maintaining, if there exists a flux vector v ∈ Rn» — все реакции набора идут с
положительным потоком, все остальные — с нулевым, и «for all molecules i ∈ C, fi ≥ 0 with
(f1, …, fm) = Mv».

Потоки целочисленные: вещественных без Mathlib нет, поэтому ослаблен носитель потока, а не
условия. **LP здесь не решается**: разрешимость (и их `Theorem 1` «semi-organization ⇒
organization в каталитической сети») отложена — это работа с симплексом, а не с определениями. -/
def MassMaintaining (N : Net) (C : List Mol) : Prop :=
  ∃ v : Rxn → Int,
    (∀ r ∈ N.rxn, r.Enabled C → 0 < v r) ∧
    (∀ r, ¬ r.Enabled C → v r = 0) ∧
    (∀ m ∈ C,
      isum (N.rxn.map (fun r => v r * (mult m r.inputs : Int))) ≤
        isum (N.rxn.map (fun r => v r * (mult m r.outputs : Int))))

/-! ## Вычислимая половина: `Bool`-зеркала и `Decidable`

Пропозициональные определения выше — предмет доказательств; `Bool`-зеркала ниже — предмет
вычисления. Мост между ними — леммы `*_iff_*`, и через них зарегистрированы `Decidable`
инстансы, поэтому `decide` решает **то же самое** `Organization`, а не его дубликат. -/

/-- `bimp a b` — импликация на `Bool`: `!a || b`. -/
def bimp (a b : Bool) : Bool := !a || b

/-- **`bimp_eq_true`**: `Bool`-импликация истинна ⟺ «если `a`, то `b`» на уровне `Bool`. -/
theorem bimp_eq_true {a b : Bool} : bimp a b = true ↔ (a = true → b = true) := by
  cases a <;> cases b <;> simp [bimp]

/-- **`enabledB`**: вычислимая включённость реакции в `C` (входы и катализаторы в `C`). -/
def enabledB (C : List Mol) (r : Rxn) : Bool :=
  r.inputs.all (fun m => decide (m ∈ C)) && r.catalysts.all (fun m => decide (m ∈ C))

/-- **`closedB`**: вычислимая замкнутость — у каждой включённой реакции все продукты в `C`. -/
def closedB (N : Net) (C : List Mol) : Bool :=
  N.rxn.all (fun r => bimp (enabledB C r) (r.outputs.all (fun m => decide (m ∈ C))))

/-- **`usedUpB`**: вычислимый расход внутри `C`. -/
def usedUpB (N : Net) (C : List Mol) (m : Mol) : Bool :=
  N.rxn.any fun r => enabledB C r && decide (m ∈ r.inputs)

/-- **`producedB`**: вычислимое производство внутри `C`. -/
def producedB (N : Net) (C : List Mol) (m : Mol) : Bool :=
  N.rxn.any fun r => enabledB C r && decide (m ∈ r.outputs)

/-- **`selfMaintainingB`**: вычислимое самоподдержание. -/
def selfMaintainingB (N : Net) (C : List Mol) : Bool :=
  C.all (fun m => bimp (usedUpB N C m) (producedB N C m))

/-- **`organizationB`**: вычислимая организация. -/
def organizationB (N : Net) (C : List Mol) : Bool :=
  closedB N C && selfMaintainingB N C

/-- **`enabled_iff_enabledB`**: пропозициональная включённость = вычислимая. -/
theorem enabled_iff_enabledB (C : List Mol) (r : Rxn) :
    r.Enabled C ↔ enabledB C r = true := by
  simp only [Rxn.Enabled, enabledB, List.all_eq_true, Bool.and_eq_true, decide_eq_true_eq]

/-- **`closed_iff_closedB`**: `Definition 2` = `closedB`. -/
theorem closed_iff_closedB (N : Net) (C : List Mol) : Closed N C ↔ closedB N C = true := by
  simp only [Closed, closedB, List.all_eq_true, bimp_eq_true, enabled_iff_enabledB,
    decide_eq_true_eq]

/-- **`used_up_iff_usedUpB`**: расход = вычислимый расход. -/
theorem used_up_iff_usedUpB (N : Net) (C : List Mol) (m : Mol) :
    UsedUp N C m ↔ usedUpB N C m = true := by
  simp only [UsedUp, usedUpB, List.any_eq_true, Bool.and_eq_true, enabled_iff_enabledB,
    decide_eq_true_eq]

/-- **`produced_iff_producedB`**: производство = вычислимое производство. -/
theorem produced_iff_producedB (N : Net) (C : List Mol) (m : Mol) :
    Produced N C m ↔ producedB N C m = true := by
  simp only [Produced, producedB, List.any_eq_true, Bool.and_eq_true, enabled_iff_enabledB,
    decide_eq_true_eq]

/-- **`selfmaintaining_iff_selfMaintainingB`**: `Definition 4` = `selfMaintainingB`. -/
theorem selfmaintaining_iff_selfMaintainingB (N : Net) (C : List Mol) :
    SelfMaintaining N C ↔ selfMaintainingB N C = true := by
  simp only [SelfMaintaining, selfMaintainingB, List.all_eq_true, bimp_eq_true,
    used_up_iff_usedUpB, produced_iff_producedB]

/-- **`organization_iff_organizationB`**: `Definition 5` = `organizationB`. -/
theorem organization_iff_organizationB (N : Net) (C : List Mol) :
    Organization N C ↔ organizationB N C = true := by
  simp only [Organization, organizationB, Bool.and_eq_true, closed_iff_closedB,
    selfmaintaining_iff_selfMaintainingB]

/-- **`Decidable` для включённости** — через `enabledB`. -/
instance instDecidableEnabled (C : List Mol) (r : Rxn) : Decidable (r.Enabled C) :=
  decidable_of_iff (enabledB C r = true) (enabled_iff_enabledB C r).symm

/-- **`Decidable` для `Closed`** — через `closedB`. -/
instance instDecidableClosed (N : Net) (C : List Mol) : Decidable (Closed N C) :=
  decidable_of_iff (closedB N C = true) (closed_iff_closedB N C).symm

/-- **`Decidable` для `UsedUp`** — через `usedUpB`. -/
instance instDecidableUsedUp (N : Net) (C : List Mol) (m : Mol) : Decidable (UsedUp N C m) :=
  decidable_of_iff (usedUpB N C m = true) (used_up_iff_usedUpB N C m).symm

/-- **`Decidable` для `Produced`** — через `producedB`. -/
instance instDecidableProduced (N : Net) (C : List Mol) (m : Mol) : Decidable (Produced N C m) :=
  decidable_of_iff (producedB N C m = true) (produced_iff_producedB N C m).symm

/-- **`Decidable` для `SelfMaintaining`** — через `selfMaintainingB`. -/
instance instDecidableSelfMaintaining (N : Net) (C : List Mol) :
    Decidable (SelfMaintaining N C) :=
  decidable_of_iff (selfMaintainingB N C = true) (selfmaintaining_iff_selfMaintainingB N C).symm

/-- **`Decidable` для `Organization`** — через `organizationB`: `decide` доступен на самом
предикате, а не на отдельной «вычислительной» формулировке. -/
instance instDecidableOrganization (N : Net) (C : List Mol) : Decidable (Organization N C) :=
  decidable_of_iff (organizationB N C = true) (organization_iff_organizationB N C).symm

/-! ## Разделимость: организация — это два свойства, а не одно -/

/-- **`organization_closed`**: организация замкнута. Первая половина `Definition 5` доступна
отдельно — «организация ⇒ замкнутость» доказывается проекцией, а не пересказом. -/
theorem organization_closed {N : Net} {C : List Mol} (h : Organization N C) : Closed N C :=
  h.1

/-- **`organization_selfmaintaining`**: организация самоподдерживается. Вторая половина
`Definition 5` — отдельная величина; именно эта теорема краснеет, если объявить
`Organization := Closed` (забыть самоподдержание). -/
theorem organization_selfmaintaining {N : Net} {C : List Mol} (h : Organization N C) :
    SelfMaintaining N C :=
  h.2

/-! ## Монотонность: что действительно монотонно

Замыкание **не** монотонно по расширению множества (`closed_not_monotone_in_set`). Монотонно
другое, и именно это нужно для рассуждений о сетях. -/

/-- **`enabled_mono`**: при расширении множества включается не меньше реакций. Смысл: причина,
по которой замыкание не монотонно — новые реакции выносят продукты наружу. -/
theorem enabled_mono {C D : List Mol} {r : Rxn} (hsub : ∀ m, m ∈ C → m ∈ D)
    (h : r.Enabled C) : r.Enabled D :=
  ⟨fun m hm => hsub m (h.1 m hm), fun m hm => hsub m (h.2 m hm)⟩

/-- **`used_up_mono`**: расход внутри множества не теряется при расширении. -/
theorem used_up_mono {N : Net} {C D : List Mol} (hsub : ∀ m, m ∈ C → m ∈ D) {m : Mol}
    (h : UsedUp N C m) : UsedUp N D m := by
  obtain ⟨r, hr, hen, hin⟩ := h
  exact ⟨r, hr, enabled_mono hsub hen, hin⟩

/-- **`produced_mono`**: производство внутри множества не теряется при расширении. Смысл:
«больше молекул — не меньше продукции» — единственная монотонность, которая есть у отношения
«производится внутри». -/
theorem produced_mono {N : Net} {C D : List Mol} (hsub : ∀ m, m ∈ C → m ∈ D) {m : Mol}
    (h : Produced N C m) : Produced N D m := by
  obtain ⟨r, hr, hen, hout⟩ := h
  exact ⟨r, hr, enabled_mono hsub hen, hout⟩

/-- **`closed_antitone_reactions`**: убрать реакции из сети — замкнутость сохраняется. Смысл:
единственная *общая* монотонность `Closed` — по сети, и она антитонная: меньше реакций — меньше
обязательств. Отсюда «организация в богатой сети остаётся замкнутой в бедной». -/
theorem closed_antitone_reactions {N N' : Net} {C : List Mol}
    (hsub : ∀ r, r ∈ N'.rxn → r ∈ N.rxn) (h : Closed N C) : Closed N' C :=
  fun r hr hen => h r (hsub r hr) hen

/-- **`closed_union_networks`**: слить две сети, каждая из которых замкнута по одному и тому же
`C`, — замкнутость сохраняется. Смысл: замыкание совместимо со сложением химии, если каждая
половина уже не выносит продукт наружу, — в отличие от сложения множеств. -/
theorem closed_union_networks {N₁ N₂ : Net} {C : List Mol} (h₁ : Closed N₁ C)
    (h₂ : Closed N₂ C) : Closed ⟨N₁.rxn ++ N₂.rxn⟩ C := by
  intro r hr hen
  rcases List.mem_append.1 hr with h | h
  · exact h₁ r h hen
  · exact h₂ r h hen

/-- **`closed_not_monotone_in_set`**: расширение множества ломает замкнутость — контрпример,
не постулат. `[a]` и `[b]` замкнуты в `unionNet` по отдельности, а `[a, b]` — нет: реакция
`a + b → c` включается ровно при расширении и выносит `c` наружу. Поэтому «монотонность `Closed`
по расширению множества» — не теорема, а её отрицание; join в решётке COT — замыкание
объединения, не объединение. -/
theorem closed_not_monotone_in_set :
    Closed unionNet [Mol.a] ∧ (∀ m, m ∈ ([Mol.a] : List Mol) → m ∈ [Mol.a, Mol.b]) ∧
      ¬ Closed unionNet [Mol.a, Mol.b] := by
  decide

/-! ## Нормализация носителя: идемпотентность

Множество хранится списком, поэтому у него есть представление с кратностями и без. Ниже:
нормировка по алфавиту идемпотентна, и оба определения от неё не зависят. -/

/-- **`memB`**: вычислимая принадлежность молекулы множеству. -/
def memB (m : Mol) (C : List Mol) : Bool := C.any (fun x => decide (x = m))

/-- **`memB_iff`**: вычислимая принадлежность = пропозициональная. -/
theorem memB_iff (m : Mol) (C : List Mol) : (memB m C = true) ↔ m ∈ C := by
  unfold memB
  rw [List.any_eq_true]
  constructor
  · rintro ⟨x, hx, hb⟩
    rw [decide_eq_true_eq] at hb
    simpa [hb] using hx
  · intro h
    exact ⟨m, h, by simp⟩

/-- **Носитель** множества: молекулы алфавита, лежащие в `C`, в порядке алфавита (сортировка и
дедупликация одним проходом). -/
def support (C : List Mol) : List Mol :=
  mols.filter (fun m => memB m C)

/-- **`mem_mols`**: каждая молекула алфавита есть в списке алфавита (перебор случаев). -/
theorem mem_mols (m : Mol) : m ∈ mols := by
  cases m <;> simp [mols]

/-- **`mem_support`**: носитель хранит ровно те молекулы, что лежали в множестве. -/
theorem mem_support {C : List Mol} {m : Mol} : m ∈ support C ↔ m ∈ C := by
  unfold support
  rw [List.mem_filter]
  exact ⟨fun h => (memB_iff m C).1 h.2, fun h => ⟨mem_mols m, (memB_iff m C).2 h⟩⟩

/-- **`support_idem`**: нормировка идемпотентна — `support (support C) = support C`. Смысл:
идемпотентность есть у нормализации представления, а не у одного раунда продуктов
(`step_not_idempotent`): повторное применение нормировки не добавляет и не теряет молекул. -/
theorem support_idem (C : List Mol) : support (support C) = support C := by
  unfold support
  apply List.filter_congr
  intro m _
  show memB m (mols.filter (fun x => memB x C)) = memB m C
  by_cases hc : memB m C = true
  · have hm : m ∈ C := (memB_iff m C).1 hc
    have hm2 : m ∈ mols.filter (fun x => memB x C) := by
      rw [List.mem_filter]
      exact ⟨mem_mols m, hc⟩
    rw [(memB_iff m (mols.filter (fun x => memB x C))).2 hm2, hc]
  · have hm : ¬ m ∈ C := fun h => hc ((memB_iff m C).2 h)
    have hm2 : ¬ m ∈ mols.filter (fun x => memB x C) := by
      intro h
      rw [List.mem_filter] at h
      exact hm ((memB_iff m C).1 h.2)
    have hf : memB m (mols.filter (fun x => memB x C)) = false :=
      Bool.eq_false_iff.2 (fun h => hm2 ((memB_iff m _).1 h))
    have hc' : memB m C = false := Bool.eq_false_iff.2 hc
    rw [hf, hc']

/-- **`closed_support`**: замкнутость зависит от носителя, а не от кратностей. Смысл: список —
законное представление множества; дубли в `C` ничего не добавляют к обязательствам. -/
theorem closed_support (N : Net) (C : List Mol) : Closed N C ↔ Closed N (support C) := by
  constructor
  · intro h r hr hen m hm
    have hen' : r.Enabled C := enabled_mono (fun _ hx => mem_support.1 hx) hen
    exact mem_support.2 (h r hr hen' m hm)
  · intro h r hr hen m hm
    have hen' : r.Enabled (support C) := enabled_mono (fun _ hx => mem_support.2 hx) hen
    exact mem_support.1 (h r hr hen' m hm)

/-- **`used_up_support`**: расход не зависит от представления носителя. -/
theorem used_up_support (N : Net) (C : List Mol) (m : Mol) :
    UsedUp N C m ↔ UsedUp N (support C) m := by
  constructor
  · intro h; exact used_up_mono (C := C) (D := support C) (fun _ hx => mem_support.2 hx) h
  · intro h; exact used_up_mono (C := support C) (D := C) (fun _ hx => mem_support.1 hx) h

/-- **`produced_support`**: производство не зависит от представления носителя. -/
theorem produced_support (N : Net) (C : List Mol) (m : Mol) :
    Produced N C m ↔ Produced N (support C) m := by
  constructor
  · intro h; exact produced_mono (C := C) (D := support C) (fun _ hx => mem_support.2 hx) h
  · intro h; exact produced_mono (C := support C) (D := C) (fun _ hx => mem_support.1 hx) h

/-- **`selfmaintaining_support`**: самоподдержание инвариантно относительно нормировки. -/
theorem selfmaintaining_support (N : Net) (C : List Mol) :
    SelfMaintaining N C ↔ SelfMaintaining N (support C) := by
  constructor
  · intro h m hm hun
    exact (produced_support N C m).1 (h m (mem_support.1 hm) ((used_up_support N C m).2 hun))
  · intro h m hm hun
    exact (produced_support N C m).2 (h m (mem_support.2 hm) ((used_up_support N C m).1 hun))

/-- **`organization_support`**: организация инвариантна относительно нормировки носителя.
Смысл: предикат описывает множество молекул, а не строчку — иначе `decide` на списках был бы
утверждением о записи. -/
theorem organization_support (N : Net) (C : List Mol) :
    Organization N C ↔ Organization N (support C) :=
  ⟨fun h => ⟨(closed_support N C).1 h.1, (selfmaintaining_support N C).1 h.2⟩,
   fun h => ⟨(closed_support N C).2 h.1, (selfmaintaining_support N C).2 h.2⟩⟩

/-! ## Один раунд продуктов: не замыкание

Продукты включённых реакций — вычислимая функция (`prods`), поэтому её можно посчитать
`decide`-ом, и через неё же связать пропозициональное `Closed` с вычислением. -/

/-- **Продукты включённых реакций** — вычислимая версия «что произвёл мир внутри `C`». -/
def prods (N : Net) (C : List Mol) : List Mol :=
  (N.rxn.filter (fun r => enabledB C r)).flatMap (fun r => r.outputs)

/-- **`mem_prods`**: `m` произведён внутри `C` ⟺ есть включённая реакция с этим продуктом. -/
theorem mem_prods {N : Net} {C : List Mol} {m : Mol} :
    m ∈ prods N C ↔ ∃ r ∈ N.rxn, r.Enabled C ∧ m ∈ r.outputs := by
  unfold prods
  simp only [List.mem_flatMap, List.mem_filter]
  constructor
  · rintro ⟨r, ⟨hr, hb⟩, hout⟩
    exact ⟨r, hr, (enabled_iff_enabledB C r).2 hb, hout⟩
  · rintro ⟨r, hr, hen, hout⟩
    exact ⟨r, ⟨hr, (enabled_iff_enabledB C r).1 hen⟩, hout⟩

/-- **Один раунд**: `C` плюс всё, что произвели включённые реакции. -/
def step (N : Net) (C : List Mol) : List Mol :=
  C ++ prods N C

/-- **`closed_iff_prods`**: замкнутость ⟺ все продукты включённых реакций лежат в `C`. Смысл:
мост между пропозициональным `Closed` (`Definition 2`) и вычислением `prods` — то, что
проверяется решением, и то, что доказано, суть одно и то же, а не два разных определения. -/
theorem closed_iff_prods (N : Net) (C : List Mol) : Closed N C ↔ ∀ m ∈ prods N C, m ∈ C := by
  constructor
  · intro h m hm
    obtain ⟨r, hr, hen, hout⟩ := mem_prods.1 hm
    exact h r hr hen m hout
  · intro h r hr hen m hm
    exact h m (mem_prods.2 ⟨r, hr, hen, hm⟩)

/-- **`step_extensive`**: один раунд ничего не выбрасывает: `C ⊆ step N C`. -/
theorem step_extensive (N : Net) (C : List Mol) : ∀ m, m ∈ C → m ∈ step N C :=
  fun _ hm => List.mem_append.2 (Or.inl hm)

/-- **`step_not_idempotent`**: один раунд ≠ замыкание — контрпример `chainNet` (`a → d`,
`a + d → e`): после первого раунда из `[a]` есть `d`, и только он включает вторую реакцию.
Значит замыкание требует итерации, а «идемпотентность» есть у нормализации носителя
(`support_idem`), не у раунда. -/
theorem step_not_idempotent : step chainNet (step chainNet [Mol.a]) ≠ step chainNet [Mol.a] := by
  decide

/-- **`step_second_round_adds`**: что именно добавляет второй раунд — `e`, которого в первом
нет. Смысл: не «списки разные», а конкретная молекула, которая появляется только на итерации. -/
theorem step_second_round_adds :
    Mol.e ∈ step chainNet (step chainNet [Mol.a]) ∧ Mol.e ∉ step chainNet [Mol.a] := by
  decide

/-! ## Пустая пища -/

/-- **`closed_empty_iff`**: пустое множество замкнуто ⟺ у каждой включающейся в нём реакции нет
продуктов. Смысл: «ничего не производится» и «ничего не работает» — разные вещи, и первое
достижимо без второго (безвыходная реакция в пустом мире замкнутости не мешает). -/
theorem closed_empty_iff (N : Net) :
    Closed N [] ↔ ∀ r ∈ N.rxn, r.Enabled [] → r.outputs = [] := by
  constructor
  · intro h r hr hen
    exact List.eq_nil_iff_forall_not_mem.2 (fun m hm => List.not_mem_nil (h r hr hen m hm))
  · intro h r hr hen m hm
    rw [h r hr hen] at hm
    exact hm

/-- **`organization_empty`**: при пустой пище пустое множество — организация. Смысл: база для
«при пустой пище существует только тривиальная организация»: тривиальная организация есть
всегда, вопрос лишь в том, есть ли нетривиальные (`food_net_only_inert`). -/
theorem organization_empty (N : Net) (h : ∀ r ∈ N.rxn, ¬ r.Enabled []) : Organization N [] := by
  refine ⟨?_, ?_⟩
  · intro r hr hen m _
    exact absurd hen (h r hr)
  · intro m hm
    exact absurd hm (List.not_mem_nil)

/-- **`mass_maintaining_empty`**: при пустой пище `∅` масс-поддерживается нулевым потоком.
Смысл: `Definition 6` записано так, что тривиальный случай проверяется, а не постулируется;
нетривиальные случаи требуют LP и здесь не решаются. -/
theorem mass_maintaining_empty (N : Net) (h : ∀ r ∈ N.rxn, ¬ r.Enabled []) :
    MassMaintaining N [] := by
  refine ⟨fun _ => 0, ?_, ?_, ?_⟩
  · intro r hr hen
    exact absurd hen (h r hr)
  · intro _ _
    rfl
  · intro m hm
    exact absurd hm (List.not_mem_nil)

/-- **`food_net_only_inert`**: при пустой пище (нет притока) любая организация инертна: внутри
неё не включается ни одна реакция. Проверено `decide` на всех восьми подмножествах алфавита.
Смысл пункта «при пустой пище существует только тривиальная организация» в честной форме:
работающая организация без притока невозможна, а замкнутые инертные множества (`[]`, `[b]`)
существуют — как и у COT, где замкнутость сама по себе дешева. -/
theorem food_net_only_inert :
    ∀ C ∈ subsets, Organization foodNet C → ∀ r ∈ foodNet.rxn, ¬ r.Enabled C := by
  decide

/-! ## Разрешимость: `decide` на конкретных сетях -/

/-- **`raf_organization`**: в RAF-подобной сети `[food, a, b]` — организация: приток даёт пищу,
`a ⇄ b` самоподдерживается. `decide` даёт `true`. -/
theorem raf_organization : Organization rafNet [Mol.food, Mol.a, Mol.b] := by
  decide

/-- **`raf_without_food_not_organization`**: `[a, b]` в той же сети — **не** организация:
приток производит пищу вне множества, замкнутость нарушена. `decide` даёт `false` на
`Organization`, то есть решает предикат в обе стороны. -/
theorem raf_without_food_not_organization : ¬ Organization rafNet [Mol.a, Mol.b] := by
  decide

/-- **`raf_food_b_organization`**: `[food, b]` — организация: `raf3` не включается без
катализатора `a`, поэтому `a` внутри не нужен. -/
theorem raf_food_b_organization : Organization rafNet [Mol.food, Mol.b] := by
  decide

/-- **`raf_catalyst_dropped_rejects`**: убрать катализатор `a` у `raf3` — и `[food, b]`
перестаёт быть организацией: реакция `b → a` включается без катализатора и выносит `a` наружу.
Смысл: катализатор в определении не украшение — без него предикат принимает сеть, которой в
действительности нет. -/
theorem raf_catalyst_dropped_rejects : ¬ Organization rafNoCatalyst [Mol.food, Mol.b] := by
  decide

/-! ## Замкнутость ≠ самоподдержание: конкретная сеть -/

/-- **`noinflow_closed`**: без притока `[food, a, b]` остаётся замкнутым: продукты всех
включённых реакций лежат внутри. -/
theorem noinflow_closed : Closed rafNoInflow [Mol.food, Mol.a, Mol.b] := by
  decide

/-- **`closed_not_selfmaintaining`**: **контрпример к `Organization := Closed`**. Та же сеть без
притока: множество замкнуто (`noinflow_closed`), но не самоподдерживается — пища расходуется
`raf1` и внутри не производится. Это и есть измеренный на движке отказ «замкнутость ≠
жизнеспособность» (плечо C), только теперь он — теорема о предикате, а не число прогона. -/
theorem closed_not_selfmaintaining :
    Closed rafNoInflow [Mol.food, Mol.a, Mol.b] ∧
      ¬ SelfMaintaining rafNoInflow [Mol.food, Mol.a, Mol.b] := by
  decide

/-! ## Объединение двух организаций — не организация -/

/-- **`union_left_organization`**: `[a]` — организация в `unionNet`. -/
theorem union_left_organization : Organization unionNet [Mol.a] := by
  decide

/-- **`union_right_organization`**: `[b]` — организация в той же сети. -/
theorem union_right_organization : Organization unionNet [Mol.b] := by
  decide

/-- **`union_not_organization`**: объединение двух организаций организацией не является:
`a + b → c` включается в объединении и выносит `c` наружу. Смысл: свойство организации не
замкнуто относительно объединения — поэтому решётка организаций строится через **замыкание**
объединения (`union_join_is_closure`), а не через него самого. -/
theorem union_not_organization : ¬ Organization unionNet [Mol.a, Mol.b] := by
  decide

/-- **`union_join_is_closure`**: замыкание объединения — организация. Смысл: контрпример выше не
«свойство бесполезно», а «join другой»: добавив вынесенный продукт, получаем организацию. -/
theorem union_join_is_closure : Organization unionNet [Mol.a, Mol.b, Mol.c] := by
  decide

/-! ## Chemoton: отказ подсистемы, чей продукт не расходуется (`L-CHEMOTON-1`, цикл 1149)

Сеть Chemoton-типа из четырёх реакций: метаболит `a`, предшественник мембраны `b`, липид `c`,
шаблон `d` (роль шаблона — катализатор без потребителей). Здесь доказывается **общая** причина, по
которой статическая COT не может служить доводом за необходимость такой подсистемы: `Definition 4`
требует производства только для того, что внутри `C` расходуется. Тот же отказ под RAF рушит RA
(катализатор больше не производится) — эта половина измерена прибором `checks/chemoton_knockout.py`,
а не здесь; связка названа, а не выдана за доказанную. -/

/-- Метаболит: `food → a`, катализатор — шаблон `d`. -/
def ctMet : Rxn := { inputs := [Mol.food], outputs := [Mol.a], catalysts := [Mol.d] }

/-- Предшественник мембраны: `a + food → b`, катализатор — липид `c`. -/
def ctPrec : Rxn := { inputs := [Mol.a, Mol.food], outputs := [Mol.b], catalysts := [Mol.c] }

/-- Липид: `b → c`, катализатор — метаболит `a`. -/
def ctLip : Rxn := { inputs := [Mol.b], outputs := [Mol.c], catalysts := [Mol.a] }

/-- Шаблон: `a + c → d`, катализатор — предшественник `b`. Потребителей у `d` нет. -/
def ctTpl : Rxn := { inputs := [Mol.a, Mol.c], outputs := [Mol.d], catalysts := [Mol.b] }

/-- Полная сеть Chemoton: приток + четыре подсистемы. -/
def ctNet : Net := { rxn := [inflow, ctMet, ctPrec, ctLip, ctTpl] }

/-- Та же сеть без шаблонной подсистемы (отказ `ctTpl`). -/
def ctNetNoTemplate : Net := { rxn := [inflow, ctMet, ctPrec, ctLip] }

/-- Мир примера: `food, a, b, c, d`. -/
def ctAll : List Mol := [Mol.food, Mol.a, Mol.b, Mol.c, Mol.d]

/-- **`chemoton_organization`**: полная сеть — организация на всём мире (перебор, не постулат). -/
theorem chemoton_organization : Organization ctNet ctAll := by decide

/-- **`chemoton_no_template_organization`**: под COT организация **выживает** без шаблонной
подсистемы — у `d` нет потребителей, а `Definition 4` требует производства только для расходуемого. -/
theorem chemoton_no_template_organization : Organization ctNetNoTemplate ctAll := by decide

/-- **`usedUp_mono`**: расход не появляется от сужения сети реакций. -/
theorem usedUp_mono {rs₁ rs₂ : List Rxn} (hsub : ∀ s, s ∈ rs₁ → s ∈ rs₂) {C : List Mol} {m : Mol}
    (h : UsedUp { rxn := rs₁ } C m) : UsedUp { rxn := rs₂ } C m := by
  rcases h with ⟨s, hs, hen, hin⟩
  exact ⟨s, hsub s hs, hen, hin⟩

/-- **`organization_remove_unused`** (COT-половина `L-CHEMOTON-1`): если из сети убирается реакция `r`
и все её продукты внутри `C` никем не расходуются, то `C` остаётся организацией. Это и есть причина,
по которой статическая COT не доказывает необходимость подсистемы: необходимость — свойство
потребителей её продукта, а не её роли в описании. -/
theorem organization_remove_unused (N : Net) (r : Rxn) (rest : List Rxn) (C : List Mol)
    (hN : N.rxn = r :: rest)
    (huse : ∀ m, m ∈ r.outputs → ¬ UsedUp { rxn := rest } C m)
    (horg : Organization N C) : Organization { rxn := rest } C := by
  constructor
  · intro s hs hen m hm
    exact horg.1 s (by rw [hN]; exact List.mem_cons_of_mem r hs) hen m hm
  · intro m hm hused
    have husedN : UsedUp N C m := by
      have hs : ∀ s, s ∈ rest → s ∈ N.rxn := by
        intro s hsr
        rw [hN]
        exact List.mem_cons_of_mem r hsr
      exact usedUp_mono hs hused
    rcases horg.2 m hm husedN with ⟨s, hsN, hen, hout⟩
    rw [hN] at hsN
    rcases List.mem_cons.mp hsN with hsr | hsr
    · subst hsr
      exact absurd hused (huse m hout)
    · exact ⟨s, hsr, hen, hout⟩

end COT
end Medium
