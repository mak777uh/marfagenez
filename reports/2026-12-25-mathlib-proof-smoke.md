# Mathlib multi-module proof smoke (2026-12-25)

Optional network/cache-dependent Lean check: `./scripts/smoke-mathlib-proof.ps1`

- Project: `pilots/f018-f013-lean`
- Module: `ChannelExponents`
- Declaration: `Medium.twoLinearChannels_ratio`
- Toolchain: pinned Lean 4.35.0 / Mathlib rev `56a005855ea17e0b0958f73ec801ae140b0a1679`
- Source SHA-256: `146298047c616948fafdacafaef9f14e48fb2eabb5aa84acbf9ce5dd54b85bec`
- Manifest SHA-256: `c90f26e467298bba7b045c2fb6089f8950514c34e3f47d4275198391896f8e8e`

Observed 2026-12-25 on the local Windows machine:

- `lake build` passed;
- `#print axioms` passed with `[propext, Classical.choice, Quot.sound]`;
- `leanchecker ChannelExponents` passed (exit 0);
- verification artifact SHA-256: `7e3059a5ceb3e7d4f5d1349fce1b971766db77994e02f27c1be6f2bbef593059`;
- elapsed about 209 seconds with `MZF_PROOF_TIMEOUT_SECONDS=900`.

Because the Mathlib replay commonly exceeds the previous 180-second limit, the default checker timeout is raised to 600 seconds; `MZF_PROOF_TIMEOUT_SECONDS` can override it. This smoke is optional and not part of deterministic `run.ps1 verify` because it depends on cached Mathlib build artifacts and is slow.
