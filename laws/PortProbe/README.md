# PortProbe — port probe for mcdoll/DynamicalSystems

Source: <https://github.com/mcdoll/DynamicalSystems> (commit `117e2b8`), Apache-2.0, author Moritz Doll.
Files under this directory are copied verbatim from upstream **except the `public import` paths**,
which are rewritten `DynamicalSystems.*` → `PortProbe.*` so the port does not collide with any
other module tree. Copyright and `Apache-2.0` headers are preserved in each file.

## Why the probe exists

`laws/lean-toolchain` pins `leanprover/lean4:v4.36.0-rc2`; upstream pins `v4.37.0-rc1`.
The probe answers one question: **how much of the Lyapunov/LaSalle development breaks on v4.36?**

## Result (2026-12-01)

8 files / 1673 lines, compiled bottom-up against mathlib `2ddf59c8` on Lean `4.36.0-rc2`:

| module | lines | errors | time | peak RSS |
|---|---|---|---|---|
| `PortProbe.Mathlib.Topology.LimitSet` | 60 | 0 | 3.2 s | 917 MB |
| `PortProbe.Mathlib.Topology.Antitone` | 55 | 0 | 4.7 s | 921 MB |
| `PortProbe.Stability.Basic` | 76 | 0 | 3.3 s | 730 MB |
| `PortProbe.Basic.NonAutonomous` | 150 | 0 | 4.7 s | 924 MB |
| `PortProbe.Mathlib.Analysis.Calculus.Flow` | 59 | 0 | 6.4 s | 1371 MB |
| `PortProbe.Basic.Autonomous` | 142 | 0 | 6.5 s | 957 MB |
| `PortProbe.Stability.Lyapunov` | 665 | 0 | 15.5 s | 1496 MB |
| `PortProbe.Stability.LaSalle` | 466 | 0 | 14.2 s | 1459 MB |

**0 errors, 0 warnings, 0 `sorry`.** Total 58.5 s wall, 1496 MB peak.

The toolchain gap turned out to be a non-issue here: every Mathlib module this closure needs
(`Mathlib.Dynamics.OmegaLimit`, `Mathlib.Analysis.ODE.Transform`,
`Mathlib.Analysis.Calculus.Deriv.MeanValue`, `Mathlib.Topology.Order.MonotoneConvergence`,
`Mathlib.Tactic.Peel`, `Mathlib.Dynamics.Flow`, …) already exists at `2ddf59c8` with compatible
signatures. No renames, no missing lemmas, no type changes were needed.

## How to rebuild

`lake env lean` does **not** honor nested `-o` paths (it writes a flat `A.B.C.olean` into the
build root), so the probe invokes `lean` directly with `LEAN_PATH` taken from lake:

```sh
cd laws
export LEAN_PATH=$(/root/.elan/bin/lake env printenv LEAN_PATH)
LEAN=/root/.elan/toolchains/leanprover--lean4---v4.36.0-rc2/bin/lean
$LEAN -o .lake/build/lib/lean/PortProbe/Stability/Lyapunov.olean PortProbe/Stability/Lyapunov.lean
```

`PortProbe` is **not** in `defaultTargets`, and no module under `Medium/` or `Legacy/` imports it.
