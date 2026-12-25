# F-018 / F-013 Mathlib pilot — provenance

- **Sources copied read-only from archive `marfagenez1/laws/Medium/`:**
  - `ChannelExponents.lean` SHA-256 `146298047c616948fafdacafaef9f14e48fb2eabb5aa84acbf9ce5dd54b85bec`
  - `BirthDeath.lean` SHA-256 `e9cdf920c9321885375d84e89af3cf940ab15b7808e4fe51b9d1d653fc4558f0`
- **Archive snapshot:** `6cacb8f7d13f7c2675c3c529e033e4782a521ccb`.
- **Toolchain:** `leanprover/lean4:v4.35.0` (commit `eb6cafb7290e8bd5f2937522d8d804f58f02bafc`), Lake from same toolchain.
- **Mathlib pin:** tag `v4.35.0`, revision `56a005855ea17e0b0958f73ec801ae140b0a1679`, URL `https://github.com/leanprover-community/mathlib4`.
- **Dependencies:** mathlib plus plausible, LeanSearchClient, importGraph, proofwidgets, aesop, Qq, batteries, Cli (resolved by `lake update` against tag v4.35.0).
- **Cache:** `lake exe cache get` completed with exit 0; cache `.ltar` files downloaded/decompressed (9031 files reported present).
- **Pilot files:** `ChannelExponents.lean` and `BirthDeath.lean` are byte copies of archived sources; `CheckAxioms.lean` prints axioms for the target theorems.
- **Status:** `lake build` and `lake env lean CheckAxioms.lean` passed (exit 0); all inspected declarations depend only on `[propext, Classical.choice, Quot.sound]`. No `sorry`/`axiom`/`native_decide`/`unsafe` occurrences in copied sources. Not accepted graph records until the Graph V1 implementation.
