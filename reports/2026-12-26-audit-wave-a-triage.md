# Audit Wave A triage and first fixes (2026-12-26)

The independent repository reviews were triaged against the code at `f333a9ebc9ad5290fbb9bbec472afdb1fbc15e2c`. These are the first verified fixes; the broader Wave A/B/C/D backlog is not claimed complete.

## Fixed in this pass

1. **Stale `run.ps1 mzf` binary (F-01).** The `mzf` lane now always runs the incremental `dotnet build`; build output is captured and shown only on failure, so machine consumers still receive clean CLI output.
2. **Proof toolchain pin substring (F-05).** `math proof verify` and `math proof replay-artifact` now require an exact `X.Y.Z` toolchain record, exact `leanprover/lean4:v<X.Y.Z>` `lean-toolchain`, and an exact parsed `Lean (version X.Y.Z, ...)` output instead of substring matches.
3. **Proof process argument interpolation (F-06).** Lean/lake commands now use `ProcessStartInfo.ArgumentList` with a pinned direct `.exe` and validated dot-separated module/declaration identifiers; no command string interpolation or shell wrapper.
4. **ContextBundle silently truncated (review finding 1).** Added `section_meta` with `returned_count`, `total_count`, `has_more` for inbox/checkpoints/decisions/accepted_results/events_since; events_since exposes `next_cursor`; top-level adds `truncated_sections`, `next_event_cursor`, and computes `has_more`/`complete` from both budget omission and SQL truncation. Existing array fields remain backward-compatible.
5. **Checkpoint ownership (F-08).** `checkpoint add --work-item` now requires a valid work item and only the current owner (running) or Main; foreign cabinets and closed work items are rejected. Summary must be non-empty.
6. **Message idempotency conflict (F-09, partial).** A duplicate key now returns `{duplicate:true}` only when sender, recipient, body, type and thread all match; a key reused by another message/sender now fails with an explicit conflict. The storage UNIQUE is still global rather than per-sender (schema follow-up remains).
7. **Regression coverage.** Workbench suite grew from 236 to **248** checks: exact toolchain pin rejection, message key conflict, inbox >10 and events >50 pagination honesty/next cursor, foreign/finished checkpoint rejection.

## Verification

- `run.ps1 verify`: **exit 0** — **289 Workbench + 60 role + 85 stress = 393 PASS**; **238 broker + 15 MCP + 111 ACP assertions PASS**.
- `scripts/smoke-role-matrix.ps1`: **37 PASS**.
- `run.ps1 mzf status` returns clean JSON as its first output after suppressed build diagnostics.
- Main DB untouched.

## Not yet done (do not treat as waived)

- **F-04 / result_ref resolution and typed acceptance:** requires an explicit design decision and migration; existing `test-result`/string refs remain accepted in tests.
- **F-07 / superseded goal deps:** requires owner choice on semantics; not changed.
- **F-02 streaming I/O, F-03 experiment crash reconcile, LabRunner isolation/env/seeds, F-11 run-success semantics:** open.
- **Literature:** persistent locator verification, rights-to-source binding, stance review transition, stale propagation: open.
- **F-12 restore closure/NTFS, F-13 environment manifest freshness, F-14 formalization authorship/reviewer separation, F-15 axiom/assumption witness, F-16 manifest-derived required list / verify --full:** open.
- **Message key per-sender migration:** open; current fix only fails closed on cross-sender reuse.







