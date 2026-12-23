# Artifact quarantine and sealing contract

Status: in-memory prototype plus durable SQLite kernel-side state store; not a production artifact service.

## Security boundary

The quarantine implementations accept bytes only through trusted kernel library calls. They do not accept paths, URLs, archive extraction requests, shell commands, or harness-selected storage locations. The in-memory prototype and SQLite store keep staged bytes private until a successful seal. The SQLite store is durable across process restarts, but it does not create filesystem ACLs, establish safe database-directory handles, authenticate intake, or isolate a validator process. Do not expose these APIs directly to a harness.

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

1. Move SQLite BLOB storage to a content-addressed Windows filesystem adapter rooted in pre-authorized handles. The current SQLite implementation persists artifact metadata and bytes in one row and commits stage/quota/audit and state transitions atomically; it is not yet a content-addressed filesystem store.
2. Keep staged content inaccessible to harness processes and other runs. Crash recovery must never publish an artifact unless the durable state is SEALED and the digest verifies.
3. Add a Windows storage adapter using pre-authorized directory/file handles. Reject traversal, UNC/device paths, alternate data streams, reparse points and hard-link escapes; verify final file identity and root containment. String-prefix checks are not sufficient.
4. Execute parsers/validators in a separately restricted process boundary with bounded CPU, memory, time and output. A validator callback in the current in-process prototype is trusted code, not a sandbox.
5. Add adversarial race, crash-at-each-transition, duplicate-concurrency, quota, cross-run access and tamper tests on Windows 11.
6. Only the integrator may publish sealed artifacts into repositories or scientific result stores. Sealing means integrity and policy acceptance, not scientific validity.

Until these gates pass, do not connect real workspace roots, accept arbitrary harness uploads, extract archives, or use this prototype as an unattended execution boundary.


## Durable SQLite implementation (schema v7)

`BrokerIdempotencyLedger` now exposes trusted-kernel operations backed by the same WAL/FULL SQLite ledger:

- `StageArtifactAsync` checks the current active, unrevoked, unexpired run and the `artifact.stage` grant, computes SHA-256 inside the kernel, stores immutable bytes and metadata, reserves request/byte quota, and appends the first audit event in one `BEGIN IMMEDIATE` transaction. Artifact ID is the stable idempotency key; an exact retry is reauthorized but does not reserve quota twice. Changed bytes or metadata under the same ID fail.
- `CompleteArtifactValidationAsync` accepts only a trusted kernel's external validation outcome, uses a guarded STAGED transition, and records the validator version. It does not run or sandbox a parser.
- `SealArtifactAsync` rechecks current run state and `artifact.seal` capability, verifies stored bytes against the broker digest, and performs a digest-guarded VALIDATED-to-SEALED update in the same transaction as the audit event.
- `ReadSealedArtifactAsync` requires a current active run, returns only SEALED bytes, verifies length and digest, and appends a read audit event transactionally.
- Per-artifact audit events form a SHA-256 chain. This is tamper-evident for retained records, not tamper-proof against an actor able to rewrite the whole database or truncate the tail without an external checkpoint.

The durable API remains trusted-kernel-only. Validation execution, authenticated harness upload, independent content-addressed blob storage, Windows ACL/reparse/hard-link/TOCTOU protections, external audit checkpoints and H4 OS isolation remain open gates. The in-memory `BrokerArtifactQuarantine` is retained as a small isolated state-machine prototype; it is not the durable store.
