import Mathlib

/-!
# Потолок каскада: R₀ ≤ k−1 и depth ≤ k при ЛЮБОМ распределении шаблона

Формальная сторона теоремы T1 из `NEW-THEOREMS-2026-12-21.md`; числа сверены с
`MATH-VERIFICATION-2026-12-21.md` и инструментом `checks/cascade_ceiling.py`.

Модель: основателей `n0` (поколение 0, не умирают), событий роста `k = cap − n0`.
След `trace` — список поколений выбранных шаблонов (по одному на событие, 0-based);
рождённый на событии с шаблоном `t` имеет поколение `t + 1`. Present перед событием:
основатели плюс уже рождённые. Валидность: выбранный шаблон обязан существовать.

Доказано ровно это и ничего больше:
* `valid_nil_tpl_eq_zero` — на первом событии present только основатели, поэтому
  шаблон обязан быть основателем (при `n0 > 0`);
* `tpl_le_born_length` — из валидности шаблон не моложе числа прошлых событий;
* `born_le_length` — всякое рождённое поколение ≤ числа событий (depth ≤ k);
* `gen2_le_k_sub_one` — рождённых поколения 2 не больше `k − 1`;
* `gen1_pos` — рождённых поколения 1 хотя бы один (непустой валидный след, `n0 > 0`);
* `r0_le_k_sub_one` — при `gen1 ≥ 1`: `R₀ = gen2/gen1 ≤ k−1` (в ℚ);
* `k2_r0_le_one` — при `k = 2`: `R₀ ≤ 1` при ЛЮБОМ смещении шаблона;
* `nonvacuity_k3` — след `[0,1,1]` при `n0 = 5`: `gen1 = 1`, `gen2 = 2`, `R₀ = 2 = k−1`.

Чего здесь НЕТ: отождествления ℚ с f64 Rust; утверждений о дискретном шаге ниже
порога; проверки операторов G3/G4 de novo (теорема предполагает duplication-рост).
-/

namespace Medium.Cascade

/-- Сколько entries списка равны `g`. -/
def countGen (g : ℕ) : List ℕ → ℕ
  | [] => 0
  | b :: bs => (if b = g then 1 else 0) + countGen g bs

/-- Present-процессы поколения `g` перед событием: `n0` основателей (поколение 0)
плюс уже рождённые поколения `g` (список `born` — поколения рождённых). -/
def presentCount (n0 : ℕ) (born : List ℕ) (g : ℕ) : ℕ :=
  (if g = 0 then n0 else 0) + countGen g born

/-- След валиден, если на каждом событии выбранный шаблон реально present.
`born` — поколения уже рождённых (в порядке событий). -/
def ValidTrace (n0 : ℕ) : List ℕ → List ℕ → Prop
  | _, [] => True
  | born, t :: ts => presentCount n0 born t > 0 ∧ ValidTrace n0 (born ++ [t + 1]) ts

lemma countGen_pos_iff {g : ℕ} {born : List ℕ} :
    countGen g born > 0 ↔ ∃ b ∈ born, b = g := by
  induction born with
  | nil => simp [countGen]
  | cons b bs ih =>
      constructor
      · intro hpos
        simp only [countGen] at hpos
        by_cases h : b = g
        · exact ⟨b, by simp, h⟩
        · simp [h] at hpos
          obtain ⟨a, ha, haeq⟩ := ih.mp hpos
          exact ⟨a, by simp [ha], haeq⟩
      · rintro ⟨a, ha, haeq⟩
        simp only [List.mem_cons] at ha
        rcases ha with (rfl | ha)
        · simp [countGen, haeq]
        · have hcs : countGen g bs > 0 := ih.mpr ⟨a, ha, haeq⟩
          simp only [countGen]
          omega

/-- Грубая граница: countGen не превосходит длины списка. -/
lemma countGen_le_length (g : ℕ) (l : List ℕ) : countGen g l ≤ l.length := by
  induction l with
  | nil => simp [countGen]
  | cons b bs ih =>
      simp only [countGen, List.length_cons]
      split <;> omega

/-- На первом событии present только основатели: при `n0 > 0` шаблон обязан быть
основателем (поколение 0). -/
lemma valid_nil_tpl_eq_zero {n0 t : ℕ} {ts : List ℕ} (hn0 : n0 > 0)
    (h : ValidTrace n0 [] (t :: ts)) : t = 0 := by
  rcases h with ⟨hpres, _⟩
  unfold presentCount at hpres
  by_cases ht : t = 0
  · exact ht
  · simp [ht, countGen] at hpres

/-- Из валидности выбранный шаблон не моложе числа прошлых событий. -/
lemma tpl_le_born_length {n0 t : ℕ} {born : List ℕ} (hpres : presentCount n0 born t > 0)
    (hb : ∀ b ∈ born, b ≤ born.length) : t ≤ born.length := by
  by_cases ht : t = 0
  · subst t; exact Nat.zero_le _
  · have hc : countGen t born > 0 := by
      unfold presentCount at hpres
      simp [ht] at hpres
      omega
    obtain ⟨b, hbmem, hbeq⟩ := countGen_pos_iff.mp hc
    have hle := hb b hbmem
    omega

/-- Всякое рождённое поколение не превосходит общего числа событий
(инвариант по рождённым + индукция по следу). -/
lemma born_le_length {n0 : ℕ} : ∀ (trace born : List ℕ),
    ValidTrace n0 born trace → (∀ b ∈ born, b ≤ born.length) →
    ∀ b ∈ (born ++ trace.map (· + 1)), b ≤ (born ++ trace.map (· + 1)).length
  | [], born, _, hb => by
      simpa using hb
  | t :: ts, born, h, hb => by
      rcases h with ⟨hpres, hvalid⟩
      have ht : t ≤ born.length := tpl_le_born_length hpres hb
      have hb' : ∀ b ∈ born ++ [t + 1], b ≤ (born ++ [t + 1]).length := by
        intro b hbmem
        rcases List.mem_append.mp hbmem with (hbmem | hbmem)
        · have hle := hb b hbmem
          have hlen : born.length ≤ (born ++ [t + 1]).length := by simp
          exact le_trans hle hlen
        · have heq : b = t + 1 := List.mem_singleton.mp hbmem
          subst heq
          simp only [List.length_append, List.length_singleton]
          omega
      have hrec := born_le_length ts (born ++ [t + 1]) hvalid hb'
      have heq : (born ++ [t + 1]) ++ ts.map (· + 1) = born ++ (t :: ts).map (· + 1) := by
        simp [List.map_cons, List.append_assoc]
      rw [heq] at hrec
      exact hrec

/-- Рождённых поколения 2 не больше `k − 1`: событие 0 копирует основателя
(рождает поколение 1), поэтому в счёт gen2 оно не входит. -/
lemma gen2_le_k_sub_one {n0 : ℕ} (hn0 : n0 > 0) {trace : List ℕ}
    (h : ValidTrace n0 [] trace) (hne : trace ≠ []) :
    countGen 2 (trace.map (· + 1)) + 1 ≤ trace.length := by
  obtain ⟨t, ts, hrefl⟩ := List.exists_cons_of_ne_nil hne
  subst trace
  have ht0 : t = 0 := valid_nil_tpl_eq_zero hn0 h
  subst t
  have hcount : countGen 2 (ts.map (· + 1)) ≤ ts.length := by
    calc
      countGen 2 (ts.map (· + 1)) ≤ (ts.map (· + 1)).length := countGen_le_length _ _
      _ = ts.length := by simp
  simp [List.map_cons, countGen]
  omega

/-- Рождённых поколения 1 хотя бы один: событие 0 рождает поколение 1. -/
lemma gen1_pos {n0 : ℕ} (hn0 : n0 > 0) {trace : List ℕ}
    (h : ValidTrace n0 [] trace) (hne : trace ≠ []) :
    countGen 1 (trace.map (· + 1)) ≥ 1 := by
  obtain ⟨t, ts, hrefl⟩ := List.exists_cons_of_ne_nil hne
  subst trace
  have ht0 : t = 0 := valid_nil_tpl_eq_zero hn0 h
  subst t
  simp [List.map_cons, countGen]

/-- Потолок: при `gen1 ≥ 1` отношение `R₀ = gen2/gen1 ≤ k − 1` (в ℚ),
где `k = trace.length`. -/
theorem r0_le_k_sub_one {n0 : ℕ} (hn0 : n0 > 0) {trace : List ℕ}
    (h : ValidTrace n0 [] trace) (hne : trace ≠ []) :
    (countGen 2 (trace.map (· + 1)) : ℚ) / (countGen 1 (trace.map (· + 1)) : ℚ)
      ≤ ((trace.length - 1 : ℕ) : ℚ) := by
  have hg2 := gen2_le_k_sub_one hn0 h hne
  have hg1 := gen1_pos hn0 h hne
  have hpos : (0 : ℚ) < (countGen 1 (trace.map (· + 1)) : ℚ) := by
    have : countGen 1 (trace.map (· + 1)) ≠ 0 := by omega
    exact_mod_cast (Nat.pos_of_ne_zero this)
  rw [div_le_iff₀ hpos]
  have hgen2le : countGen 2 (trace.map (· + 1)) ≤ trace.length - 1 := by omega
  by_cases hk : trace.length - 1 = 0
  · have hz : countGen 2 (trace.map (· + 1)) = 0 := by omega
    simp [hz, hk]
  · have hmul : trace.length - 1 ≤ (trace.length - 1) * countGen 1 (trace.map (· + 1)) := by
      have := Nat.mul_le_mul_left (trace.length - 1) hg1
      simpa using this
    have hnat : countGen 2 (trace.map (· + 1)) ≤
        (trace.length - 1) * countGen 1 (trace.map (· + 1)) :=
      le_trans hgen2le hmul
    exact_mod_cast hnat

/-- При `k = 2` (валидный след длины 2): `R₀ ≤ 1` при ЛЮБОМ шаблоне. -/
theorem k2_r0_le_one {n0 : ℕ} (hn0 : n0 > 0) {trace : List ℕ}
    (h : ValidTrace n0 [] trace) (hk : trace.length = 2) :
    (countGen 2 (trace.map (· + 1)) : ℚ) / (countGen 1 (trace.map (· + 1)) : ℚ) ≤ 1 := by
  have hne : trace ≠ [] := by
    intro hnil
    subst trace
    simp at hk
  have h := r0_le_k_sub_one hn0 h hne
  have hk' : (trace.length - 1 : ℕ) = 1 := by omega
  simpa [hk'] using h

/-- Невакуумность: след `[0,1,1]` при `n0 = 5` валиден и даёт
`gen1 = 1`, `gen2 = 2`, то есть `R₀ = 2 = k − 1` при `k = 3`. -/
theorem nonvacuity_k3 : ValidTrace 5 [] [0, 1, 1] ∧
    countGen 1 ([0, 1, 1].map (· + 1)) = 1 ∧
    countGen 2 ([0, 1, 1].map (· + 1)) = 2 := by
  constructor
  · simp [ValidTrace, presentCount, countGen]
  constructor
  · simp [countGen, List.map_cons]
  · simp [countGen, List.map_cons]

end Medium.Cascade
