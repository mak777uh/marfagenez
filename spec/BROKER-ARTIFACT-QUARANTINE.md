# Broker Artifact Quarantine and Sealing Contract

Status: design contract; no harness artifact publication is enabled.

## Trust boundary

Harness output is untrusted until the kernel has received, bounded, hashed, validated and sealed it. A staged artifact is not authoritative, scientifically valid, or visible to other tasks. Only a kernel-owned sealing operation can publish an immutable content-addressed object and metadata record.

The harness never chooses the storage path, CAS key, final digest, validation status, visibility, owner, or artifact lifecycle state.

## Artifact identity and metadata

Each artifact has:
- kernel-generated opaque artifact ID;
- owning task/run/attempt and originating operation ID;
- declared artifact kind from a closed registry;
- bounded declared media type and filename label (display-only, not a path);
- broker-computed SHA-256 digest and byte length;
- validation profile/version and structured validation result;
- quarantine object reference and, after sealing, immutable CAS object reference;
- provenance links to source IDs and parent artifacts where applicable.

The original staged bytes are immutable. Transformations produce new artifact IDs with explicit parent/derivation links.

## Stage protocol

1. Authorize the active run and `artifact.stage` capability; reserve request and byte quotas transactionally.
2. Create a kernel-owned quarantine object with an unguessable name using exclusive creation and restrictive ACLs.
3. Stream bytes into quarantine while enforcing a hard byte limit; never trust a caller-declared length.
4. Flush and close the handle; compute SHA-256 and actual byte length from the stored bytes.
5. Persist a non-authoritative staged record and audit event. A retry with the same operation ID returns the same staged result; changed content under the same key is an idempotency conflict.
6. On crash, reconcile orphaned files and metadata; unknown files remain quarantined and are never auto-published.

## Validation

Validation is kind-specific and fail-closed. It may include:
- magic-byte/media-type agreement;
- parser validation and structural limits;
- archive entry count, nesting, expanded-size and compression-ratio limits;
- rejection of path traversal and links inside archives;
- malware scanning where available;
- schema validation and required provenance metadata;
- domain-specific checks for scientific datasets, code, images, models or reports.

A validator result is scoped to the exact digest, validator version and policy profile. Replacing bytes invalidates the result. A successful parser or malware scan is not a scientific correctness judgment.

Validation must run in a separate restricted worker where parsers are treated as hostile-input processors. It must not execute submitted code, macros, notebooks, model weights, scripts or build hooks.

## Seal protocol

1. Reauthorize the run, artifact ownership, operation capability and non-revoked/non-expired state.
2. Confirm staged object identity and rehash the actual bytes.
3. Require a successful validation result for the exact digest and current required validator profile.
4. Promote/copy into a kernel-owned immutable CAS object using a no-overwrite operation; verify the destination digest and length.
5. Commit artifact metadata, sealed state, idempotency response and audit event atomically.
6. If filesystem promotion succeeds but the database transaction fails, leave an unreferenced CAS object; recovery may verify and reconcile it, but must never publish it based only on file presence.
7. If metadata commits but the process crashes before response delivery, replay returns the same sealed artifact result.

Filesystem and SQLite cannot share one atomic transaction. The protocol therefore uses immutable content-addressed objects, write-ahead metadata states, idempotent promotion and recovery reconciliation; it must not claim cross-resource atomicity.

## Access and lifecycle

Quarantine is private to the owning run and kernel. Other runs cannot list, read or promote it. Sealed artifacts are readable only through a task-scoped authorization path. Revocation blocks new reads and mutations according to policy but cannot erase bytes already legitimately received by a harness.

Unsealed artifacts expire under a kernel retention policy and are deleted only after a reconciliation check. Sealed CAS objects are garbage-collected only when no authoritative metadata or provenance edge references them.

Artifact sealing means storage integrity and policy validation passed. It does not mean the artifact's claims, code, measurements or scientific conclusions are true.

## Required tests

- cross-task/run/attempt stage, read and seal attempts are denied;
- oversized, truncated and interrupted uploads remain unsealed;
- caller-supplied digest/length mismatch is rejected;
- duplicate stage/seal replay returns one logical artifact;
- same operation ID with changed bytes conflicts;
- symlink, junction, reparse, hard-link, traversal, ADS, UNC and device-path attacks fail;
- root replacement and TOCTOU races are tested using real Windows handles;
- archive bombs, nested archives, path traversal entries and malformed formats fail closed;
- parser crash/timeout/resource exhaustion cannot compromise broker;
- crash at every stage/hash/validate/promote/metadata/response boundary recovers safely;
- destination CAS collision with mismatched bytes fails closed;
- no unreferenced or unvalidated file becomes visible after recovery;
- GC preserves every object reachable from authoritative metadata/provenance;
- artifact sealing never implies scientific validity.

## Implementation boundary

Implement in-memory state-machine tests first, then a Windows quarantine adapter and fake validator. Use real Windows 11 filesystem tests for ACLs, reparse points, handles, crash recovery and no-overwrite promotion. Keep all artifact operations disabled until those tests pass. Do not let the harness access quarantine or CAS paths directly.
