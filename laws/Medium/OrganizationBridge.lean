import Medium.Organization
import Medium.CompartmentDiscrete

/-!
# Мост «организация ≠ жизнь»: замкнутость и самоподдержание не покупают шаг

`Medium.Organization` даёт **структуру**: `Closed`, `SelfMaintaining`, `Organization`
(словарь Dittrich & Speroni di Fenizio, `L-042`) — предикат на множестве молекул,
в котором нет ни одной цены. `Medium.CompartmentDiscrete` и `Medium.RepairCapacity`
дают **цену**: `boundaryStep`, `energyAfterBoundaryRepair`, `repairCapacityFloor`,
`repair_capacity_floor_iff`, `boundary_repair_price_ceiling_iff`, `stationaryCapacity`
(инсайт `I-018`). До этого файла между половинами не было ни одной теоремы, и главное
утверждение статьи — «организация не гарантирует жизни, когда починка платная»
(`docs/PAPER-v2-closure-price.md` §2.1–2.2, линия `L3`/плечо C, решение `Q-051`,
возврат к закрытой линии `QL-skin` по `reason=prior-void`) — оставалось прозой.

Здесь половины сведены в один объект: `Vessel` — пара «сеть + множество молекул» из
`Organization` и счёт «целость + энергия» из `CompartmentDiscrete`. Формулировки
честные: **один шаг**, без выдуманной непрерывной динамики. `done` (сколько целости
починка фактически вернула) — данное шага, а не вывод какой-либо динамики; поэтому
все утверждения ниже — про шаг, а про траекторию здесь не утверждается ничего.

## Словарь моста

* `Vessel.Carries` — структурная половина: `Organization N S` (замкнуто ∧
  самоподдерживается).
* `Vessel.surplus` = `income − maintenance` — пошаговый поток.
* `Vessel.repairBill` = `price · (decay · floor)` — счёт за удержание целости на полу.
* `Vessel.SurvivesStep` — обе книги закрылись: целость не сползла под пол и резерв
  не проеден. Отрицание этого и есть «жизнеспособность ложна» за шаг.

## Что здесь доказывается

1. `organization_price_above_threshold_not_viable` (**главная**) — организация при
   цене выше порога шаг не переживает: целость и резерв не удержать одновременно.
2. `organization_capacity_below_floor_loses_integrity` — та же смерть по второй
   причине: ремонтная способность ниже выведенного пола `repairCapacityFloor`, и
   тогда целость **падает за шаг** при любой цене.
3. `at_floor_survives_iff_surplus_covers_bill` — порог точен: шаг переживаем ⟺ счёт
   за целость помещается в поток. Это не «одна сторона», а `↔`.
4. `price_ceiling_is_surplus_over_loss` — тот же порог в виде потолка на цену
   (`boundary_repair_price_ceiling_iff`, `repair_capacity_floor`), то есть язык статьи.
5. `paper_threshold_is_400` — `L1` статьи числами базовой обстановки: `P* = I/w = 400`.
6. `threshold_discriminates_organization_does_not` — **дихотомия**: одна и та же
   организация (одна сеть, одно множество молекул) жива при `P = 300` и мертва при
   `P = 600`; различает порог цены, а `Organization` — нет.
7. `survival_does_not_imply_organization` — **обратная сторона**: набор, который
   организацией не является (`rafNoInflow` замкнут, но не самоподдерживается), шаг
   переживает. Выживание не влечёт организацию.
8. `organization_and_viability_independent` — итог: реализуются все четыре
   комбинации, то есть предикаты независимы, а не «один слабее другого».

## Чего здесь нет (отложенный лейн, `lab/deferred.jsonl`)

Половина, которая требует Mathlib-мощности, **не** доказана и не подменена ослабленной
формулировкой:

* **LP/симплекс.** `MassMaintaining` в `Organization` записан через поток
  `v : Rxn → Int`, но разрешимость этой системы (теорема Диттриха «semi-organization
  ⇒ organization в каталитической сети») — задача линейного программирования;
  в `laws` нет ни симплекса, ни `linarith`-мощности на мультимножествах. Поэтому
  масс-поддержание здесь не используется вовсе.
* **Траектория.** Кривая исчерпания капитала (`L2`: `t(P) = ln(1 + k/(w − k)) / ln(1 + k)`),
  сходимость дискретной ёмкости (`capacity_step_strictly_contracts` — один шаг) и
  «живёт ли система *всегда*» требуют итерации шага и пределов; здесь доказан только
  шаг, и §2.2 статьи (два вердикта, окно зомби-хвоста) остаётся за пределами файла.
* **Непрерывная динамика.** `RepairCapacity` доказывает стационарную алгебру
  `dC/dt`, а не переход; этот файл её не переписывает и ничего про ODE не заявляет.

Пин отложенного лейна держит `lab/deferred.jsonl` (Mathlib `v4.36.0`, commit
`fc4f59e577feb1a4956671bc04ac18aaaf8cd842`); `lake update` в этом наряде не запускался.

## Границы утверждений

Модель цены — та же, что в `CompartmentDiscrete`: стоимость `price · done`, без
членa `repairUpkeep · C`; роли `C` и `done` разделены (`done` — фактически
восстановленное, `C` — доступная способность). Соответствие арифметики ℝ и f64 в
Rust здесь не утверждается: теоремы — про ℝ, как и весь `CompartmentDiscrete`.
-/

namespace Medium
namespace OrganizationBridge

open Medium.COT

/-! ## Один шаг: структура и счёт на одном объекте -/

/-- **Судно шага**: структурная половина (`net`, `mols`) и счёт цены (`integrity`,
`floor`, `decay`, `income`, `maintenance`, `price`, `done`, `energy`).

Поля не связаны определениями: связь между книгами объявляют теоремы ниже, а не
структура. `done` — данное шага (сколько целости починка вернула), поэтому ни одна
теорема файла не выводит его из динамики. -/
structure Vessel where
  /-- Сеть, в которой спрашивают `Organization`. -/
  net : Net
  /-- Множество молекул — носитель структурного предиката. -/
  mols : List Mol
  /-- Целость границы на начало шага. -/
  integrity : ℝ
  /-- Пол целости: ниже него шаг жизни не засчитывается. -/
  floor : ℝ
  /-- Доля износа целости за шаг. -/
  decay : ℝ
  /-- Приход из потока за шаг. -/
  income : ℝ
  /-- Расход на поддержание, кроме починки, за шаг. -/
  maintenance : ℝ
  /-- Цена единицы починки целости. -/
  price : ℝ
  /-- Сколько целости починка фактически вернула за шаг. -/
  done : ℝ
  /-- Резерв энергии на начало шага. -/
  energy : ℝ

/-- **Структурная половина моста**: множество — организация
(`Closed ∧ SelfMaintaining`). -/
def Vessel.Carries (v : Vessel) : Prop := Organization v.net v.mols

/-- Пошаговый поток `income − maintenance` — «сколько есть» на шаг. -/
def Vessel.surplus (v : Vessel) : ℝ := v.income - v.maintenance

/-- Счёт за удержание целости на полу: `price · (decay · floor)`. Это ровно та
величина, с которой работает `boundary_repair_price_ceiling_iff`. -/
def Vessel.repairBill (v : Vessel) : ℝ := v.price * (v.decay * v.floor)

/-- Целость после шага — та же функция, что в `CompartmentDiscrete`. -/
def Vessel.integrityAfter (v : Vessel) : ℝ :=
  CompartmentDiscrete.boundaryStep v.integrity v.decay v.done

/-- Энергия после платной починки — та же функция, что в `CompartmentDiscrete`. -/
def Vessel.energyAfter (v : Vessel) : ℝ :=
  CompartmentDiscrete.energyAfterBoundaryRepair
    v.energy v.income v.maintenance v.price v.done

/-- **Жизнеспособность одного шага**: целость не сползла под пол и резерв не проеден.
Отрицание этого предиката и есть форма «жизнеспособность ложна» в этом файле — одна
книга из двух не закрылась. -/
def Vessel.SurvivesStep (v : Vessel) : Prop :=
  v.floor ≤ v.integrityAfter ∧ v.energy ≤ v.energyAfter

/-! ## 1. Главная теорема: цена выше порога — организация не переживает шаг -/

/-- **`organization_price_above_threshold_not_viable`** (главная). Если множество
`Carries` (организация по `Organization`), а счёт за удержание целости на полу больше
пошагового потока (`price · decay · floor > income − maintenance`), то шаг не
переживается: **нельзя** одновременно не сползти под пол и не проесть резерв.

Смысл: `Organization` ничего не гарантирует про жизнь — она живёт в другой книге.
Гипотеза `_hOrg` стоит в посылке и не участвует в выводе (поэтому и подчёркнута) —
это и есть содержание теоремы, а не дефект формулировки: арифметика цены не спрашивает
про замыкание. Различимость доказывают
`threshold_discriminates_organization_does_not` и
`organization_and_viability_independent`. -/
theorem organization_price_above_threshold_not_viable
    (v : Vessel) (_hOrg : v.Carries)
    (hAtFloor : v.integrity = v.floor)
    (hPrice : 0 < v.price)
    (hGap : v.surplus < v.repairBill) :
    ¬ v.SurvivesStep := by
  rintro ⟨hKeep, hSolvent⟩
  have hKeep' : v.floor ≤ CompartmentDiscrete.boundaryStep v.floor v.decay v.done := by
    simpa [Vessel.integrityAfter, hAtFloor] using hKeep
  have hNeed : v.decay * v.floor ≤ v.done :=
    (CompartmentDiscrete.boundary_floor_iff_at_floor v.floor v.decay v.done).1 hKeep'
  have hSolvent' : v.price * v.done ≤ v.surplus := by
    simp only [Vessel.energyAfter, CompartmentDiscrete.energyAfterBoundaryRepair,
      Vessel.surplus] at hSolvent ⊢
    linarith
  have hGap' : v.surplus < v.price * (v.decay * v.floor) := by
    simpa [Vessel.repairBill] using hGap
  have hMono : v.price * (v.decay * v.floor) ≤ v.price * v.done :=
    mul_le_mul_of_nonneg_left hNeed hPrice.le
  linarith

/-- **`organization_capacity_below_floor_loses_integrity`**: вторая причина смерти —
не цена, а ёмкость. Если ремонтная способность `C` ниже пола
`repairCapacityFloor decay floor repairScale`, а фактическая починка `done` ограничена
этой способностью (`done ≤ repairScale · C`), то целость **падает за шаг** при любой
цене: даже бесплатная починка не успевает за износом.

Смысл: цена — не единственный способ соврать про жизнь; нехватка способности даёт то
же падение, только другим механизмом. Гипотеза `_hOrg` снова в посылке и снова не
нужна выводу — организация не помогает ни ценой, ни ёмкостью. -/
theorem organization_capacity_below_floor_loses_integrity
    (v : Vessel) (repairScale C : ℝ) (_hOrg : v.Carries)
    (hAtFloor : v.integrity = v.floor)
    (hScale : 0 < repairScale)
    (hCap : v.done ≤ repairScale * C)
    (hShort : C < CompartmentDiscrete.repairCapacityFloor v.decay v.floor repairScale) :
    v.integrityAfter < v.floor := by
  have hNotNeed : ¬ (v.decay * v.floor ≤ v.done) := by
    intro hNeed
    have hLe : v.decay * v.floor ≤ repairScale * C := le_trans hNeed hCap
    have hFloorLe : CompartmentDiscrete.repairCapacityFloor v.decay v.floor repairScale ≤ C :=
      (CompartmentDiscrete.repair_capacity_floor_iff v.decay v.floor repairScale C hScale).1 hLe
    linarith
  have hLt : v.done < v.decay * v.floor := not_le.mp hNotNeed
  have hStep : v.integrityAfter = (1 - v.decay) * v.floor + v.done := by
    simp [Vessel.integrityAfter, CompartmentDiscrete.boundaryStep, hAtFloor]
  rw [hStep]
  nlinarith [hLt]

/-! ## 2. Порог точен: шаг переживаем ровно тогда, когда поток покрывает счёт -/

/-- **`at_floor_survives_iff_surplus_covers_bill`**: на полу целости шаг переживаем
(найдётся такая фактическая починка `done`, при которой закрыты обе книги) **тогда и
только тогда**, когда счёт `price · decay · floor` помещается в поток
`income − maintenance`.

Смысл: порог — не оценка и не одна сторона, а `↔`. Именно поэтому `Organization` как
различитель бесполезен: различитель — это неравенство про деньги, и оно точное. -/
theorem at_floor_survives_iff_surplus_covers_bill
    (v : Vessel) (hPrice : 0 < v.price) :
    (∃ done : ℝ,
        v.floor ≤ CompartmentDiscrete.boundaryStep v.floor v.decay done ∧
          v.energy ≤
            CompartmentDiscrete.energyAfterBoundaryRepair
              v.energy v.income v.maintenance v.price done) ↔
      v.repairBill ≤ v.surplus := by
  constructor
  · rintro ⟨done, hKeep, hSolvent⟩
    have hNeed : v.decay * v.floor ≤ done :=
      (CompartmentDiscrete.boundary_floor_iff_at_floor v.floor v.decay done).1 hKeep
    have hSolvent' : v.price * done ≤ v.surplus := by
      simp only [CompartmentDiscrete.energyAfterBoundaryRepair, Vessel.surplus] at hSolvent ⊢
      linarith
    have hBill : v.price * (v.decay * v.floor) ≤ v.price * done :=
      mul_le_mul_of_nonneg_left hNeed hPrice.le
    simp only [Vessel.repairBill, Vessel.surplus] at hSolvent' ⊢
    linarith
  · intro hBill
    refine ⟨v.decay * v.floor, ?_, ?_⟩
    · exact (CompartmentDiscrete.boundary_floor_iff_at_floor v.floor v.decay
        (v.decay * v.floor)).2 (le_refl _)
    · simp only [CompartmentDiscrete.energyAfterBoundaryRepair, Vessel.surplus,
        Vessel.repairBill] at hBill ⊢
      linarith

/-- **`price_ceiling_is_surplus_over_loss`**: тот же порог, прочитанный как потолок на
цену: `price · (decay · floor) ≤ surplus ↔ price ≤ surplus / (decay · floor)`. Это
`boundary_repair_price_ceiling_iff` из `CompartmentDiscrete`, переписанный словами
моста, — чтобы «порог» в статье и «потолок цены» в коде были одной формулой. -/
theorem price_ceiling_is_surplus_over_loss
    (v : Vessel) (hDecay : 0 < v.decay) (hFloor : 0 < v.floor) :
    v.repairBill ≤ v.surplus ↔ v.price ≤ v.surplus / (v.decay * v.floor) := by
  have hceiling :=
    CompartmentDiscrete.boundary_repair_price_ceiling_iff
      v.price v.surplus v.decay v.floor hDecay hFloor
  simpa [Vessel.repairBill] using hceiling

/-- **`paper_threshold_is_400`**: `L1` статьи числами её базовой обстановки —
износ `w = 5/1000` за шаг, доход `I = 2.0 · q` при `q = 1`, содержания нет. Тогда
граница держится ⟺ `w · P ≤ I`, то есть `P ≤ I/w = 400`: ниже 400 — выживание, выше —
обрыв на первом шаге.

Смысл: то же неравенство `repairBill ≤ surplus`, что в главной теореме, даёт **число**
статьи, и число проверяется арифметикой, а не пересказом. -/
theorem paper_threshold_is_400 (price : ℝ) :
    price * (5 / 1000 * 1) ≤ 2 - 0 ↔ price ≤ 400 := by
  constructor <;> intro h <;> nlinarith

/-! ## 3. Дихотомия: порог различает, `Organization` — нет -/

/-- Базовое судно: организация `[food, a, b]` в `rafNet` и параметры базовой обстановки
статьи (`q = 1`, `w = 5/1000`, `I = 2.0`), цена починки — параметр. -/
noncomputable def baseVessel (price : ℝ) : Vessel :=
  { net := rafNet
    mols := [Mol.food, Mol.a, Mol.b]
    integrity := 1
    floor := 1
    decay := 5 / 1000
    income := 2
    maintenance := 0
    price := price
    done := 5 / 1000
    energy := 10 }

/-- **`threshold_discriminates_organization_does_not`**: одна и та же организация — одна
сеть `rafNet`, одно множество `[food, a, b]`, один и тот же износ, доход и резерв —
**выживает** при `price = 300` и **гибнет** при `price = 600`.

Смысл: счастье возможно (положительный пример ниже порога), смерть при цене выше —
не приговор структуре: `Carries` истинно в обоих случаях, а различает только счёт за
целость. Это и есть «разделимость»: порог различает, `Organization` — нет. -/
theorem threshold_discriminates_organization_does_not :
    (baseVessel 300).Carries ∧ (baseVessel 300).SurvivesStep ∧
      (baseVessel 600).Carries ∧ ¬ (baseVessel 600).SurvivesStep ∧
        (baseVessel 300).net = (baseVessel 600).net ∧
          (baseVessel 300).mols = (baseVessel 600).mols := by
  refine ⟨?_, ?_, ?_, ?_, rfl, rfl⟩
  · exact raf_organization
  · simp [baseVessel, Vessel.SurvivesStep, Vessel.integrityAfter, Vessel.energyAfter,
      CompartmentDiscrete.boundaryStep, CompartmentDiscrete.energyAfterBoundaryRepair]
    norm_num
  · exact raf_organization
  · intro h
    have hEnergy := h.2
    simp [baseVessel, Vessel.energyAfter,
      CompartmentDiscrete.energyAfterBoundaryRepair] at hEnergy
    norm_num at hEnergy

/-! ## 4. Обратная сторона: выживание не влечёт организацию -/

/-- Судно без организации внутри: та же целость и та же дешёвая цена, но носитель —
`rafNoInflow` на `[food, a, b]`, то есть множество, которое замкнуто и **не**
самоподдерживается (`closed_not_selfmaintaining`). -/
noncomputable def driftingVessel : Vessel :=
  { net := rafNoInflow
    mols := [Mol.food, Mol.a, Mol.b]
    integrity := 1
    floor := 1
    decay := 5 / 1000
    income := 2
    maintenance := 0
    price := 100
    done := 5 / 1000
    energy := 10 }

/-- **`survival_does_not_imply_organization`**: шаг переживается, хотя организация
ложна: границу можно оплатить и удержать, не имея замкнутого самоподдерживающегося
набора молекул.

Смысл: обратное включение тоже не работает — жизнь не влечёт организацию, как и
организация не влечёт жизнь. Две книги пишутся независимо. -/
theorem survival_does_not_imply_organization :
    ¬ driftingVessel.Carries ∧ driftingVessel.SurvivesStep := by
  constructor
  · intro h
    exact closed_not_selfmaintaining.2 h.2
  · simp [driftingVessel, Vessel.SurvivesStep, Vessel.integrityAfter, Vessel.energyAfter,
      CompartmentDiscrete.boundaryStep, CompartmentDiscrete.energyAfterBoundaryRepair]
    norm_num

/-- То же судно с запредельной ценой — свидетель четвёртой комбинации
(`¬ Carries ∧ ¬ SurvivesStep`). -/
noncomputable def driftingVesselDear : Vessel := { driftingVessel with price := 600 }

/-- **`organization_and_viability_independent`**: реализуются все четыре комбинации
структуры и жизни. Значит предикаты **независимы**: ни `Organization ⇒ жизнь`, ни
`жизнь ⇒ Organization`, и ни один не является ослаблением другого.

Смысл: это и есть итог моста, и он сильнее, чем «есть контрпример». Если бы
`Organization` был просто слабее жизни, третьей комбинации не существовало бы; она
есть, и она — организация, которую цена убила. -/
theorem organization_and_viability_independent :
    (∃ v : Vessel, v.Carries ∧ v.SurvivesStep) ∧
      (∃ v : Vessel, v.Carries ∧ ¬ v.SurvivesStep) ∧
        (∃ v : Vessel, ¬ v.Carries ∧ v.SurvivesStep) ∧
          (∃ v : Vessel, ¬ v.Carries ∧ ¬ v.SurvivesStep) := by
  refine ⟨⟨baseVessel 300, ?_, ?_⟩, ⟨baseVessel 600, ?_, ?_⟩,
    ⟨driftingVessel, ?_, ?_⟩, ⟨driftingVesselDear, ?_, ?_⟩⟩
  · exact raf_organization
  · simp [baseVessel, Vessel.SurvivesStep, Vessel.integrityAfter, Vessel.energyAfter,
      CompartmentDiscrete.boundaryStep, CompartmentDiscrete.energyAfterBoundaryRepair]
    norm_num
  · exact raf_organization
  · intro h
    have hEnergy := h.2
    simp [baseVessel, Vessel.energyAfter,
      CompartmentDiscrete.energyAfterBoundaryRepair] at hEnergy
    norm_num at hEnergy
  · intro h
    exact closed_not_selfmaintaining.2 h.2
  · simp [driftingVessel, Vessel.SurvivesStep, Vessel.integrityAfter, Vessel.energyAfter,
      CompartmentDiscrete.boundaryStep, CompartmentDiscrete.energyAfterBoundaryRepair]
    norm_num
  · intro h
    exact closed_not_selfmaintaining.2 h.2
  · intro h
    have hEnergy := h.2
    simp [driftingVesselDear, driftingVessel,
      Vessel.energyAfter, CompartmentDiscrete.energyAfterBoundaryRepair] at hEnergy
    norm_num at hEnergy

end OrganizationBridge
end Medium
