# Artifact quarantine and sealing contract

Status: first-stage in-process kernel state machine; not a production artifact service.

## Security boundary

The quarantine implementation accepts bytes only through a trusted kernel library call. It does not accept paths, URLs, archive extraction requests, shell commands, or harness-selected storage locations. Its byte arrays remain private until a successful seal. It is not durable, does not create filesystem ACLs, and does not isolate a validator process. Do not expose this API directly to a harness.

## State machine

`STAGED -> VALIDATED -> SEALED`

`STAGED -> REJECTED`

- **STAGED**: kernel copied the bytes, checked the opaque run/artifact IDs, artifact class, closed media-type set, UTC timestamp and size bounds, and computed SHA-256. A per-run byte quota is reserved under the same in-process lock as insertion.
- **VALIDATED**: a kernel-selected validator accepted a private byte copy. The digest is recomputed after validation and the state transition is compare-and-swap guarded. Validator version is recorded.
- **REJECTED**: a validator rejected the content. Rejected bytes are never publishable.
- **SEALED**: only a VALIDATED artifact with the exact expected digest can transition to SEALED. The digest is recomputed at seal time. Exact seal retries are idempotent.

Artifact IDs are globally immutable within the quarantine instance. Exact duplicate stage calls return the original descriptor. Rebinding an ID to another run, payload, class or media type fails. A run cannot describe or read another run's artifact. Only SEALED bytes can be retrieved, and their digest is rechecked on every read.

## Limits

- Maximum single artifact: 16 MiB.
- Default run quarantine budget: 64 MiB (configurable up to 1 GiB).
- Accepted media types: JSON, plain text, Markdown, CSV and PDF.
- Artifact classes are short identifier tokens, not paths.
- No archive extraction occurs during staging or validation.

## Required next gates

1. Replace process-memory storage with a durable SQLite-backed quarantine journal and immutable content-addressed storage. Stage metadata, quota reservation, operation idempotency, audit and state transitions must commit atomically.
2. Keep staged content inaccessible to harness processes and other runs. Crash recovery must never publish an artifact unless the durable state is SEALED and the digest verifies.
3. Add a Windows storage adapter using pre-authorized directory/file handles. Reject traversal, UNC/device paths, alternate data streams, reparse points and hard-link escapes; verify final file identity and root containment. String-prefix checks are not sufficient.
4. Execute parsers/validators in a separately restricted process boundary with bounded CPU, memory, time and output. A validator callback in the current in-process prototype is trusted code, not a sandbox.
5. Add adversarial race, crash-at-each-transition, duplicate-concurrency, quota, cross-run access and tamper tests on Windows 11.
6. Only the integrator may publish sealed artifacts into repositories or scientific result stores. Sealing means integrity and policy acceptance, not scientific validity.

Until these gates pass, do not connect real workspace roots, accept arbitrary harness uploads, extract archives, or use this prototype as an unattended execution boundary.
