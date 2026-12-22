# Artifact upload CLI — append-only implementation receipts

Branch: `ext/ARTIFACT-UPLOAD-CLI-001`, based on master at `a5f9599cd77067f3570447d1db2f0b27a1cd673d`.

| Commit | Change |
|---|---|
| `ff52f3b0aefb830dd7cb2f502bbde8eb1fd78a6b` | Make upload-session creation transactional/audited and add owner-checked, idempotent close. |
| `5896fb09ee24e831ce448c940f72a355ff5d2790` | Add `upload-open`, `upload-put`, `upload-close`, and canonical `bundle-hash` CLI commands. |
| `677edb92be523947003840dbc45b8af889dc6536` | Test upload-session ownership, close idempotency, and rejection of post-close writes. |
| `bf2dda9a81fbbea094df26988b9e6c6d9354131d` | Add CLI integration tests for upload, descriptor creation, close, and hash round-trip. |
| `bb88725db921aff413134b55267dbf367720c4c5` | Tighten the closed-upload test to assert the exact Control Plane conflict type. |
| `b425cb12c9fa4652a67fb53f593680f9abcfe6e3` | Require an explicit per-file byte limit, bound reads to limit+1, and validate bundle descriptors before hashing. |
| `555ac24814608d4a4c4da96087f74c3aa2ecc73b` | Test malformed/duplicate descriptors, traversal, and bounded upload behavior. |
| `9ff132b5f617ac02c00f49c0cb178b1376e72776` | Add the first end-to-end upload instructions to onboarding. |
| `0da14df27145ed227626bf6ac994b4ed716c0a67` | Reject empty descriptor arrays before computing a bundle hash. |
| `ce04b14283c84a495dbbb014ce4798636b879804` | Test rejection of empty bundle descriptor arrays. |
| `410c4c863cf794660d9a6698c2bf4be97b3519dc` | Update onboarding to the bounded upload form; an immediate self-review found this update duplicated the earlier inserted block. |
| `778d8bdcc4d269f0818496ae2f533a95e3b41c02` | Remove the duplicate instructions; onboarding now contains exactly one upload lifecycle section. |

## Guardrails

- Every uploaded file receives a descriptor derived from the exact bytes stored by the Control Plane.
- Local upload is refused for symlink/non-regular paths and is memory-bounded by mandatory `--max-bytes`.
- Bundle hashing validates non-empty descriptor arrays, exact field sets, safe relative paths, unique paths, SHA-256, media type and integer byte counts.
- Upload close is owner-bound and idempotent; new blobs cannot be added after close.
- The final submission remains subject to immutable TaskVersion, lease fencing, upload ownership, write-scope, disk-budget, bundle-hash and trusted validation checks.
- No direct database/blob writes, new permission, or network API has been added.
