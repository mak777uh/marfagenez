# Trusted harness group supervisor contract

**Status:** v1 process/session orchestration and Broker task/checkpoint binding implemented; exact-head Windows CI passed. Broker-mediated task description and checkpoint append now route through the per-agent MCP gateway and current broker actor lease. Evidence reads, durable host heartbeat and automatic restart recovery remain open. The in-process broker-backed wrapper monitors the supervisor and revokes leases after unexpected process/group or gateway loss.

## Ownership model

The trusted host owns one native ACP process/session for the Main role and up to four persistent worker harnesses: Planner, Implementer, Reviewer and Researcher. Worker roles are unique in a group and must be direct children of the registered Main agent. Agent IDs are bounded ASCII identifiers. A group cannot contain a second Main or a sixth agent.

Each harness receives its own AppContainer context and its own ACP Job Object. The host requires an AppContainer context for every managed process; the ACP adapter applies the configured Job Object process/memory limits. Native harness tools, plugins, prompts, event formats and internal agent loops remain inside the selected harness.

## Runtime operations

- Start Main and create its native ACP session.
- Start a worker only after Main exists and bind it to Main as parent.
- Route prompts and ACP session events to/from the selected native session.
- Return an immutable group snapshot with native agent identity, session ID, PID and process start time.
- Verify liveness by checking both the retained ACP session/process handle and the PID/start-time pair, preventing PID reuse from being mistaken for the original process.
- Stop one worker independently; stopping Main or disposing the group closes all worker Job Objects and their process trees.

Permission policy defaults to the ACP adapter's deny behavior. A trusted caller may supply a policy callback; this callback is the intended future Broker authorization integration point. Harness JSON never supplies trusted actor identity.

## Evidence boundary

The current group test uses five mock ACP processes, each in a distinct zero-capability AppContainer, and verifies main/worker roles, prompt routing, process identity, duplicate-role/parent/capacity rejection, worker stop and group teardown. It proves outer process/session orchestration only.

It does not prove real Goose `session/new`, model inference, real tool calls, broker actor/session issuance, checkpoint routing, typed durable handoff, restart recovery, cross-process IPC, or complete H4. No automatic task resume is claimed. The host is not yet a full production agent runtime.

## Next integration

1. Add Broker-owned task bootstrap and session lease issuance bound to verified host process identity and native session ID.
2. Route authorization decisions through the broker before ACP permission responses and before checkpoint writes.
3. Persist agent lifecycle events and task-state transitions in journal v2.
4. Add host instance heartbeat/revocation and fail-closed restart recovery.
5. Exercise the full path with a real native harness once deterministic session creation is available.

## Broker-bound task and session authority

`BrokerBackedHarnessGroup` is the trusted in-process bridge between the ACP supervisor and the Broker ledger. It creates a task run under an active run authority, starts the AppContainer-bound Main harness, and asks the Broker to issue an actor-session lease bound to the verified process ID, process start time, digest of the native ACP session ID, host-instance ID and a random nonce. Worker registration and lease issuance follow the same order.

The actor-session digest is generated and retained by the Broker/host boundary. It is never accepted from harness JSON and is not exposed by the wrapper. The wrapper also retains each agent's expected AppContainer package SID and exposes an internal gateway-peer verifier: the named-pipe inspector must supply the SID read from the connected process token, while the supervisor independently verifies PID creation time and membership in the exact ACP Job Object. A same-user process outside that job or a process with a mismatched package SID is rejected. Checkpoint writes use the host-held actor context and the Broker rechecks current authority and lease state transactionally. A stopped or revoked session cannot replay a checkpoint mutation.

ACP permission requests remain deny-by-default in this wrapper. The current implementation does not yet translate native permission requests into Broker operations; do not grant tool permissions through an ad hoc callback. The future permission adapter must derive the agent identity from the trusted host routing table and reauthorize each operation in Broker.

The broker-backed wrapper runs a bounded in-process liveness monitor. It polls the supervisor snapshot, detects unexpected Main exit or supervisor disposal, revokes all broker actor leases and run authority, and tears down the process group fail-closed. A regression test kills Main unexpectedly and waits for journal recovery classification to become `RecoveryRequired`. This is process-lifetime monitoring only; it is not a durable host heartbeat and does not survive host termination. Disposal and fail-closed paths revoke agent leases and the run, then tear down the supervised process group. This is intentionally terminal; durable host heartbeat, abandoned-lease process verification and automatic task resume are not implemented. After a host process crash, the new host must classify the journal and require fresh OS process/session proof; an unexpired lease alone is not sufficient. The integration test uses mock ACP processes in separate AppContainers; it is not evidence of real Goose model/tool execution or complete H4.

## Launch resource ownership and retry semantics

The caller transfers ownership of `AcpLaunchSpec.AppContainerContext` to the supervisor when calling `StartMainAsync` or `StartWorkerAsync`. Every rejection before a session is registered disposes that context, including invalid roles, duplicate roles, invalid parent, capacity exhaustion, cancellation while waiting for the supervisor gate, and ACP launch/session initialization failures. Ownership is retained by the supervisor only after the native session is created and its snapshot is constructed.

Session entries are removed from the supervisor registry only after `AcpProcessSession.DisposeAsync` succeeds. If disposal fails, the entry remains registered so a later `StopAgentAsync` or `DisposeAsync` can retry; the group refuses to start a replacement Main while any prior session remains. Group cleanup attempts every managed session and reports aggregate failures rather than silently dropping process/job handles.

These guarantees cover trusted-host resource ownership. They do not upgrade Job Objects into a sandbox and do not replace the separate H4 isolation acceptance suite.

