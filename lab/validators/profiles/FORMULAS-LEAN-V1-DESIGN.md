# Prototype contract: formulas-lean-v1

**Status: PROTOTYPE PRESENT / NOT REGISTERED / NOT TRUSTED.**  
The file lab/validators/lean_candidate_runner.py is an experimental implementation of part of this contract. It is not a runnable validator profile, must not be listed in a task's validators, and must not call record_validation. It does not produce validation/v1.

## Implemented prototype surface

- Request lean-validation-request/v1 is strict-key JSON and the caller must supply the SHA-256 of the exact request bytes.
- Both base_commit and candidate_commit are full Git SHAs. The trusted checkout must be clean and exactly at base_commit; the candidate must descend from it.
- The runner source itself must byte-match its committed blob in the trusted base.
- Candidate diff is restricted to regular, non-executable .lean blobs inside laws/Medium/ or laws/Legacy/. The target module's source file must itself be changed by the candidate. Runner, profile, build config, toolchain and gate files are outside the allowed write set.
- Changed source is lexically scanned (comments and strings excluded) for sorry, admit, sorryAx, new axiom, any unsafe token and debug.skipKernelTC.
- The laws/ source overlay is extracted from the pinned base commit and only changed candidate Lean blobs are copied into it. Candidate files are never executed as host shell commands.
- Bubblewrap is mandatory. There is no unsandboxed fallback. The child requires user, IPC, PID, network and UTS namespaces explicitly (not the optional userns-try mode), clears the inherited environment before adding a small allowlist, drops capabilities, sees a read-only source tree and package cache, and gets a separate writable build directory. The scratch /tmp tmpfs is capped at 1 GiB. The runner applies wall/CPU/address-space/file-size/file-descriptor/process limits and caps retained log output.
- lake build and lake build Legacy run in the isolated candidate project.
- A helper requires the target to be a Lean theorem declaration (ConstantInfo.thmInfo), asks Lean's collectAxioms for the declaration's transitive axiom closure, rejects unsafe target declarations, and checks exact definitional type equality by elaborating example : (pinned statement) := @declaration.
- Output is a mechanical-only lean-runner-result/v1 report plus a log hash. It is not a Control Plane Validation record.

## Required inputs and trust roots before registration

- A separately provisioned and independently verified Linux sandbox image digest; bubblewrap version/binary digest and user-namespace policy.
- Externally anchored hashes for the Lean toolchain installation and the entire dependency/cache environment. A version string and Git package revisions alone do not establish binary or prebuilt .olean integrity.
- A trusted package-cache construction procedure. The current prototype checks package Git revisions, rejects ordinary dirty package checkouts and requires the Mathlib build cache, but does not prove the integrity/provenance of prebuilt .olean files or of the host's Lean binaries. This is a blocking gap.
- A hard total disk quota/cgroup policy for the candidate build tree. The prototype caps the sandbox scratch /tmp at 1 GiB and limits individual file size and process resources, but does not impose a strict aggregate disk quota on .lake/build.
- An independent red-team review of namespace/mount behavior, symlink/hardlink/path handling, process/file-descriptor inheritance, output races, filesystem exhaustion, macro/plugin execution and kernel escape attempts.
- Negative fixtures for every policy branch, positive fixtures for Medium and Legacy, deterministic replay tests and an end-to-end run on the exact target runner image.
- An immutable profile manifest pinning runner source hash, gate hash, Lean/toolchain and dependency roots. The image/cache hash must come from trusted provisioning, not from the candidate.
- A trusted caller identity that supplies the request hash and immutable statement/source pins. A CLI flag alone is not authentication.
- Validation service transport must be protected; the existing actor="validation-service" string check is not cryptographic authentication.

## Exact checks still required

1. Bundle intake: exact hashes, safe path resolution, symlink/hardlink escape prevention, size and aggregate resource limits.
2. Protected scope: candidate cannot replace runner/profile/checks/run.sh/laws/lakefile.toml/lean-toolchain/lake-manifest.json or trusted gate files.
3. Build target module and full impacted dependency closure using the pinned dependency environment.
4. Reject proof holes, user axioms, unsafe declarations and kernel bypass options; inspect transitive #print axioms/collectAxioms result against a reviewed allowlist.
5. Statement identity: exact declaration type must match pinned normalized statement; reject weakening, hidden premises and drift.
6. Capture target full name/type hash, source file/range, dependency closure, axioms, base/candidate tree, runner/profile/image/toolchain/cache hashes and complete logs.
7. Separate mechanical result from independent Lean steward's semantic review and main's Decision.
8. Emit a validation/v1 record only from a separately authenticated validation service after all checks and provenance validation; this prototype intentionally cannot do that.

## Result taxonomy

- mechanical_passed: prototype checks completed; not acceptance.
- policy_violation: candidate outside the source allowlist or direct banned syntax found.
- proof_hole: desired taxonomy for a registered profile; current prototype may surface direct holes as policy_violation and transitive sorryAx as axiom_policy_violation.
- statement_drift: the exact statement check fails.
- axiom_policy_violation: unapproved axiom in the target's transitive closure.
- build_failure: Lean/Lake compilation failed; not a scientific refutation.
- environment_failure: pinned toolchain/dependency/sandbox unavailable or trust preconditions fail.
- timeout: resource budget exhausted.
- needs_data: statement is not yet mathematically/semantically ready; return to formula workcell.

No result above may map to scientific refuted. mechanical_passed is not proof_closed, verified_in_model, empirical support or human acceptance.

## Prototype invocation

See lab/validators/lean_candidate_runner.py --help. Invocation requires a request file with external SHA-256 pin, a clean trusted checkout, installed pinned toolchain/package cache, Bubblewrap and a new output path whose parent already exists. The command is a developer experiment only; do not put it into routine agent loops or Control Plane profiles until every blocking item above is closed.
