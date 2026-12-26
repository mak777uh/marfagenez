# Compact post-60-cycle block: improvements + 30 cycles

Date: 2026-12-26. Journal: `reports/role-cycles/2026-12-26-compact-30/cycle-01.md` … `cycle-30.md`.

## Part I — improvements implemented before the 30 cycles

1. **Task coalescing/deduplication** (`Knowledge.cs`): triggers and `knowledge task add` now reuse an active `(note_id, task_kind)` task instead of creating duplicate pending work; repeated note revisions update one active `note_followup` (event `knowledge.task.coalesced`). Schema unchanged.
2. **Compact role board** (`mzf knowledge board [--role] [--limit N]`): shows WIP active science tasks, counts, top tasks per role (`main`, `mathematics`, `literature`, `lab_external`) and external lab handoffs. Used throughout this block.
3. **Role/WIP discipline** (`spec/KNOWLEDGE-LOOP.md`): WIP cap 3, Main single block objective/no new lab requests, Math one proof obligation first, Literature source funnel candidate→license→text→passage→Work/Version/Passage/Stance, external lab boundary, bookkeeping limit.
4. **Tests/verify:** 328 Workbench checks PASS (new coalescing/board tests included), 60 role checks, 85 stress checks, `run.ps1 verify` exit 0. Health separation for external handoff messages already in place from prior block.

## Part II — scientific output of the 30 compact cycles

### New real Lean theorem (not reuse of an existing declaration)

- File: `pilots/def11-organization/MassMaintaining.lean` (built as new Lean library; `lakefile.toml` updated).
- Declaration: `Medium.COT.mass_maintaining_implies_selfmaintaining`.
- Statement: `∀ (N : Net) (C : List Mol), MassMaintaining N C → SelfMaintaining N C`.
- Proof verified by real Lean; axioms checked: `propext`, `Classical.choice`, `Quot.sound`.
- Accepted assertion: `formula_mass_maintaining_implies_selfmaintaining`; proof artifact SHA-256 `adf01137b244a4aec28595cecc31018a2d617779a1e67e0b0c8895c1f9f42b2f`; formalization approved and accepted by Main.
- Scope/limits recorded in auto note: this is DEF-11 **integer-flux** weakening of L-042 Definition 6 on finite lists/nets; real-valued LP feasibility `R^n` and full COT Theorem 1 remain open. Consequence: mass-maintaining flow already implies self-maintenance (Definition 4); organization additionally needs closure (Definition 5).

### Two verified open sources — actual rights + passage verification + stance

1. **PMC1289388 — “Quasispecies Made Simple”** (Bull, Meyers, Lachmann; PLoS Comput Biol 2005; DOI `10.1371/journal.pcbi.0010061`; CC BY 4.0).
   - Work `w-pmc1289388`, Version `v-pmc1289388`, snapshot `snap-pmc1289388`.
   - Rights `rights-pmc1289388-ccby-canon` bound to canonical plain-text SHA-256 `94cdeda76b9b91bb9295b31abe9f35f02ee2654ded6f47edfa6c864a64f86b2a`.
   - Passage `p-pmc1289388-error-threshold-v` (verbatim quote on error thresholds/catastrophes as mutation–selection equilibrium properties); recorded verification `pv-f94c205f56d2` (quote/locator/source match true), passage reviewed `verified`.
   - Candidate hypothesis `hyp_pmc_replacement_rate_threshold`; stance `st-pmc1289388-threshold` (`supports`, with explicit two-genotype assumption delta), reviewed `verified`.
2. **PLOS pcbi.1008314 — “The synergy of damage repair and retention promotes rejuvenation and prolongs healthy lifespans in cell lineages”** (Schnitzer et al., PLoS Comput Biol 2020; DOI `10.1371/journal.pcbi.1008314`; CC BY 4.0).
   - Work `w-plos-pcbi1008314`, Version `v-plos-pcbi1008314`, snapshot `snap-plos-pcbi1008314`.
   - Rights `rights-plos-pcbi1008314-ccby` bound to canonical plain-text SHA-256 `1ac0115698b522e654049ca671ad438ff9e1b2912d6451e78de8bdcdee508e5d`.
   - Passage `p-plos-pcbi1008314-rejuvenation` (verbatim quote: rejuvenated daughter with full replicative potential); recorded verification `pv-3bf126473888` (quote/locator/source match true), passage reviewed `verified`.
   - Candidate hypothesis `hyp_plos_damage_repair_retention`; stance `st-plos1008314-rejuvenation` (`supports`, explicit yeast-lineage model assumption delta), reviewed `verified`.

Private full texts remain outside Git/CAS (`C:\MarfagenezData\private-sources\open-access\...`); only short verbatim excerpts and hashes are in the graph.

### L2 hypothesis refinement from verified sources

- `note-lineage-persistence-inequality` revised with PMC1289388: replacement rate `w_i(1−mu_i)` vs competitor; error catastrophe is equilibrium change, not necessarily extinction; back-mutation/neutral-network caveats; still hypothesis (no accepted L2 formula).
- `note-l2-heredity-repair-lineage` revised with both verified sources: yeast damage repair/retention rejuvenation is model-specific; candidate lineage conditions remain hypotheses; existing lab handoff stays external.
- Links note→passage added; auto math_feedback tasks processed and closed; no L3 formula.

## Final state

- Health `ok`, schema v22, **events 909**, internal `unacked_messages=0`, `external_handoff_messages=4`, **wip_active=0**.
- Assertions: **13 total / 11 accepted** (10 previous accepted + new theorem; 2 new hypotheses candidate/unadmitted); checked proofs: **10**.
- Knowledge notes: **21** (only +1 auto note this block), links: **43** (+5).
- Tasks: done 26, cancelled 15, **in_progress 5 external lab tasks**, pending science tasks 0, blocked 13 documented gaps; `formulas_without_knowledge_note=0`.
- No new lab requests created; 4 external handoff messages remain unacked by design; no lab result simulated.
- Honest blockers: maintenance/Pirt candidate still blocked by 503/license verification; PCT/PLOS are L2/quasispecies model-specific sources, not proof of L1 COT theorem; real-valued LP/Theorem 1 and nontrivial mass-maintaining flux existence remain open.

## Backup / verification

- Pre-cycle backup: `C:\MarfagenezData\backups\20261226-pre-compact-30-cycles`.
- Final durable backup: `C:\MarfagenezData\backups\20261226-post-compact-30-cycles`; DB SHA-256 `c98d72ba3e2d00f68be09168994ecace71bc950fcbec4d016557c7e35369c7b0`; manifest copied to `reports/evidence/post-compact-30-cycles-backup-20261226/`.
- `run.ps1 verify` exit 0; 328 Workbench checks PASS, 60 role checks, 85 stress checks.
- Commit/push recorded in final response (both `plan/agent-first-20261224` and `master`).

## Compactness assessment vs previous 60 cycles

- Previous two blocks: mostly notes/statuses, 2 reused Lean declarations, 0 verified sources.
- This block: **1 new proved theorem** (new Lean file) + **2 rights/passage/stance-verified sources** + **0 new science pending tasks**, WIP 0, only one auto note created; all external dependencies visible. This is the intended movement from bookkeeping to closed evidence loops.
