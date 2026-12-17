import Mathlib

set_option autoImplicit false

/-!
# SharedPool: один пул — одна цена (дележ субстрата, энергии и ёмкости в одном шаге)

Движок `core/src/constraint_dynamics.rs` (цикл 1347, `Q-62`, `FINDING-2161`) получил режим
`Rationing::Shared`. Прежний режим (`Greedy`) считал скорости всех процессов по одному снимку
состояния и позволял каждому взять полный оборот: недостача срезалась `max(0.0)`, а выходы
начислялись по полной, поэтому **конкуренция рождала вещество** (замер: `19.0` лишних единиц
за `20` шагов при притоке `1.0` в шаг).

Дележ в `Shared` нормирует спрос процессов **одним для ресурса** множителем:

    λ_m = min (1, x_m / Σ_i q_{i,m}·d_i)                       вещество m
    λ_E = min (1, max (0, E + E_in − maint) / Σ_i e_i·d_i)      энергия
    λ_cap(j) = min (1, (cap_j − cᵐ_j) / Σ_i B[j,i]·d_i)         ёмкость основы j
    v_i = d_i · min (λ_m для входов i, λ_E, λ_cap(j) для основ, которые i делает)

Здесь доказано то, чем этот режим отличается от прежнего:

* `pool_not_exceeded` — запас ресурса не превышается: `λ·D ≤ A` (неравенство, а не надежда);
* `rate_le_demand` — процесс не получает больше, чем просил (`λ·d ≤ d`);
* `sum_pool_not_exceeded` — сумма по всем процессам тоже не превышает запас: конкуренция
  считается вместе, а не по одному;
* `share_complete` — если запас меньше спроса, он расходуется **весь** (`λ·D = A`): дележ не
  теряет ресурс в недодаче;
* `sum_order_free` — итог не зависит от порядка процессов в описании; порядок не был причиной
  дефекта, причиной был снимок скоростей (это измерено в `core/tests/shared_pool.rs`);
* `lam_zero`, `lam_one_of_abundant`, `lam_mono_pool`, `lam_nonneg`, `lam_le_one` — поведение
  множителя на границах и монотонность по запасу.

Чего эти теоремы НЕ говорят: они не утверждают, что мир жив, что организация самоподдерживается
или что учёт массы сходится. Сходимость книги — отдельное утверждение: она верна **ровно**
настолько, насколько малы поимённые дефекты процессов (`World::mass_defect`), и именно так её
надо читать. Дележ честен всегда, замкнутость книги — свойство сети, а не дележа.
-/

namespace SharedPool

/-- Множитель дележа: `λ = min 1 (A/D)`. `A` — запас ресурса, `D` — суммарный спрос. -/
noncomputable def lam (A D : ℝ) : ℝ := min 1 (A / D)

/-- Скорость процесса: спрос `d`, урезанный общим множителем ресурса. -/
noncomputable def rate (A D d : ℝ) : ℝ := lam A D * d

theorem lam_le_one (A D : ℝ) : lam A D ≤ 1 :=
  min_le_left _ _

theorem lam_nonneg {A D : ℝ} (hA : 0 ≤ A) (hD : 0 < D) : 0 ≤ lam A D := by
  unfold lam
  exact le_min zero_le_one (div_nonneg hA hD.le)

/-- Пустой запас — пустая скорость: вещество не берётся из ничего. -/
theorem lam_zero (D : ℝ) : lam 0 D = 0 := by
  unfold lam
  rw [min_eq_right (by simp), zero_div]

/-- Запас не меньше спроса — просят полный оборот. -/
theorem lam_one_of_abundant {A D : ℝ} (hD : 0 < D) (h : D ≤ A) : lam A D = 1 := by
  unfold lam
  rw [min_eq_left ((one_le_div hD).mpr h)]

/-- **Запас не превышается**: `λ·D ≤ A`. Это и есть разница с прежним режимом, где тот же снимок
давал `D > A`, а недостачу срезал `max(0.0)`, оставляя выходы полными. -/
theorem pool_not_exceeded {A D : ℝ} (hD : 0 < D) : lam A D * D ≤ A := by
  unfold lam
  by_cases h : A / D ≤ 1
  · rw [min_eq_right h]
    have hz : D ≠ 0 := hD.ne'
    field_simp
    exact le_refl A
  · have h2 : 1 < A / D := lt_of_not_ge h
    rw [min_eq_left h2.le, one_mul]
    exact le_of_lt ((one_lt_div hD).mp h2)

/-- Процесс не получает больше, чем просил. -/
theorem rate_le_demand {A D d : ℝ} (hd : 0 ≤ d) : rate A D d ≤ d := by
  unfold rate
  exact mul_le_of_le_one_left hd (lam_le_one A D)

/-- **Дележ не теряет ресурс**: если спрос не меньше запаса, запас расходуется весь. -/
theorem share_complete {A D : ℝ} (hD : 0 < D) (h : A ≤ D) : lam A D * D = A := by
  have hdiv : A / D ≤ 1 := (div_le_one hD).mpr h
  unfold lam
  rw [min_eq_right hdiv]
  have hz : D ≠ 0 := hD.ne'
  field_simp

/-- **Конкуренция считается вместе**: сумма по всем процессам не превышает запас, каким бы ни был
спрос каждого. Это уже не «по одному процессу», а весь шаг. -/
theorem sum_pool_not_exceeded {ι : Type*} [Fintype ι]
    (q d : ι → ℝ) (A : ℝ) (hD : 0 < ∑ i, q i * d i) :
    ∑ i, q i * (lam A (∑ j, q j * d j) * d i) ≤ A := by
  have hstep : ∀ i, q i * (lam A (∑ j, q j * d j) * d i)
      = lam A (∑ j, q j * d j) * (q i * d i) := by
    intro i
    ring
  calc ∑ i, q i * (lam A (∑ j, q j * d j) * d i)
      = ∑ i, lam A (∑ j, q j * d j) * (q i * d i) := by
        exact Finset.sum_congr rfl (fun i _ => hstep i)
    _ = lam A (∑ j, q j * d j) * ∑ i, q i * d i := by
        rw [Finset.mul_sum]
    _ ≤ A := pool_not_exceeded hD

/-- **Порядок процессов не решает**: перестановка описания не меняет ни одного слагаемого суммы,
то есть ни одной скорости. Аудит назвал порядок механизмом дефекта; теорема говорит, что порядок
здесь ни при чём, и замер `core/tests/shared_pool.rs` это подтверждает. -/
theorem sum_order_free {ι : Type*} [Fintype ι] (f : ι → ℝ) (σ : Equiv.Perm ι) :
    ∑ i, f (σ i) = ∑ i, f i :=
  Equiv.sum_comp σ f

/-- Больше запас — не меньше доля: множитель монотонен по запасу. -/
theorem lam_mono_pool {A₁ A₂ D : ℝ} (hD : 0 < D) (h : A₁ ≤ A₂) : lam A₁ D ≤ lam A₂ D := by
  unfold lam
  exact min_le_min le_rfl (div_le_div_of_nonneg_right h hD.le)

/-- Книга массы сходится **ровно** на дефект процессов: прирост массы за шаг равен притоку минус
сумма `дефект·v`, где дефект процесса — `вход − выход − потери − произведённая основа`. -/
theorem mass_identity (inflow defect v Δ : ℝ) (h : Δ = inflow - defect * v) :
    Δ + defect * v = inflow := by
  linarith

end SharedPool
