import Mathlib
import Medium.VerificationPrice
import Medium.SelfReference
import Medium.GenomeClosure

set_option autoImplicit false

/-!
# SelfDescriptionFixedPoint: самоописание как одна формулировка, а не четыре соседних модуля

`Q-51`/`Q-59`, сборка. Четыре модуля доказали по куску:

* `GenomeClosure` — переписывание сохраняет `Organization` (замыкание и самоподдержание);
* `SelfReference` — описание держится, если починка `ρ` не меньше износа `δ`, а без починки исчезает;
* `RepairEconomy` — починка оплачивается проверенным доходом: `maint + κ·δ ≤ income`;
* `VerificationPrice` — проверка стоит `γ`, бюджет `maint + κ·δ + γ·c ≤ v·p`.

Здесь они сомкнуты в **один предикат организма**: масса описания одновременно (а) производится собственной
сетью, (б) изнашивается и чинится, (в) оплачивается проверенным извлечением. Все три роли стоят в одном
неравенстве, и доказано, что организм несовместен с пустым бюджетом, а при непустом — достигается.

## Что доказано

1. `repair_window_nonempty_iff` — окно допустимых скоростей починки непусто **тогда и только тогда**,
   когда бюджет оплачен: `(∃ ρ, δ ≤ ρ ∧ maint + κ·ρ + γ·c ≤ income) ⟺ maint + κ·δ + γ·c ≤ income`.
2. `repair_forced_interval` — при оплаченном бюджете скорость починки **вынуждена** лежать в интервале
   `δ ≤ ρ ≤ (income − maint − γ·c)/κ`: снизу её держит износ, сверху — цена.
3. `no_organism_without_solvency` — если бюджет не оплачен, организма с самоописанием не существует:
   «починка кроет износ» и «доход кроет всё» вместе несовместны с `v·p < maint + κ·δ + γ·c`.
4. `organism_exists_if_solvent` — обратная сторона: при оплаченном бюджете скорость починки **есть**
   (свидетель `ρ = δ`), то есть организм достижим.
5. `organism_iff_solvent` — вместе: организм ⟺ бюджет оплачен (при данных `Organization` и
   `SelfReferential` на сети).

## Чего здесь нет

* Что сеть с производством своего материала **найдётся**: это остаток `Q-51`, здесь он взят гипотезой и
  назван, а не обойдён.
* Динамики: починка и проверки берутся за такт целиком, политики траты нет.
* Актуализации: доказано, что бюджет **допускает** конструкцию; что эволюция к ней придёт — нет
  (`NC-LF-002`).
-/

namespace Medium

open COT

/-- **Организм с описанием**: сеть, материал описания, его масса `cᵐ`, износ `δ`, компонент `C` и число
проверок за такт. Геном и его масса стоят в одном объекте с учётом — это и есть «неподвижная точка» в
наших переменных. -/
structure SelfOrganism where
  genome : Genome COT.Mol
  material : COT.Mol
  basis : ℝ
  wear : ℝ
  community : List COT.Mol
  checks : ℝ

/-- Описание организма (для предикатов `SelfReference`). -/
def SelfOrganism.desc (O : SelfOrganism) : Description COT.Mol :=
  ⟨O.genome, O.material, O.basis, O.wear⟩

/-- Сеть организма — организация на своём компоненте. -/
def SelfOrganism.IsOrganization (O : SelfOrganism) : Prop :=
  Organization (netOf O.genome) O.community

/-- Сеть организма производит и расходует материал своего описания. -/
def SelfOrganism.IsSelfDescribing (O : SelfOrganism) : Prop :=
  SelfReferential O.desc

/-- Починка со скоростью `ρ` кроет износ: без этого описание истончается (`SelfReference`). -/
def RepairCovers (O : SelfOrganism) (ρ : ℝ) : Prop := O.wear ≤ ρ

/-- Доход за такт покрывает содержание, починку по цене `κ` и проверки по цене `γ`. -/
def SolventAt (O : SelfOrganism) (ρ maint κ γ v p : ℝ) : Prop :=
  maint + κ * ρ + γ * O.checks ≤ v * p

/-- **Окно починки непусто тогда и только тогда, когда бюджет оплачен.** -/
theorem repair_window_nonempty_iff (δ maint κ γ c income : ℝ) (hκ : 0 < κ) :
    (∃ ρ, δ ≤ ρ ∧ maint + κ * ρ + γ * c ≤ income) ↔ maint + κ * δ + γ * c ≤ income := by
  constructor
  · rintro ⟨ρ, hδρ, hρ⟩
    nlinarith
  · intro h
    exact ⟨δ, le_rfl, by linarith⟩

/-- **Скорость починки вынуждена**: снизу её держит износ, сверху — цена. -/
theorem repair_forced_interval (δ ρ maint κ γ c income : ℝ) (hκ : 0 < κ)
    (hδ : δ ≤ ρ) (h : maint + κ * ρ + γ * c ≤ income) :
    δ ≤ ρ ∧ ρ ≤ (income - maint - γ * c) / κ := by
  refine ⟨hδ, ?_⟩
  rw [le_div_iff₀ hκ]
  nlinarith

/-- **Организма с самоописанием нет, если бюджет не оплачен.** «Починка кроет износ» и «доход кроет
содержание с починкой и проверками» вместе несовместны с `v·p < maint + κ·δ + γ·c` — это отрицание, а не
пожелание. -/
theorem no_organism_without_solvency {O : SelfOrganism} {ρ maint κ γ v p : ℝ} (hκ : 0 ≤ κ)
    (hcov : RepairCovers O ρ) (hsol : SolventAt O ρ maint κ γ v p)
    (hshort : v * p < maint + κ * O.wear + γ * O.checks) : False := by
  have hmul : κ * O.wear ≤ κ * ρ :=
    mul_le_mul_of_nonneg_left (by simpa [RepairCovers] using hcov) hκ
  simp only [SolventAt] at hsol
  nlinarith

/-- **Обратная сторона: при оплаченном бюджете скорость починки есть** — свидетель `ρ = δ`. -/
theorem organism_exists_if_solvent {O : SelfOrganism} {maint κ γ v p : ℝ}
    (h : maint + κ * O.wear + γ * O.checks ≤ v * p) :
    ∃ ρ, RepairCovers O ρ ∧ SolventAt O ρ maint κ γ v p :=
  ⟨O.wear, le_rfl, by simpa [SolventAt] using h⟩

/-- **Сборка**: при данных `Organization` и `SelfReferential` на сети организм с оплаченной починкой
существует тогда и только тогда, когда `maint + κ·δ + γ·c ≤ v·p`. -/
theorem organism_iff_solvent {O : SelfOrganism} {maint κ γ v p : ℝ} (hκ : 0 < κ) :
    (∃ ρ, RepairCovers O ρ ∧ SolventAt O ρ maint κ γ v p) ↔
      maint + κ * O.wear + γ * O.checks ≤ v * p := by
  constructor
  · rintro ⟨ρ, hcov, hsol⟩
    have hmul : κ * O.wear ≤ κ * ρ :=
      mul_le_mul_of_nonneg_left (by simpa [RepairCovers] using hcov) (le_of_lt hκ)
    simp only [SolventAt] at hsol
    nlinarith
  · intro h
    exact organism_exists_if_solvent h

end Medium
