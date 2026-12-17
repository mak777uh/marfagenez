import Mathlib
import Medium.SelfDescriptionFixedPoint

set_option autoImplicit false

/-!
# LivingDescription: свидетель существования — сеть, где `Organization` и `SelfReferential` держатся вместе

`Q-51`, остаток «существование». Предыдущие модули доказывали **совместимость**: если сеть организация и
если она производит свой материал, то организм допустим бюджетом (`SelfDescriptionFixedPoint`). Не хватало
главного — примера, где оба предиката выполнены **одновременно**. Без него вся линия оставалась условной.

Здесь такой пример предъявлен и проверен машиной. Взят RAF-подобный мир `Organization.rafNet`
(приток + автокаталитическое ядро `a ⇄ b`), материал описания — молекула `a`, потому что её
**производит** `raf1` (`food → a`) и **расходует** `raf2` (`a → b`). Геном записан реакциями, а не ссылками
(это и есть конструктивность из `GenomeAlgebra`), и его развёртка даёт ровно `rafNet`.

## Что доказано

1. `netOf_livingGenome` — развёртка описанного генома **есть** `rafNet` (не «похожа», а равна).
2. `livingGenome_organization` — `Organization` на компоненте `[food, a, b]`: берётся из
   `Organization.raf_organization` через равенство развёртки, то есть без переизобретения предиката.
3. `livingGenome_selfDescribing` — сеть производит и расходует `a`, значит описание самоописывающее.
4. `living_description_witness` — **∃ организм**: организация и самоописание одновременно.
5. `living_description_solvent` — тот же организм **оплачиваем**: при `maint = 0.1`, `κ = 1`, `γ = 0.01`,
   `c = 1` и доходе `v·p = 0.5` скорость починки `ρ = 0.1` проходит обе границы
   (`0.1 ≤ ρ ≤ (0.5 − 0.1 − 0.01)/1`). Числа проверены `norm_num`, а не подобраны на глаз.

## Чего здесь нет

* Динамики: предикаты статические, поток и масса за такт не считались. Это свидетель **существования**, а
  не измерение жизни; для измерения нужен прогон в кампании.
* Масс-баланса: сколько `a` тратится на починку против синтеза — отдельный учёт (`Q-43` — сохранение массы).
* Расширения алфавита: здесь шесть молекул, поэтому по `FINDING-2145` форм не больше `64`. Свидетель
  показывает, что **внутри** этого потолка жизнь совместна, и ничего не говорит о выходе за него.
-/

namespace Medium

open COT

/-- Реакция притока в записи описания. -/
def specInflow : RxnSpec COT.Mol := ⟨[], [COT.Mol.food], []⟩

/-- `food → a` с катализатором `a`: производит материал описания. -/
def specRaf1 : RxnSpec COT.Mol := ⟨[COT.Mol.food], [COT.Mol.a], [COT.Mol.a]⟩

/-- `a → b` с катализатором `b`: расходует материал описания. -/
def specRaf2 : RxnSpec COT.Mol := ⟨[COT.Mol.a], [COT.Mol.b], [COT.Mol.b]⟩

/-- `b → a` с катализатором `a`: замыкает цикл `a ⇄ b`. -/
def specRaf3 : RxnSpec COT.Mol := ⟨[COT.Mol.b], [COT.Mol.a], [COT.Mol.a]⟩

/-- **Геном живого описания**: четыре процесса, добавленные переписыванием, а не ссылками. -/
def livingGenome : Genome COT.Mol :=
  Genome.addRxn
    (Genome.addRxn
      (Genome.addRxn
        (Genome.addRxn Genome.seed specInflow.inputs specInflow.outputs specInflow.catalysts)
        specRaf1.inputs specRaf1.outputs specRaf1.catalysts)
      specRaf2.inputs specRaf2.outputs specRaf2.catalysts)
    specRaf3.inputs specRaf3.outputs specRaf3.catalysts

/-- Развёртка описанного генома **равна** `rafNet`: конструктивный геном дотягивается до готовой сети. -/
theorem netOf_livingGenome : netOf livingGenome = rafNet := by
  simp [netOf, livingGenome, unfold, toRxn, rafNet, inflow, raf1, raf2, raf3,
    specInflow, specRaf1, specRaf2, specRaf3]

/-- Сеть этого генома — организация на компоненте `[food, a, b]`. -/
theorem livingGenome_organization :
    Organization (netOf livingGenome) [COT.Mol.food, COT.Mol.a, COT.Mol.b] := by
  rw [netOf_livingGenome]
  exact raf_organization

/-- Сеть производит `a` (реакция `raf1`) — материал, которым записано описание. -/
theorem livingGenome_produces :
    ProducesOwn (⟨livingGenome, COT.Mol.a, 1, 0.1⟩ : Description COT.Mol) := by
  refine ⟨⟨[COT.Mol.food], [COT.Mol.a], [COT.Mol.a]⟩, ?_, by simp⟩
  simp [livingGenome, unfold, specInflow, specRaf1, specRaf2, specRaf3]

/-- Сеть расходует `a` (реакция `raf2`) — тот же материал, что производит. -/
theorem livingGenome_consumes :
    ConsumesOwn (⟨livingGenome, COT.Mol.a, 1, 0.1⟩ : Description COT.Mol) := by
  refine ⟨⟨[COT.Mol.a], [COT.Mol.b], [COT.Mol.b]⟩, ?_, by simp⟩
  simp [livingGenome, unfold, specInflow, specRaf1, specRaf2, specRaf3]

/-- Описание самоописывающее: и производство, и расход — своим материалом. -/
theorem livingGenome_selfDescribing :
    SelfReferential (⟨livingGenome, COT.Mol.a, 1, 0.1⟩ : Description COT.Mol) :=
  ⟨livingGenome_produces, livingGenome_consumes⟩

/-- **Свидетель существования**: организм, который одновременно организация и самоописание. -/
theorem living_description_witness :
    ∃ O : SelfOrganism, O.IsOrganization ∧ O.IsSelfDescribing := by
  refine ⟨⟨livingGenome, COT.Mol.a, 1, 0.1, [COT.Mol.food, COT.Mol.a, COT.Mol.b], 1⟩, ?_, ?_⟩
  · exact livingGenome_organization
  · exact livingGenome_selfDescribing

/-- Тот же организм **оплачиваем**: починка `ρ = 0.1` проходит обе границы бюджета
(`maint = 0.1`, `κ = 1`, `γ = 0.01`, `c = 1`, доход `v·p = 0.5`). -/
theorem living_description_solvent :
    ∃ O : SelfOrganism, O.IsOrganization ∧ O.IsSelfDescribing ∧
      ∃ ρ, RepairCovers O ρ ∧ SolventAt O ρ 0.1 1 0.01 1 0.5 := by
  refine ⟨⟨livingGenome, COT.Mol.a, 1, 0.1, [COT.Mol.food, COT.Mol.a, COT.Mol.b], 1⟩,
    livingGenome_organization, livingGenome_selfDescribing, 0.1, ?_, ?_⟩
  · simp [RepairCovers]
  · simp only [SolventAt]
    norm_num

/-- Обратная сторона того же свидетеля: при доходе ниже порога починки нет — и это тот же организм,
а не абстрактный пример. -/
theorem living_description_needs_budget :
    ¬ ∃ ρ, RepairCovers ⟨livingGenome, COT.Mol.a, 1, 0.1, [COT.Mol.food, COT.Mol.a, COT.Mol.b], 1⟩ ρ ∧
      SolventAt ⟨livingGenome, COT.Mol.a, 1, 0.1, [COT.Mol.food, COT.Mol.a, COT.Mol.b], 1⟩
        ρ 0.1 1 0.01 1 0.05 := by
  rintro ⟨ρ, hcov, hsol⟩
  simp only [RepairCovers, SolventAt] at hcov hsol
  nlinarith

end Medium
