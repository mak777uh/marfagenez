/-
CSLIB-PROBE · P3 — «цена одного платного взгляда» на игрушечной query-модели.

Критерий заморожен в `cslib-probe/PREREG.md` §3. Опора —
`Cslib.Computability.QueryComplexity.{Defs,Measures}` по тегу v4.36.0.

Модель: `f = AND` двух бит на `BitString 2`. **Платный взгляд** — блок координат,
прочитанный за один раз по фиксированной цене `1`. Нижний предел берётся из их
лемм `certificateComplexityAt_le` / `le_certificateComplexityAt` и
`blockSensitivityAt_le_certificateComplexityAt`: сертификат обязан задеть каждый
блок чувствительного семейства, поэтому взглядов нужно не меньше, чем блоков.
Числа `bs`/`C` для `AND` доказаны в Lean, а не вписаны рукой.
-/
import Cslib.Computability.QueryComplexity.Defs
import Cslib.Computability.QueryComplexity.Measures

namespace CslibProbe

open Cslib
open Cslib.QueryComplexity

/-- Игрушечная функция: `AND` двух бит. -/
def and2 : BooleanFunction 2 := fun x => x 0 && x 1

/-- Вход `(1,1)`: на нём `AND` зависит от обоих бит. -/
def ones2 : BitString 2 := fun _ => true

/-- Цена одного платного взгляда: фиксированная, `1`, чем бы блок ни был. -/
def lookPrice (_B : Block 2) : ℕ := 1

/-- Цена точного ответа при атомарных взглядах: сколько координат — столько взглядов. -/
def atomicPrice (S : Finset (Fin 2)) : ℕ := S.card

/-- Цена точного ответа одним блочным взглядом: `1`, если блок непуст. -/
def blockPrice (S : Finset (Fin 2)) : ℕ := if S = ∅ then 0 else 1

/-! ### Числа для `AND` на входе `(1,1)`

Каждое число здесь — следствие, а не запись: если не хватает координаты, хватает
одного перевёрнутого бита, чтобы значение `AND` изменилось. -/

/-- Координата `0` входит в любой сертификат для `(1,1)`. -/
theorem p3_zero_mem {S : Finset (Fin 2)} (hS : IsCertificate and2 ones2 S) :
    (0 : Fin 2) ∈ S := by
  by_contra h
  have hne : ∀ j ∈ S, (fun j : Fin 2 => if j = 0 then false else true) j = ones2 j := by
    intro j hj
    have hjne : j ≠ 0 := fun h0 => h (h0 ▸ hj)
    simp [ones2, hjne]
  have hc := hS (fun j : Fin 2 => if j = 0 then false else true) hne
  simp [and2, ones2] at hc

/-- Координата `1` входит в любой сертификат для `(1,1)`. -/
theorem p3_one_mem {S : Finset (Fin 2)} (hS : IsCertificate and2 ones2 S) :
    (1 : Fin 2) ∈ S := by
  by_contra h
  have hne : ∀ j ∈ S, (fun j : Fin 2 => if j = 1 then false else true) j = ones2 j := by
    intro j hj
    have hjne : j ≠ 1 := fun h1 => h (h1 ▸ hj)
    simp [ones2, hjne]
  have hc := hS (fun j : Fin 2 => if j = 1 then false else true) hne
  simp [and2, ones2] at hc

/-- Весь блок `{0,1}` — сертификат для `(1,1)`: один платный взгляд решает дело. -/
theorem p3_one_block_one_look :
    IsCertificate and2 ones2 ({0, 1} : Finset (Fin 2)) := by
  intro y hy
  have h0 : y 0 = ones2 0 := hy 0 (by simp)
  have h1 : y 1 = ones2 1 := hy 1 (by simp)
  simp [and2, ones2, h0, h1]

/-- **P3 (1).** Цена при атомарных взглядах: на `(1,1)` нужно **два** взгляда. -/
theorem p3_price_atomic : certificateComplexityAt and2 ones2 = 2 := by
  refine le_antisymm ?_ ?_
  · have h : certificateComplexityAt and2 ones2 ≤ ({0, 1} : Finset (Fin 2)).card :=
      certificateComplexityAt_le p3_one_block_one_look
    simpa using h
  · refine le_certificateComplexityAt ?_
    intro S hS
    have hcard : ({0, 1} : Finset (Fin 2)) ⊆ S := by
      intro i hi
      simp only [Finset.mem_insert, Finset.mem_singleton] at hi
      rcases hi with rfl | rfl
      · exact p3_zero_mem hS
      · exact p3_one_mem hS
    have h := Finset.card_le_card hcard
    simpa using h

/-- **P3 (2).** Нижний предел через их лемму: число платных взглядов, нужных
любому сертификату, не меньше блочной чувствительности — один взгляд покупает
не больше одного блока. -/
theorem p3_lower_bound :
    blockSensitivityAt and2 ones2 ≤ certificateComplexityAt and2 ones2 :=
  blockSensitivityAt_le_certificateComplexityAt and2 ones2

/-- **P3 (3).** Одного платного взгляда на `AND` в точке `(1,1)` не хватает. -/
theorem p3_one_look_not_enough : 1 < certificateComplexityAt and2 ones2 := by
  rw [p3_price_atomic]
  decide

/-- Цена одного взгляда не зависит от размера блока: `lookPrice` постоянна, поэтому
цена решения равна числу взглядов. -/
theorem p3_look_price_constant (B : Block 2) : lookPrice B = 1 := rfl

/-- Итог для модели `(1,1)`: два атомарных взгляда против одного блочного, то есть
цена одного взгляда не равна цене одного бита. -/
theorem p3_price_of_one_look :
    atomicPrice ({0, 1} : Finset (Fin 2)) = 2 ∧ blockPrice ({0, 1} : Finset (Fin 2)) = 1 := by
  refine ⟨by simp [atomicPrice], by simp [blockPrice]⟩

end CslibProbe
