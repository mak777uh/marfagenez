

## 2026-11-30 — A1 — organ negative-energy repair guard

- Candidate branch: `audit/audit-merge-2026-11-30`; base: `712acf48b4923eb517bd642dc5f54e61d7e0a78e`.
- `Part::step` now leaves non-positive energy untouched instead of clamping a negative balance to zero when repair was requested.
- Added a regression test for both zero and positive skin-repair requests after maintenance exhausts energy.
- Validation: not executed here; run `bash run.sh test exp` on the exact integrated HEAD. Check stored organ-line hashes before accepting any changed recorded trajectory.

## 2026-11-30 — A2 — checked Part constructor and open semantics question

- Added additive `Part::checked_new(q, decay, cost) -> Option<Part>`; legacy `Part::new` and public fields remain unchanged.
- Validation domain: finite `0 < q <= 1`, finite `0 <= decay < 1`, finite `cost >= 0`.
- Added boundary/rejection unit cases. No Chain/Division death behavior changed; Q-029 records the unresolved semantic question.
- Validation: not run here; exact-head `bash run.sh test exp preflight` remains required.

## 2026-11-30 — A3 — Lean FFI build is fail-closed in the gate

- The optional stub remains available for ordinary development builds. Setting `MARFA_LEAN_STRICT=1` makes every `write_stub` fallback fatal.
- The second GCC compile (after appending the runtime constructor) now fails the build on either a non-zero exit or process-spawn error; it can no longer continue with an object missing the constructor.
- Toolchain discovery prefers `lean --print-prefix`; the compatibility scan fallback sorts roots and entries deterministically.
- The normal gate's Rust test/build steps, the Lean-FFI feature probe and hosted serialized FFI step set strict mode. The explicit no-Lean stub test remains non-strict by design.
- Added a PATH-shim regression script for failure on the second GCC invocation and wired it into the experiment audit lane.
- Validation: not run in this environment. Required: `bash checks/lean_build_constructor_fail_closed.sh`, `bash checks/stub_links.sh`, `bash run.sh lean dispatcher build exp`.

## 2026-11-30 — A4 — Learning identity theorems are placeholders, not laws

- Renamed the three direct hypothesis restatements with a `placeholder_` prefix and rewrote their docstrings to state their exact evidential status.
- Kept `learning_reduces_noise` unchanged; it is a substantive inequality proved from the exponential definition and positive parameters.
- Added `checks/lean_tautology.py`: scans Lean theorem/lemma declarations for a proof consisting solely of a hypothesis whose proposition is identical to the conclusion; has an explicit three-entry allowlist and a self-test.
- Wired the detector into the `lean` gate section. No KG claim evidence reference was found for the old theorem identifiers in the reviewed node registry.
- Validation: not executed here. Required: `python3 checks/lean_tautology.py --selftest`, `bash run.sh lean reach preflight`.

### A4 follow-up — repair detector escaping and declaration boundary (2026-11-30)

- Corrected Python regex/newline escaping in `checks/lean_tautology.py`.
- The parser now bounds each theorem declaration by the next theorem/lemma and permits the namespace terminator after the final declaration; its self-test includes that final-declaration case.
- This follow-up corrects the detector implementation; it does not change the three placeholder declarations or the Lean model.
- Validation still requires execution of the detector self-test and full Lean gate.

## 2026-11-30 — A5 — correct closure-world candidate C terminology

- Replaced the unsupported phrase “bifurcation by gamma” with the fixed-D stationary solution `C*=C0/(1+tau*gamma*D)`.
- Recorded that the ODE is linear in C, C=0 is not invariant for positive C0/tau, and the gamma threshold is an intersection with the exogenous Cmin.
- Synchronized the Q-027 entry with the already-recorded answer table: “pole of the parameter, not a bifurcation.” The uploaded plan's “Q-027 open” note is stale relative to the repository.
- F-032 numerical values and conclusions were not changed.
- Validation: not executed here; run `bash run.sh preflight kg` and review claim-bound wording on the exact branch HEAD.

## 2026-11-30 — A6 — state EXP-4106 contrasts without overclaiming

- Replaced the broad “early repair prolongs life / late repair does not” prose with the exact wear-erase/R-model contrasts.
- Kept the reported P3 estimate and interval: +25.8333 T90 ticks [14.4146, 45.1687], directional p=0.00049975.
- P2 remains unconfirmed: −3 ticks [−4.08333, 15.8396], Holm p=0.145927; the text explicitly says equivalence is not established.
- No estimates, intervals, p-values, or underlying result artifacts were changed.
- Validation: not executed here; run `bash run.sh preflight exp` and verify claim-bound text against the saved analysis artifacts.

### A3 follow-up — avoid copying the warmed Cargo target into the failure probe (2026-11-30)

- The constructor-failure probe runs in the exp lane after the main Rust build. It now removes the copied `core/target` before starting its isolated `--target-dir`, avoiding a needless duplicate of the warmed release build.
- No source behavior or test assertion changed.
