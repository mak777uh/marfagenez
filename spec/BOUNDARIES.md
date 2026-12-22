# Boundaries and write policy

## Immutable archive
`marfagenez1/**` is read-only. Expected subtree SHA: `9b873e3ba446b1f8f33e2a19b80f55d4795318fc`. No formatter, test, generated output, runtime or cleanup command may write there.

## Active write scope
P0 permits changes only to the new root policy files and the following active paths when explicitly needed: `.github/workflows/`, `ADR/`, `spec/`, `src/`, `python/`, `math/`, `evals/open/`, `cases/`, `scripts/`, `tests/`, `docs/`.

Do not create a new top-level mirror of legacy `core/`, `lab/`, `kg/`, `laws/`, `literature/`, `results/`, `verus/` or `.coord/`. Add code only as required by a passing vertical slice.

## Runtime data
Database, WAL/SHM and CAS objects live outside the repository at `MARFAGENEZ_HOME`, defaulting to a local profile path. Network shares and cloud-synced folders are not authoritative storage.

The policy file is not a security boundary by itself. Worker writes must be mediated by the kernel and progressively enforced with Windows identity/ACL isolation.