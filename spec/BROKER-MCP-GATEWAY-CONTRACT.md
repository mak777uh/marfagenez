# Broker MCP Tool Gateway Contract

**Status:** implementation contract; no MCP gateway is exposed yet. The current ACP adapter sends an empty `mcpServers` list, and native ACP permission requests remain deny-by-default.

## 1. Purpose and boundary

Expose a deliberately small, task-scoped tool surface to native harnesses without giving harness processes direct access to the authoritative SQLite database, filesystem roots, credentials, or host process controls.

Marfagenez remains the outer control plane. The selected native harness owns its agent loop, model/provider integration, native plugins, native subagents and conversation context. The gateway is an MCP capability adapter, not a second agent runtime.

Initial tools, after their runtime handlers and tests exist:

- `task.describe`: read-only bounded task/run/agent summary and current journal head.
- `task.checkpoint.append`: append one validated checkpoint under the broker-issued actor session.
- `evidence.read`: read a bounded slice from an immutable, allowlisted evidence snapshot.

The following operations are not exposed by the first gateway release: `artifact.stage`, `artifact.seal`, `progress.append`, `claim.propose`, `run.cancel`, and `workspace.diff`. They require dedicated runtime handlers, independent validation or explicit outer-control-plane semantics. Membership in `BrokerOperations.All` is not sufficient to expose an MCP tool.

## 2. Trust boundaries and identity

1. A distinct gateway process runs per ACP agent inside that agent's AppContainer and Job Object tree.
2. The gateway receives only an opaque per-run IPC endpoint and a short-lived connection nonce through its filtered launch environment. It never receives the broker database path or run-binding digest.
3. The trusted host creates the IPC endpoint and binds it to exactly one `runId`, `taskRunId`, `agentId`, host instance and current actor-session lease.
4. The broker derives actor identity from the authenticated IPC client process, its AppContainer package SID, Job Object membership and host-side process/session registry. Identity fields in MCP arguments are ignored or rejected.
5. The broker rechecks process identity and current lease/authority on every operation, including idempotent replay. A stale PID, reused PID, mismatched package SID, wrong Job Object, revoked lease, expired run or wrong endpoint binding fails closed.
6. No shared pipe name, caller-provided PID, actor ID, role, lease epoch, task ID, run ID or binding digest is accepted as authentication.

Named-pipe ACLs are necessary but not sufficient. The server must obtain the connected client PID using the OS API, open and inspect the client token, compare the expected AppContainer package SID, verify that the process is in the expected Job Object, and bind the connection to a host-owned process handle/start-time tuple. If any identity proof is unavailable, the request is denied. The design must include pipe-instance limits, message-size bounds, handshake deadlines, per-client request limits and disconnect cleanup.

## 3. Wire protocol

- MCP transport: stdio between native harness and its per-agent gateway process.
- Gateway-to-host transport: Windows named pipe with message framing; the broker endpoint is not exposed outside the local machine.
- Protocol version and message schema are explicit and versioned.
- Each request has a random operation ID, tool name and bounded JSON arguments. The trusted gateway supplies no authority: the broker attaches task/run/attempt/binding context from its endpoint registration.
- Maximum request and response sizes are bounded before JSON parsing; strict UTF-8, duplicate-property rejection, depth limits and closed schemas apply.
- Unknown methods, tools, properties, schema versions and capabilities are denied. No generic shell, arbitrary file, URL, process, SQL, reflection or dynamic plugin tool exists.
- Tool discovery returns only the exact tools enabled by the task's broker-owned capability grants.

## 4. Authorization and execution

Every tool call follows this order:

1. Validate IPC peer identity and endpoint registration.
2. Parse and validate the MCP tool request against a closed tool-specific schema.
3. Resolve the host-owned actor session; verify current process identity and lease.
4. Construct a broker request using broker-owned task/run/attempt/binding data.
5. Re-load run authority and evaluate capability, expiry, revocation and quotas.
6. Re-check actor-session authority inside the same SQLite write transaction used for mutation and idempotency replay.
7. Execute only transactional database effects in that transaction. Filesystem, process, network or other external effects must first be represented by a transactional outbox record and delivered by a separately idempotent worker.
8. Persist response, idempotency record and append-only audit event atomically.
9. Return a bounded, schema-validated response. Never return secrets, raw host paths, connection strings, process handles or session-binding digests.

For checkpoint append, the broker overrides/validates actor identity, role, lease epoch, task/run/attempt and sequence. The host must not trust a checkpoint's claimed actor identity. The shared journal sequence and per-agent checkpoint sequence are assigned/checked transactionally.

For evidence reads, the broker authorizes the source ID against the run allowlist, reserves byte/request quota and records the bounded read in the evidence audit chain. The tool cannot provide a URL or filesystem path.

## 5. Error and retry semantics

Stable machine-readable outcomes include: `INVALID_REQUEST`, `UNKNOWN_TOOL`, `NOT_AUTHORIZED`, `STALE_SESSION`, `QUOTA_EXCEEDED`, `SOURCE_NOT_FOUND`, `IDEMPOTENCY_CONFLICT`, `UNAVAILABLE` and `INTERNAL_ERROR`.

- A repeated operation ID with the same canonical request digest returns the stored response only after current authority and actor-session checks.
- Reusing an operation ID with different content returns an idempotency conflict.
- A timeout after request submission is ambiguous; the client retries only with the same operation ID and identical request.
- A pipe disconnect never implies that a side effect did not happen.
- No external side effect is claimed exactly-once unless the downstream system supports a durable idempotency key and reconciliation.
- Denials and protocol violations are audited without echoing sensitive payloads.

## 6. Lifecycle

- Gateway starts only after ACP process identity and broker actor-session issuance succeed.
- Gateway is bound to the exact agent process/job and AppContainer workspace.
- On worker stop, main stop, process exit, lease expiry, authority revocation or supervisor failure, the host closes the pipe, revokes the actor session and terminates the gateway process tree.
- The gateway cannot outlive its agent or reconnect to another run.
- Recovery creates a new authenticated endpoint only after host-side process/session verification. A journal lease alone is not proof of process liveness.

## 7. Required acceptance tests

- Positive: one permitted task.describe, checkpoint append and evidence read.
- Negative: wrong AppContainer SID, wrong Job Object, wrong PID/start time, PID reuse, another agent's endpoint, another run/task, stale/revoked/expired lease, missing capability, quota exhaustion, malformed/oversize/duplicate-key JSON, unknown method/tool/property, path/URL injection, forged actor fields, invalid checkpoint sequence, evidence source not allowlisted.
- Replay: same operation ID/same digest succeeds as replay after reauthorization; same ID/different digest conflicts; replay after revocation is denied.
- Lifecycle: gateway killed, worker killed, Main killed, host killed, pipe disconnect during request, timeout before/after commit, duplicate delivery, supervisor restart.
- Isolation: no DB file access, no inherited handles, no arbitrary host filesystem access, no network capability, no cross-agent pipe access.
- Every negative case asserts both the response and absence of unauthorized state mutation.

## 8. Implementation gates

1. Implement and test a Windows named-pipe identity primitive independently.
2. Implement a per-agent gateway process and authenticated host endpoint.
3. Implement read-only task.describe and evidence.read handlers.
4. Implement checkpoint append using the existing internal `BrokerTaskActorSession` and journal v2 writer.
5. Add the MCP server config to ACP `session/new` only after the IPC and lifecycle tests pass.
6. Run a real native harness smoke with no-secret deterministic fixtures; retain the empty MCP server list until that gate is green.
7. Do not mark H4 complete from these tests alone; integrate with the full H4 adversarial suite and independent review.


## Implemented Windows transport primitive (2026-12-24)

The Host assembly now contains an internal one-agent named-pipe endpoint primitive:

- Creates an unpredictable local pipe name and 256-bit connection nonce.
- Uses a protected DACL containing SYSTEM, the current host logon SID, ALL APPLICATION PACKAGES and exactly the expected AppContainer package SID.
- Sets `PIPE_REJECT_REMOTE_CLIENTS`; the pipe is created non-inheritable and in the ordinary local named-pipe namespace.
- Obtains the connected client PID from the pipe handle, opens the process and token, requires `TokenIsAppContainer`, reads the package SID from the OS token and records the process creation time.
- Delegates package-SID/PID/start-time verification to the trusted broker-backed supervisor, which checks membership in the exact ACP Job Object.
- Rejects unauthorized same-user clients before the bounded versioned nonce handshake; the handshake has a 4 KiB input limit and constant-time nonce comparison.
- Accepts one authenticated connection only. No broker database path, authority digest or capability grant is passed to the gateway process.

The endpoint is not yet wired to `AcpLaunchSpec.mcpServers`, does not yet run a gateway executable, and does not implement MCP framing or task/evidence/checkpoint handlers. The empty MCP server list remains in force until those pieces and lifecycle tests pass.


## 9. ACP MCP registration seam (2026-12-24)

The ACP adapter now accepts an explicit, typed AcpMcpServerConfig list on AcpLaunchSpec and forwards the same bounded configuration through session/new, session/load and session/resume.

- Default remains an empty list; this change grants no tool by default.
- At most eight servers are accepted; names are unique bounded ASCII identifiers.
- Executable paths must pass the ACP local executable checks; in AppContainer mode MCP executables must be staged inside the run workspace or installed under Program Files/Windows.
- Argument count/length and environment count/key/value sizes are bounded; NUL and line-break injection is rejected.
- Windows mock ACP tests inspect the registration payload for create/load/resume and reject duplicate server names before process launch.

This is only the ACP configuration seam. It does not create a gateway executable, named-pipe client, broker-side MCP dispatcher, or any enabled tool handler. Do not populate McpServers for production until those components and the real Goose tool-call test pass.


## ACP v1 wire-shape correction (2026-12-24)

The v1 stdio MCP server shape uses `name`, `command`, `args` and `env`, where `env` is an array of `{ name, value }` objects. This implementation targets the pinned Goose ACP v1 handshake and intentionally does not emit the v2 `type: stdio` discriminator. Environment names are unique case-insensitively on Windows. The serializer emits the protocol v1 shape; no environment values are logged.


## MCP JSON-RPC protocol core (2026-12-24)

`BrokerMcpJsonRpcServer` is now an implemented, transport-agnostic MCP JSON-RPC core in the Host assembly.

- Supports `initialize`, `ping`, `tools/list` and `tools/call`; notifications do not receive responses.
- Exposes exactly `task.describe`, `evidence.read` and `task.checkpoint.append`. Unknown tools are rejected before reaching the dispatcher.
- Enforces a 1 MiB message bound, JSON depth 16, unique object keys, a closed JSON-RPC envelope, object-only tool arguments and closed top-level tool schemas.
- The dispatcher is injected by the trusted host; tool errors are returned without echoing exception text or sensitive request data.
- Windows ACP tests cover initialize, the exact tool list, dispatch allowlisting, notification behavior, duplicate-key rejection, malformed JSON and oversize messages.

**Explicitly not complete:** this class is not a standalone executable, does not own stdio or named-pipe framing, does not authenticate a peer, does not activate a pending connection after lease issuance, and has no production dispatcher. It must only be placed behind the authenticated per-agent transport. No ACP `mcpServers` registration is enabled by this change.


A separate `BrokerNamedPipeRpcServer` framing loop is also implemented. It accepts only an already-authenticated duplex stream, processes one request at a time, enforces 1 MiB request/response bounds, rejects empty/partial/oversize frames, uses a bounded per-request cancellation timeout, and emits newline-delimited responses. The caller must delay starting this loop until actor lease issuance and current-authority verification. It is not yet wired to `BrokerNamedPipeEndpoint` or the supervisor, and it does not replace `BrokerWireCodec`/`BrokerResponseCodec` validation in the future dispatcher.


## Two-phase gateway bootstrap (2026-12-24)

ACP may launch an MCP stdio child during `session/new`, while the broker actor lease is issued only after native session creation returns. Requiring a live lease during the initial pipe handshake creates a bootstrap deadlock/retry race. The Host now separates two checks:

1. `VerifyGatewayPeerIdentityAsync` is pre-lease transport authentication only: it compares the OS-observed AppContainer package SID with the package SID supplied by the trusted launch context and verifies the PID/start-time tuple is a descendant of the exact owning ACP Job Object. It grants no tool authority.
2. The accepted connection remains pending. Before any RPC dispatch, the Host must call `VerifyGatewayPeerAsync` again after actor-session issuance; this checks current live lease/process identity and the package SID recorded for the agent.

The Windows integration fixture now makes the ACP `session/new` handler wait for the MCP child to complete its nonce handshake, proving that the identity phase can finish before `session/new` returns. It then verifies the post-lease activation check separately. The actual production endpoint-to-RPC loop orchestration remains to be wired; no tool dispatch is permitted during the pending phase.


The pre-lease verifier deliberately does not acquire the supervisor lifecycle semaphore: the supervisor holds that semaphore while awaiting `session/new`, so using the normal post-session verifier would deadlock exactly when the MCP child connects. `HarnessGroupSupervisor` now publishes the just-started ACP session in a concurrent pending-session map before sending `session/new`; the identity-only verifier checks the descendant against that session's retained Job Object without waiting for session completion. The pending entry is removed on successful registration or failed startup. The broker-backed post-lease verifier continues to use the normal gated supervisor path.


## Standalone MCP gateway process and RPC envelope (2026-12-24)

A self-contained `win-x64` executable project now exists at `src/Marfagenez.Harness.McpGateway/`.

- Reads MCP JSON-RPC only from stdin and writes protocol responses only to stdout; diagnostics go to stderr and never include the pipe nonce.
- Connects only to the local named pipe named by `MFZ_BROKER_PIPE`, proves possession of `MFZ_BROKER_NONCE` in the versioned handshake, and validates the acknowledgement.
- For each tool call, sends a serialized request ID, the allowlisted tool name and arguments. The wire envelope intentionally contains no task/run/agent ID, capability, lease, binding digest, path or URL; those values must be resolved by the authenticated Host connection.
- Enforces bounded strict UTF-8 newline framing, serial request/response matching, a 30-second request timeout and connection closure on ambiguous transport failure. It does not silently retry a possibly committed operation with a new ID.
- `BrokerGatewayPipeProtocol` defines the closed request/response envelope and checks the response request ID.
- Windows tests cover nonce handshake, evidence-read round-trip, denied response, mismatched response ID and invalid bootstrap inputs. The verifier also publishes the self-contained Windows executable.

**Still not production-wired:** `BrokerBackedHarnessGroup` does not yet stage this executable into an AppContainer workspace, add it to ACP `mcpServers`, or own the pending-to-active pipe/RPC orchestration. The Host-side dispatcher is not implemented. The executable and protocol tests do not constitute a real Goose tool call. Keep ACP `mcpServers` empty until the Host dispatcher, process staging, lifecycle cleanup and real-harness conformance are complete.


## Per-agent Gateway package staging helper (2026-12-24)

`BrokerMcpGatewayStager.StageAsync` now copies a trusted host-published Gateway package into a new `broker-gateway` directory inside one AppContainer workspace and returns the explicit ACP v1 stdio server configuration. It rejects reparse points, path escapes, pre-existing staging destinations, empty/oversized packages, more than 128 files, and packages larger than 256 MiB; it records SHA-256 for each staged file and verifies the copied bytes. The returned environment contains only the local pipe name and bootstrap nonce; command-line arguments remain empty.

Windows tests verify executable/dependency copying, path placement, hashes, ACP config, overwrite refusal and missing-executable rejection. This helper is not yet invoked by `BrokerBackedHarnessGroup`; the runtime still needs to create the endpoint before ACP start, call the stager, add the returned config to `McpServers`, retain the pending connection, and start the RPC loop only after the lease is issued and revalidated. Package source must be a trusted host-published directory; this helper is not a general-purpose untrusted archive extractor and does not claim handle-relative TOCTOU protection.


## Host-side Broker tool dispatch (2026-12-24)

The Host now has a per-agent `BrokerGatewayRpcDispatcher` that binds the authenticated connection to the trusted agent ID captured by the Host, rechecks OS process identity and live broker lease before opening the RPC loop, and routes each bounded request through `BrokerBackedHarnessGroup`. The group rechecks current authority on every call.

- `evidence.read` derives task/run/attempt/binding digest from the broker-created task context. `BrokerEvidenceSnapshotStore` rechecks the actor's current lease epoch and session-binding digest inside the same SQLite transaction as the evidence authorization/read/audit operation.
- `task.checkpoint.append` accepts only the checkpoint content payload. The Host injects task/run/attempt, agent ID, role, lease epoch, binding digest and operation ID from trusted state, validates the canonical journal record, and routes it through the existing transactional/idempotent checkpoint writer. The supplied checkpoint timestamp is treated as payload data so identical operation IDs remain replay-stable.
- `task.describe` reads the immutable broker-run description (objective, scope, acceptance criteria and non-goals), includes its SHA-256 digest and authoritative task/run/attempt IDs, and requires the `task.describe` capability. If no description was supplied at run registration, it returns `TASK_DESCRIPTION_UNAVAILABLE` rather than fabricating one.
- Unknown tool names, invalid argument shapes and missing/revoked leases fail closed. Error responses do not echo exception text.

Windows integration tests exercise the AppContainer child handshake before `session/new` returns, then start the dispatcher only after the actor lease is issued, perform a real named-pipe RPC request, verify the unavailable task-description result, and confirm clean disconnect. Broker-backed tests cover actor-bound evidence read, checkpoint append with host-derived identity, and idempotent replay.

**Still not complete:** `BrokerBackedHarnessGroup` does not yet create/stage the Gateway endpoint/config automatically or own the pending-to-active connection lifecycle. The Gateway executable is not yet registered with Goose in production. The task description persistence path and real Goose tool-call conformance remain open.


## Immutable task description persistence (schema v3)

`BrokerRunBinding` can carry an optional `BrokerTaskDescription`. Run registration validates and stores a canonical JSON document plus SHA-256 digest in `broker_task_descriptions` within the same SQLite transaction as the run binding. The v2-to-v3 migration creates this table and immutable update/delete triggers. The codec bounds the objective, each list, item lengths and total UTF-8 bytes, rejects duplicate list entries and unknown/duplicate JSON properties, and verifies the stored canonical form and digest when the Host loads a task run. Descriptive metadata grants no capabilities; `task.describe` executes through the broker's authorized transaction path, including current run authority, the immutable capability grant, response-size quota, idempotency, audit and actor-session recheck. Existing runs without a description remain valid and return `TASK_DESCRIPTION_UNAVAILABLE` after authorization.


## Host lifecycle activation (runtime implementation slice)

`BrokerBackedHarnessGroup.CreateAsync` accepts a trusted published Gateway directory or reads `MFZ_BROKER_MCP_GATEWAY_PACKAGE`. For each Main/worker launch it creates the per-agent named-pipe endpoint before ACP `session/new`, stages the self-contained Windows Gateway into that agent's private AppContainer workspace, and appends exactly one `broker-gateway` ACP v1 stdio registration. The supervisor retains the pending root-process identity window while the Gateway child starts. The endpoint authenticates the child PID/start-time, AppContainer package SID, exact Job Object membership and one-time nonce, but does not dispatch tools yet.

The Gateway handles MCP `initialize` and `tools/list` locally, so the ACP `session/new` handshake can finish without a broker actor lease. Host then issues the broker actor lease, revalidates the accepted Gateway peer against that lease, closes the pending identity window and starts the per-agent RPC dispatcher. Tool calls sent earlier remain buffered until this post-lease dispatcher starts; no pre-lease broker operation is executed. Each tool call then rechecks live process/lease and operation-specific authorization. An unexpected Gateway disconnect fails the broker-backed group closed; normal teardown revokes authority, cancels the RPC loop, closes the pipe and terminates the supervised Job Object tree.

Windows integration tests publish and stage the actual self-contained Gateway executable, launch it as a child of the mock ACP agent inside AppContainer/Job, exercise MCP initialize and the closed three-tool list, queue `task.describe` before `session/new` completes, assert no pre-lease response, and verify the response arrives only after actor lease issuance. The same Windows verification also starts the pinned real Goose ACP v1 harness with this per-agent Gateway registration inside AppContainer/Job and verifies the Gateway peer is authenticated and the Host dispatcher activates after lease issuance. The mock ACP integration test exercises a queued `task.describe` call end-to-end. A real Goose-originated `tools/call` remains NOT-VERIFIED because the smoke does not invoke a model-driven tool call.


### AppContainer named-pipe namespace requirement

- The per-agent pipe name is rooted in the Windows LOCAL namespace (full Win32 path: \\\\.\\pipe\\LOCAL\\MfzBroker_<random>). This is required for packaged/AppContainer clients on supported Windows versions; a pipe under the global \\\\.\\pipe\\MfzBroker_* namespace is not a valid AppContainer IPC endpoint even when its DACL grants the package SID.
- Host creation, Gateway connection, staging validation and tests must preserve the exact LOCAL prefix. Do not silently fall back to the global pipe namespace.
- This namespace rule is a transport prerequisite, not peer authentication: the endpoint still validates the connected package SID, exact process creation identity and Job Object membership, and withholds broker authority until MCP initialization, notifications/initialized and the closed tools/list handshake have completed.
