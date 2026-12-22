# Research-cycle receipt integration test fix — 2026-12-22

Branch: `ext/MATH-CYCLE-RECEIPT-IMPLEMENTATION-002`.

## Finding

The hosted full repository gate reached `lab/tests` and failed. Inspection of the new
`SubmissionReceiptIntegrationTest` fixture found that it computed the trusted immutable
TaskVersion SHA-256 but left the receipt's `task_version_sha256` at the placeholder
value inherited from the unit-test fixture. The validator correctly rejected that
mismatch; the positive integration tests were testing an invalid receipt.

## Fix

- Set `self.receipt["task_version_sha256"]` to the actual `self.task_sha` before
  serializing/uploading the receipt.
- No production validation was weakened or changed.
- Commit: `aa456b9c0bc9ae4a88e8bfc86dbb28772d8fd4b8`.

## Validation boundary

The previous full gate failed in `lab/tests`; this is the identified fixture defect.
A fresh `verification-fast` and full gate on the updated PR HEAD are required before
merge. No passing result is claimed by this receipt.
