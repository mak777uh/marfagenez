# Lean 4.35.0 pin and mathlib cache check — 2026-12-25

## Pin

- Installed with `elan toolchain install leanprover/lean4:v4.35.0`.
- `lean --version` → `Lean (version 4.35.0, x86_64-w64-windows-gnu, commit eb6cafb7290e8bd5f2937522d8d804f58f02bafc, Release)`.
- Lake → `5.0.0-src+eb6cafb`.
- Installed at `C:\Users\Admin\.elan\toolchains\leanprover--lean4---v4.35.0`.

## Mathlib cache probe

- Project: `C:\MarfagenezData\pilots\mathlib-probe-435` (`lean-toolchain` v4.35.0).
- `lake update` resolved `mathlib` tag `v4.35.0`, revision `56a005855ea17e0b0958f73ec801ae140b0a1679`, and dependencies; exit 0.
- `lake exe cache get` → exit 0; log ended with `No files to download` / `Already decompressed 9031 file(s)`; cache `.ltar` directory `%USERPROFILE%\.cache\mathlib` approx 0.42 GB, mathlib package build tree has 112,359 `.lean`/olean-side files.
- The throwaway `Probe.lean` compile failed because the test file contained a literal `\n` from a PowerShell quoting mistake; this is not a Lean/mathlib cache failure. It is not counted as a pass.
- The real F-018/F-013 pilot build uses the same cached mathlib packages via a directory junction; see its report.

## Consequences

- `leanprover/lean4:v4.35.0` is the active formal toolchain pin (see `environment-manifest.json`).
- Mathlib pin for V1 pilot: tag `v4.35.0`; any stored proof record must record this tag/rev and manifest/hash.
- Next: compile/copy proofs for F-018 and F-013 and record the actual `#print axioms` result.
