# Broker Evidence Source Resolver Contract

Status: design contract; no source is currently exposed through a live broker endpoint.

## Security model

A harness refers to evidence only by an opaque, kernel-issued `source_id`. It never supplies a filesystem path, URL, database key, credential, repository locator, or provider query as an authority-bearing identifier. The resolver maps an authorized source ID to a kernel-owned immutable source record after checking the active run binding and its source allowlist.

The resolver is a read boundary, not a search engine and not a general-purpose fetch API. Source discovery/import is a separate trusted workflow that validates and snapshots content before assigning an ID.

## Immutable source record

A source record contains:
- opaque source ID and source kind from a closed registry;
- content digest (SHA-256), byte length and media type;
- immutable snapshot/version identifier;
- provenance metadata and capture timestamp;
- validation status and validator version;
- kernel-owned storage object reference, never a caller-provided path;
- access classification and policy labels.

A source ID is never rebound to different bytes. Updating content creates a new source ID/version. Deletion or revocation is represented as a tombstone/policy state, not by silently changing the record.

## Resolution algorithm

For every request the kernel:
1. parses a strict bounded request with an opaque source ID;
2. loads the authoritative run and verifies task/run/attempt/binding digest, expiry, revocation and active state;
3. verifies the source ID is in the run's explicit allowlist;
4. loads the immutable source record from the kernel-owned catalog;
5. checks classification, validation state, media-type policy and requested byte range;
6. opens the content through the storage abstraction with reparse-safe, handle-relative semantics;
7. verifies object identity, length and digest before returning bytes;
8. applies per-operation byte quotas and emits an audit record.

Unknown ID, unauthorized ID, unavailable storage, digest mismatch, invalid range, and policy denial remain distinct outcomes. Missing or inaccessible evidence is UNKNOWN, never evidence of absence.

## Bounded reads

Reads use explicit maximum byte counts and optional ranges. The kernel rejects integer overflow, negative offsets, oversized ranges and requests that exceed the run's remaining byte quota. Streaming reads must enforce the limit while reading, not only from metadata. A partial read is explicitly marked incomplete and cannot be mistaken for a complete source.

The harness receives only the requested bytes and a bounded descriptor: source ID, digest, byte range, total length, media type, provenance summary and completeness. It does not receive storage paths or catalog internals.

## Provenance and scientific integrity

The source snapshot preserves original bytes and capture metadata. Normalization, OCR, extraction, chunking, embedding and derived representations are separate artifacts linked to the source by explicit derivation records. They never overwrite the source or inherit its validation status automatically.

A citation/claim must point to a stable source ID plus byte/page/section locator and quote or structured-value span. Resolver success proves only that bytes match a stored snapshot; it does not prove that the source is authoritative, the claim is true, or the interpretation is correct.

## Required tests

- cross-task and cross-attempt source substitution is denied;
- allowlisted ID resolves only for the matching active binding;
- unknown, revoked, expired and terminal runs fail closed;
- source ID cannot be rebound to new bytes;
- digest, length, media type and snapshot version are verified;
- traversal, UNC, device paths, ADS, symlink/junction/reparse and hard-link attacks cannot escape storage root;
- reparse/root replacement races between lookup and open are rejected;
- short reads, truncation, changed backing object and digest mismatch are explicit;
- range overflow, zero/negative bounds, oversized streams and quota exhaustion are rejected;
- partial content is never represented as complete evidence;
- missing/ambiguous evidence maps to UNKNOWN, not a negative result;
- derived OCR/chunks/embeddings preserve a link to original source and do not overwrite it.

## Implementation boundary

Start with an in-memory catalog and immutable byte snapshots to prove authorization and digest behavior. Then add a Windows storage adapter using handle-relative operations and restrictive ACLs, with adversarial race tests on the actual supported filesystem. Do not expose paths, URLs, generic network fetch, shell or SQL to a harness. Do not connect external sources until provider-specific acquisition, credential isolation and provenance capture are independently reviewed.
