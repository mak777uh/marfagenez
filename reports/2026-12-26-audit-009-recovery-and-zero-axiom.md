# Audit 009 — zero-axiom fixture and main-DB recovery drill

**Date:** 2026-12-26  
**Scope:** Gate 1 evidence; no Cycle-1 canary has been written and `g-sci-graph-dod` remains open.

## Zero-axiom constructive Lean fixture

Added `pilots/zero-axiom-lean/`:

- `ZeroAxiom.lean`: `theorem zero_axiom_nat_add_zero (n : Nat) : n + 0 = n := by rfl`
- pinned `lean-toolchain` `leanprover/lean4:v4.35.0`
- local `lakefile.toml` and `lake-manifest.json` (no external packages)
- `.gitignore` excludes `.lake/`

`scripts/verify-proof-checker.ps1` now verifies both the existing DEF-11 Mathlib pilot and this zero-axiom project through Workbench:

- `math proof verify p-zero ...` returned `ok:true`, `exit_code:0`, `recheck_exit_code:0`, `axioms:[]` (real Lean `#print axioms` → no axioms);
- verification artifact SHA: `133727820ef9db38b2ce516181c6912712c08366cf9ab52745dff8912e07e1c2`;
- canonical source SHA: `d769aab1be193d0eca678fce3452085057ec13b02d46a753d6e7db8a50987af5`;
- manifest raw SHA: `dd4dc4e29c90a0ee953f477e2970c3da34b954226a5eaade9988bf4f3459f914`;
- formalization approved by separate `cab-main`; acceptance produced `formal_axis=lean_checked`, `assumption_axis=unconditional`; zero-axiom chain passes the real checker script.

## Main-DB backup → restore → event rebuild → digest drill

Executed on the actual main database `C:\MarfagenezData\workbench.db` (63 events; **V1 scientific rows are still 0**, so this is a technical main-DB parity drill, not a post-canary real-scientific-row drill):

- backup: `C:\MarfagenezData\backups\20261226-audit009-recovery-drill`
- restored copy: `C:\MarfagenezData\recovery-drills\20261226-restored\workbench.db`
- event-rebuilt copy: `C:\MarfagenezData\recovery-drills\20261226-rebuilt.db`
- steps: `backup` exit 0 → `restore ... --to ...` exit 0 → `event rebuild ... --cabinet cab-main` exit 0 → `graph digest` comparisons.

Observed parity:

- source/main graph digest: `8ab2bee121de42ea812a6e4962414a4fbc1c8b1c99e7bf05984850006b2e1a49`
- restored graph digest: `8ab2bee121de42ea812a6e4962414a4fbc1c8b1c99e7bf05984850006b2e1a49`
- rebuilt graph digest: `8ab2bee121de42ea812a6e4962414a4fbc1c8b1c99e7bf05984850006b2e1a49`
- event rebuild: `ok:true`, `events:63`, `graph_v1_rows:0`, `object_link_mismatch:false`, `event_chain_ok:true`, `integrity_ok:true`, `foreign_key_problems:0`
- event-rebuild source/target graph digest: both `7a4edccfbea282f5f2aa9971682c65290bdf11be4d7eaf3fc4a4edaa12e6fd01`
- restored leaf graph counts: all V1 counts 0.

A repeatable script was added: `scripts/recovery-drill.ps1` (requires a fresh WorkDir; never mutates SourceDb; compares source/restored/rebuilt digests and records JSON summary).
The script was executed on a fresh `C:\MarfagenezData\recovery-drills\20261226-script-check` workspace and returned exit 0 with matching source/restored/rebuilt digests.

## Additional Gate-1 hygiene completed

- `--manifest-sha` is now mandatory for every Lean proof, including `--core-only` core Lean projects.
- Verification artifacts now record both `manifest_sha256` (raw file identity) and `manifest_canonical_json_sha256` (canonical JSON normalized hash); `lake-manifest.json` itself is still preserved byte-for-byte in the proof project.
- `run.ps1 verify-full` after these changes: **exit 0** — 308 Workbench + 60 role + 85 stress; Real Lean proof checker (DEF-11); **Zero-axiom constructive Lean fixture**; external Lean artifact replay; all seven Mathlib pilot targets PASS.

**Must be repeated after the real Cycle-1 canary has written scientific rows** before claiming real-scientific-data recovery.

## Remaining blockers (unchanged)

- real Cycle-1 canary and `g-sci-canary-cycle-1`;
- post-canary backup/restore/rebuild with non-empty V1 scientific rows;
- independent semantic review of formalization and owner sign-off;
- waiver/pin stale refresh, provider snapshot binding and other P1 items listed in `reports/2026-12-26-audit-009-p0-hardening-progress.md`;
- independent review and owner sign-off; main-DB scientific canary rows are still empty.

## CI confirmation

- GitHub Actions run **51934059005** on commit `4c8a568443a3cafa3961bbeb1be3637fd7c92d50`: **success** (Windows contract, Lean proof export/replay all green).

