import Organization

namespace Medium.COT

theorem isum_nonneg (l : List Int) (h : ∀ x ∈ l, 0 ≤ x) : 0 ≤ isum l := by
  induction l with
  | nil => simp [isum]
  | cons x xs ih =>
      have hx : 0 ≤ x := h x (by simp)
      have hxs : ∀ y ∈ xs, 0 ≤ y := by intro y hy; exact h y (by simp [hy])
      have hih := ih hxs
      simp [isum]
      omega

theorem isum_pos_of_mem (l : List Int) (h : ∀ x ∈ l, 0 ≤ x) (a : Int) (ha : a ∈ l) (hpos : 0 < a) : 0 < isum l := by
  induction l with
  | nil => cases ha
  | cons x xs ih =>
      rw [List.mem_cons] at ha
      have hx : 0 ≤ x := h x (by simp)
      have hxs : ∀ y ∈ xs, 0 ≤ y := by intro y hy; exact h y (by simp [hy])
      rcases ha with hxa | hxa
      · subst hxa
        have htail := isum_nonneg xs hxs
        simp [isum]
        omega
      · have hih := ih hxs hxa
        have htail := isum_nonneg xs hxs
        simp [isum]
        omega

theorem isum_map_eq_zero (l : List Rxn) (f : Rxn → Int) (h : ∀ r ∈ l, f r = 0) : isum (l.map f) = 0 := by
  induction l with
  | nil => rfl
  | cons r rs ih =>
      have hr : f r = 0 := h r (by simp)
      have hrs : ∀ x ∈ rs, f x = 0 := by intro x hx; exact h x (by simp [hx])
      simp [isum, hr, ih hrs]

theorem mult_eq_zero_of_not_mem {m : Mol} {l : List Mol} (h : m ∉ l) : mult m l = 0 := by
  unfold mult
  have hnil : l.filter (fun x => decide (x = m)) = [] := by
    rw [List.filter_eq_nil_iff]
    intro x hx hdec
    have hxm : x = m := of_decide_eq_true hdec
    exact h (by simpa [hxm] using hx)
  simp [hnil]

theorem mult_pos_of_mem {m : Mol} {l : List Mol} (h : m ∈ l) : 0 < mult m l := by
  unfold mult
  have hmem : m ∈ l.filter (fun x => decide (x = m)) := by
    rw [List.mem_filter]
    exact ⟨h, by simp⟩
  cases hf : l.filter (fun x => decide (x = m)) with
  | nil => rw [hf] at hmem; simp at hmem
  | cons x xs => simp

theorem mass_maintaining_implies_selfmaintaining (N : Net) (C : List Mol) :
    MassMaintaining N C → SelfMaintaining N C := by
  intro hM m hm hused
  rcases hM with ⟨v, hpos, hzero, hnet⟩
  by_cases hp : Produced N C m
  · exact hp
  · exfalso
    have hno : ∀ r ∈ N.rxn, r.Enabled C → m ∉ r.outputs := by
      intro r hr hen hmem
      exact hp ⟨r, hr, hen, hmem⟩
    rcases hused with ⟨r0, hr0, hen0, hmem0⟩
    have hnetm := hnet m hm
    have hLnonneg : ∀ x ∈ N.rxn.map (fun r => v r * (mult m r.inputs : Int)), 0 ≤ x := by
      intro x hx
      rw [List.mem_map] at hx
      rcases hx with ⟨r, hr, rfl⟩
      by_cases he : r.Enabled C
      · exact Int.mul_nonneg (Int.le_of_lt (hpos r hr he)) (Int.natCast_nonneg (mult m r.inputs))
      · rw [hzero r he]; simp
    have hLmem : v r0 * (mult m r0.inputs : Int) ∈ N.rxn.map (fun r => v r * (mult m r.inputs : Int)) := by
      exact List.mem_map.mpr ⟨r0, hr0, rfl⟩
    have hr0pos : 0 < v r0 * (mult m r0.inputs : Int) := by
      apply Int.mul_pos
      · exact hpos r0 hr0 hen0
      · exact Int.natCast_pos.mpr (mult_pos_of_mem hmem0)
    have hLpos : 0 < isum (N.rxn.map (fun r => v r * (mult m r.inputs : Int))) := by
      exact isum_pos_of_mem _ hLnonneg _ hLmem hr0pos
    have hRzero : isum (N.rxn.map (fun r => v r * (mult m r.outputs : Int))) = 0 := by
      apply isum_map_eq_zero
      intro r hr
      by_cases he : r.Enabled C
      · have hnot : m ∉ r.outputs := hno r hr he
        rw [mult_eq_zero_of_not_mem hnot]
        simp
      · rw [hzero r he]
        simp
    omega

end Medium.COT
