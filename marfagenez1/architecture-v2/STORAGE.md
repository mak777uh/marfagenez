# Architecture v2 — storage and consistency contract

**Status:** implementation contract draft; not yet a production storage engine.

## Decision

Use a local-first relational core (SQLite) plus a content-addressed artifact directory. Keep the logical data model portable so a future PostgreSQL backend can be added if measured multi-host write contention requires it.

Do not start with a graph database. Claims and evidence need typed relations, constraints, transactions, and reliable provenance more than they need a graph-specific storage engine. SQLite recursive queries and indexed edge tables are sufficient until real query workloads show otherwise.

## Data ownership

- SQLite stores metadata, typed object revisions, relations, task state projections, run state projections, and append-only events.
- The artifact store stores immutable byte sequences under their SHA-256 digest.
- Git stores code, schema, model definitions, and human-reviewed design decisions.
- No component is allowed to treat a mutable working-tree file as the authoritative bytes of an already registered artifact.

## Consistency rules

1. An artifact is written to a temporary file, hashed, fsynced, and atomically published under a digest-derived path. Existing bytes at that path must hash to the same digest.
2. Artifact metadata is committed only after the blob is durably published. A crash may leave an unreferenced blob; it must never leave a database row pointing to a partial blob.
3. Object revisions and events are append-only. Current object/task/run state is a projection that can be rebuilt from events.
4. Every state-changing transaction appends its event and updates the projection in the same SQLite transaction.
5. Every mutation has an idempotency key. Retrying after a timeout must not create a second logical event.
6. Workers never write directly to the shared database. They submit structured commands to one local writer service; readers may use read-only connections.
7. Leases carry monotonically increasing fencing tokens. A worker with an old token cannot publish a result after its lease has been reassigned.
8. Timestamps are UTC RFC 3339 strings. Ordering is determined by event sequence, not wall-clock timestamps alone.
9. JSON payloads are validated against a pinned schema before storage. Unknown fields are rejected for canonical records.
10. A schema upgrade is a new migration with a checksum. Existing rows are not rewritten in place.

## SQLite operating mode

- Enable foreign keys on every connection.
- Use WAL mode for concurrent readers and a serialized writer.
- Keep transactions short; never hold a transaction while an agent or experiment is running.
- Set a bounded busy timeout and retry only idempotent commands.
- Back up using SQLite's online backup API, not by copying a live database file.
- Run integrity_check and foreign_key_check as maintenance diagnostics.
- Do not use shared network filesystems as a multi-host SQLite database.

## Event log and projections

The event log is the durable record of state transitions. It is not a requirement to model every internal computation as an event.

Examples:
- ObjectCreated / ObjectRevisionAdded / ObjectSuperseded
- ArtifactRegistered / ArtifactQuarantined
- TaskQueued / TaskLeased / TaskLeaseExpired / TaskCompleted / TaskFailed
- RunStarted / RunCompleted / RunFailed
- ClaimProposed / ClaimReviewed / ClaimStateChanged

Events are append-only and carry actor, aggregate, time, idempotency key, payload, and integrity hash. Serialize payloads with RFC 8785 JSON Canonicalization Scheme before hashing; the stored payload bytes are the bytes whose SHA-256 is recorded. Compute each event hash over the previous event hash (empty for the first event), a zero byte separator, and the canonical event envelope excluding the event_hash field. Verify the chain from the first event when restoring or auditing a snapshot. Projections may be rebuilt. A projection rebuild must produce the same state from the same ordered event stream and projection version.

The schema_migrations table records each applied version, name, exact migration-file SHA-256, and timestamp. A migration is applied in one transaction; its checksum is verified on every startup. A changed historical migration file is a hard error, not an implicit re-apply.

## Artifact layout

Use a two-level content-addressed layout, for example:

    artifacts/sha256/ab/cd/abcdef... (full 64-character digest)

The path is derived from the hash; it is never supplied by an agent. The database stores media type, byte size, hash, and optional source locator metadata. Original filenames are metadata, not storage identity.

Large artifacts are immutable. Derived artifacts point to their input artifact hashes and transformation code revision. Retention and cache policy are separate from scientific provenance.

## What must not happen

- no mutable "latest.csv" as the only copy of a result;
- no path-only provenance;
- no deletion because a file looks temporary;
- no silent overwrite of an artifact with the same logical name;
- no direct agent SQL access;
- no shared database file mounted writable by multiple hosts;
- no schema migration that destroys old interpretation or units.
