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

## F-013 (quadratic channels)

Second target on the same project/module: declaration `Medium.twoQuadraticChannels_ratio`, source `ChannelExponents.lean`.

- `lake build`, `#print axioms`, `leanchecker ChannelExponents` — exit 0;
- axioms: `[propext, Classical.choice, Quot.sound]`;
- artifact SHA-256: `458d33aa64eb691052166a3ff3cb429fab6f0a2c5256a44388761cd9dfa149a2`;
- elapsed about 101 seconds.

## BirthDeath (second module)

Target on `BirthDeath.lean` / module `BirthDeath`: declaration `Medium.geom_dist_sums_to_one`.

- `lake build`, `#print axioms`, `leanchecker BirthDeath` — exit 0;
- axioms: `[propext, Classical.choice, Quot.sound]`;
- artifact SHA-256: `a9412a7ba867ee8c4ef6715fb45b901e9f39b1cf0c6f8b03c920c6b5f843baef`;
- elapsed about 101 seconds.

The smoke script accepts `-Target f018|f013|birthdeath|linear-refute|quadratic-refute|geom-median|p-star|all` (default `all`) and runs the same real verification path for all seven declarations in `CheckAxioms.lean` across two modules.

## Remaining CheckAxioms declarations (all verified)

Additional targets verified with the same script (all `lake build`, `#print axioms`, `leanchecker` exit 0; axioms `[propext, Classical.choice, Quot.sound]` in every case):

| Target | Module | Declaration | Artifact SHA-256 |
|---|---|---|---|
| `linear-refute` | `ChannelExponents` | `Medium.twoLinearChannels_refute_count_law` | `fbe4035933b2fafb2a254d898e66dd066c98a0c9d2af1dc55d8b4f78e2d30753` |
| `quadratic-refute` | `ChannelExponents` | `Medium.twoQuadraticChannels_refute_count_law` | `cf745558ede4f7b8641d18c686c3ee8c009f17e59b54df24355c32cc97fabfdb` |
| `geom-median` | `BirthDeath` | `Medium.geom_median_rho` | `cd6caf1b691c5f54dc0411ebc445ebdc318b970c0ccad1db20636cdaed650eb5` |
| `p-star` | `BirthDeath` | `Medium.p_star_eq_rho_div` | `fc82453eca62caaeec963d580d777086e59dd01ca2115fec7d69808977520c9c` |

Combined with the first three targets, all seven declarations printed by the pilot `CheckAxioms.lean` have been independently rechecked by `leanchecker` in this local Mathlib cache environment. This is still a seven-declaration pilot, not proof of the full library.

Because the Mathlib replay commonly exceeds the previous 180-second limit, the default checker timeout is raised to 600 seconds; `MZF_PROOF_TIMEOUT_SECONDS` can override it. This smoke is optional and not part of deterministic `run.ps1 verify` because it depends on cached Mathlib build artifacts and is slow.
