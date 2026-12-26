import RafClosure

namespace Medium.COT

/-- Membership in concatenated outputs of a reaction list. -/
theorem mem_outputsOf (R : List Rxn) (m : Mol) :
    m ∈ outputsOf R ↔ ∃ r ∈ R, m ∈ r.outputs := by
  induction R with
  | nil => simp [outputsOf]
  | cons r rs ih =>
      simp [outputsOf, ih, List.mem_cons]

/-- Boolean inputs-met predicate unfolded to universal input membership. -/
theorem inputsMetB_true {C : List Mol} {r : Rxn} :
    inputsMetB C r = true ↔ ∀ m ∈ r.inputs, m ∈ C := by
  unfold inputsMetB
  rw [List.all_eq_true]
  constructor
  · intro h m hm
    exact (decide_eq_true_iff).mp (h m hm)
  · intro h m hm
    exact (decide_eq_true_iff).mpr (h m hm)

/-- Adding available molecules preserves input-enabledness. -/
theorem inputsMetB_mono {C D : List Mol} {r : Rxn}
    (hCD : ∀ m ∈ C, m ∈ D) (h : inputsMetB C r = true) :
    inputsMetB D r = true := by
  rw [inputsMetB_true] at h ⊢
  intro m hm
  exact hCD m (h m hm)

/-- Food-generation step is monotone in both reaction and molecule lists. -/
theorem fgenNext_mono {R S : List Rxn} {C D : List Mol}
    (hRS : ∀ r ∈ R, r ∈ S) (hCD : ∀ m ∈ C, m ∈ D) :
    ∀ x ∈ fgenNext R C, x ∈ fgenNext S D := by
  intro x hx
  rw [fgenNext, List.mem_append] at hx ⊢
  rcases hx with hxC | hxO
  · exact Or.inl (hCD x hxC)
  · rw [mem_outputsOf] at hxO
    rcases hxO with ⟨r, hr, hout⟩
    rw [List.mem_filter] at hr
    rcases hr with ⟨hrR, hrP⟩
    apply Or.inr
    rw [mem_outputsOf]
    refine ⟨r, ?_, hout⟩
    rw [List.mem_filter]
    exact ⟨hRS r hrR, inputsMetB_mono hCD hrP⟩

/-- Any finite number of food-generation steps is monotone in R and C. -/
theorem fgenN_mono {R S : List Rxn} {C D : List Mol}
    (hRS : ∀ r ∈ R, r ∈ S) (hCD : ∀ m ∈ C, m ∈ D) (n : Nat) :
    ∀ x ∈ fgenN R n C, x ∈ fgenN S n D := by
  induction n generalizing C D with
  | zero =>
      intro x hx
      exact hCD x hx
  | succ n ih =>
      intro x hx
      simp [fgenN] at hx ⊢
      exact ih (C := fgenNext R C) (D := fgenNext S D)
        (fgenNext_mono hRS hCD) x hx

/-- Food-generation closure grows with the number of steps. -/
theorem fgenN_succ_extensive (R : List Rxn) (C : List Mol) (n : Nat) :
    ∀ x ∈ fgenN R n C, x ∈ fgenN R (n + 1) C := by
  intro x hx
  simp [fgenN]
  exact fgenN_mono (fun r hr => hr) (fun m hm => List.mem_append_left _ hm) n x hx

/-- More food-generation steps never remove molecules. -/
theorem fgenN_le {R : List Rxn} {C : List Mol} {n m : Nat} (h : n ≤ m) :
    ∀ x ∈ fgenN R n C, x ∈ fgenN R m C := by
  induction h with
  | refl => intro x hx; exact hx
  | step _ ih => intro x hx; exact fgenN_succ_extensive R C _ x (ih x hx)

/-- Empty reaction set is RAF from any food set. -/
theorem RAF_empty (F : List Mol) : RAF F [] := by
  constructor
  · intro r hr; simp at hr
  · refine ⟨0, ?_⟩
    intro r hr; simp at hr

/-- RA is closed under union/append of reaction lists. -/
theorem RA_append {R S : List Rxn} (hR : RA R) (hS : RA S) : RA (R ++ S) := by
  intro r hr
  rw [List.mem_append] at hr
  rcases hr with hrR | hrS
  · rcases hR r hrR with ⟨c, hc, r0, hr0, hm⟩
    exact ⟨c, hc, r0, List.mem_append_left S hr0, hm⟩
  · rcases hS r hrS with ⟨c, hc, r0, hr0, hm⟩
    exact ⟨c, hc, r0, List.mem_append_right R hr0, hm⟩

/-- Food-generatedness is closed under union/append. -/
theorem FGeneratedFrom_append {F : List Mol} {R S : List Rxn} (hR : FGeneratedFrom F R)
    (hS : FGeneratedFrom F S) : FGeneratedFrom F (R ++ S) := by
  rcases hR with ⟨nR, hnR⟩
  rcases hS with ⟨nS, hnS⟩
  refine ⟨max nR nS, ?_⟩
  intro r hr m hm
  rw [List.mem_append] at hr
  rcases hr with hrR | hrS
  · have h1 : m ∈ fgenN R nR F := hnR r hrR m hm
    have h2 : m ∈ fgenN (R ++ S) nR F :=
      fgenN_mono (fun x hx => List.mem_append_left S hx) (fun x hx => hx) nR m h1
    exact fgenN_le (Nat.le_max_left nR nS) m h2
  · have h1 : m ∈ fgenN S nS F := hnS r hrS m hm
    have h2 : m ∈ fgenN (R ++ S) nS F :=
      fgenN_mono (fun x hx => List.mem_append_right R hx) (fun x hx => hx) nS m h1
    exact fgenN_le (Nat.le_max_right nR nS) m h2

/-- RAF sets from the same food set are closed under union/append. -/
theorem RAF_append {F : List Mol} {R S : List Rxn} (hR : RAF F R) (hS : RAF F S) :
    RAF F (R ++ S) :=
  ⟨RA_append hR.1 hS.1, FGeneratedFrom_append hR.2 hS.2⟩

/-- Concatenate a finite family of reaction lists. -/
def unionAll : List (List Rxn) → List Rxn
  | [] => []
  | R :: Rs => R ++ unionAll Rs

/-- The union of any finite family of RAF sets from the same food set is RAF. -/
theorem RAF_unionAll (F : List Mol) :
    ∀ (L : List (List Rxn)), (∀ R ∈ L, RAF F R) → RAF F (unionAll L) := by
  intro L
  induction L with
  | nil =>
      intro _
      exact RAF_empty F
  | cons R Rs ih =>
      intro h
      have hR : RAF F R := h R (by simp)
      have hRs : ∀ S ∈ Rs, RAF F S := fun S hS => h S (by simp [hS])
      exact RAF_append hR (ih hRs)

end Medium.COT
