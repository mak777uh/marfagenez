import Medium.TailLaw
import Medium.CapScale
import Medium.ShockShape

set_option autoImplicit false
namespace Medium

/-! ## TailCapComposition: что определения TailLaw и CapScale говорят о связи C с CAP

T6 (план 2026-12-02). Вопрос: «C ∝ CAP» — выводится ли из определений?

Ответ модуля: **нет**, и здесь записано, почему именно, а не только что.

Определения, которые есть в репозитории:

* `TailLaw.quadSurv A B C p = exp (A − B*p − C*p²)` — B и C СВОБОДНЫЕ
  параметры фита; ни один из них ни от чего не зависит, CAP в TailLaw не
  встречается вовсе;
* `CapScale.horSurv a0 beta gamma CAP p = exp (a0 − CAP*(beta*p + gamma*p²))` —
  CAP входит МНОЖИТЕЛЕМ ВНУТРИ определения; коэффициенты
  B = CAP*beta, C = CAP*gamma получаются раскрытием скобок;
* `ShockShape.baseB gb = 0.98 + gb` — третья величина с именем B: база
  знаменателя закона приращения, к горизонту отношения не имеет.

Что из этого следует формально (`horSurv_eq_quadSurv`, `kappa_cap_scale`,
`cb2_cap_cube`): CAP-форма ЕСТЬ квадратичный закон с коэффициентами
CAP*beta, CAP*gamma, и наблюдаемый показатель kappa масштабируется
горизонтом.

Что НЕ следует (`cap_split_free`): обратное направление — для ЛЮБЫХ
коэффициентов (B, C) при любом ненулевом горизонте найдутся beta = B/CAP и
gamma = C/CAP. Поэтому «B, C ∝ CAP» выполняется тождественно: оно не
ограничивает данные, не может быть опровергнуто измерением на одном
горизонте и потому является ОПРЕДЕЛЕНИЕМ beta и gamma, а не законом хвоста.
Содержание, которое можно измерить, — не линейность, а НЕЗАВИСИМОСТЬ
наклона gamma = C/CAP от горизонта; его форма — `capLinear_iff_cross`
(отношение C/CAP одинаково на разных горизонтах, эмпирика D-Q7m:
C800/2 против C400, `CapScale.c_half`).

Недостающее определение, без которого «C ∝ CAP» теоремой не станет:
определение горизонта как ЧИСЛА ШАГОВ с однородным пер-шаговым законом
(сумма CAP одинаковых шагов `hd beta gamma p` от p). Его арифметическое
ядро — `horizon_sum_scales`; сама однородность шага по горизонту
(i.i.d.-предположение DP-машины) в репозитории не определена нигде.
-/

/-! ## 1. Композиция: CAP-форма — это квадратичный закон с B = CAP*beta, C = CAP*gamma -/

/-- Склейка определений: закон хвоста с CAP-структурой `horSurv` — это
квадратичный закон `TailLaw.quadSurv` с коэффициентами B = CAP*beta и
C = CAP*gamma. Записано как равенство ДВУХ ОПРЕДЕЛЕНИЙ, а не как вывод
линейности: правая часть получается раскрытием скобок в левой, поэтому
«C = CAP*gamma» верно для любой пары (C, CAP) с подходящим gamma
(см. `cap_split_free`). -/
theorem horSurv_eq_quadSurv (a0 beta gamma CAP p : ℝ) :
    horSurv a0 beta gamma CAP p = quadSurv a0 (CAP * beta) (CAP * gamma) p := by
  unfold horSurv quadSurv
  congr 1
  ring

/-- Наблюдаемая жёсткость хвоста (локальный показатель гибели) квадратичного
закона с коэффициентами B = CAP*beta, C = CAP*gamma равна CAP*(beta + 2*gamma*p):
горизонт множит κ, но НЕ меняет её форму (линейность по p сохраняется). Это
единственное, что определения говорят о зависимости «коэффициентов хвоста» от
горизонта: множитель CAP у обоих сразу. -/
theorem kappa_cap_scale (beta gamma CAP p : ℝ) :
    kappa (CAP * beta) (CAP * gamma) p = CAP * kappa beta gamma p := by
  unfold kappa
  ring

/-- Перенос инварианта D-Q7l: при B = CAP*beta и C = CAP*gamma жёсткость
хвоста C*B² = CAP³*(gamma*beta²). Значит инвариант «C*B² ≈ 430» — свойство
ОДНОГО горизонта (CAP = 400), а не закона: между горизонтами он не
переносится и растёт как куб горизонта (частный случай удвоения —
`CapScale.cb2_doubling`). -/
theorem cb2_cap_cube (beta gamma CAP : ℝ) :
    (CAP * gamma) * (CAP * beta) ^ 2 = CAP ^ 3 * (gamma * beta ^ 2) := by
  ring

/-! ## 2. Обратное направление: почему «C ∝ CAP» — определение, а не теорема -/

/-- ГЛАВНОЕ (почему из определений «C ∝ CAP» не выводится как закон).
Для ЛЮБЫХ коэффициентов (B, C) и ЛЮБОГО ненулевого горизонта CAP пара
beta = B/CAP, gamma = C/CAP делает линейность точной. Следствие: ни одно
измерение на одном горизонте не может опровергнуть «B, C ∝ CAP» — утверждение
выполняется тождественно, значит не ограничивает данные и не является
утверждением о мире. Оно ВВОДИТ beta и gamma (деление на CAP), а не следует
из TailLaw/CapScale. -/
theorem cap_split_free (B C CAP : ℝ) (hCAP : CAP ≠ 0) :
    ∃ beta gamma : ℝ, B = CAP * beta ∧ C = CAP * gamma :=
  ⟨B / CAP, C / CAP,
    (mul_div_cancel₀ B hCAP).symm, (mul_div_cancel₀ C hCAP).symm⟩

/-- То же в терминах функции горизонта: сколь бы ни зависела жёсткость хвоста
от CAP (любая функция Cfun : ℝ → ℝ), в каждый горизонт она раскладывается как
CAP*gamma. Формулировка «нефальсифицируемости»: подставить в определение можно
любую зависимость, включая квадратичную и экспоненциальную, — поэтому
«линейность» ничего не исключает. -/
theorem cap_split_free_fun (Bfun Cfun : ℝ → ℝ) (CAP : ℝ) (hCAP : CAP ≠ 0) :
    ∃ beta gamma : ℝ, Bfun CAP = CAP * beta ∧ Cfun CAP = CAP * gamma :=
  cap_split_free (Bfun CAP) (Cfun CAP) CAP hCAP

/-- Содержательное (опровержимое) прочтение «C ∝ CAP»: склон gamma = C/CAP
не зависит от горизонта. -/
def CapLinear (Cfun : ℝ → ℝ) : Prop := ∃ gamma : ℝ, ∀ CAP : ℝ, Cfun CAP = CAP * gamma

/-- Критерий: при C(0) = 0 линейность по CAP равносильна постоянству отношения
C/CAP между горизонтами (перекрёстная форма без деления:
C(CAP₁)*CAP₂ = C(CAP₂)*CAP₁). Именно это, а не «линейность», измеряет D-Q7m
(C800/2 против C400, `CapScale.c_half`) — и именно этого нет среди определений:
ни TailLaw, ни CapScale не утверждают, что gamma одинаков на разных CAP. -/
theorem capLinear_iff_cross (Cfun : ℝ → ℝ) (h0 : Cfun 0 = 0) :
    CapLinear Cfun ↔
      ∀ CAP₁ CAP₂ : ℝ, CAP₁ ≠ 0 → CAP₂ ≠ 0 →
        Cfun CAP₁ * CAP₂ = Cfun CAP₂ * CAP₁ := by
  constructor
  · rintro ⟨gamma, hg⟩ CAP₁ CAP₂ _ _ 
    rw [hg CAP₁, hg CAP₂]
    ring
  · intro h
    refine ⟨Cfun 1, fun CAP => ?_⟩
    by_cases hCAP : CAP = 0
    · rw [hCAP, h0, zero_mul]
    · have h1 : Cfun 1 * CAP = Cfun CAP := by
        simpa using h 1 CAP one_ne_zero hCAP
      calc Cfun CAP = Cfun 1 * CAP := h1.symm
        _ = CAP * Cfun 1 := mul_comm _ _

/-! ## 3. Две разные B: дрейфовая база и коэффициент хвоста -/

/-- База дрейфа `ShockShape.baseB gb = 0.98 + gb` и коэффициент хвоста при
фиксированном горизонте — РАЗНЫЕ величины: при gb = 0.4 база дрейфа равна 1.38,
а B хвоста на CAP = 400 (замороженный фит D-Q7m, beta = 0.015302155) равна
6.120862. Ни одно из определений их не отождествляет, поэтому формулировка
«линейность при дрейфовой нормировке B = 0.98 + gb» о CAP не говорит ничего. -/
theorem driftBase_ne_capB : baseB 0.4 < 400 * (0.015302155 : ℝ) := by
  unfold baseB
  norm_num

/-- Цена подмены базы: инвариант D-Q7l «C*B² ≈ 430» посчитан с ДРЕЙФОВОЙ базой
B = 1.38 (TailLaw.cb2_gb04). Если подставить ту же B, что даёт C = 225.925592
как CAP*gamma на CAP = 400 (B = 6.120862), инвариант ломается: C*B² ≈ 8462.
Значит «C ∝ 1/B²» (D-Q7l) и «C ∝ CAP» (D-Q7m) — утверждения о РАЗНЫХ B, и
переносить инвариант с одного горизонта на другой нельзя (ср. `cb2_cap_cube`). -/
theorem cb2_tailbase_breaks :
    (8464 : ℝ) < 225.925592 * (6.120862 : ℝ) ^ 2
      ∧ 225.925592 * (6.120862 : ℝ) ^ 2 < (8465 : ℝ) := by
  constructor <;> norm_num

/-! ## 4. Чего не хватает, чтобы «C ∝ CAP» стало теоремой -/

/-- Арифметическое ядро недостающего определения: если суммарный лог-показатель
за горизонт из n шагов есть СУММА n одинаковых пер-шаговых шагов `hd beta gamma p`
(однородность шага по горизонту — предположение DP-машины, в репозитории не
определено), то суммарный показатель равен n*hd, то есть коэффициенты закона
линейны по числу шагов. Сама однородность — постулат: без неё линейность не
выводится (`cap_split_free`). -/
theorem horizon_sum_scales (n : ℕ) (beta gamma p : ℝ) :
    ∑ _i ∈ Finset.range n, hd beta gamma p = (n : ℝ) * hd beta gamma p := by
  rw [Finset.sum_const, Finset.card_range, nsmul_eq_mul]

#print axioms horSurv_eq_quadSurv
#print axioms kappa_cap_scale
#print axioms cb2_cap_cube
#print axioms cap_split_free
#print axioms cap_split_free_fun
#print axioms capLinear_iff_cross
#print axioms driftBase_ne_capB
#print axioms cb2_tailbase_breaks
#print axioms horizon_sum_scales
end Medium
