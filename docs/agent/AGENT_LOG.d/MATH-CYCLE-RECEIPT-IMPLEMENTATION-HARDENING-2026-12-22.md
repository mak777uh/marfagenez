# Research-cycle receipt runtime hardening — append-only commit receipts

Branch: `ext/MATH-CYCLE-RECEIPT-IMPLEMENTATION-002`.
The original implementation commits are recorded in `MATH-CYCLE-RECEIPT-IMPLEMENTATION-2026-12-22.md`; the distinct query/snapshot fix is recorded in `MATH-CYCLE-RECEIPT-EDGE-CASE-2026-12-22.md`.

This entry closes the subsequent hardening batch:

| Commit | Change |
|---|---|
| `74ee02f5ec0a748cc38b32292e2ea89cefa050a0` | Remove a silent exception from query/snapshot path validation. |
| `9bf88ceae0913a0981110a7c4cc406d95a0f14c1` | Install the JSON Schema validator in the hosted full-gate Python environment. |
| `597c261d537e775c4335e1656f79741d68313b00` | Validate the actual uploaded ArtifactStore blobs and trusted upload metadata rather than checkout paths. |
| `6fdfe85b0094fb0d93f5f6eb287609aa6a6a3628` | Pass the trusted ArtifactStore from the main submission validator. |
| `90ec47bcd45a305b4e57b7f939e2f03178f46830` | Require the canonical receipt path in the immutable task write scope at publication. |
| `6dc61639414f0bf298326dfc99d28566d9e56f51` | Test publication rejection for missing scope and wrong department. |
| `2fcfeb0a35c9fd0756f62a6364ca0d69320b7cc8` | Refuse worker entry when an opt-in task has no authorized receipt path. |
| `28115aa14a92ace495a59fcf17b56d5b59505f0b` | Expose the exact receipt path and scope requirement in the research-cycle contract. |
| `07b6c94170565c202f617156d903936e33b4acb2` | Print the pre-authorized artifact path in worker terminal context. |
| `edecf0e9a46db0dbe4d1c48a91dedd01fccaecc3` | Test early worker-entry refusal without the reserved path. |
| `12af6f01866c15ab04a6f19bc156ee31a2ac171a` | Replace Git-tree fixtures with a real temporary ArtifactStore integration test and decoy checkout files. |
| `3c17e4f2db6ec1facea61c0a52c4f5d5ea0d8ba0` | Document the exact write-scope reservation in onboarding. |
| `ea21b111a239ea1fbc0266d455eb3d7d2d9f036a` | Align implementation docs with ArtifactStore and the write-scope contract. |
| `4aa9a8a99f8df99fd80895303f0f70998a22231e` | Bound schema errors, SQLite failures and large-artifact reads; reject over-limit blobs before hashing. |
| `e49b1063d750a0f77aea8a8cc914eaa376e66794` | Harden evidence path validation against NUL bytes. |
| `d7110a9c1d60420acc80df56d658802dc619e64d` | Add NUL-path and positive checked-relevant receipt tests. |
| `2dca8d3818336b29e2cdd745a73daec981bf6347` | Test uploader ownership, metadata media type and receipt-size limits. |
| `19d66cc88d7bf0a2070a570701f2f4044ee859aa` | Align the oversized-receipt fixture with trusted metadata and clarify agent identity binding. |
| `a5a5374515a7bdd9f7fccebf21871ca5b9a75bad` | Reject actual NUL characters in receipt/evidence paths. |
| `6771da7219ae0b55c40a92e13b96784ea2a32b66` | State the Control Plane identity trust boundary accurately in documentation. |
| `fc28b47e3419adad4ba483b35d7a9362a8adef86` | Verify each uploaded blob in one bounded read rather than hashing it twice. |
| `a5ec62e1174b1f9f4bb4ae162373c4c04dc94f7e` | Require an opt-in cycle profile to be the task's sole pinned validator. |
| `f8e11e17ca6c12fe9e901091b31d0b89085e9fab` | Enforce the single-profile contract again at worker entry. |
| `ed282fb2be4cce7b2b86cbf9eb2ae77a8c88a0f6` | Test rejection of mixed cycle and legacy profiles at publication. |
| `4bce98ff5f6191cafa724563e4230da3dc82bd63` | Test rejection of mixed profiles at worker entry. |
| `8417be403cb6f177fea7c353fe6fceea534f1afa` | Document the single pinned validator and reserved receipt path in task schema. |

## Guardrails retained

- Legacy tasks and validator profiles remain unchanged.
- Opt-in tasks must have an explicit, sole cycle profile and an authorized receipt path before workers enter.
- Receipt/evidence bytes are read from the exact content-addressed uploads and checked against Control Plane metadata and ownership.
- No receipt can promote a scientific status or replace independent review.
- No background worker, new queue, new database, network call or new permission was introduced.
