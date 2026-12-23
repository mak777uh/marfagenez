# Windows handle-relative artifact store design

Status: design gate for the next implementation task. This document is not evidence that the filesystem adapter exists or that H4 isolation is satisfied.

## Decision

The durable SQLite quarantine remains the authority for artifact identity, run authorization, quota reservation, validation state and publication state. A future Windows filesystem adapter may hold immutable blob bytes, but it must not accept a harness-supplied path and must not resolve an untrusted multi-component path with ordinary path-based CreateFileW calls.

The adapter is constructed by the trusted broker from a pre-authorized root directory handle. Harnesses receive opaque artifact identifiers only. The root handle and all descendant directory handles remain broker-owned.

The existing WindowsFileGuard is useful for defensive reads and code-intelligence scanning, but its path-based open/ancestor checks are not a handle-relative storage primitive. Validating a string and subsequently opening that string leaves a namespace race. Do not reuse it as proof of race-free artifact storage.

## Threat model and non-goals

Assume a harness may submit hostile bytes and identifiers, race filesystem namespace changes where it has access, create links/reparse points in any directory it can modify, crash the broker at any instruction boundary, retry requests concurrently, and attempt cross-run reads. The broker's private storage root must not be writable by harness identities.

This adapter is not a sandbox. It does not by itself protect against a compromised broker, administrator/kernel, malicious storage driver, offline database replacement, or a filesystem that violates the required semantics. SQLite and the blob volume are separate durability domains; there is no cross-resource atomic transaction.

## Root provisioning

1. Provision a dedicated local fixed-volume directory outside every harness workspace. Do not accept its path from a harness or task payload.
2. Apply and verify an explicit Windows DACL before opening it: broker service identity only, administrators/system as operationally required, no inherited write access for harness identities. Fail closed if the effective ACL cannot be verified.
3. Reject UNC, device namespace, volume-GUID aliases supplied as user input, alternate data streams, and non-fixed/removable/network filesystems. The configured root is administrator/broker configuration, not request data.
4. Open the root once as a directory handle with backup-semantics and open-reparse-point behavior. Verify directory attributes, no reparse tag, volume identity, final handle path and file ID. Retain the handle for the adapter lifetime.
5. Provision fixed internal directories (staging, blobs, quarantine) under that root. Open each relative to its already-open parent handle; verify each opened object by handle and retain the handles. Do not re-resolve them by absolute path on each operation.

A root path check is a provisioning check only. It is not the security boundary for subsequent operations.

## Handle-relative traversal and opens

Use a Windows API path that actually anchors each child open to a retained parent directory handle (for example, native NtCreateFile with OBJECT_ATTRIBUTES.RootDirectory and a single validated relative component, or an equivalently strong supported primitive). Before implementation, document the selected API contract, required access/share flags, error mapping and supported Windows/filesystem versions.

For every component:
- Accept exactly one component, never a path. Reject empty, dot, dot-dot, slash, backslash, colon (therefore ADS), NUL, device names, trailing dot/space and any alternate namespace syntax.
- Prefer broker-generated ASCII names: random staging IDs and lowercase 64-character SHA-256 blob names. Never derive a filesystem name from a harness-provided artifact class, media type, display name or path.
- Open with open-reparse-point semantics and the correct directory/non-directory constraint. Query attributes/tag by the returned handle and reject every reparse point, including unknown tags.
- Keep parent handles open. Do not perform a check-then-open sequence against a path string. Do not fall back to ordinary path opens if the relative-handle primitive is unavailable.
- Use sharing flags that prevent delete/rename while a sensitive handle is in use where compatible with the operation. Document any unavoidable sharing window.
- Query stable file identity (volume serial plus file ID) using handle information; compare identities when reopening or reconciling. Reject unexpected volume changes and files with link count other than one where hard-link semantics are relevant.
- Treat final-path strings as diagnostic evidence only, not as the containment proof. Containment follows from the chain of retained parent handles and relative opens.

If the chosen primitive cannot guarantee these properties on the supported Windows 11 filesystems, stop and retain SQLite BLOB storage. Do not downgrade to string-prefix checks.

## Blob write and content addressing

1. Broker computes SHA-256 and length from the received in-memory/private stream; the client never chooses the digest.
2. Create a new random staging file relative to the retained staging directory handle with create-new semantics. Never overwrite an existing staging name.
3. Write with bounded streaming; enforce the 16 MiB per-artifact and 64 MiB per-run limits before accepting more bytes. Reject short writes and unexpected length changes.
4. Flush file data and metadata to stable storage using the strongest supported flush operation; close/reopen relative to the retained directory handle and verify file ID, length and digest by handle.
5. Publish the immutable blob name derived only from the verified digest using a handle-relative rename that cannot replace an existing target. If the digest target already exists, open it relative to the blob directory and verify exact length and digest before deduplicating. Never trust a filename as proof of content.
6. Flush the destination directory where the selected Windows/filesystem API supports it; document platform limitations and test power-loss assumptions. A successful API return is not a substitute for crash-recovery tests.

The adapter must not extract archives, interpret formats or execute parsers.

## SQLite coordination and crash recovery

The filesystem and SQLite cannot be committed atomically as one transaction. Use an explicit recoverable protocol:
- First reserve run quota and persist a durable pending-intake record with opaque artifact ID, expected digest, length, run ID and idempotency key.
- Write and verify the staging blob; atomically move it to the digest namespace without replacement.
- In a SQLite transaction, transition the artifact to STAGED and append the audit event. Only this committed row makes the artifact addressable by broker APIs.
- On restart, reconcile pending rows and filesystem objects by opaque ID, digest, length and file identity. A verified blob with no committed artifact row is an orphan, never readable; clean it only after a conservative grace period and a second identity check. A pending row with a missing/mismatched blob fails closed and is marked unavailable/rejected through an auditable recovery transition.
- Validation and SEALED transitions remain guarded SQLite state changes. A blob is never readable/publishable merely because it exists in the digest directory.
- Every read requires current run authorization, SEALED state, an open handle obtained relative to the retained blob directory, and a fresh length/digest verification. Return bytes from that already-verified handle, not by reopening a path.
- Recovery must be idempotent and safe under repeated crashes. No recovery path may infer SEALED from filesystem presence.

Specify and test quota reservation release/retention rules for failed intake, rejected artifacts, orphan blobs and retries. Do not reclaim a digest blob while any committed artifact row references it.

## Required adversarial tests

All tests run on Windows 11 in the required CI job; tests must exercise the real native implementation, not a mock of the security property.

1. Relative-open anchoring: swap/rename ancestor directories between operations; prove every child remains anchored to the retained parent handle.
2. Reparse attacks: symlink, junction, mount point and unknown reparse tag at each directory depth; every attempt fails closed.
3. Namespace parsing: traversal, mixed separators, ADS, UNC, device paths, reserved DOS names, trailing dots/spaces, embedded NUL and Unicode edge cases.
4. Hard links and identity: multiple-link files, replacement, rename, volume mismatch and file-ID mismatch.
5. Concurrent writers: same artifact ID/same bytes, same ID/different bytes, same digest/different IDs, duplicate target creation and quota races.
6. Mutation: mutate/extend/truncate while writing, validating and reading; no unverified bytes are returned or sealed.
7. Crash matrix: terminate after reservation, partial write, flush, verification, rename, STAGED commit, VALIDATED commit and SEALED commit; restart repeatedly and verify invariants.
8. Orphan collection: crash during cleanup, concurrent reference creation, file-ID replacement and stale pending rows.
9. Authorization: cross-run access, revoked/expired run, missing stage/seal/read grants and exact retry after revocation.
10. Audit: altered metadata, missing event, reordered event, truncated tail and database restore. State clearly which attacks require an external checkpoint to detect.

## Acceptance criteria

- The implementation exposes no path-based filesystem operation to harnesses.
- All storage opens and renames are relative to broker-held directory handles; there is no fallback path-based open.
- Root DACL, volume, filesystem capabilities and retained handle identity are verified at provisioning.
- Stable identity and digest are verified on write, recovery and read.
- Crash recovery is deterministic, idempotent and never promotes an artifact to SEALED.
- The full adversarial matrix passes on Windows CI.
- Documentation distinguishes atomic SQLite transitions from non-atomic filesystem coordination.
- H4 remains a separate required gate: the harness and any validator/parser still need a genuine OS isolation boundary before untrusted unattended execution.

Until all criteria pass, keep the schema-v7 SQLite BLOB implementation as the active trusted-kernel store and do not connect real workspace roots or arbitrary harness uploads.
