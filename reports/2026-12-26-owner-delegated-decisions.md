# Owner-delegated technical decisions (2026-12-26)

The owner delegated the engineering-policy choices from the independent audits. Decisions below favour long-lived, fail-closed operation over convenience; none loosens a scientific gate.

## D1. Typed work results at acceptance

`work accept` now requires `result_ref` in the explicit form `<kind>:<id>`. Supported kinds: `artifact`, `proof`, `verification`, `assertion`, `passage`, `sci_work` (V1), `lit_work` (legacy V0 publication work), `run`. Opaque strings (including `test-result`) are rejected. An `artifact:<sha256>` reference must exist in both the artifact table and CAS, and the CAS bytes are re-hashed against the SHA-256 at acceptance time. Other kinds must resolve to an existing row in their owning table. Historical already-accepted rows are not rewritten; the rule applies to new acceptance.

Implementation: `src/Marfagenez.Workbench/WorkResultRefs.cs` and `WorkAccept`.

## D2. Scientific acceptance stays fail-closed

Math Assertion acceptance remains restricted to the validated Lean path for non-definition/non-axiom/non-assumption assertions, with approved formalization and a verified, revision-bound proof. Computational, empirical, literature and mixed evidence policies are not approximated by loosening this gate; each gets an explicit policy and tests before it can accept. Definitions/axioms/assumptions remain their own administrative categories and are not represented as Lean-verified theorems.

## D3. Superseded goals do not silently satisfy dependencies

A dependent goal must not become ready merely because its prerequisite was marked `superseded`. The long-term rule is an explicit dependency remap (or replacement goal) with an auditable record; until remapped the dependent goal stays blocked and health should expose the unresolvable dependency. This is recorded as a policy decision; the CLI remap/warning implementation remains follow-up work.

## D4. Fast verify vs full verification

`run.ps1 verify` stays the fast deterministic gate. A separate `verify --full` (or nightly/pre-release script) will run the real Lean proof-checker export/replay plus needed Mathlib smoke. Mandatory Mathlib cache builds are not put into every incremental verify; the proof-checker path remains covered in CI.

## D5. Frozen Broker/ACP

Broker/ACP remain frozen integration tracks until the single-agent scientific path justifies unfreezing; the existing suites remain part of verification while they stay green. No live DSH↔Broker named-pipe claim is made. Before unfreezing, run a fresh live smoke and re-audit.

## D6. Lab runner trust boundary

LabRunner is treated as a trusted local runner, not a sandbox. Streaming I/O, environment/seeds application, crash reconciliation, Job Object/limits and cleaned environment are prerequisites before large/untrusted experiments; full OS-boundary assurance requires independent security review. Do not describe current LabRunner as sandboxed.

## Immediate follow-up order

1. Finish Wave A durability: result_ref typed acceptance tests, streaming I/O, experiment crash reconciliation.
2. Message idempotency per-sender schema migration.
3. Literature persistent locator/rights/review/stale work.
4. Full Lean/Mathlib verification lane and remaining documentation/manifest freshness.






