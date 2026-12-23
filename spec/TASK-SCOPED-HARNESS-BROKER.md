---
id: TASK-SCOPED-HARNESS-BROKER-v1
status: contract / partial implementation
platform: Windows 11 x64 native only
---

# Task-scoped Harness Broker v1

## 1. Purpose

The broker is the only bridge between a native harness run and Marfagenez-owned research state. It grants narrowly scoped operations over one immutable task/run envelope. It is not an agent loop, a shell proxy, a general filesystem API, a Git credential helper, or a replacement for the harness's native tools.

The ACP transport in `Marfagenez.Harness.Acp` owns protocol framing and one child process/session. The broker owns outer authorization, idempotency, task-scoped reads, artifact publication, and audit records. A transport may be ACP, a vendor SDK, app-server, or another reviewed adapter; the same broker contract applies.

## 2. Trust boundaries

- Harness process, native plugins, model output, tool arguments, session IDs, event payloads, and workspace files are untrusted.
- Broker policy and task/run records are authoritative. Harness self-reports are not.
- Broker storage credentials, SQLite write handles, CAS administration, Git credentials, evaluator secrets, sealed holdouts, and archive roots never enter the harness process.
- The broker must not trust a path, task ID, run ID, capability name, digest, or artifact status merely because the harness supplied it.
- Job Objects provide process-tree lifecycle control only. They do not enforce broker authorization or OS isolation.
- A broker response is a capability-limited result, not a transferable bearer token. No ambient authority is implied by knowing an ID.

## 2.1 Wire schemas

The initial strict request and response envelopes are defined in `harness/broker/request.schema.json` and `harness/broker/response.schema.json` (JSON Schema Draft 2020-12). Both close the top-level object; request arguments are closed per operation; successful response payloads are operation-specific. Schema validation is only structural: the kernel must still verify binding authenticity, current task/run state, capability grants, source membership, quotas, and semantic constraints. JSON Schema `format` checks must be configured as assertions for UUID fields, not treated as annotations.

## 3. Immutable run binding

Before launch, the kernel creates a signed/hashed `BrokerRunBinding` containing:

- `task_id`, `run_id`, `attempt`, immutable task-contract digest;
- workspace identity and canonical root, repository/worktree ref and allowed write root;
- harness ID, exact version/build, adapter ID/version, profile digest and native session reference (once created);
- a sorted, explicit capability allowlist with operation-specific limits;
- read-source manifest: immutable source IDs, permitted ranges/locators and source digests;
- resource limits: request count, bytes read, artifact count/bytes, wall-clock expiry;
- broker policy version and creation timestamp.

The binding is created by the kernel, never by the harness. A run cannot change its task, workspace, profile, source manifest, or grants after launch. A changed scope creates a new run binding.

The broker verifies the binding against authoritative kernel state on every operation. A signature/hash detects mutation; it does not replace authorization or revocation checks.

## 4. Minimal operation surface

Only these operation families may be exposed initially:

| Operation | Purpose | Default |
|---|---|---|
| `task.describe` | Read immutable objective, scope, acceptance and non-goals | allow |
| `evidence.read` | Read an explicitly listed immutable source by ID and bounded range | deny unless listed |
| `artifact.stage` | Submit bounded bytes into a run-scoped quarantine/staging area | allow within quota |
| `artifact.seal` | Ask kernel to validate, hash and seal a staged artifact | deny until validation |
| `progress.append` | Append a bounded structured progress event | allow |
| `claim.propose` | Submit a typed claim candidate with evidence locators and uncertainty | allow as untrusted proposal |
| `run.cancel` | Request cancellation of this run | allow |
| `workspace.diff` | Read a bounded, sanitized diff of this run's own workspace | deny until enabled |

No initial operation may:
- execute arbitrary commands, PowerShell, scripts, SQL, or Git;
- read arbitrary absolute paths or traverse outside the run workspace;
- write directly to SQLite, CAS authoritative roots, source corpus, archive or another run;
- publish to the repository, push branches, merge PRs, or change task grants;
- read credentials, environment secrets, native session databases, private chain-of-thought, evaluator keys or holdout data;
- fetch arbitrary URLs or provide a general network proxy.

Unknown operation names, fields, versions, or capability combinations fail closed.

## 5. Authorization and path rules

Authorization is the intersection of:
1. immutable task contract;
2. run binding and explicit capability grant;
3. operation-specific schema and quota;
4. current run state (not cancelled, expired, sealed, or terminal);
5. independent kernel-side policy.

A harness cannot grant itself authority by asking for permission, by returning an approval-shaped event, or by selecting an ACP permission option. ACP permission UX and broker authorization are separate layers.

Path-bearing inputs are not accepted by the initial evidence API. Sources are addressed by opaque IDs resolved from the allowlisted manifest. Workspace operations resolve paths relative to a pre-opened run-root handle, reject absolute/UNC/device paths, reject traversal and alternate data streams, reject reparse points at every component, and verify final handle identity remains beneath the root. String-prefix checks are insufficient. If handle-relative resolution and reparse-safe verification are unavailable, the operation returns `UNKNOWN/UNAVAILABLE` rather than falling back to unsafe path checks.

The broker must never resolve paths against the process current directory or a user-controlled environment variable.

## 6. Artifact publication protocol

1. Harness submits bytes and metadata to `artifact.stage`; the broker enforces per-artifact and per-run quotas while streaming.
2. Bytes are written only to a run-scoped quarantine location inaccessible to other harnesses.
3. Broker computes SHA-256 itself; caller-supplied digests are comparison hints only.
4. A validator checks media/type limits, path policy, manifest requirements, and any domain-specific acceptance checks. Untrusted archives are not extracted during intake.
5. On success, the kernel copies or atomically promotes validated bytes into CAS, records provenance (task/run/attempt, harness/profile, source refs, validator version, digest, size, timestamp), and marks the artifact sealed.
6. On failure, the staged item remains quarantined or is discarded under retention policy; it never becomes authoritative.
7. Only the kernel/integrator may attach sealed artifacts to a repository change or scientific result.

A duplicate artifact with the same digest is idempotent only within the same declared content class and provenance policy. A digest collision or metadata mismatch is a hard integrity failure, not a reason to overwrite.

## 7. Idempotency and concurrency

Every mutating request includes `operation_id` (UUID), `task_id`, `run_id`, `attempt`, and `binding_digest`.

The idempotency key is `(run_id, operation_id)`. The kernel stores the request digest and terminal response:
- same key + same canonical request digest returns the original response;
- same key + different request digest is rejected as `IDEMPOTENCY_CONFLICT`;
- concurrent duplicates serialize to one execution;
- a timed-out client may retry with the same key and must not create a second artifact or progress event.

Operations are bounded and cancellation-aware. A client timeout does not imply the operation failed; query the same idempotency key to recover its recorded outcome. Broker recovery must reconcile staged bytes and authoritative metadata before accepting new writes.

## 8. Audit and observability

For every request, record:
- task/run/attempt, operation ID and canonical request digest;
- binding and policy versions;
- operation name, decision, reason code, quota usage and timing;
- source/artifact IDs and broker-computed digests where applicable;
- idempotency outcome, cancellation and terminal result.

Do not log full evidence contents, secrets, environment values, private reasoning, or unrestricted path strings. Logs must distinguish denied, invalid, unavailable, unknown, timed out, staged, validated, sealed and failed. Missing telemetry is explicit; it is not interpreted as no operation.

## 9. Run state and revocation

The kernel-owned authority store appends `REGISTERED`, `REVOKED`, and `STATE_TRANSITION` events in the same SQLite transaction as the corresponding authority mutation. Lifecycle events form a per-run SHA-256 hash chain and expose only run ID, binding digest, state transition, revocation flag, and timestamp. Repeated revocation and compare-and-swap transition failures do not append duplicate events. The chain detects interior modification, deletion, or reordering; it does not detect tail truncation unless a checkpoint is retained outside the ledger. Schema v3 migrates existing v1/v2 ledgers transactionally; historical runs are not backfilled because their original lifecycle events cannot be reconstructed reliably.

The broker accepts operations only while the authoritative run state permits them. Cancellation immediately blocks new mutations; in-flight work is cancelled or reconciled before terminalization. Sealing a run closes staging and write operations. Expiry and revocation are checked on each call, not only at process launch.

A crashed harness does not invalidate already sealed artifacts. Unsealed staged artifacts remain non-authoritative and are reconciled/quarantined during recovery. Retrying work creates a new attempt and binding; it does not silently reuse the prior attempt's write authority.

## 10. Required conformance tests

### Authorization
- task A cannot read task B's source, workspace, run, artifact or session;
- same task, different attempt cannot mutate a previous attempt;
- unlisted source ID, forged binding digest, revoked grant and unknown operation are denied;
- ACP allow-shaped permission event cannot bypass broker policy;
- expired, cancelled, sealed and terminal runs reject new mutations.

### Filesystem and artifact boundary
- absolute, UNC, device, traversal, ADS, symlink/junction/reparse, hard-link and race/replacement cases;
- root rename/replacement and workspace reparse insertion between validation and open;
- oversized stream, quota exhaustion, truncated upload, malformed metadata, archive bomb and type mismatch;
- harness cannot read quarantine of another run or authoritative CAS/SQLite roots;
- caller-supplied digest mismatch and duplicate operation replay.

### Reliability
- same operation ID with same body returns byte-identical semantic result;
- same operation ID with different body fails deterministically;
- concurrent duplicate stage/seal requests create one logical artifact;
- crash between stage/hash/validate/promote/metadata commit is recovered without publishing partial state;
- cancellation during upload/validation and client timeout followed by retry;
- audit record exists for allow, deny, invalid, timeout and recovery paths.

### Scientific integrity
- claim proposals remain untrusted until evidence locators are resolved and independently checked;
- evidence absence/ambiguity is UNKNOWN, never a negative finding;
- artifact sealing never implies scientific validity;
- evaluator and holdout assets remain inaccessible to harness and broker-facing task tools.

No broker release is accepted until these tests run on Windows 11 x64 and the filesystem race tests exercise the actual supported filesystem configuration.

## 11. Implementation sequence

1. Define typed request/response records and strict versioned JSON schemas; reject unknown fields.
2. Implement an in-process policy evaluator against authoritative task/run state, with no external side effects.
3. Add idempotency ledger and bounded audit events.
4. Add immutable evidence-source resolver (IDs only; no path API).
5. Add quarantine staging and kernel-owned hash/validation/seal pipeline.
6. Add a read-only task-scoped MCP façade; do not expose generic filesystem, shell, SQL or network tools.
7. Integrate with one ACP mock run; then one installed harness in a disposable profile after H0.
8. Add Windows handle-relative workspace access and race tests before enabling workspace diff or any filesystem write capability.

Each step must have independent tests and remain disabled by default until its own acceptance gate passes.

## 11.1 Implementation status (2026-12-23)

The first broker implementation slice is present in src/Marfagenez.Harness.Broker/:

- BrokerAuthorization is a pure evaluator over a kernel-loaded binding and authoritative run-state snapshot. It checks task/run/attempt identity, authoritative binding digest, active/revoked/expiry state, operation grants, source allowlisting, request count and byte quotas.
- BrokerWireCodec rejects oversized/malformed JSON, duplicate properties, unknown envelope or argument fields, unsupported schema versions, invalid identifiers and invalid operation-specific argument shapes. It produces a typed v1 request and can project it into the authorization evaluator's input.
- tests/Marfagenez.Harness.Broker.Tests/ covers positive authorization, cross-scope substitutions, invalid/unknown/unavailable outcomes, expiry/revocation/state/quota checks, duplicate JSON keys, unknown fields, malformed JSON, operation argument constraints and the wire-to-policy path.
- scripts/verify-harness-broker.ps1 is part of run.ps1 verify.

This is structural validation implemented in code, not yet an independent JSON Schema validator. The JSON Schema files remain the normative wire contract; CI tests must continue to detect drift between those schemas and the decoder.

**Not implemented and not enabled:** authenticated binding issuance/signature verification, evidence-source resolver, artifact quarantine/staging/sealing, MCP façade, ACP integration, handle-relative workspace access, and OS isolation. Durable idempotency, request audit, authoritative run state, per-operation capability grants, source-ID allowlisting, strict response validation, and run-lifecycle audit are now implemented as kernel-side storage/policy components, but are not yet wired to a live broker endpoint. The current binding constructor is a trusted-kernel model boundary, not a cryptographic security boundary. No harness process should consume this library directly as an authority service until the missing kernel-owned layers are implemented and tested.

## 11.2 Durable idempotency and audit implementation (2026-12-23)

The next implementation slice adds `BrokerIdempotencyLedger` backed by the pinned SQLite dependency graph:

- The key is `(run_id, operation_id)`; the broker computes a canonical request digest from the validated wire request (fixed envelope order, recursively sorted object keys, preserved array order and exact strings). The harness does not provide an authoritative digest.
- Writers use SQLite `BEGIN IMMEDIATE`, WAL journaling, `synchronous=FULL`, a bounded busy timeout and a versioned schema. A same-key/same-digest retry returns the original response; a changed digest or operation is a conflict.
- The operation callback, response, idempotency record and audit event commit in one SQLite transaction. If the callback throws or cancellation rolls back the transaction, its database mutations and idempotency record are rolled back; the key remains retryable.
- The callback is restricted to effects in the same SQLite database. It must not perform network, process, filesystem, Git, CAS or other external effects. Such work must be represented by an outbox record committed in the transaction and executed by a separately idempotent worker.
- Completion, replay, digest conflict and rolled-back execution attempts are audited. An aborted attempt leaves its key retryable. Each run has a SHA-256 hash chain; verification detects event mutation, deletion or reordering within the retained chain. It is tamper-evident, not tamper-proof: it detects mutation and interior deletion/reordering in the retained chain, but a principal able to rewrite the whole database can recompute it; truncation of the tail requires an external checkpoint to detect.
- Database paths must be absolute local paths. The caller must place the file in a kernel-owned directory with restrictive Windows ACLs and no reparse-point traversal. The library does not itself establish those ACLs or an OS isolation boundary.

Conformance tests cover duplicate replay, digest conflict, concurrent duplicate serialization, process-reopen recovery, transactional rollback/retry, ordered audit, audit-chain mutation detection and rejection of UNC paths.

This ledger is not yet wired to a live broker endpoint. Authoritative run state and quota reservation are implemented by `BrokerRunAuthorityStore` in the same transactional SQLite store. No external operation or harness process is enabled by this library alone.

## 11.3 Kernel-owned run authority and atomic quota reservation (2026-12-23)

The run-authority slice added schema v2 tables for immutable run bindings, per-operation capability grants and allowlisted source IDs. Schema v3 adds the separate lifecycle audit chain. Existing schema-v1 and schema-v2 ledgers are migrated transactionally; existing idempotency responses and request-audit rows are preserved. Historical lifecycle events are not backfilled because they cannot be reconstructed reliably.

- `RegisterRunAsync` is a trusted-kernel operation. It persists task/run/attempt identity, binding digest, expiry, active state, capability limits and source IDs. Duplicate run IDs fail rather than mutate an existing binding.
- `ExecuteAuthorizedAsync` accepts raw UTF-8 request bytes and parses them before entering the broker path. The typed execution method and unauthenticated low-level ledger method are internal to the broker/test assemblies.
- Within one `BEGIN IMMEDIATE` transaction, the broker loads current run state, capability grant and source membership; evaluates task/run/attempt/digest/status/revocation/expiry/capability policy; checks the idempotency key; reserves per-operation request and byte quota; runs the database-only handler; and commits the response, idempotency row and audit event.
- A duplicate is reauthorized against current run state before replay. A completed replay does not consume execution quota. The stored response is revalidated and its SHA-256 digest is checked before it can be returned. Revocation, expiry or terminal state therefore blocks even a previously completed replay.
- Quota reservation is in the same transaction as handler effects and idempotency. An aborted handler rolls back both reservation and database effects, records an `ABORTED` audit event separately, and leaves the operation key retryable.
- Run revocation and compare-and-swap state transitions are kernel-owned operations. Allowed transitions are intentionally narrow; terminal states cannot return to Active.

The tests cover successful registered execution, replay after quota exhaustion, revoked replay denial, unlisted source denial, request-quota exhaustion, quota rollback/retry, terminal-state denial, malformed raw input and migration from the schema-v1 audit format.

This remains a kernel-side storage/policy component, not a complete broker service. Run bindings are trusted database records, not yet cryptographically signed; ACLs/reparse-safe directory establishment, external-effect outbox delivery, response-schema validation, source resolution, artifact staging/sealing, MCP/ACP exposure and H4 OS isolation remain unimplemented. All callers must reauthorize before using `GetAsync` or `ReadAuditAsync` to disclose run-scoped data; those methods are not harness-facing APIs.

## 11.4 Strict response contract (2026-12-23)

The broker response schema is now enforced in code by `BrokerResponseCodec`:

- It rejects oversized or malformed JSON, duplicate keys, unknown envelope/quota/result fields, unsupported schema versions, invalid UUID/digest/reason codes and negative quota values.
- Each successful operation has a closed, operation-specific result shape. Error decisions require an empty result object.
- The response must echo the originating `operation_id`, `binding_digest` and operation exactly. The authorized execution path validates this before committing; replay validates the stored response again before returning it.
- Stored response JSON is independently checked against its persisted SHA-256 digest on recovery.

The low-level internal ledger primitive retains generic JSON-object validation for isolated storage tests. Harness-facing execution must use the raw-byte authorized entrypoint and strict response contract. Quota values in a response are supplied by the trusted broker handler; the codec validates their structure and non-negativity, while the handler must derive them from authoritative state.

## 11.5 Run lifecycle audit (2026-12-23)

Schema v3 adds a kernel-owned per-run lifecycle audit chain. `REGISTERED`, `REVOKED`, and `STATE_TRANSITION` events are appended in the same SQLite transaction as the corresponding authority mutation. A failed compare-and-swap transition and repeated revocation do not append events. Events expose only run ID, binding digest, prior/next status, revocation state and timestamp; they do not contain request bodies or harness output.

`ReadRunLifecycleAuditAsync` is bounded and returns metadata only. `VerifyRunLifecycleAuditAsync` checks the complete retained per-run chain. As with the request audit, this is tamper-evident rather than tamper-proof: it detects interior modification/deletion/reordering, but cannot detect tail truncation without a checkpoint stored outside the ledger. Schema v1 and v2 migrate transactionally to v3. Existing runs are not assigned fabricated historical lifecycle events; newly registered runs begin a verifiable chain at `REGISTERED`.

The tests cover registration, revocation, duplicate revocation, state transitions, chain verification, and creating a valid lifecycle chain after v1 migration. Windows CI remains the required validation gate.

## 11.6 Transactional outbox storage (2026-12-23)

Schema v4 adds a kernel-owned outbox table. The current implementation provides:
- bounded JSON-object intents for the single registered type `artifact.publish`, with per-item, per-operation, per-run active-item, active-byte and retained-record quotas;
- enqueue inside the parent authorized operation's SQLite transaction, so handler rollback removes the intent and idempotent replay does not enqueue again;
- kernel-generated effect IDs and broker-computed payload digests;
- bounded claims with lease tokens, expiry/reclaim, attempt counters and a terminal dead-letter state;
- acknowledgement and failure transitions guarded by the current unexpired lease token;
- cancellation of pending effects on run revocation or state transition, and cancellation of pending/expired leased effects when the run is no longer active or has expired.

The tests cover atomic enqueue/replay, expired lease reclamation, stale-token rejection, acknowledgement, retry/dead-letter and revocation cancellation. Schema v1/v2/v3 migrations create v4 outbox storage while preserving existing request and lifecycle audit records.

The outbox now has a separate per-effect append-only SHA-256 audit chain. `ENQUEUED`, `LEASE_ACQUIRED`, `DELIVERED`, `RETRY_SCHEDULED`, `DEAD_LETTERED` and `CANCELLED` are the closed event vocabulary. Enqueue, claim, acknowledgement and worker-reported failure events are appended in the same SQLite transaction as their state mutation. Each event binds the effect/run IDs, transition, attempt, lease expiry, timestamp and previous hash. Verification detects mutation, interior deletion and reordering in the retained per-effect chain. As with the other local chains, tail truncation is not detectable without an external checkpoint, and a principal able to rewrite the complete database can recompute hashes.

**Not implemented or enabled:** a real external dispatcher/adapter, remote idempotency/reconciliation, cancellation of an external effect already in flight, and crash-injection at every delivery boundary. The current API is a storage/state-machine primitive only. It guarantees neither exactly-once external effects nor safe dispatch to arbitrary destinations. The only registered type has no active adapter and must not be interpreted as permission to publish artifacts.

## 12. Explicit non-goals

- Reimplementing a harness's agent loop, tools, memory, plugins or subagents.
- Sharing native harness sessions or hidden prompts between agents.
- Treating model output, self-evaluation, ACP permission UX or a digest as proof of correctness.
- Providing a universal filesystem/shell/network bridge.
- Enabling unattended autonomous execution before H0-H4 evidence exists.


## 11.7 External dispatch ambiguity and recovery journal (2026-12-23)

Schema v5 adds a durable dispatch-attempt journal separate from the outbox's lease queue. A worker must call `BeginOutboxDispatchAsync` immediately before crossing the external-effect boundary. That transaction rechecks the active run, current lease and payload digest, creates a unique dispatch token, and records `Started` before any adapter call is permitted.

The protocol deliberately distinguishes these states:

- **Leased, no dispatch attempt:** no external call has been authorized by this protocol; an expired lease may be reclaimed.
- **Started:** the external call may be in flight. Lease expiry does not permit automatic reclaim.
- **OutcomeUnknown:** the process may have crashed after the remote system applied the effect but before local acknowledgement. Automatic retry is prohibited.
- **ResolvedDelivered:** a trusted acknowledgement or reconciliation result records delivery.
- **ResolvedNotApplied:** a trusted reconciler has authoritative evidence that the remote effect was not applied; the item may return to Pending only if its run remains active and unrevoked.

The future broker host must call `RecoverOutboxDispatchesAsync` during startup under its normal kernel lifecycle coordination; this converts abandoned `Started` attempts to `OutcomeUnknown`. The current repository has no live dispatcher host, so the method is implemented and tested but is not yet invoked by a production service. The dispatch journal records a per-effect SHA-256 event chain for start, unknown outcome and explicit resolution. `FailOutboxAsync` does not turn a started dispatch into a retry; it preserves the ambiguous state. Acknowledgement now requires a recorded dispatch attempt. The lease queue excludes unresolved dispatches even after lease expiry.

The resolver is a trusted kernel-side API, not a harness capability. A `NotApplied` resolution requires an authoritative remote status lookup proving that the effect was not applied. A remote idempotency key derived from the stable effect ID could support a separate safe-replay protocol, but it does not prove non-delivery and that protocol is not implemented here. If the remote system cannot establish the outcome, the effect remains blocked for operator/kernel reconciliation. A receipt string alone is not proof; the caller of the internal resolution API must already have verified the remote evidence.

This closes the local crash window by refusing unsafe retries; it does **not** make a remote side effect exactly-once. A crash can still occur after the remote system applies an action and before local state is committed. The durable journal preserves that ambiguity instead of guessing. No external dispatcher or adapter is enabled by this change.


## 11.8 In-memory immutable evidence snapshot prototype (2026-12-23)

The first evidence resolver implementation is deliberately limited to an in-memory trusted-intake catalog:

- BrokerEvidenceSnapshotCatalog.RegisterSnapshot copies caller bytes, computes SHA-256 inside the kernel-side catalog, binds the digest/length/media type/snapshot version/provenance/capture time/validation state to an opaque source ID, and refuses rebinding that ID to different bytes or metadata.
- The initial closed media-type set is plain text, Markdown, JSON, PDF, CSV and XML. Snapshots are bounded to 16 MiB; individual reads are bounded to 1 MiB.
- Resolve takes only a typed opaque-ID request; there is no path, URL, SQL, shell, or provider locator in the request surface. It calls the existing task/run/attempt/digest/status/revocation/expiry/capability/source-allowlist evaluator before looking up bytes.
- The resolver verifies the stored byte length and SHA-256 on every read, returns a copied byte range and a descriptor with the stable source ID/digest/provenance, and explicitly marks whether the returned range is the complete snapshot. The catalog never returns its backing array.
- Unknown IDs, authorization denial, invalid bounds and unavailable/corrupt content are distinct dispositions. A partial read is not represented as a complete source.

This is a proof-of-boundary prototype, not a production source service. The catalog is process-memory only; it has no durable catalog, atomic quota reservation, audit event, authenticated intake, external acquisition pipeline, or persistent tombstone/revocation. The current API is a trusted-kernel library surface and must not be exposed directly to a harness. It does not establish Windows ACLs, handle-relative file access, reparse/hard-link/race safety, or H4 isolation. The next implementation gate is a persistent immutable catalog joined transactionally to the run authority store and read quotas, followed by a Windows storage adapter using handle-relative operations and adversarial filesystem race tests. Until those gates pass, do not connect real evidence roots or external providers.


## 11.9 Persistent immutable evidence snapshots and read accounting (2026-12-23)

The broker ledger now has a schema-v6 SQLite evidence catalog:

- Trusted-kernel intake is bound to an existing source ID allowlisted for an active, unrevoked, unexpired run. The catalog stores immutable bytes, kernel-computed SHA-256, byte length, closed media type, snapshot version, provenance label, UTC capture time and validation status in one SQLite transaction.
- Repeating the exact intake is idempotent. Reusing the same source ID with different bytes or metadata is rejected. The catalog is keyed by source ID and never accepts a path or URL as a storage locator.
- Every bounded read reloads the run binding and authority, checks capability, source allowlist, expiry, status and revocation, then reserves request/byte quota and appends the read audit event in the same SQLite write transaction.
- Stored bytes are rehashed before disclosure. Read results are copied bounded slices with explicit completeness metadata. An allowlisted but absent source is UNKNOWN; corrupt or mismatched content is UNAVAILABLE.
- Evidence read audit is append-only at the API boundary and forms a per-run SHA-256 hash chain. It records successful reads, authorization-denied attempts, missing-source probes and corrupt-content outcomes, including byte ranges and returned-fragment digest.
- Evidence read operation IDs are idempotent: the canonical request digest includes the byte offset and maximum range; an exact retry replays the persisted response without reserving quota again, while a changed range under the same ID is an idempotency conflict. Persisted response bytes and metadata are digest-checked before replay.

This closes process-restart durability and atomic SQLite quota/audit accounting for the prototype. It is still a trusted-kernel library API, not an enabled harness endpoint. Intake bytes currently arrive from a trusted caller in memory and are stored as SQLite BLOBs; there is no authenticated source acquisition, filesystem root resolver, Windows handle-relative I/O, ACL/reparse/hard-link/race proof, separate parser sandbox, or H4 isolation. Do not connect real evidence roots or external providers. The next gate is a Windows storage adapter that imports from pre-authorized handles into this immutable catalog, plus adversarial filesystem race tests and crash/recovery validation.


## 11.10 Artifact quarantine state machine (2026-12-23)

The first kernel-owned quarantine state machine is implemented in `BrokerArtifactQuarantine` and specified in `spec/ARTIFACT-QUARANTINE-CONTRACT.md`:

- Stage copies bounded bytes, validates opaque IDs and closed metadata vocabularies, computes SHA-256, enforces per-run byte quotas and makes artifact IDs immutable. Exact retries are idempotent; rebinding is rejected.
- Validation runs only through a trusted kernel-selected callback over a private copy. A digest recheck and state compare-and-swap prevent accepting a changed staged payload. Rejection is terminal.
- Sealing requires VALIDATED state and the exact expected digest; the broker recomputes the digest at seal. Only SEALED bytes can be read, with another integrity check. Cross-run describe/read attempts fail closed.

This is deliberately an in-process state-machine prototype. It is not durable, has no filesystem quarantine, no authenticated harness upload endpoint, no atomic persistent audit/outbox, and no separate validator sandbox. The callback executes trusted code in-process. It must not be exposed to a harness or used for unattended execution. Next: durable SQLite stage/quota/idempotency/audit transactions, CAS-backed immutable content, Windows handle-relative storage and adversarial filesystem race tests, then an isolated validator process. Sealing is not scientific validation.


## 11.11 Durable SQLite artifact quarantine (2026-12-23)

Schema v7 adds `broker_artifacts` and `broker_artifact_audit` to the existing SQLite ledger. Trusted-kernel `StageArtifactAsync` stores copied bytes, kernel-computed digest and immutable metadata; reserves the `artifact.stage` request/byte quota; and appends `STAGED` in the same immediate transaction. Artifact ID is the stable idempotency key. Exact retries recheck current run/capability authority but do not consume quota again; rebinding fails. `CompleteArtifactValidationAsync` commits a trusted external validation outcome with a guarded state transition. `SealArtifactAsync` checks current `artifact.seal` authority, verifies the persisted bytes and performs digest-CAS sealing with its audit event in one transaction. `ReadSealedArtifactAsync` checks active run state, returns only sealed bytes after integrity verification and records the read. Per-artifact audit chains are verifiable but remain local tamper-evidence, not tamper-proof.

This is durable SQLite BLOB storage, not independent content-addressed filesystem storage. The validator is not launched or sandboxed here; its outcome is trusted input from the kernel. APIs are not harness-facing. Windows ACLs, handle-relative storage, reparse/hard-link/TOCTOU protections, authenticated upload, external audit checkpoints and H4 OS isolation remain required before real harness artifacts can enter this path.
