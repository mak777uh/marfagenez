import Mathlib

set_option autoImplicit false

/-!
# ClosureFixedPoint: замыкание как неподвижная точка — выведено из шага CCN

Внешний разбор 16.12 предложил (M2) превратить `closure` из числового класса в
формальный. Здесь доказывается ровно та часть, которая следует из кода
`core/src/constraint_dynamics.rs` шагом алгебры, а не из прогона:

    cᵐ(t+1) = cᵐ + P·(1 − cᵐ/K) − δ·cᵐ,      P = Σ_j B[j,i]·v_i     (производство основы)

* неподвижная точка шага `cᵐ* = P·K/(δ·K + P)` (`step_fixed`), и она единственна
  (`step_unique`) — «ёмкостный» стационар не подбирается;
* функциональность `cᶠ = clamp((cᵐ − θ)/(1 − θ), 0, 1)` жива (`cᶠ ≥ θ`) тогда и
  только тогда, когда `cᵐ ≥ θ·(2 − θ)` (`functional_alive_iff`): при `θ = 1/2`
  это `0.75`, то есть множитель в пороге `FINDING-2135` — не совпадение, а вывод;
* порог по производству `P ≥ a·δ·K/(K − a)` при `a = θ·(2 − θ)` (`production_threshold`)
  и его частный случай `θ = 1/2` (`threshold_at_half`) — ровно предсказание
  `P ≥ 0.75·δ·K/(K − 0.75)`, проверенное в `CCN-004` в трёх точках;
* не-насыщенность: при `K ≤ 1` стационар строго ниже `1` (`cstar_lt_one_of_cap_le_one`),
  значит ребро петли видно; при `d = 0` стационар садится на ёмкость
  (`cstar_eq_cap_of_no_decay`) — это и есть «живой труп» нулевого распада.

## Что это даёт и чего не даёт

Даёт: стационар и порог жизни — теоремы о **шаге отображения**, а значит `closure`
перестаёт зависеть от того, дожил ли прогон до рабочей точки.

Не даёт (граница применимости):
* ничего о транзиенте: время выхода на `cᵐ*` и отклик на шок — отдельный модуль,
  здесь только неподвижная точка;
* `P` взято постоянным: связь «производство зависит от `cᵐ`» (петля) в порог не входит,
  поэтому теорема говорит о **замыкании на уровне основы**, а не о самоподдержании сети;
* сохранение массы при `вход × (1 − cᵐ/K)` не доказано: это отдельный вопрос (`Q-43`);
* `δ = 0` и бесконечная ёмкость — вырожденные случаи, названы отдельными леммами.
-/

namespace Medium

/-- Неподвижная точка ёмкостного шага: `cᵐ* = P·K/(δ·K + P)`. -/
noncomputable def cstar (P d K : ℝ) : ℝ := P * K / (d * K + P)

/-- Функциональное состояние ограничения: `cᶠ = clamp((cᵐ − θ)/(1 − θ), 0, 1)`. -/
noncomputable def cfun (th x : ℝ) : ℝ := max 0 (min 1 ((x - th) / (1 - th)))

/-- **Неподвижная точка шага.** `cᵐ* + P·(1 − cᵐ*/K) − δ·cᵐ* = cᵐ*`. -/
theorem step_fixed {P d K : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 ≤ d) :
    cstar P d K + P * (1 - cstar P d K / K) - d * cstar P d K = cstar P d K := by
  have hdK : 0 ≤ d * K := mul_nonneg hd (le_of_lt hK)
  have hden : d * K + P ≠ 0 := by
    have : 0 < d * K + P := by linarith
    exact ne_of_gt this
  have hKne : K ≠ 0 := ne_of_gt hK
  unfold cstar
  field_simp
  ring

/-- **Единственность.** Другой неподвижной точки у шага нет. -/
theorem step_unique {P d K c : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 ≤ d)
    (h : c + P * (1 - c / K) - d * c = c) : c = cstar P d K := by
  have hdK : 0 ≤ d * K := mul_nonneg hd (le_of_lt hK)
  have hden : d * K + P ≠ 0 := by
    have : 0 < d * K + P := by linarith
    exact ne_of_gt this
  have hKne : K ≠ 0 := ne_of_gt hK
  have h1 : P * (1 - c / K) = d * c := by linarith
  unfold cstar
  field_simp at h1 ⊢
  nlinarith [h1]

/-- **Функциональность жива тогда и только тогда, когда основа выше `θ·(2−θ)`.**
При `θ = 1/2` это `cᵐ ≥ 0.75` — множитель порога `FINDING-2135`. -/
theorem functional_alive_iff {th x : ℝ} (hth0 : 0 ≤ th) (hth1 : th < 1)
    (hx : th ≤ x) : th ≤ cfun th x ↔ th * (2 - th) ≤ x := by
  have hpos : 0 < 1 - th := by linarith
  constructor
  · intro h
    rcases le_total 0 (min 1 ((x - th) / (1 - th))) with h0 | h0
    · have hdiv : th ≤ (x - th) / (1 - th) := by
        rw [cfun, max_eq_right h0] at h
        exact le_trans h (min_le_right _ _)
      rw [le_div_iff₀ hpos] at hdiv
      nlinarith [hdiv]
    · have hzero : th = 0 := by
        rw [cfun, max_eq_left h0] at h
        linarith
      subst hzero
      linarith
  · intro h
    have hdiv : th ≤ (x - th) / (1 - th) := by
      rw [le_div_iff₀ hpos]
      nlinarith [h]
    have hmin : th ≤ min 1 ((x - th) / (1 - th)) := le_min (le_of_lt hth1) hdiv
    unfold cfun
    exact le_trans hmin (le_max_right 0 _)

/-- **Стационар против порога.** `a ≤ cᵐ*` равносильно `a·(δ·K + P) ≤ P·K`. -/
theorem cstar_ge_iff {P d K a : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 ≤ d) :
    a ≤ cstar P d K ↔ a * (d * K + P) ≤ P * K := by
  have hdK : 0 ≤ d * K := mul_nonneg hd (le_of_lt hK)
  have hden : 0 < d * K + P := by linarith
  unfold cstar
  rw [le_div_iff₀ hden]

/-- **Порог по производству — выведенное число, а не подбор.**
`a ≤ cᵐ*` при `0 < a < K` равносильно `P ≥ a·δ·K/(K − a)`. -/
theorem production_threshold {P d K a : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 ≤ d)
    (ha : 0 < a) (haK : a < K) :
    a ≤ cstar P d K ↔ a * d * K / (K - a) ≤ P := by
  rw [cstar_ge_iff (a := a) hP hK hd]
  have hKa : 0 < K - a := by linarith
  constructor
  · intro h
    rw [div_le_iff₀ hKa]
    nlinarith [h]
  · intro h
    have h' : a * d * K ≤ P * (K - a) := by
      rw [div_le_iff₀ hKa] at h
      linarith
    nlinarith [h']

/-- **Порог при `θ = 1/2`.** `a = θ·(2−θ) = 3/4`, значит
`P ≥ (3/4)·δ·K/(K − 3/4)` — ровно предсказание `CCN-004`. -/
theorem threshold_at_half {P d K : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 ≤ d)
    (hK2 : 3 / 4 < K) :
    3 / 4 ≤ cstar P d K ↔ 3 / 4 * d * K / (K - 3 / 4) ≤ P :=
  production_threshold (a := 3 / 4) hP hK hd (by norm_num) hK2

/-- **Не-насыщенность.** При конечной ёмкости и распаде стационар строго ниже ёмкости,
значит `cᶠ < 1` и ребро петли видно. -/
theorem cstar_lt_cap {P d K : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 < d) :
    cstar P d K < K := by
  have hdK : 0 < d * K := mul_pos hd hK
  have hden : 0 < d * K + P := by linarith
  unfold cstar
  rw [div_lt_iff₀ hden]
  nlinarith [hdK, hP]

/-- **Достаточное условие видимости:** `K ≤ 1` и распад дают `cᵐ* < 1`. -/
theorem cstar_lt_one_of_cap_le_one {P d K : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 < d)
    (hK1 : K ≤ 1) : cstar P d K < 1 :=
  lt_of_lt_of_le (cstar_lt_cap hP hK hd) hK1

/-- **Без распада стационар садится на ёмкость** — функциональность насыщена, петля не видна. -/
theorem cstar_eq_cap_of_no_decay {P K : ℝ} (hP : 0 < P) (hK : 0 < K) :
    cstar P 0 K = K := by
  have hPne : P ≠ 0 := ne_of_gt hP
  unfold cstar
  field_simp
  ring

/-- Шаг основы ограничения: `c' = c + P·(1 − c/K) − δ·c`. -/
noncomputable def cstep (P d K c : ℝ) : ℝ := c + P * (1 - c / K) - d * c

/-- **Точное условие не-насыщенности:** `cᵐ* < 1 ⟺ P·(K − 1) < δ·K`.
`K ≤ 1` достаточно, но не необходимо. -/
theorem nonsaturation_iff {P d K : ℝ} (hP : 0 < P) (hK : 0 < K) (hd : 0 < d) :
    cstar P d K < 1 ↔ P * (K - 1) < d * K := by
  have hdK : 0 < d * K := mul_pos hd hK
  have hden : 0 < d * K + P := by linarith
  unfold cstar
  rw [div_lt_iff₀ hden]
  constructor <;> intro h <;> nlinarith

/-- **Стационар растёт с производством** — монотонность по `P`. -/
theorem cstar_mono_production {P₁ P₂ d K : ℝ} (hP : 0 < P₁) (hd : 0 < d) (hK : 0 < K)
    (h : P₁ < P₂) : cstar P₁ d K < cstar P₂ d K := by
  have hdK : 0 < d * K := mul_pos hd hK
  have h1 : 0 < d * K + P₁ := by linarith
  have h2 : 0 < d * K + P₂ := by linarith
  unfold cstar
  rw [div_lt_div_iff₀ h1 h2]
  have hstep : 0 < (d * K) * (P₂ - P₁) := mul_pos hdK (by linarith)
  nlinarith [mul_pos hK hstep]

/-- **Стационар падает с распадом** — монотонность по `δ` в обратную сторону. -/
theorem cstar_anti_decay {P d₁ d₂ K : ℝ} (hP : 0 < P) (hK : 0 < K) (hd₁ : 0 ≤ d₁)
    (h : d₁ < d₂) : cstar P d₂ K < cstar P d₁ K := by
  have hK2 : 0 < d₂ * K := mul_pos (lt_of_le_of_lt hd₁ h) hK
  have h1 : 0 < d₁ * K + P := by
    have : 0 ≤ d₁ * K := mul_nonneg hd₁ (le_of_lt hK)
    linarith
  have h2 : 0 < d₂ * K + P := by linarith
  unfold cstar
  rw [div_lt_div_iff₀ h2 h1]
  have hPK : 0 < P * K := mul_pos hP hK
  have hdiff : 0 < d₂ - d₁ := by linarith
  nlinarith [mul_pos hPK hdiff, hK]

/-- **Ошибка шага сокращается:** `c' − cᵐ* = (c − cᵐ*)·(1 − δ − P/K)`.
`λ = 1 − δ − P/K` — диагональная часть якобиана. -/
theorem step_error {P d K c : ℝ} (hK : K ≠ 0) (hden : K * d + P ≠ 0) :
    cstep P d K c - cstar P d K = (c - cstar P d K) * (1 - d - P / K) := by
  unfold cstep cstar
  field_simp
  ring

/-- **Ошибка через `n` шагов:** `(c_n − cᵐ*) = (c − cᵐ*)·λ^n`. -/
theorem step_iterate_error {P d K c : ℝ} (hK : K ≠ 0) (hden : K * d + P ≠ 0) (n : ℕ) :
    (cstep P d K)^[n] c - cstar P d K = (c - cstar P d K) * (1 - d - P / K) ^ n := by
  induction n with
  | zero => simp
  | succ n ih =>
      rw [Function.iterate_succ_apply', step_error hK hden, ih, pow_succ]
      ring

end Medium
