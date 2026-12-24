# Task Journal Transactional API Contract

**Status:** implementation contract proposal, not runtime evidence  
**Version:** 1  
**Date:** 2026-12-24  
**Depends on:** `TASK-JOURNAL-CONTRACT.md`, `BrokerTaskJournalRules`, SQLite task-journal schema v1

## 1. Purpose and boundary

This document turns the task-journal schema into a sequence of broker-owned transactional operations. It is deliberately narrower than a multi-agent runtime: it specifies the persistence and recovery boundary only.

The harness never receives a SQLite connection, database path, journal table name, or authority to choose its own actor identity. It submits a bounded request through the broker. The broker derives the actor from the authenticated ACP session-to-run binding and evaluates current run authority before looking up an idempotency replay.

The journal records structured progress and evidence references, not raw conversation transcripts, credentials, environment dumps, or arbitrary memory blobs. A checkpoint is a claim by an agent; it is not proof that the claimed work exists or that the process is alive.

## 2. Current implementation baseline

The repository currently has:
- strict typed checkpoint validation and canonical checkpoint SHA-256;
- task/agent state-transition rules;
- SQLite schema v1 for task runs, agent identities, leases, append-only checkpoints/events, file claims and per-task idempotency rows;
- SQLite constraints for immutable identities, bounded team topology, state transitions, lease epochs, append-only records and file-claim conflicts.

It does **not** yet have public transactional task-journal mutation APIs, a full journal-chain verifier, broker authorization/capability integration for journal operations, quota reservation, atomic journal-to-broker-audit binding, workspace reconciliation, or restart recovery. Schema constraints are defense in depth, not an authorization boundary.

## 3. Trusted request envelope

Every operation uses a common envelope:

- `runId`, `taskId`, `attempt`;
- `operationId` (UUID, unique within the task run);
- `operation` (closed allowlist);
- `bindingDigest` (current broker-owned run-binding digest);
- bounded operation-specific payload;
- optional `expectedTaskRevision` for compare-and-swap mutations.

The following fields are **not accepted from the harness as authority**: `agentId`, `role`, `parentAgentId`, `leaseEpoch`, `sessionBindingDigest`, authorization capabilities, expiry decisions, audit sequence, or hash-chain predecessor. The broker derives these from its authenticated ACP/session mapping and current database state.

The broker computes the request digest over a versioned canonical representation. The operation name, run/task/attempt identity, expected revision and payload all participate. Unknown properties, duplicate JSON properties, invalid UTF-8, oversize payloads and noncanonical identifiers fail closed.

## 4. Operation allowlist

| Operation | Capability | Effect |
|---|---|---|
| `task.create` | `task.create` | Bind one task attempt to an existing authorized broker run |
| `agent.register` | `task.delegate` | Create one main agent or a direct child of the main agent |
| `agent.lease.issue` | `task.delegate` | Bind a broker-issued lease to an authenticated ACP session |
| `agent.lease.revoke` | `task.delegate` | Revoke the current lease; never infer process death |
| `task.transition` | `task.checkpoint` | Advance task state with revision CAS |
| `checkpoint.append` | `task.checkpoint` | Append one validated structured checkpoint |
| `file-claim.acquire` | `task.checkpoint` | Acquire exclusive or shared-read-only repository-relative claim |
| `file-claim.release` | `task.checkpoint` | Release the caller's claim |
| `journal.read` | `task.checkpoint` | Read bounded, verified journal records |
| `journal.recover` | supervisor-only | Verify and classify recovery; never resume a process |

Capabilities above are proposed names. They must be added to the canonical broker operation registry and explicit run grants before any mutation API is exposed. No wildcard capability or implicit grant is permitted.

## 5. Atomic mutation protocol

Every mutating operation follows the same sequence:

1. Parse and validate the bounded envelope before opening a write transaction.
2. Resolve the authenticated ACP session to the broker-owned run binding and actor. Ignore or reject any caller-supplied actor identity.
3. Re-evaluate current run status, binding expiry/revocation, capability, task/run/attempt match, source/evidence allowlists and quota limits. This happens on **every request, including retries**.
4. Open a SQLite `BEGIN IMMEDIATE` transaction.
5. Read the operation idempotency row for `(task_run_id, operation_id)`.
6. If present, compare operation type and request digest. Exact match returns the stored response; mismatch returns an idempotency conflict. Do not repeat the mutation.
7. For a new operation, re-read mutable task revision, actor state, lease epoch and lease state inside the transaction. Check lease expiry against the broker's trusted clock at this point; a SQLite trigger cannot safely decide wall-clock authority.
8. Reserve request/byte/checkpoint quotas atomically in the same transaction.
9. Apply the operation, append its task event/checkpoint and update task revision as required.
10. Append the corresponding broker audit event and immutable task-journal idempotency response in the same transaction.
11. Commit once. Any failure before commit rolls back every mutation and quota reservation.

The response is serialized and size-checked before commit. The idempotency row stores the exact response bytes or a canonical representation plus digest; replay must not reconstruct a response from current mutable state.

If the current broker audit API cannot participate in this transaction without weakening its existing invariants, the operation must fail closed until a shared transaction primitive exists. A second transaction is not an acceptable substitute.

## 6. Hash-chain format

Task events and checkpoints share one per-task ordered journal sequence. The schema may retain separate physical tables, but the verifier must reconstruct one deterministic logical order and reject duplicate, missing or ambiguous revisions.

For each record, define a versioned canonical payload with explicit UTF-8 encoding, ordinal field ordering, invariant numeric formatting and UTC timestamps in round-trip format. Hashes are lowercase hexadecimal SHA-256.

Use domain separation:

```text
eventHash = SHA256(
  UTF8("marfagenez.task-journal.event.v1\0")
  || rawBytes(previousHash)
  || canonicalRecordBytes
)
```

The first record uses 32 zero bytes as the predecessor. Checkpoint payload digest, canonical checkpoint digest, record type, task/run identity, revision, actor, lease epoch and timestamp are included in canonical bytes. The event's stored digest fields are inputs to verification, never trusted outputs.

Verifier requirements:
- validate lowercase 64-hex digest encoding before decoding;
- require a zero predecessor for the first record;
- require each later predecessor to equal the previous computed hash;
- recompute every record hash;
- verify checkpoint payload digest and re-run strict checkpoint validation;
- verify monotonic sequence/revision and legal state transitions;
- verify actor belongs to the task and checkpoint lease epoch matches the recorded lease at append time;
- reject gaps, duplicates, unknown record types, malformed timestamps and trailing/unrecognized fields;
- return the first failing sequence and a stable error code without returning unverified checkpoint content.

The existing schema-v1 event/checkpoint tables are not yet sufficient to prove a single total order between the two record classes. The implementation must add an explicit journal sequence or a migration that provides an unambiguous shared ordering before claiming full-chain verification. Do not infer cross-table order from timestamps.

## 7. Checkpoint semantics

A checkpoint is accepted only if:
- the authenticated actor is the registered agent for this task;
- the agent is in an allowed nonterminal state;
- the current lease is active, unexpired and bound to this ACP session;
- the task state permits checkpointing;
- the checkpoint identity, sequence and lease epoch match broker-derived values;
- all paths pass repository-relative path validation and claim ownership checks;
- evidence references resolve to sealed, validated, allowlisted evidence snapshots;
- all per-agent and per-task quotas remain within bounds.

Checkpoint append and event append are one transaction. Sequence numbers are allocated by the broker, not the agent. A checkpoint cannot complete a task. Completion requires a separate transition from `Verifying`, after acceptance criteria and evidence have been evaluated.

## 8. Recovery protocol

Recovery is a supervisor operation, not an agent request.

1. Reopen the ledger and validate schema versions.
2. Verify the complete task journal chain and all checkpoint payload digests.
3. Re-evaluate current run authority and revocation.
4. Inspect the last committed task state, agent states and lease epochs.
5. Treat every lease as a historical authorization interval, **not** as process liveness.
6. Obtain process-tree liveness only from the host lifecycle supervisor using retained process/job handles and the recorded session binding.
7. Compare the recorded repository commit and worktree patch digest with a fresh, read-only workspace inspection.
8. Verify referenced evidence snapshots are still present, sealed and digest-valid.
9. Reconcile open file claims and pending outbox work; never replay an external side effect from a checkpoint.
10. If any check is missing, corrupt, stale or ambiguous, transition the task to `RecoveryRequired` and require explicit supervisor action.

Recovery never executes agent-supplied commands, restores arbitrary files from checkpoint text, or resumes a process based solely on a journal record.

## 9. Resource limits and retention

Initial implementation must use conservative constants and test boundaries:
- checkpoint payload: 64 KiB maximum (already enforced by schema/rules);
- at most five agents per task (one main, four direct subagents);
- bounded journal read pages (maximum 256 records per call);
- bounded event/checkpoint text and list counts from `BrokerTaskJournalRules`;
- explicit per-task checkpoint count, total journal bytes, operation count and evidence-reference limits;
- quota reservation and rollback in the same SQLite transaction;
- no raw transcript retention and no unbounded compaction.

Exact lifetime/retention periods remain an operator policy decision and must not be guessed by the runtime. Compaction may only occur after a verifiable compaction checkpoint is committed; active tasks retain all records needed to reconstruct current state and provenance.

## 10. Required adversarial tests

Before enabling runtime operations, test:
1. exact retry after commit returns byte-identical response and performs no second mutation;
2. same operation ID with changed payload, operation, task or revision conflicts;
3. authority revocation/expiry between first request and retry denies replay;
4. two concurrent writers with the same expected revision yield exactly one commit;
5. stale lease epoch and session-binding mismatch cannot append;
6. lease expiry during queued writer contention is rechecked after transaction acquisition;
7. checkpoint, event, audit and idempotency insertion failure at every boundary rolls back all writes and quota;
8. event/checkpoint interleaving, gaps, duplicate revisions, altered predecessor, payload and canonical digest are detected;
9. tampering, truncation and deletion are detected after process restart;
10. malformed/oversize JSON, duplicate keys, unknown fields and invalid Unicode are rejected;
11. path traversal, ADS, DOS devices, case-fold collision and conflicting file claims are rejected;
12. missing or corrupt evidence and changed worktree commit produce `RecoveryRequired`;
13. expired lease is not treated as process death; a live old process blocks replacement until host reconciliation;
14. dead process with unexpired lease is not resumed; lease revocation/replacement requires supervisor confirmation;
15. quota exhaustion is atomic and exact-boundary requests behave deterministically;
16. external outbox effects are never replayed by task recovery.

## 11. Acceptance gates and non-claims

The first runtime milestone may claim only:
- authorized transactional task/agent/checkpoint persistence;
- verified append-only journal integrity;
- deterministic idempotent retry semantics;
- conservative recovery classification.

It may **not** claim:
- persistent native harness sessions;
- automatic process restart or liveness from leases;
- safe workspace rollback/restore;
- H4 isolation or unattended untrusted-agent approval;
- scientific validity of any hypothesis;
- successful multi-agent productivity or autonomous self-evolution.

A later milestone must add the missing shared journal sequence/migration, transaction-aware broker authorization/audit interface, quota accounting, recovery reconciliation and independent security review. Keep the existing SQLite BLOB evidence/artifact stores authoritative until separate filesystem durability and Windows handle-relative acceptance gates pass.


## 12. Schema-v1 to v2 shared-order migration decision

Schema v1 contains two append-only collections with independent order domains:
- `broker_task_events.sequence` is a database-wide AUTOINCREMENT value;
- `broker_task_checkpoints.checkpoint_sequence` is per agent.

Timestamps are not a valid substitute for a shared order. The migration must therefore **not** invent an interleaving for existing rows.

### 12.1 Preserve legacy history as an explicitly unordered baseline

In one `BEGIN IMMEDIATE` transaction, for every task run:
1. Read all v1 event and checkpoint rows.
2. Encode every row using a versioned, typed, length-prefixed binary canonical format. Include every persisted field, including legacy sequence values, actor/agent identity, payload and canonical digests, timestamps, predecessor and stored hash.
3. Sort canonical rows by a documented bytewise key: record class, then stable task/agent identity, then the legacy sequence within that class. This sort is only for a deterministic *set commitment*; it must never be represented as historical cross-table order.
4. Compute `legacyBaselineHash = SHA256(UTF8("marfagenez.task-journal.legacy-baseline.v1\\0") || taskRunIdBytes || lengthPrefixedSortedRows)`.
5. Store one `broker_task_journal_heads` row per task run with `next_sequence = 1`, `head_hash = legacyBaselineHash`, `legacy_baseline_hash`, `legacy_event_count`, `legacy_checkpoint_count`, and migration version.
6. Create an append-only `broker_task_journal_entries` table keyed by `(task_run_id, sequence)`. Each new row carries record type, broker-derived actor, lease epoch, canonical payload bytes/digest, previous hash, computed event hash and UTC timestamp.
7. Freeze inserts into the v1 event/checkpoint tables after migration. Keep them readable as legacy history; new writes go only to v2 entries. Existing update/delete protections remain.
8. Commit the new schema version and all head/baseline rows atomically. Any failure rolls the entire migration back.

The first v2 entry uses the baseline hash as its predecessor. Subsequent entries use the preceding v2 entry hash. Thus the chain proves integrity of the v1 *set* plus an ordered v2 suffix, without falsely claiming to reconstruct v1 event/checkpoint interleaving.

### 12.2 Canonical encoding requirements

The binary encoding must be unambiguous and versioned:
- fixed record-type byte;
- each field encoded as a fixed-width field tag, unsigned length, then exact UTF-8 or fixed-width integer bytes;
- null distinct from empty string;
- integers in a single documented byte order;
- timestamps normalized to UTC RFC 3339 with fixed fractional precision;
- strings validated as strict UTF-8; no Unicode normalization unless explicitly versioned;
- no dependence on SQL row order, locale, current culture, JSON property order or floating-point formatting.

The verifier recomputes the legacy baseline from the retained v1 rows and compares it with the stored baseline before trusting any v2 suffix. It then verifies contiguous v2 sequence numbers, predecessor links, record hashes, payload digests, lease snapshots and legal state transitions. Missing or altered legacy rows invalidate the baseline.

### 12.3 Migration and failure tests

Required tests:
- migrate empty v1 task and populated v1 task;
- deterministic baseline across reopen and query-plan/order variation;
- distinguish null from empty and reject malformed UTF-8;
- fail after each DDL/data step and prove transaction rollback leaves schema v1 usable;
- concurrent opens serialize and only one migration commits;
- duplicate migration is idempotent and preserves the exact baseline;
- altered/deleted legacy row fails baseline verification;
- altered v2 entry, predecessor, payload or sequence gap fails at the first affected sequence;
- v1 inserts after migration fail closed while reads remain available;
- a crash after migration commit but before the caller receives success is safely retryable;
- the first v2 append chains from the legacy baseline, not a guessed timestamp interleave.

The v1-to-v2 migration implementation candidate is in branch ext/task-journal-v2-migration. It creates a legacy set baseline and an ordered v2 suffix anchor; tests independently recompute the baseline, detect altered legacy rows, freeze v1 inserts, and verify transaction rollback on malformed legacy timestamps. It still requires exact-head Windows CI. No v2 writer, full-chain verifier or recovery guarantee is implied yet.


## v2 checkpoint append implementation candidate

The broker now has an internal task.checkpoint.append operation. Its actor identity comes from a trusted host-supplied internal context, not harness JSON. The context is rechecked against the current agent lease and session-binding digest inside the same SQLite transaction, before both new execution and idempotent replay. The handler appends canonical checkpoint bytes to the v2 shared-order chain, advances the head with compare-and-swap, and relies on the existing transaction to commit idempotency and audit state. This is not yet wired to ACP session creation/routing; the OS process supervisor must supply the trusted context. Full v2 chain verification and restart recovery classification remain separate acceptance work.


## V2 verification and recovery classification candidate

The broker can recompute the legacy baseline and verify the ordered v2 suffix (contiguous sequence, canonical payload digest, predecessor hash, entry hash and head). Restart classification is fail-closed: corruption is Corrupt; a terminal task is VerifiedTerminal; a current unexpired agent lease is AwaitingHostProcessVerification; and no current lease is RecoveryRequired. The presence of a lease is not proof that the supervised process is alive. ACP host process/session revalidation is required before any resume action.


## Host-restart quarantine implementation

The broker now exposes an internal trusted-host recovery operation, `QuarantineTaskRunForRecoveryAsync`, for the case where a replacement host cannot prove the previous process, Job Object and ACP session identity.

- It first verifies the legacy baseline and complete v2 journal chain.
- It acquires a SQLite write transaction and checks that the journal head has not changed since verification.
- It atomically revokes every active agent lease, transitions Active/Waiting agents to LeaseExpired, appends lease-revocation and agent-state events, transitions the task to RecoveryRequired and appends TASK_RECOVERY_REQUIRED.
- Existing checkpoint entries are retained and verified. Repeated quarantine is idempotent.
- The accepted reasons are closed: HOST_RESTART, HOST_PROCESS_IDENTITY_UNAVAILABLE, JOB_OBJECT_IDENTITY_UNAVAILABLE and IPC_ENDPOINT_UNAVAILABLE.
- It never resumes a process, reissues an actor session or treats an unexpired lease as liveness evidence. A new task attempt or explicit future recovery protocol is required.

The Windows-independent broker ledger tests cover checkpoint preservation, old-session invalidation, journal verification and repeated quarantine. This operation is a fail-closed recovery gate, not automatic task resume.
