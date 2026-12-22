# Research-cycle receipt hardening — append-only receipts

This follow-up closes one representation ambiguity discovered during review of the implementation branch.

- `144dd66d423298a53f186b08c9a4c893ee3c35ed` — the validator now rejects a `checked_no_match` entry that points both its query log and its source/index snapshot at the same artifact path. The two artifacts are checked independently against manifest hashes and actual committed bytes.
- `4e6aad6a1a3bc7a313529e59a9850973ba1b8916` — add a regression test for the shared-path bypass.

No scientific status, task profile default, review decision or integration authority is changed.
