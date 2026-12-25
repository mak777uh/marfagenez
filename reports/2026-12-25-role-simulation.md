# Role simulation on a disposable Workbench DB (2026-12-25)

The current DeepSeek Harness session acted as all four role profiles on a disposable DB: `C:\MarfagenezData\role-sim-20261225\workbench.db`. The main DB and all scientific V1 tables were untouched.

## Actors and work

- **Main (`cab-main`)** created cabinets `cab-math`, `cab-lit`, `cab-lab`, goal `g-role-sim`, one decision, and three work items. Main approved formalization `f-role`, accepted assertion `a-role`, accepted all three completed work items, and closed `g-role-sim`.
- **Mathematician (`cab-math`)** claimed `w-role-math`, checkpointed, created concept `org-role` and theorem `a-role`, added a Lean proof, ran real `math proof verify` on `pilots/def11-organization` declaration `Medium.COT.organization_iff_organizationB`, added FormalizationRecord `f-role`, checkpointed and submitted.
- **Literature (`cab-lit`)** claimed `w-role-lit`, checkpointed, fetched Crossref fixture snapshot `snap-role-lit` (source_mode fixture), added `w-role-paper` / `v-role-lit` / passage `p-role-lit`, ran structural verify and rights-gated local source-text verify (`source_text_match: true`), checkpointed and submitted.
- **Lab (`cab-lab`)** claimed `w-role-lab`, checkpointed, added CPU resource `cpu-role`, experiment `x-role`, plan `p-37b17d78`, run `r-14c20323`, finished run with status success, validated experiments, checkpointed and submitted.

## Checks

- final status: 4 cabinets, 1 goal (closed), 1 decision, 3 work items all `done`, 1 artifact, 6 checkpoints, 59 events;
- `event verify`: 59 events, valid; `event validate`: both V1 rows and envelope checks OK (Graph V1 digest later matched on rebuild);
- `math validate`, `lit validate`, `experiment validate`: all zero findings;
- `context-bundle` for each of the four role cabinets showed the shared decision and all three accepted results;
- `event rebuild --to rebuild.db`: 59 events, 16 Graph V1 rows, 16 tables, matching source/target digest, `event_chain_ok` and `integrity_ok`;
- disposable DB health: `warn` only because no backup is recorded for a disposable DB; 0 dangling/object/FK issues.

## Findings

1. A first mathematician proof record listed `Classical.choice` in the expected axiom set; real verification correctly failed with `axiom set mismatch: expected [propext, Classical.choice, Quot.sound], got [propext, Quot.sound]`. Re-adding a proof with the actual axiom list (`propext, Quot.sound`) passed; the fail-closed checker behavior is correct.
2. Unique role-cabinet IDs must be passed explicitly as `--cabinet` (or `--system` for setup/system operations); `MZF_ACTOR=cab-main` alone is not an actor selector (only `MZF_ACTOR=system` is recognized). This is the existing explicit-actor contract and should be documented for role runners.
3. `sci passage verify` without `--source-file` is structural only (`source_text_match: null`); with a fulltext rights record and local source file it returned true. Page/locator semantics remain unverified as documented.
4. Health warning `no backup recorded` on the disposable DB is expected; it is not a role or data failure.

## Boundary

This exercises all four Workbench role profiles through the Workbench CLI with the current DSH session as the real worker. The in-memory Broker/ACP suites (238 broker assertions, 15 MCP gateway assertions, 111 ACP assertions) are independently green, but this run did not establish a live DSH↔Broker named-pipe session; that remains an integration detail for the independent review rather than a separate worker to launch.
