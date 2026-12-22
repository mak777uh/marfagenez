# VERIFY-GATE-FIX-FORWARD-2026-12-22

## Cause

The Verification Plane selftest was wired into the canonical `run.sh` as
`python3 lab/cli/main.py verify selftest --json`, but the two derived gate
records were not refreshed:

- `checks/gate_protects.py` enumerates the new `lab/cli/main.py` invocation,
  while `lab/gate-protects.json` did not yet name that protected instrument.
- `docs/GATE-COVERAGE.json` retained the previous SHA-256 for `run.sh`.

This produced the hosted preflight failures `gate_protects` and
`gate_coverage_fresh` on the earlier PR #27 run. No gate was disabled,
weakened, or bypassed.

## Fix-forward

- Registered `lab/cli/main.py` as a named, human-reviewed protected object;
  registry now contains 304 entries.
- Refreshed only the `run.sh` input digest in `docs/GATE-COVERAGE.json`;
  census values remain unchanged because this CLI invocation is not a
  `checks/*.py` gate instrument.
- The implementation commits are:
  - `62d874fa9c254e8ddeabf06804a177467d1e4b91` — refresh coverage artifact.
  - `45769924394f2eee5c82bf8f47722511ec8dc781` — register CLI selftest.
  - `601636898d4170532d8e91e9c8e83706cb4104b8` — preserve the registry's one-space JSON formatting.
  - `8a34fadcaaaa62ab2b908ce7a4cde1effb33312a` — record the review basis for the new instrument.

## Validation boundary

The prior hosted gate failed specifically at the two stale derived records.
The updated branch must pass a fresh hosted `verification-fast` and the
canonical full `gate` on its new HEAD before PR #27 can be merged.
No test success is claimed by this receipt; the new hosted verdict is pending.
