# Q-189 — mathematical graph scout and bounded crosswalk (2026-12-21)

**Branch:** ext/Q-189  
**Base:** ca54af21a67df265666b7246b1fe279ad4feda7c  
**Scope:** first repeatable one-shot mathematical graph traversal; one literature evidence card; one bounded RAF/COT/DynamicOrg crosswalk. No canonical scientific state changes.

## Commit receipts

- 06c4f244a487a94b5b20f35b5f1345fa0fa00653 — add pinned math-graph scout
- 6dcc1823273b40ed5819e00633327be059b35416 — add scout unit tests
- ca755a7a2f1f2551724752366c9ebe94622ef8e7 — preserve literature node epistemic/provenance
- 0bcd6fa6134cad6152181e96103df3db609f13aa — strengthen data-pending and dimensional tests
- 31a1a0b7fac3bcc229f26cf36ee87249f174517f — include exact finite witnesses and counts
- 0884e59954f2b4b97804560ceff0ca6ffb1ae67c — first crosswalk record
- 2f0905d40380907b27c34d9cbed2ffbe82a97d73 — pin prior theorem-reading record
- c8ca302cd7e43282e32631db76541bf5a1be3555 — compose earlier CP/RN check with MATH-PILOT-02
- fae5fa296142832602b057f105f7aafdbc7956f1 — pin all source records from the requested commit
- 76de2cab95d8a9b41af80bed7282713efb60d2fe — test source pinning and bounded crosswalk
- 7f303c983e67d78921b78792bad483512e976bb6 — make source fixtures UTF-8 safe
- aa0bb7e4775d178afd857ab658c91a6528296a19 — document corrected RN-from-R' projection and bounded reachability result
- fa7aeb422268cb05885063b7b5c412519322fac4 — align theorem locator and source-text marker
- 2a09e890c740b296cf48fb29d4186a34c3be61cb — assert the no-transfer boundary
- 17617f4446f8e10c92ec7ebd4dc07e56e127d675 — register the scout
- 3baf5413e0ebcf50780389dc06cd3289e6f8efe9 — record first Q-189 slice in MATH-CONTOUR
- f85d99522fedfa07487a831598393de5d3b0cf62 — match source flux predicate exactly in tests
- ad72253e64b2cb23511b7c0483e3fc4d84bd2a03 — report pinned Git subprocess failures cleanly
- aa231780660faaf251c4631424186ad71e7a44a6 — support append-only journal sidecars
- 3ea822ffbaa7c74abf1228f32336b0810d1e9e7d — append implementation state record

## Scientific and engineering boundaries

- FINDING-2035's correction is retained: the paper's RN is constructed from selected RAF subset R', not the whole source network.
- The previous fragment_read access level for L-113 and the limited reading scope in FINDING-2030 are preserved.
- MATH-PILOT-02 remains exact only in declared finite classes A/B. The scout does not upgrade it into a universal theorem.
- Formula composition candidates require explicit statements, typed structure, symbol definitions, units and assumptions. LaTeX-only formula records remain data_pending.
- The report is pinned to source SHA-256 values and is immutable under ignored lab/state/math-scout/.
- No KG, literature register, Lean law, scientific epistemic status, preregistration, queue or goal vector is mutated.
- No network retrieval, Lean execution, task publication or daemon is started.

## NOT CLAIMED

Unit tests, local bash run.sh all, the pinned full-repository dry-run and hosted Actions have not yet been verified for this branch. The branch/PR is a review candidate only; it is not merged.

- fb87b8bbe7c357ce93a0ac2e8c4b3b1728977647 — exclude synthetic GitHub PR merge commits from journal backlog; authored branch commits remain covered.

- 90319296b07d19608ab8a095930a386a0e3fc93a — require a recursively well-typed expression tree with declared symbol leaves; reject any shared-symbol unit conflict.
- 820699fe3fed0e52d63a78a7e5fcc662e2ade5d4 — add a regression test for malformed expression trees with undeclared symbol leaves.

- fb87b8bbe7c357ce93a0ac2e8c4b3b1728977647 — interim synthetic PR merge handling.
- 90319296b07d19608ab8a095930a386a0e3fc93a — strict recursive typed AST and shared-symbol unit compatibility.
- 820699fe3fed0e52d63a78a7e5fcc662e2ade5d4 — malformed AST regression test.
- e18f7feb2bf5788e0b72b70f97cef8e53fec921c — precise GitHub synthetic PR merge filtering; ordinary merge commits remain in backlog.

- 1d3fb4ad9e896b04d33bc82c609bace30fa63b61 — align the unit-test pilot snapshot with all pinned count/status markers used by the report builder.

- ab6458eb48c1b9fa2447e586722e57a7a0d0da0f — require formula-level unit maps to exactly match each typed symbol's unit declaration.
- fa9db5f5ba4ad779d3c60ba41f345d70dc30b05b — add a regression test for conflicting formula-level and symbol-level units.

- 25767a23769b04672c0d610e0f80fbe4bfe057ce — add a real-checkout pinned `--dry-run` integration test over the current Git SHA and all source snapshots.

- feaa441805dad50a71781e3f2e08ea7b1b017ec4 — constrain formula expression AST to an explicit operator set and arity table; reject non-finite numeric literals.
- d59ed436dbf89191d0fe9f2e972d91ba019d3a60 — add planted tests for unknown operators, wrong arity and NaN constants.

- 3af3caab8d90ea97da4a573f56438dbb1ddb7c2c — expose a reusable pinned `scan_commit` operation for the event consumer.
- 1d5e719fc039a950d09c0cb82a3ac718f0b33ef6 — run the math scout on the exact accepted integration `head_after` before event receipt/ack; fail closed on scout error.
- 789239a295cd2fecaf488f7caa8ff0a8ead0e5d3 — test durable-before-ack ordering, identical replay, dry-run no-write and no-ack on scout failure.
- acfab0c800798dc66c437a824448f8f40bda85f9 — document the P1 → Q-189 event-triggered execution path and failure semantics.
- 50c877c8f36fec3f8008525cb435a92f632a33b5 — register the combined event-driven detector/scout in TOOLS-REGISTRY.

- 9ad752dbe97a24411d478a35217dce05df7753e8 — append event-triggered P1 → Q-189 scout semantics to AGENT_STATE.

- a46986012164f4cf754e3cb2efbe6116c76a3baa — main `integration-finish` now registers the one-shot consumer before the event, then performs bounded math event draining; failures retain the unacked event and return nonzero.
- 043139cb4800aa985ac214a0bd25ea70075d6732 — add CLI dispatch tests for register → finish → drain order, fail-closed replay outcome, multi-batch drain, bounded backlog and malformed consumer summaries.
- 0136bb61ddd70c047058d8bdde5d7777ac0a5227 — document the automatic CLI trigger and bounded replayable drain in Continuous Formalization.
- a35e864339f9b5419b8fdbd60110fa236a32f157 — update TOOLS-REGISTRY with the main CLI → P1 consumer → Q-189 scout path.
- 9de235067ebed230082efa7822f9ad306573bb81 — append the orchestration behavior to AGENT_STATE after the implementation.

- f92830336bb64f9abcb7f81b99516a839e2b8d75 — preserve the existing top-level integration-finish status/id fields when adding math post-processing metadata.
- 10242661fbf622b4dbd674ddf2da74d41f75639e — test the additive response contract.
- 3a62f47b6fe7875eb82d487d6214f7864d9410f0 — test CLI nonzero exit on post-processing failure while retaining `status=integrated`.
- da27acc98feeffdc959de9f9e662186c28c7f2d5 — append the response-compatibility and CLI-failure semantics to AGENT_STATE.


## Mainline port receipt (2026-12-22)

Branch: `ext/Q-189-mainline`, based on master merge `256858bc3ead08109bc34c1f75993aa8c3dd40eb`.
The following commits re-applied Q-189 changes on top of current master while retaining the Q-149 Lean preflight and journal implementation:
```text
73c49735a8139328609fbfde7db82258e14e23b4
7229bf56170ccbc641b2fe9850004811ce8bc787
22aaa4b58b249e330ff8f06192f3f14097f09f85
35d499a7a5c92494f638a07b599763e69a856085
025ea876178e08a32e2a84dc682763561b28b005
eac102da9fe69b0817f630dbe25949ba024f17c1
b45eb914dd6b9cddfc156d96a01990d562273eb0
ce7dcdf29303c70d97ff1e338a89957907b51691
d6637d54630f345a40e8f106fedc19853119120c
eff2ae04105cc8de96b0b4adabd1e38f361cb593
c670e180387644ebf778e262290943ff85a2f38d
4ca94774ed76373e8b20cf9afd5cd53839e48e41
31e19862e47e86f5ab56e33b186222620ef454bf
```
The Q-149 `checks/log_check.py` blob was already identical and was retained. The Tools Registry and AGENT_STATE append-only record were merged without dropping Q-149 material. Mainline-port validation is pending.

## Master merge receipt (2026-12-22)

Q-149 was merged to master as `256858bc3ead08109bc34c1f75993aa8c3dd40eb`.
The first post-merge `master` full gate completed its Rust/Lean/Verus/FFI preparation successfully and failed only because `checks/log_check.py` found that this real GitHub merge commit was not yet named in a journal sidecar.
This receipt records the exact merge commit; it does not suppress merge commits or weaken the backlog check. The next integration uses rebase-merge so the last commit in the branch is this journal update, avoiding a new unrecorded synthetic merge commit.

## Historical backlog hardening receipt (2026-12-22)

`ff77c270ba7fdc77adc265b45c8826dbd61ae463` adds pinned-commit detection and explicit skip for `head_after` snapshots that predate `lab/math_graph_scout.py`; newer snapshots still fail closed if required inputs are absent.
`b7be802c6ecf0bc92bddde68b345d4c8b16f7453` adds tests for a real pre-scout git commit and event receipt/ack behavior without a fake derived artifact.
AGENT_STATE update: 9a497d333fdabba84cab0c1e520122a176f17c47.
The previous journal receipt already names Q-149 master merge `256858bc3ead08109bc34c1f75993aa8c3dd40eb`. This sidecar update is intentionally the final branch commit, keeping journal coverage current.

## Executable source pinning receipt (2026-12-22)

`cf938dc71750a4bbdb931dacbe1a267a3eb9f5af` checks the pinned commit's `lab/math_graph_scout.py` and `lab/cf_common.py` bytes against the runtime sources before import; mismatched versions are explicitly skipped without a derived artifact.
`1d8fceaffc46e4929e99d2a0a0f1819d8b9fba01` tests a historical commit whose runtime scout source has changed.
AGENT_STATE update: 32115a1697276055188a83a8293e61e944b6fe34.
This sidecar append is the final branch commit, keeping the journal coverage anchor at HEAD.

## CLI JSON contract test correction receipt (2026-12-22)

`53f74228b9ba841c378067dc3ce54d8fca2ad25c` changes the postprocess-failure test to assert the preserved top-level `status == integrated`; production CLI behavior is unchanged.
AGENT_STATE update: deb96c7b830f90250edba0d80b25ce720d044334.
Run 50903593871 failed in `lab/tests` after all preparation/Lean/Verus/FFI steps succeeded. The changed test path is covered by a new full-gate run on the next branch head.