# DEF-11 core Lean pilot — provenance

- **Source:** `marfagenez1/laws/Medium/Organization.lean` (read-only archive, not executed from there).
- **Archive snapshot:** commit `6cacb8f7d13f7c2675c3c529e033e4782a521ccb`; tree `9b873e3ba446b1f8f33e2a19b80f55d4795318fc` (see environment-manifest).
- **Copied source SHA-256:** `d48b149df798bbb64b2d8b74352708e949b00ca3a4133c89952a56ad857f5855` (48,172 bytes; 713 lines).
- **Legacy record note:** old `definitions.jsonl` entry for DEF-11 contains `lean_sha256: e03fcb6622…`, which does **not** match the archived source file above. Legacy hashes are hints, not current proof provenance; only this copy's SHA-256 is used in the new pilot.
- **Toolchain:** `leanprover/lean4:v4.35.0` (commit `eb6cafb7290e8bd5f2937522d8d804f58f02bafc`, Windows x64). Installed under `%USERPROFILE%/.elan/toolchains`; pinned in `lean-toolchain`.
- **Imports:** none (core Lean; no Mathlib).
- **Checks run:** `lake build`; `lake env lean CheckAxioms.lean`; `lake env leanchecker Organization`; `lake env leanchecker --fresh Organization`.
- **Result:** build/pass; all six inspected declarations depend only on `[propext, Quot.sound]`; no `sorry`/`axiom`/`native_decide` occurrences in the copied source; checker exits 0.
