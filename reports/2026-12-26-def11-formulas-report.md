# Optimal next formulas around DEF-11 — 2026-12-26

**Result:** PASS. Four formula-level laws were added to main DB, each with real Lean verification, formalization approved by Main, acceptance, and typed `depends_on` edge to the accepted DEF-11 definition.

**Rationale:** after the heart (`Organization = Closed ∧ SelfMaintaining`) and its theorem, the next optimal objects are the structural laws needed to reason about it: carrier normalization invariance, closure monotonicity in reactions, closure composition under network union, and the failure of closure monotonicity in the carrier set. These laws prepare later L1/empirical and L2+ work; peripheral channel-exponent formulas were not promoted ahead of the core.

**Frozen V1 kind note:** `spec/MATHGRAPH-V1.md` frozen V1 kind dictionary has no separate `formula` kind; canonical formula statements are represented as `lemma`/`proposition` assertions with `extensions.formula_lean` metadata and real Lean proof, not a schema change. Schema remains v20.

## Added formulas

| Assertion | Kind | Lean declaration | Axioms | Proof artifact SHA-256 |
|---|---|---|---|---|
| `def11_formula_support_invariance` — `∀ (N : Net) (C : List Mol), Organization N C ↔ Organization N (support C)` | lemma | `Medium.COT.organization_support` | `propext, Quot.sound` | `1c619efc35a5838e6c7e63c67c500b927703e3e31f4cda8fc0a1dc99b0e10802` |
| `def11_formula_closed_antitone_reactions` — `∀ {N N′} {C}, (∀ r, r ∈ N′.rxn → r ∈ N.rxn) → Closed N C → Closed N′ C` | lemma | `Medium.COT.closed_antitone_reactions` | none | `3ea950db963b7bae25ff7e1fee82459894f4c47ac8d956f62cecf994a8283946` |
| `def11_formula_closed_union_networks` — `∀ {N₁ N₂} {C}, Closed N₁ C → Closed N₂ C → Closed ⟨N₁.rxn ++ N₂.rxn⟩ C` | lemma | `Medium.COT.closed_union_networks` | `propext` | `778dcc12c4ccd97051b087de5375a7c7105c7c8d2bec2bcbf67e9d0fecb880c1` |
| `def11_formula_closed_not_monotone_in_set` — `Closed unionNet [a] ∧ (∀ m∈[a], m∈[a,b]) ∧ ¬ Closed unionNet [a,b]` | proposition | `Medium.COT.closed_not_monotone_in_set` | `propext, Quot.sound` | `8baaa4fb69511a6c1880c9b009a004609b446b2ba0b91a12d37055f70005a3ce` |

Each has formalization `f-def11-formula-*`, review approved by Main, and acceptance with current `formal_axis=lean_checked`, `assumption_axis=unconditional`, `formalization_axis=approved`, `literature_axis=unknown`, `empirical_axis=not_tested`, `stale_flags=[]`.

## Graph links and evidence

- Accepted typed edges `e-def11-*-depends-definition-v2` link each formula to `def11_organization` with current endpoint provenance (`reports/2026-12-26-def11-formulas.json` evidence ref).
- One first-attempt candidate edge `e-def11-support-depends-definition` lacks provenance and is inert/candidate (not accepted); v2 accepted edge supersedes its role. Immutable history is preserved; no SQL deletion.
- Machine report: `reports/2026-12-26-def11-formulas.json`.
- Pre-formula backup: `C:\MarfagenezData\backups\20261226-pre-def11-formulas`.
- Durable post-formula backup: `C:\MarfagenezData\backups\20261226-post-def11-formulas`; database SHA-256 `89c5800d23de5a3ef23a7257cc862303c8ee2015e6c91afc47db98db064d4014`; includes all five proof artifacts and CAS files; manifest copied to `reports/evidence/post-formula-backup-20261226/manifest.json`.
- Restore+replay check: `ok=true`, restored digest equals current `9e9299bf8fbde19e14dd1036aca9823b99b3792c4bff52fd7be7b97169136e4b`.
- Main counts: 1 concept, 6 accepted assertions, 5 checked proofs, 1 formalization/verification per assertion, 5 accepted math edges total (4 current accepted + 1 inert candidate), 1 stance, 1 work/version, 1 passage verification, 1 rights record.
