

## 2026-11-30 — A1 — organ negative-energy repair guard

- Candidate branch: `audit/audit-merge-2026-11-30`; base: `712acf48b4923eb517bd642dc5f54e61d7e0a78e`.
- `Part::step` now leaves non-positive energy untouched instead of clamping a negative balance to zero when repair was requested.
- Added a regression test for both zero and positive skin-repair requests after maintenance exhausts energy.
- Validation: not executed here; run `bash run.sh test exp` on the exact integrated HEAD. Check stored organ-line hashes before accepting any changed recorded trajectory.
