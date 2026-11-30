

## 2026-11-30 — A1 — organ negative-energy repair guard

- Candidate branch: `audit/audit-merge-2026-11-30`; base: `712acf48b4923eb517bd642dc5f54e61d7e0a78e`.
- `Part::step` now leaves non-positive energy untouched instead of clamping a negative balance to zero when repair was requested.
- Added a regression test for both zero and positive skin-repair requests after maintenance exhausts energy.
- Validation: not executed here; run `bash run.sh test exp` on the exact integrated HEAD. Check stored organ-line hashes before accepting any changed recorded trajectory.

## 2026-11-30 — A2 — checked Part constructor and open semantics question

- Added additive `Part::checked_new(q, decay, cost) -> Option<Part>`; legacy `Part::new` and public fields remain unchanged.
- Validation domain: finite `0 < q <= 1`, finite `0 <= decay < 1`, finite `cost >= 0`.
- Added boundary/rejection unit cases. No Chain/Division death behavior changed; Q-029 records the unresolved semantic question.
- Validation: not run here; exact-head `bash run.sh test exp preflight` remains required.
