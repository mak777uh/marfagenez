import Mathlib

set_option autoImplicit false

/-!
# Reproduction: цена наследования и поглощающая пустая машинерия

Цикл 1351, ход `Q-63` (уровень `L2`). Движок: `core/src/genome.rs` (описание как наследуемый
объект) и `core/tests/reproduction.rs` (плечи `P1`…`P8`), находка `docs/FINDING-2164.md`.

Здесь доказано ровно три вещи, и каждая — про **цену** и **порог**, а не про жизнь:

* `copy_cost_mono` — цена копирования растёт с длиной описания, а `copy_cost_pos` говорит, что при
  положительной цене за символ копирование не бесплатно. Длина описания `L = 6·n_procs + 2·n_edges`
  — это то, за что платят вещество и энергию;
* `intact_decays` (вместе с `intact_shorter_lives_longer`) — доля неповреждённых описаний без ремонта
  `q^(L·g)` не растёт ни с числом поколений, ни с длиной: описание без ремонта портится, и это
  арифметика, а не наблюдение;
* `no_seed_is_absorbing` — при нулевой машинерии и непустых зависимостях у каждого процесса
  каталитический множитель равен нулю у всех: пустое состояние **поглощающее**, и сборка с нуля
  невозможна. `seed_runs_from_zero` — обратная сторона: процесс без зависимостей имеет множитель
  единица, то есть только он и может начать.

Чего эти теоремы НЕ говорят: что мир жив, что потомок соберётся, что линия не вымрет и что цена
копирования кем-то оплачена. Сборку и жизнь измеряет прогон, а не Lean; здесь — только арифметика
цены и структура поглощающего состояния.
-/

open scoped BigOperators

namespace Reproduction

/-- Длина описания в символах: шесть символов на процесс (пять полей плюс бит присутствия)
и два на ребро «кто производит основу». -/
def lenSymbols (nProcs nEdges : ℕ) : ℕ := 6 * nProcs + 2 * nEdges

/-- Цена копирования: `perSymbol` вещества (или энергии) за символ описания. -/
def copyCost (nProcs nEdges : ℕ) (perSymbol : ℝ) : ℝ := (lenSymbols nProcs nEdges : ℝ) * perSymbol

/-- Длина описания растёт с числом процессов и рёбер. -/
theorem len_symbols_mono {n₁ n₂ e₁ e₂ : ℕ} (h1 : n₁ ≤ n₂) (h2 : e₁ ≤ e₂) :
    lenSymbols n₁ e₁ ≤ lenSymbols n₂ e₂ := by
  unfold lenSymbols
  omega

/-- Цена копирования монотонна по длине описания: больше процессов и рёбер — дороже. -/
theorem copy_cost_mono {n₁ n₂ e₁ e₂ : ℕ} (h1 : n₁ ≤ n₂) (h2 : e₁ ≤ e₂) {c : ℝ} (hc : 0 ≤ c) :
    copyCost n₁ e₁ c ≤ copyCost n₂ e₂ c := by
  unfold copyCost
  have h := len_symbols_mono h1 h2
  have hcast : ((lenSymbols n₁ e₁ : ℕ) : ℝ) ≤ ((lenSymbols n₂ e₂ : ℕ) : ℝ) := by
    exact_mod_cast h
  exact mul_le_mul_of_nonneg_right hcast hc

/-- При положительной цене за символ копирование не бесплатно. -/
theorem copy_cost_pos {nProcs nEdges : ℕ} (h : 0 < lenSymbols nProcs nEdges) {c : ℝ} (hc : 0 < c) :
    0 < copyCost nProcs nEdges c := by
  unfold copyCost
  have hcast : (0 : ℝ) < ((lenSymbols nProcs nEdges : ℕ) : ℝ) := by exact_mod_cast h
  exact mul_pos hcast hc

/-- Пустое описание не стоит ничего: у него нет ни одного символа. -/
theorem copy_cost_of_empty {c : ℝ} : copyCost 0 0 c = 0 := by
  unfold copyCost lenSymbols
  norm_num

/-- Доля неповреждённых описаний после `g` поколений копирования с долей ошибки `μ`: `q ^ (L·g)`,
где `q = 1 − μ` — доля уцелевших символов. -/
def intact (q : ℝ) (L g : ℕ) : ℝ := q ^ (L * g)

/-- Нулевое поколение не повреждено ни одним копированием. -/
theorem intact_zero (q : ℝ) (L : ℕ) : intact q L 0 = 1 := by
  unfold intact
  simp

/-- Шаг поколения: ещё одно копирование умножает долю на `q^L`. -/
theorem intact_succ {q : ℝ} {L g : ℕ} : intact q L (g + 1) = intact q L g * q ^ L := by
  unfold intact
  rw [Nat.mul_succ, pow_add]

/-- Без ремонта описания доля неповреждённых не растёт с числом поколений. -/
theorem intact_decays {q : ℝ} (h0 : 0 ≤ q) (h1 : q ≤ 1) {L : ℕ} :
    ∀ g : ℕ, intact q L (g + 1) ≤ intact q L g := by
  intro g
  rw [intact_succ]
  have hq : q ^ L ≤ 1 := pow_le_one₀ h0 h1
  have hg : 0 ≤ intact q L g := by
    unfold intact
    positivity
  nlinarith

/-- Короткое описание без ремонта живёт дольше длинного: `q^(L+1) ≤ q^L` при `0 ≤ q ≤ 1`. -/
theorem intact_shorter_lives_longer {q : ℝ} (h0 : 0 ≤ q) (h1 : q ≤ 1) {L : ℕ} :
    q ^ (L + 1) ≤ q ^ L :=
  pow_le_pow_of_le_one h0 h1 (Nat.le_succ L)

/-- Процесс с непустыми зависимостями при нулевой функции ограничений не делает ни одного оборота:
его каталитический множитель — произведение нулей. -/
theorem needs_nonempty_zero_velocity {κ : Type*} [DecidableEq κ] (needs : Finset κ) (c : κ → ℝ)
    (hne : needs.Nonempty) (hzero : ∀ j ∈ needs, c j = 0) :
    (∏ j ∈ needs, c j) = 0 := by
  obtain ⟨a, ha⟩ := hne
  exact Finset.prod_eq_zero ha (hzero a ha)

/-- Процесс без зависимостей имеет множитель единица — он и только он заводит сборку с пустой
машинерии. -/
theorem seed_runs_from_zero {κ : Type*} [DecidableEq κ] (c : κ → ℝ) :
    (∏ _j ∈ (∅ : Finset κ), c _j) = 1 :=
  Finset.prod_empty

/-- **Поглощающее состояние.** Если каждый процесс чего-то требует, а машинерия пуста, то сборка
не начинается ни с какого процесса: все множители нулевые, и пустое состояние остаётся пустым. -/
theorem no_seed_is_absorbing {ι κ : Type*} [DecidableEq κ] (needs : ι → Finset κ) (c : κ → ℝ)
    (hne : ∀ i, (needs i).Nonempty) (hzero : ∀ j, c j = 0) :
    ∀ i, (∏ j ∈ needs i, c j) = 0 := by
  intro i
  exact needs_nonempty_zero_velocity (needs i) c (hne i) (fun j _ => hzero j)

end Reproduction
