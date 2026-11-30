# Handoff report — audit merge 2026-11-30

**Status:** candidate implementation committed on an isolated branch; not merged into `master`, no PR opened.

## Exact base and branch

- Base/current master at the time of rebase: `a5d81f55bdd0e64cfabc047b7ebfd0eabbb54b2d`
- Branch: `audit/audit-merge-2026-11-30-rebased`
- Implementation HEAD before this report: `74247fb5d280f214cdc4a39eb802eaa2c384dc8d`
- The five implementation commits below are based directly on that master. The branch is a direct descendant of the stated base with no behind commits; the handoff report itself is a separate documentation commit.
- Old branch `audit/audit-merge-2026-11-30` is stale and diverged from the current master (17 commits ahead and 14 behind at the last comparison). **Do not merge the old branch.** Use only the rebased branch above.
- All work described below is on the audit branch. `master` was not changed by these commits.

## Commits on the rebased branch

1. `4ba935cdfc4cbde149a0134e45e187885d4d95ed` — `fix(organ): preserve negative energy and validate Part inputs`
2. `6bbe126edc4c246cb84b339b0c89e90bdd8cd8d7` — `fix(build): make Lean FFI strict and gate checks current-master safe`
3. `08ed883da22f4fdfa5a4b48a029ce4e968e921fb` — `docs(research): narrow closure-world and EXP-4106 claims`
4. `a45ade91b1814a4696d31832a40586e980f73722` — `fix(kg): refresh reachability snapshot on current master graph`
5. `74247fb5d280f214cdc4a39eb802eaa2c384dc8d` — `fix(kg): recompute reachability rows from current master graph`

This report is added in a follow-up commit after the five implementation commits.

## Changes and review notes

### Organ model

- `Part::step` no longer allows a repair request to turn an already-negative energy balance into zero. This preserves the later death check.
- Added `Part::checked_new(q, decay, cost) -> Option<Part>` with finite/range checks: `0 < q <= 1`, `0 <= decay < 1`, `cost >= 0`.
- Added two Rust regression tests. The documented source-test count moves from 481 to **483**; the docs/protocol counters on this branch were updated accordingly.
- Legacy `Part::new` and public fields are retained for compatibility.
- Q-029 is open: the intended death semantics for negative energy in `Chain` and `Division` remain unresolved. Those models were not changed.

### Lean FFI build contract

- `MARFA_LEAN_STRICT=1` forbids silently falling back to the zero-return stub in the gate; non-strict development builds retain the fallback.
- The build script now fails closed when it cannot read or write the generated Lean C file, when the constructor marker is already present, or when the second GCC compile fails.
- Toolchain discovery prefers the prefix returned by the selected Lean executable and sorts its fallback scan deterministically.
- Cargo watches `MARFA_LEAN_STRICT`, `PATH`, and `HOME` via `rerun-if-env-changed`, so cached stub selection cannot silently survive an environment switch.
- Strict mode is applied to gate Rust test/build steps and serialized FFI tests.
- Added `checks/lean_build_constructor_fail_closed.sh`, which injects a failure on the second GCC call and expects the build to fail.

### Lean theorem audit

- Current master had already removed the three direct assumption-return placeholders from `laws/Medium/Learning.lean`; the rebased branch deliberately preserves that mainline implementation and does not rewrite the Lean file.
- Added `checks/lean_tautology.py`, a narrow syntactic detector for declarations whose conclusion text is identical to a named hypothesis and whose whole proof term is that hypothesis. It is **not** a general Lean parser, proof-quality checker, or semantic tautology detector.
- The detector self-test runs automatically before its scan. Current-master allowlist is empty.
- Both new checks are listed in `PROTOCOL.md`.

### Research wording

- Closure-world candidate C is described as a linear capacity ODE. For fixed positive parameters its stationary level is `C*=C0/(1+tau*gamma*D)`; the gamma threshold is a crossing of the exogenous `Cmin`, not an established bifurcation.
- Q-027 is marked answered consistently with the answer table (“parameter pole, not a bifurcation”).
- EXP-4106 prose is limited to the wear-erase/R model: early P3 contrast +25.8333 T90 [14.4146, 45.1687], directional p=0.00049975; late P2 contrast −3 [−4.08333, 15.8396], Holm p=0.145927. The late contrast is unconfirmed; equivalence is not established.
- No raw experiment estimates or result artifacts were changed.

### KG reachability snapshot

Recomputed from the **current master** `a5d81f55` source files `kg/nodes.jsonl`, `kg/graph.json` and the frozen legacy-isolation allowlist:

| Measure | Current snapshot |
|---|---:|
| Nodes | 1,206 |
| Edges | 915 |
| Conclusion nodes audited | 163 |
| Reachable | 6 |
| No-link | 133 |
| No-source | 11 |
| Legacy isolated conclusion rows | 13 |
| Total isolated graph nodes | 114 |
| Legacy isolates still isolated | 110 |
| New isolated graph-node IDs | `L-109`, `L-110`, `L-111`, `L-112` |

The four new isolated nodes are hypothesis-level literature-extract claims with source/artifact metadata but no graph relations. They remain `no-link`; no support edges were fabricated from source references. The reachability generator now emits the ID lists, and the regression test checks that the Markdown renderer preserves the source-bearing isolated ID and explanation.

No node, edge, claim text, epistemic status, literature-map cell or experimental artifact was changed by this reachability refresh.

## CI and test status at report preparation

Hosted workflow run for implementation HEAD `74247fb5`:

- [GitHub Actions run 46372386896](https://github.com/mak777uh/marfagenez/actions/runs/46372386896)
- Last observed state: **in progress**.
- Checkout, Rust toolchain, Rust cache, Python, Verus installation, Lean installation, Lean cache, ShellCheck and Python YAML dependency steps succeeded.
- `Validate workflow contract` succeeded.
- `Verify Lean FFI feature selection` was still in progress at last check; serialized FFI tests and full `run.sh all` had not yet completed.
- Do not treat this as a green full gate until the run concludes successfully on the exact final branch HEAD.

The WSL-local gate was not run from this editing environment. Hosted CI is the authoritative execution evidence here.

## Required integration verification

After the main agent has reviewed the diff on the exact integrated HEAD, run:

```bash
python3 checks/lean_tautology.py --selftest
python3 checks/lean_tautology.py
bash checks/lean_build_constructor_fail_closed.sh
bash checks/stub_links.sh
python3 -m unittest checks.test_kg_reach
python3 tools/kg_reach.py --write
git diff --exit-code -- kg/reachability-report.json docs/KG-REACHABILITY.md
bash run.sh all
```

Also verify that the rebased branch still has `master` as its merge base before merging. If master moves again, rebase the candidate onto the new HEAD and re-run the full gate; do not force-push or merge the stale original audit branch.

## Ownership and merge boundary

- No PR was opened.
- No commit was pushed to or merged into `master` by this work.
- The main agent should review the five implementation commits and this report, resolve any concurrent changes, and perform the eventual integration/push.
