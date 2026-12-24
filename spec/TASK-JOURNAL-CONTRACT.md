# Task Journal Contract v1

**Status:** design contract only. No runtime implementation or recovery guarantee is implied by this document.

## 1. Purpose

Define a kernel-owned durable task journal that lets a task-execution system reconstruct the last verified state of a multi-agent task after process restart, transient-context loss or context compaction.

The journal stores structured task state and references to immutable evidence. It is not a conversation transcript database and is not a substitute for run authority, the broker audit ledger, evidence snapshots, artifact quarantine or Windows OS isolation.

## 2. Non-goals

- It does not implement a harness runtime, agent scheduler, model provider or ACP session.
- It does not grant capabilities or authorize external effects.
- It is not an OS sandbox or H4 approval.
- It does not promise that a native harness session survived a process or host failure.
- It does not store raw prompts, full transcripts, credentials, API keys, environment dumps or unrestricted logs.
- It does not make an unverified workspace or repository state trustworthy merely because a checkpoint exists.

## 3. Authority and trust boundary

1. Every task run is bound to one authoritative BrokerRunBinding: task ID, run ID, attempt and binding digest.
2. Task-journal mutations are kernel/broker operations. Harness processes and subagents never receive direct access to the SQLite database or journal file.
3. Every mutation rechecks current run authority, expiry, revocation, status and the actor's registered membership/lease.
4. A task checkpoint is state evidence, not an authorization grant. It cannot widen the run's capabilities, source allowlist, byte/request quota or filesystem scope.
5. Checkpoint writes use a dedicated task.checkpoint capability with independent request/byte quotas; do not silently reuse progress.append. Agent registration, lease issue/revocation and task-run lifecycle administration are kernel-only control-plane operations.
6. Agent identity is derived from the broker-owned ACP/session-to-agent binding. The broker must never trust agentId, role or lease epoch supplied in an untrusted request payload.\n7. External effects remain in the transactional outbox and are never replayed merely because a task checkpoint is replayed.

## 4. Identity and team shape

- TaskRunId, TaskId, RunId and AgentId are opaque bounded identifiers.
- Exactly one Main agent exists per task run.
- At most four Subagent identities may be registered; maximum team size is five.
- Roles are descriptive (Main, Planner, Implementer, Reviewer, Researcher) and do not themselves grant permissions.
- Agent IDs are issued by the broker when a session is registered; agents cannot self-select or impersonate another agent.\n- Every subagent has a parent agent ID; v1 should require the main agent as the direct parent to avoid an unbounded nested delegation tree.
- Each agent has an independent checkpoint sequence, lease epoch and state.
- Replacing a failed agent creates a new lease epoch; it does not silently reuse the old process identity.

## 5. State machines

### Task run

States:
- Created
- Planned
- Active
- Paused
- Verifying
- Completed
- Failed
- Cancelled
- RecoveryRequired

Allowed transitions:
- Created -> Planned | Cancelled | Failed
- Planned -> Active | Cancelled | Failed
- Active -> Paused | Verifying | Failed | Cancelled | RecoveryRequired
- Paused -> Active | Cancelled | Failed | RecoveryRequired
- Verifying -> Active | Completed | Failed | Cancelled | RecoveryRequired
- RecoveryRequired -> Paused | Failed | Cancelled

Completed, Failed and Cancelled are terminal. Reopening a terminal run requires a new attempt/run binding, not mutation of the old run.

### Agent

States:
- Registered
- Ready
- Active
- Waiting
- Completed
- Failed
- Cancelled
- LeaseExpired

Allowed transitions:
- Registered -> Ready | Cancelled
- Ready -> Active | Cancelled
- Active -> Waiting | Completed | Failed | Cancelled | LeaseExpired
- Waiting -> Active | Completed | Failed | Cancelled | LeaseExpired
- LeaseExpired -> Ready only after a new lease epoch is issued and the supervisor reconciles the old process identity
- Completed, Failed and Cancelled are terminal.

A lease expiration is not proof that the underlying process exited. The supervisor must reconcile the process handle and Job Object state separately.

## 6. Checkpoint document

A checkpoint is a bounded, versioned, canonical JSON document. Minimum fields:

- schemaVersion
- taskRunId, taskId, runId, attempt
- agentId, role, agentLeaseEpoch
- checkpointSequence, phase
- objective
- completedItems
- nextActions
- openQuestions
- decisions
- fileClaims
- acceptanceCriteria
- testResults
- evidenceSnapshotIds
- repositoryCommit
- worktreePatchDigest
- resourceUse
- createdAtUtc

Validation requirements:
- Unknown JSON members are rejected.
- The canonical serialized representation is hashed before persistence.
- Maximum checkpoint payload: 64 KiB.
- Every array and string has a separate explicit count/length limit.
- Evidence references must resolve to sealed, validated evidence snapshots that remain authorized for the current run.
- Repository commit and patch digest use strict SHA-1/SHA-256 hex formats as appropriate; no arbitrary filesystem path is stored as a substitute for a digest.
- fileClaims contain normalized repository-relative paths only; v1 accepts ASCII paths only until Unicode normalization/case-folding is explicitly specified. Reject absolute paths, traversal, ADS, device names, reparse escape and case-folding collisions.
- No transcript, prompt history, credentials, API keys, cookies, access tokens, environment variables, arbitrary process dumps or unrestricted command output is accepted.
- The schema is allowlisted; secret scanning is defense in depth, not the primary control.

## 7. Persistence and transaction rules

The implementation should use the existing broker SQLite database and its established durability policy:
- WAL journal mode;
- synchronous=FULL;
- foreign keys enabled;
- trusted_schema=OFF;
- serialized writers using BEGIN IMMEDIATE;
- atomic commit of task-run revision, checkpoint, event/audit record and idempotency result;
- rollback leaves the operation retryable;
- optimistic concurrency uses an explicit expectedRevision;
- idempotency binds operation ID to a canonical request digest;
- checkpoints and events are append-only and hash-chained.

Initial quotas to validate in implementation:
- maximum 5 agents per task run;
- maximum 64 KiB per checkpoint;
- maximum 4096 checkpoints/events per run;
- maximum 4 MiB total checkpoint payload per run;
- maximum 256 file claims per agent;
- bounded checkpoint frequency and per-agent write quotas.

These are proposed v1 limits, not yet measured capacity targets.

## 8. Recovery algorithm

Recovery must be fail-closed:

1. Load the authoritative run binding and verify it is active, unexpired and not revoked.
2. Verify the complete event/checkpoint hash chain and all stored digests.
3. Verify task-run and agent state transitions; reject impossible or terminal-state mutation.
4. Select the latest valid checkpoint per registered agent and the latest main-agent aggregate checkpoint.
5. Revalidate each evidence snapshot ID against the run's current allowlist and sealed/validated state.
6. Reconcile repository commit, worktree patch digest and file claims against the actual workspace before resuming.
7. Reconcile process liveness using held process handles/Job Object state; a journal lease alone never proves process liveness.
8. Expired leases require a new epoch and explicit restart decision.
9. Reauthorize every pending external action independently; do not replay outbox effects from a checkpoint.
10. If any digest, authority, repository, evidence or process invariant cannot be established, transition to RecoveryRequired and do not launch an agent.

A valid checkpoint means “this structured state was durably recorded”; it does not mean the external world is unchanged.

## 9. Context compaction

Compaction is a new append-only checkpoint, not destructive rewriting:
- completed work is summarized and linked to immutable evidence/artifact IDs;
- active objectives, unresolved questions, decisions, next actions and safety constraints remain explicit;
- old checkpoint hashes remain verifiable;
- compaction is idempotent and has a measurable payload reduction;
- raw conversation transcripts are excluded by default.

A compaction algorithm must be evaluated for information loss on held-out task recovery tests before it is enabled automatically.

## 10. Multi-agent collaboration and file ownership

- The main agent owns task-level state transitions, integration and final verification.
- Subagents receive explicit task scopes and bounded file claims.
- Exclusive file claims are the default. Overlap requires an explicit shared-read-only or serialized handoff.
- Subagents return patch/artifact references; they do not concurrently mutate a shared canonical worktree by default.
- The main agent validates and integrates patches, then records the resulting repository commit and evidence references.
- Agent roles and file claims are not substitutes for OS-level access controls.

## 11. Proposed API surface

- CreateTaskRun
- RegisterAgent
- AcquireAgentLease
- TransitionTaskRun
- TransitionAgent
- AppendCheckpoint
- ClaimFiles
- ReleaseFiles
- GetRecoverySnapshot
- VerifyTaskJournal

AppendCheckpoint requires the dedicated task.checkpoint grant and a broker-derived actor/session binding. RegisterAgent, AcquireAgentLease and task-run lifecycle administration are kernel-only. All mutating APIs require the current run binding, actor identity, expected revision, idempotency operation ID and bounded request digest.

## 12. Required acceptance tests

1. Every allowed state transition succeeds; every unlisted transition is rejected.
2. Terminal runs cannot be reopened.
3. Two writers using the same expected revision produce one success and one conflict.
4. Exact idempotent retry replays; same operation ID with a different digest conflicts.
5. Tampering with a checkpoint, event, previous hash or payload digest is detected.
6. Revoked, expired, failed, cancelled or sealed authority cannot append a checkpoint.
7. Unregistered agent, wrong parent, duplicate main agent and sixth agent are rejected.
8. Stale lease epoch cannot write after replacement.
9. Unknown checkpoint fields, oversize payloads and invalid identifiers are rejected.
10. Unsealed, unvalidated or non-allowlisted evidence references are rejected.
11. Path traversal, absolute paths, ADS, device names and normalized path collisions are rejected.
12. Conflicting exclusive file claims are rejected.
13. Transaction failure between checkpoint, task-state update and audit event leaves no partial commit.
14. Restart recovers the last valid checkpoint and does not infer process liveness from lease state.
15. Corrupt repository digest or unavailable evidence yields RecoveryRequired, not automatic resume.
16. Compaction preserves all active/open items and produces a verifiable new checkpoint.
17. Quota exhaustion is atomic and does not partially update task state.
18. Outbox effects are not replayed by task recovery.

## 13. Implementation gates and explicit non-claims

Before implementation:
- add the dedicated task.checkpoint capability and broker-derived actor/session identity;
- define canonical JSON schema and migration/version policy;
- define exact quota and retention policy;
- map evidence snapshot IDs to the existing evidence store;
- define how repository commit and worktree patch digests are produced and verified.

Before any live multi-agent task:
- pin a native harness and verify its ACP/session lifecycle on the target Windows host;
- verify process-tree containment and the selected AppContainer profile;
- specify network capabilities explicitly;
- pass the relevant H4 gates for the chosen threat model.

This contract is not implementation evidence, not a transcript-memory feature, not an OS sandbox, and not approval for unattended execution.

## 14. SQLite schema v1 implementation boundary

The first durable storage foundation uses a separate task-journal schema version table so it can evolve independently of the existing broker ledger schema. The current schema initializer creates:

- task runs bound by foreign key to an existing broker run, with task/run/attempt identity, state and monotonic revision;
- broker-issued agent identities, role and direct-main parent relationship, bounded team size, explicit state and lease epoch;
- agent session leases with immutable session-binding digest and issuance/expiry timestamps, one active lease per agent;
- append-only task events and checkpoints with payload digests, canonical checkpoint digest, previous hash and event hash;
- file claims with exclusive/shared-read-only modes and a database trigger preventing conflicting owners;
- immutable per-task idempotency operation records.

Database triggers enforce one main agent, at most four subagents, direct parent binding, agent and task state transitions, monotonic lease epochs, one active lease, active lease/current epoch checks for checkpoint insertion; expiry is re-evaluated by the authorized kernel mutation path inside its transaction, append-only checkpoints/events/idempotency records, and task file-claim conflict rules. Task-run state changes must increment the revision exactly once and follow the declared transition graph.

The schema is not yet a complete task-journal runtime. It does not expose mutation APIs, verify the full hash chain, atomically bind each checkpoint to a broker idempotency/audit record, or implement restart recovery. Those operations must be implemented in kernel-only code using one SQLite transaction and current run authorization. The schema alone does not establish process liveness or OS isolation.


## 15. Current recovery implementation boundary

The current broker implementation now verifies the durable task-journal hash chain and exposes
`QuarantineTaskRunAfterHostRestartAsync` as the trusted host-startup entry point. For every
non-terminal task, this operation preserves committed checkpoints, revokes active agent leases,
moves the task to `RecoveryRequired`, and appends the corresponding recovery events in the
journal transaction. Repeating the operation is idempotent. A corrupt journal or unknown task
fails closed.

This is deliberately **quarantine, not resume**. `AwaitingHostProcessVerification` is a
classification state, not permission to reuse a lease. No automatic process reattachment,
ACP-session restoration, Gateway reconnection, or lease reissuance is implemented. Until a
separate recovery protocol proves the exact process creation time, Job Object membership,
AppContainer package SID, ACP session binding, and authenticated IPC peer under the new Host,
the only permitted disposition is terminal recognition or `RecoveryRequired`. Checkpoints
remain durable evidence; they do not prove that the old process is alive or trustworthy.
