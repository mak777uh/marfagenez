# Broker Transactional Outbox Contract

Status: design contract; not an enabled delivery service.

## Purpose

The broker's authorized operation callback may mutate only the broker's own SQLite database. It must not perform network, process, filesystem, Git, CAS, or other external effects while the idempotency transaction is open. An operation that needs a later external effect records an immutable outbox intent in that same transaction. A kernel-owned dispatcher performs the effect after commit.

The outbox is a reliability mechanism, not a permission grant. It cannot widen a run's capabilities, bypass revocation, or make an untrusted destination safe.

## Atomicity and identity

Each intent has:
- a kernel-generated opaque `effect_id`;
- `run_id`, originating `operation_id`, and the broker-computed request digest;
- a closed `effect_type` from a kernel registry (never a URL, command, executable path, or arbitrary plugin name);
- a bounded, versioned payload validated by the effect-type codec;
- a broker-computed payload SHA-256 digest;
- creation time and delivery state.

A uniqueness constraint on `(run_id, operation_id, effect_id)` and the parent idempotency transaction ensures one logical intent per operation. The harness cannot supply or choose an authoritative digest, destination, delivery state, retry count, or lease token.

The outbox insert is committed atomically with the operation response, idempotency row, quota reservation, and request-audit event. If the operation aborts, its outbox intents roll back too. A duplicate request replays the stored response and does not enqueue a second effect.

## Delivery state machine

`Pending -> Leased -> Delivered`

`Leased -> Pending` after lease expiry or a retryable failure.

`Leased -> DeadLetter` after a bounded retry policy classifies the effect as permanently failed or the retry budget is exhausted.

No transition returns `Delivered` or `DeadLetter` to `Pending` automatically. Manual redrive, if later added, must be a separate kernel-authorized operation with its own audit event and fresh idempotency identity.

Claiming uses a short SQLite write transaction and a random kernel-generated lease token with a bounded expiry. The dispatcher performs external I/O outside the SQLite transaction. Acknowledgement succeeds only if the current row is still leased with the exact token and expected attempt. Stale workers cannot acknowledge a lease that has been reclaimed.

## Delivery semantics

The outbox guarantees durable at-least-once dispatch attempts, not exactly-once external effects. A worker can crash after the remote effect succeeds but before local acknowledgement. Therefore each registered effect adapter must provide a stable idempotency key (the `effect_id`) to the destination or implement an independently verifiable reconciliation protocol. If neither is possible, that effect type must remain disabled.

A dispatcher must never infer success from a timeout. It records an explicit unknown/reconciliation-needed outcome and retries only through the effect adapter's idempotent contract. No generic retry of arbitrary HTTP, shell, Git, or filesystem operations is permitted.

## Authorization and revocation

Before dispatch, the kernel rechecks:
- the run exists and is not revoked or expired;
- the run state permits this effect type;
- the effect type remains enabled by kernel policy;
- payload digest and schema are valid;
- the effect has not already been delivered or dead-lettered.

The outbox is not a way to preserve authority after a run is revoked. Revocation blocks pending effects. A leased effect may already be in flight; adapters must support cancellation or report an explicit uncertain result. The kernel must not claim that revocation can undo an external effect that has already happened.

## Audit and observability

Every enqueue, lease claim, lease expiry/reclaim, successful acknowledgement, retry classification, dead-letter, cancellation, and reconciliation outcome receives a bounded kernel audit event. Audit data contains IDs, effect type, digest, attempt, outcome and timestamps; it does not contain secret-bearing payload content.

Outbox state changes and their audit records are committed atomically. The dispatcher records the remote idempotency key and adapter result reference, not credentials or unrestricted response bodies.

## Required tests

- enqueue commits with the operation and disappears on handler rollback;
- same operation replay creates no second intent;
- unique constraint rejects duplicate intent identity;
- concurrent workers cannot hold the same live lease;
- expired lease can be reclaimed, and stale token cannot acknowledge;
- crash after remote success but before acknowledgement is reconciled through the stable effect ID;
- revocation/expiry before dispatch blocks pending effects;
- revocation during dispatch produces an explicit uncertain/cancelled outcome;
- permanent failures dead-letter after bounded attempts;
- malformed/oversized payloads and unknown effect types fail closed;
- outbox rows and audit events survive process restart and database recovery;
- no effect adapter can receive arbitrary destinations or raw commands from harness input.

## Implementation boundary

Implement the storage/state machine first, then a deterministic fake adapter and crash-injection tests. Do not enable a real external adapter until it has a closed payload schema, a stable remote idempotency mechanism, explicit destination policy, least-privilege credentials, and Windows 11 integration tests. The dispatcher must run as a kernel-owned component, never inside the harness process.
