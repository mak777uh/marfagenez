import Medium.ClosureFixedPoint

set_option autoImplicit false

/-!
# SaturationInvisibility: ребро видно только в дефиците

Задним числом это одна лемма объясняет серию нулевых knockout'ов
(`CCN-002` → `K7 = A` бит-в-бит, `CCN-003` → ноль на насыщенном стационаре,
`FINDING-2117/2118` → 36 прогонов с `0.0000`): ворота процесса в
`core/src/constraint_dynamics.rs` мультипликативны и обрезаны сверху:

    v = vmax · Π_j cᶠ_j,    cᶠ_j = clamp((cᵐ_j − θ)/(1 − θ), 0, 1)

Если `cᵐ_j ≥ 1`, то `cᶠ_j = 1` и **снятие зависимости от `j` не меняет ничего**:
величина не реагирует на изменение `cᵐ_j` в насыщенной области
(`cfun_eq_one_of_one_le`, `gate_eq_vmax_of_all_saturated`). Обратно, если хоть одно
основание в дефиците (`th ≤ cᵐ_j < 1`), ворота строго ниже `vmax`
(`gate_lt_vmax_of_deficit`), и только тогда ребро измеримо:

    `gate = vmax` ⟺ все основания насыщены    (`edge_visible_iff_deficit`)

## Что это даёт и чего не даёт

Даёт: **закон дизайна knockout'а**, а не наблюдение. Все прогоны «сними ребро и
посмотри» обязаны работать в дефиците (`K < 1` или напряжение по субстрату); нулевой
отклик в насыщенном мире — не отсутствие организации, а слепота прибора. Этим три
цикла нулей превращаются из «неудачных прогонов» в подтверждение леммы.

Чего не даёт (граница применимости):
* ничего о размере отклика: только «ноль против ненуля»; размеры — якобиан, отдельный шаг;
* `vmax` и `θ` постоянны, ворота берутся по одному основанию за раз;
* работаем в области `cᵐ ≥ θ`, где нижняя обрезка `clamp` не активна, поэтому о ней
  утверждений нет;
* лемма говорит о **статическом** отображении `cᵐ ↦ v`, а не о траектории: медленное
  гашение шока на насыщенном стационаре (`FINDING-2135`, `Δcᶠ_BD = 0.010092`) ею
  не объясняется и не предсказывается.
-/

namespace Medium

/-- Функциональное состояние не больше единицы — обрезка сверху. -/
theorem cfun_le_one (th x : ℝ) : cfun th x ≤ 1 :=
  max_le (by norm_num) (min_le_left _ _)

/-- Функциональное состояние не меньше нуля — обрезка снизу. -/
theorem cfun_nonneg (th x : ℝ) : 0 ≤ cfun th x :=
  le_max_left _ _

/-- **Насыщение:** при `1 ≤ cᵐ` функциональность равна единице, и от величины `cᵐ`
она больше не зависит. -/
theorem cfun_eq_one_of_one_le {th x : ℝ} (hth : th < 1) (hx : 1 ≤ x) :
    cfun th x = 1 := by
  have hpos : 0 < 1 - th := by linarith
  have hdiv : 1 ≤ (x - th) / (1 - th) := by
    rw [le_div_iff₀ hpos]
    linarith
  unfold cfun
  rw [min_eq_left hdiv, max_eq_right (by norm_num : (0 : ℝ) ≤ 1)]

/-- **Дефицит:** при `θ ≤ cᵐ < 1` функциональность строго меньше единицы. -/
theorem cfun_lt_one_of_lt_one {th x : ℝ} (hth : th < 1) (hx0 : th ≤ x) (hx1 : x < 1) :
    cfun th x < 1 := by
  have hpos : 0 < 1 - th := by linarith
  have hdiv : (x - th) / (1 - th) < 1 := by
    rw [div_lt_iff₀ hpos]
    linarith
  unfold cfun
  exact max_lt (by norm_num) (by rw [min_eq_right (le_of_lt hdiv)]; exact hdiv)

/-- Произведение ворот по списку оснований. -/
noncomputable def cfProd (th : ℝ) : List ℝ → ℝ
  | [] => 1
  | x :: xs => cfun th x * cfProd th xs

/-- Ворота процесса: `v = vmax · Π_j cᶠ_j`. -/
noncomputable def gate (vmax th : ℝ) (l : List ℝ) : ℝ := vmax * cfProd th l

theorem cfProd_nonneg (th : ℝ) (l : List ℝ) : 0 ≤ cfProd th l := by
  induction l with
  | nil => norm_num [cfProd]
  | cons x xs ih =>
      rw [cfProd]
      exact mul_nonneg (cfun_nonneg _ _) ih

theorem cfProd_le_one {th : ℝ} {l : List ℝ} : cfProd th l ≤ 1 := by
  induction l with
  | nil => norm_num [cfProd]
  | cons x xs ih =>
      rw [cfProd]
      exact le_trans (mul_le_of_le_one_right (cfun_nonneg _ _) ih) (cfun_le_one _ _)

/-- **Всё насыщено — ворота открыты ровно на `vmax`.** -/
theorem cfProd_eq_one_of_all_saturated {th : ℝ} {l : List ℝ} (hth : th < 1)
    (h : ∀ x ∈ l, 1 ≤ x) : cfProd th l = 1 := by
  induction l with
  | nil => norm_num [cfProd]
  | cons x xs ih =>
      have hx : 1 ≤ x := h x (by simp)
      have hxs : ∀ y ∈ xs, 1 ≤ y := fun y hy => h y (by simp [hy])
      rw [cfProd, cfun_eq_one_of_one_le hth hx, ih hxs, mul_one]

/-- **Один дефицит делает произведение строго меньше единицы.** -/
theorem cfProd_lt_one_of_deficit {th : ℝ} {l : List ℝ}
    (h : ∃ x ∈ l, cfun th x < 1) : cfProd th l < 1 := by
  induction l with
  | nil => obtain ⟨x, hx, _⟩ := h; exact absurd hx (by simp)
  | cons y ys ih =>
      rw [cfProd]
      obtain ⟨x, hx, hlt⟩ := h
      rcases List.mem_cons.mp hx with rfl | hx
      · have hrest : cfProd th ys ≤ 1 := cfProd_le_one
        have hpos : 0 ≤ cfProd th ys := cfProd_nonneg th ys
        have hle' : cfun th x * cfProd th ys ≤ cfun th x :=
          mul_le_of_le_one_right (cfun_nonneg th x) hrest
        linarith
      · have hy : cfun th y ≤ 1 := cfun_le_one _ _
        have hrest : cfProd th ys < 1 := ih ⟨x, hx, hlt⟩
        have hle' : cfun th y * cfProd th ys ≤ cfProd th ys :=
          mul_le_of_le_one_left (cfProd_nonneg th ys) hy
        linarith

/-- **Петля не видна на насыщенном стационаре.** Все основания насыщены — ворота
равны `vmax`, и снятие любого ребра не меняет ничего. -/
theorem gate_eq_vmax_of_all_saturated {vmax th : ℝ} {l : List ℝ} (hth : th < 1)
    (h : ∀ x ∈ l, 1 ≤ x) : gate vmax th l = vmax := by
  unfold gate
  rw [cfProd_eq_one_of_all_saturated hth h, mul_one]

/-- **В дефиците ворота строго ниже `vmax`** — ребро измеримо. -/
theorem gate_lt_vmax_of_deficit {vmax th : ℝ} {l : List ℝ} (hv : 0 < vmax)
    (hle : ∀ x ∈ l, th ≤ x) (h : ∃ x ∈ l, x < 1) : gate vmax th l < vmax := by
  unfold gate
  obtain ⟨x, hx, hlt⟩ := h
  have hth : th < 1 := lt_of_le_of_lt (hle x hx) hlt
  have hdeficit : ∃ y ∈ l, cfun th y < 1 :=
    ⟨x, hx, cfun_lt_one_of_lt_one hth (hle x hx) hlt⟩
  have hprod : cfProd th l < 1 := cfProd_lt_one_of_deficit hdeficit
  have hpos : 0 ≤ cfProd th l := cfProd_nonneg th l
  have : vmax * cfProd th l < vmax * 1 := by
    exact mul_lt_mul_of_pos_left hprod hv
  linarith

/-- **Закон наблюдаемости ребра:** при `cᵐ_j ≥ θ` ворота равны `vmax` тогда и только
тогда, когда все основания насыщены. Ребро видно ⟺ есть дефицит. -/
theorem edge_visible_iff_deficit {vmax th : ℝ} {l : List ℝ} (hv : 0 < vmax)
    (hth : th < 1) (hle : ∀ x ∈ l, th ≤ x) :
    gate vmax th l = vmax ↔ ∀ x ∈ l, 1 ≤ x := by
  constructor
  · intro h
    by_contra hnot
    simp only [not_forall, not_le] at hnot
    obtain ⟨x, hx, hlt⟩ := hnot
    have hgate : gate vmax th l < vmax := gate_lt_vmax_of_deficit hv hle ⟨x, hx, hlt⟩
    linarith
  · intro h
    exact gate_eq_vmax_of_all_saturated hth h

end Medium
