import Mathlib
import Medium.GenomeAlgebra

set_option autoImplicit false

/-!
# GenomeClosure: переписывание генома сохраняет организацию (`T-EM1`)

`Q-51`, второй срез. `Medium.GenomeAlgebra` доказал, что описание конструктивно и что при
фиксированном алфавите форм конечное число. Здесь смыкается вторая половина: **переписывание
описания не разрушает организацию**, если добавленная реакция безопасна.

Главное в том, что «безопасна» — не вкусовое слово, а два проверяемых условия:

* её выходы лежат в `C` (`∀ m ∈ outputs, m ∈ C`) — иначе замыкание **рвётся**, и это доказано
  контрпримером (`closed_lost_by_leak`), а не заявлено;
* её входы уже производятся внутри `C` (`Produced N C m`) — иначе множество перестаёт
  самоподдерживаться: молекула начинает расходоваться, не будучи произведённой.

Отсюда `organization_rewrite`: добавление процесса к геному сохраняет `Organization`, и это
первый мост между алгеброй описаний и предикатом жизни.

## Что доказано

1. `netOf_addRxn` — развёртка генома в сеть CCN согласована с конкатенацией: добавление процесса
   к описанию есть добавление реакции к сети.
2. `closed_append_single` — замыкание сохраняется, если выходы новой реакции внутри `C`.
3. `selfmaintaining_append` — самоподдержание сохраняется, если входы новой реакции уже
   производятся внутри `C` (монотонность `Produced` + разбор `UsedUp`).
4. `organization_append`, `organization_rewrite` — то же для `Organization` и для генома.
5. `closed_lost_by_leak` — **негативный контроль**: реакция с выходом вне `C` ломает замыкание.
   Без него «сохраняется при безопасной реакции» было бы тавтологией.

## Чего здесь нет

* Сохранения **живости** (поток, `flow > 0`): `Organization` — статический предикат, а жизнь в
  наших приборах требует ещё дефицита и потока (`WitnessFlux`, `C-042`). Добавление реакции может
  съесть поток, не ломая организацию.
* `duplicate`/`concat` на уровне организаций: дублирование доказывается тем же прибором
  (`organization_append` с уже произведёнными входами), слияние — `closed_union_networks` из
  `Organization`; здесь взят шаг, который был нужен для `T-EM1`.
* Самореференции описания (`T-EM3`): она требует учёта `MetabolicWorld` и остаётся следующим шагом.
-/

namespace Medium

open COT

/-- Реакция описания как реакция CCN: одинаковые поля, разные роли (описание против значения). -/
def toRxn (s : RxnSpec COT.Mol) : COT.Rxn := ⟨s.inputs, s.outputs, s.catalysts⟩

/-- Сеть CCN, которую задаёт описание. -/
def netOf (g : Genome COT.Mol) : COT.Net := ⟨(unfold g).map toRxn⟩

/-- Пустое описание разворачивается в пустую сеть. -/
theorem netOf_seed : (netOf Genome.seed).rxn = [] := rfl

/-- Добавление процесса к описанию есть добавление реакции к сети — согласованность развёртки. -/
theorem netOf_addRxn (g : Genome COT.Mol) (i o c : List COT.Mol) :
    (netOf (Genome.addRxn g i o c)).rxn = (netOf g).rxn ++ [⟨i, o, c⟩] := by
  simp [netOf, unfold, toRxn]

/-- Замыкание сохраняется, если выходы новой реакции лежат в `C`. -/
theorem closed_append_single {C : List COT.Mol} {N : COT.Net} (h : Closed N C) {r : COT.Rxn}
    (ho : ∀ m ∈ r.outputs, m ∈ C) : Closed ⟨N.rxn ++ [r]⟩ C := by
  intro r' hr' hen
  rcases List.mem_append.1 hr' with h1 | h1
  · exact h r' h1 hen
  · rw [List.mem_singleton] at h1
    subst h1
    exact ho

/-- Производство монотонно по добавлению реакции. -/
theorem produced_append_mono {C : List COT.Mol} {N : COT.Net} {r : COT.Rxn} {m : COT.Mol}
    (h : Produced N C m) : Produced ⟨N.rxn ++ [r]⟩ C m := by
  obtain ⟨r', hr', hen, hm⟩ := h
  exact ⟨r', List.mem_append_left _ hr', hen, hm⟩

/-- Расход в расширенной сети — либо прежний, либо от новой реакции. -/
theorem usedUp_append {C : List COT.Mol} {N : COT.Net} {r : COT.Rxn} {m : COT.Mol}
    (h : UsedUp ⟨N.rxn ++ [r]⟩ C m) : UsedUp N C m ∨ (r.Enabled C ∧ m ∈ r.inputs) := by
  obtain ⟨r', hr', hen, hm⟩ := h
  rcases List.mem_append.1 hr' with h1 | h1
  · exact Or.inl ⟨r', h1, hen, hm⟩
  · rw [List.mem_singleton] at h1
    subst h1
    exact Or.inr ⟨hen, hm⟩

/-- Самоподдержание сохраняется, если входы новой реакции уже производятся внутри `C`. -/
theorem selfmaintaining_append {C : List COT.Mol} {N : COT.Net} {r : COT.Rxn}
    (h : SelfMaintaining N C) (hin : ∀ m ∈ r.inputs, Produced N C m) :
    SelfMaintaining ⟨N.rxn ++ [r]⟩ C := by
  intro m hmC hu
  rcases usedUp_append hu with h1 | ⟨_, hmin⟩
  · exact produced_append_mono (h m hmC h1)
  · exact produced_append_mono (hin m hmin)

/-- **`T-EM1` на уровне сети**: добавление безопасной реакции сохраняет организацию. -/
theorem organization_append {C : List COT.Mol} {N : COT.Net} {r : COT.Rxn}
    (h : Organization N C) (ho : ∀ m ∈ r.outputs, m ∈ C)
    (hin : ∀ m ∈ r.inputs, Produced N C m) : Organization ⟨N.rxn ++ [r]⟩ C :=
  ⟨closed_append_single h.1 ho, selfmaintaining_append h.2 hin⟩

/-- **`T-EM1` на уровне генома**: переписывание описания сохраняет организацию. -/
theorem organization_rewrite {g : Genome COT.Mol} {C i o c : List COT.Mol}
    (h : Organization (netOf g) C) (ho : ∀ m ∈ o, m ∈ C)
    (hin : ∀ m ∈ i, Produced (netOf g) C m) :
    Organization (netOf (Genome.addRxn g i o c)) C := by
  have key : Organization ⟨(netOf g).rxn ++ [⟨i, o, c⟩]⟩ C :=
    organization_append (N := netOf g) (r := ⟨i, o, c⟩) h ho hin
  have hnet : netOf (Genome.addRxn g i o c) = ⟨(netOf g).rxn ++ [⟨i, o, c⟩]⟩ := by
    simp [netOf, unfold, toRxn]
  rw [hnet]
  exact key

/-- **Негативный контроль**: реакция с выходом вне `C` рвёт замыкание. Без этого «сохраняется при
безопасной реакции» было бы тавтологией. -/
theorem closed_lost_by_leak :
    ¬ Closed ⟨[⟨[], [COT.Mol.b], []⟩]⟩ [COT.Mol.a] := by
  intro h
  have hen : (⟨[], [COT.Mol.b], []⟩ : COT.Rxn).Enabled [COT.Mol.a] := by
    refine ⟨?_, ?_⟩ <;> simp [List.mem_nil_iff]
  have := h ⟨[], [COT.Mol.b], []⟩ (by simp) hen COT.Mol.b (by simp)
  simp at this

end Medium
