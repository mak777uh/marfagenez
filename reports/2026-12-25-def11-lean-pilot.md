# DEF-11 Lean pilot — 2026-12-25

**Project:** [pilots/def11-organization/](../pilots/def11-organization/)
**Toolchain:** Lean 4.35.0 (pin), Lake 5.0.0-src+eb6cafb, Windows x64.
**Source:** read-only archive copy (`marfagenez1/laws/Medium/Organization.lean`), SHA-256 `d48b149d…`.

## Commands and results

```powershell
cd pilots/def11-organization
lake build
lake env lean CheckAxioms.lean
lake env leanchecker Organization
lake env leanchecker --fresh Organization
```

- `lake build` → `Build completed successfully`.
- `#print axioms` for `organization_iff_organizationB`, `raf_organization`, `raf_catalyst_dropped_rejects`, `closed_not_selfmaintaining`, `union_not_organization`, `raf_food_b_organization` → each `[propext, Quot.sound]`.
- `leanchecker Organization` and `--fresh Organization` → exit 0.
- Source has no `sorry`, `axiom`, or `native_decide` occurrences.
- Actual namespace is `Medium.COT.*` (not `Medium.*` as in old record); old `lean_sha256` does not match the archived file. See [PROVENANCE](../pilots/def11-organization/PROVENANCE.md).

**Status:** real kernel-checked DEF-11 pilot passed; `accepted`/graph record not yet created until Graph V1 implementation.
`Mathlib` cache/pin for F-013/F-018 remains to be checked separately.
