# Self-audit of Main work — 2026-12-26

**Scope:** whole autonomous work from plan Rev5 through core staging, main launch, Q-060 closure, DEF-11 formula expansion, evidence/report integrity and main-DB health.

## Verdict

Core scientific pipeline is healthy and consistent: main health `ok`; event hash chain valid; 6/6 assertions accepted and current; 5/5 proofs checked current; 0 stale/revoked/expired flags; 0 missing artifacts; 0 orphan CAS files; durable backups restore and replay to the current digest. No scientific row or historical event was deleted or rewritten.

## Found and fixed automatically

1. **Goal consistency gate false failure after closing DoD.** The consistency script queried only open goals, so completed goals disappeared from the comparison. Fixed to query `goal list --all`; all 9 tracked metadata goals now match trigger dependencies and priorities.
2. **Stale backup pointer after disposable launch recovery.** The launch script's internal recovery backup lived under the deleted staging workdir, so health pointed at a removed path. Created durable pre/post backups (`20261226-cycle1-post-canary`, later `20261226-post-def11-formulas`) and verified restore + event replay with equal graph digest; health now points to the durable post-formula backup.
3. **Frozen V1 has no formula kind.** Instead of forcing a schema change, represented formula laws as `lemma`/`proposition` assertions with canonical formula text in `statement` and `extensions.formula_lean`; schema remains v20.
4. **Context metadata rejected initially.** Top-level `formula_lean` was rejected by the V1 context validator; moved formula metadata under `extensions`, then assertions were accepted.
5. **Declaration axiom sets differ.** First test used one expected axiom set for all four formulas and accurately failed on `closed_antitone_reactions` (no axioms). Checked Lean `#print axioms` for each declaration and recorded exact sets: `[propext, Quot.sound]`, `[]`, `[propext]`, `[propext, Quot.sound]`; all real Lean verifications then passed.
6. **Formula graph linkage missing.** Added accepted typed `depends_on` edges from each formula assertion to `def11_organization` with complete provenance (`evidence_ref` to `reports/2026-12-26-def11-formulas.json`). First edge attempt had no provenance and remains an inert candidate (`e-def11-support-depends-definition`); its v2 accepted edge is active. History is preserved; no SQL deletion.
7. **Lingering open formula goal.** `g-sci-def11-formula-expansion` remained open after its work item completed; closed it with recorded Main self-audit decision, added it to `spec/goal-gate-metadata.json`, regenerated projections.
8. **Stale projections/reports after changes.** Regenerated `GOAL-QUEUE.md` and `SYSTEM-BRIEF.md`; updated staging report to final frozen hashes/HEAD; closeout records CI run `51957569526` success on `e78382144`; formula report records all four artifacts and durable backup.

## Verification evidence

- `run.ps1 verify` after fixes: **exit 0**; 313 Workbench + 60 role + 85 stress checks PASS; projections and 9-goal consistency gate PASS; native harness invariants PASS.
- Real Lean proof verification for all five main proofs (core DEF-11 theorem + four formula laws): checks passed with retained CAS artifacts; no `sorry`/axiom hacks introduced.
- Main health: `status=ok`, 237 events, event chain valid, V1 assertions 6 accepted/current, 5 proofs checked, 1 stance verified current, rights 0 revoked/expired, artifacts 5, missing 0, orphan CAS 0.
- Durable post-formula backup manifest: `C:\MarfagenezData\backups\20261226-post-def11-formulas\manifest.json` (copied to `reports/evidence/post-formula-backup-20261226/`); DB SHA `89c5800d23de5a3ef23a7257cc862303c8ee2015e6c91afc47db98db064d4014`; 5 proof artifacts + CAS retained. Restore+replay `ok=true`, digest equal `9e9299bf8fbde19e14dd1036aca9823b99b3792c4bff52fd7be7b97169136e4b`.
- CI on formula commit `54684a69def7477245cfd645cbce4d5dfd8b448c` (`Windows native contract`): **success**, run `51960563002`; previous launch commit `1bf029e46` CI success run `51958591724`.
- No full PDF/full text stored for L-042; only abstract/metadata with short verbatim quote; literature axis remains honestly `unknown` and stance `mentions`.

## Known non-blocking items (not hidden)

- One inert candidate math edge remains from the failed no-provenance attempt; accepted v2 edges cover all four formulas. It cannot affect accepted graph queries, and immutable event history is intentionally not deleted.
- Literature support for the Lean theorem remains `unknown`; L-042 is abstract-level conceptual provenance, not theorem proof. Human/external audits are periodic optional feedback per owner direction.
- P1 hardening, 20-claim migration, stance-rights pilot, empirical/lab reproduction checks, L2/L3/L4 growth and coding-continuity evaluation remain open follow-up goals, not blockers for the accepted narrow Cycle-1 core.
- Workbench code was not changed for formula additions (only script added and committed); formula data/operations were applied to main DB via event-safe commands.
