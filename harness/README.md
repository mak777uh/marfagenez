# Native harness registry

This directory is the machine-readable candidate inventory for the Windows-native harness-first architecture.

## Evidence meaning

The registry is deliberately conservative:

- `evaluation_order` is an order for investigation, not a quality ranking or a benchmark result.
- `transport_candidates` are documented integration surfaces, not verified support in an installed build.
- `host_installation_state=NOT_CHECKED_ON_TARGET_HOST` means the target Windows 11 machine has not been inventoried in this repository.
- `capability_state=DOCUMENTATION_REVIEWED_NOT_HOST_VERIFIED` distinguishes desk research from a successful local probe.
- `lifecycle_state=NOT_TESTED` and `isolation_state=NOT_VERIFIED` are hard blockers, not missing cosmetic metadata.
- Every candidate has `unattended_approval=NOT_APPROVED`. No candidate is eligible for unattended untrusted work.

The registry is not an installation manifest, it does not install or launch products, and it contains no local paths, credentials, profile contents or session data. Exact binary version/hash, profile/config/plugin digests and Windows host evidence belong in a later immutable profile record, after local H0 discovery and review.

## ACP v1 prototype

The first-party protocol/process transport prototype is documented in spec/ACP-ADAPTER-CONTRACT.md and implemented in src/Marfagenez.Harness.Acp/. It is tested against a child-process mock, not an installed harness. ACP is not a sandbox and the adapter is not approved for unattended work.

## Candidate progression

1. Run the read-only local discovery command in the root README on the target Windows 11 host. Keep its report local; do not commit it.
2. Review one exact installed version's official transport/API, session lifecycle, event coverage, cancellation/resume, permission modes, plugin model and credential handling.
3. Build a disposable profile for that exact version. Pin binary, configuration, plugins/extensions, skills and model/provider policy by digest. Do not copy secrets into Git.
4. Implement a thin adapter using the strongest native API. Keep the harness's inner loop, tools, context, memory, plugins and subagents native.
5. Pass H1 same-task correctness and observability checks; then H2 broker, H3 lifecycle and H4 OS-isolation gates. H1 success never implies H4 security approval.
6. Only a separate explicit gate decision can change `unattended_approval`; this verifier intentionally rejects any such change while the global H0-H4 policy is still pending.

## Verification

`pwsh ./run.ps1 verify` checks that the registry parses, its structure is compatible with the committed JSON Schema, candidate IDs exactly match the H0 discovery candidate set, candidate order is unique and complete, all source links are HTTPS, and no candidate is silently marked installed, host-verified, isolated or approved.

The verifier performs explicit structural and policy-invariant checks against the schema's declared shape; it does not run a general-purpose JSON Schema engine or validate that upstream documentation is still current. The dated source audit and primary URLs remain the basis for claims.
