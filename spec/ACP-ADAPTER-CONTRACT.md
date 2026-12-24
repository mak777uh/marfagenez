# ACP v1 process-adapter slice

**Status:** ACP v1 stdio transport and native suspended Windows launch are implemented. An optional per-run zero-capability AppContainer context is integrated. A pinned Goose v1.44.0 real-binary initialize/session-new probe is wired in `spec/NATIVE-HARNESS-CONFORMANCE.md`; its exact-head Windows CI result is pending. Full H1 behavior, H2 broker integration, H3 recovery and complete H4 OS isolation remain pending.

## Scope

The first-party **Marfagenez.Harness.Acp** library is a deliberately narrow Windows-native ACP v1 stdio adapter. It is not a generic agent runtime. It does not replace the native agent loop, model integration, memory, plugins, tools, subagents or approvals.

The current slice implements:
- absolute local .exe launch through native `CreateProcessW`, a fixed working directory, a correctly quoted command line and no shell interpolation;
- a filtered child environment (small Windows runtime allowlist plus explicit per-invocation overrides; override values are never written to logs);
- newline-delimited UTF-8 JSON-RPC 2.0 framing with strict UTF-8, bounded message size, request/response correlation and a bounded event queue that fails rather than silently dropping events;
- ACP v1 initialization with **no advertised filesystem, terminal, elicitation, subagent, plan or other optional client capabilities**;
- session/new, session/prompt, capability-gated session/load and session/resume (including required cwd and MCP server fields), and session/cancel;
- preservation of native session update event types and IDs, while redacting agent_thought_chunk content before it enters the event stream;
- fail-closed session/request_permission: the default policy chooses only a concrete reject_once option; if no such option is offered or a policy response is invalid, it returns cancelled. It never chooses an allow option;
- unknown Agent-to-Client methods are answered with JSON-RPC method-not-found; no filesystem/terminal RPC implementation is present;
- `CREATE_SUSPENDED` plus `PROC_THREAD_ATTRIBUTE_JOB_LIST`: the child is assigned to its Job Object at process creation and membership is verified against the exact parent-held handle before `ResumeThread`;
- optional `WindowsAppContainerRunContext`: a unique zero-capability AppContainer profile, protected per-run workspace and profile-local temp/data directories; `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` is supplied at process creation, and the suspended token must report the exact expected package SID and zero declared capabilities before resume;
- when AppContainer context is present, the working directory is constrained to its workspace, the executable must be staged in that workspace or installed under Program Files/Windows, and the environment omits inherited user-profile variables; the context is consumed by the session and cleaned after the Job Object process tree is drained;
- dedicated stdin/stdout/stderr pipes with `PROC_THREAD_ATTRIBUTE_HANDLE_LIST`; only the three child-side stdio handles are inherited, parent pipe ends are non-inheritable, and the Job Object handle is not inherited;
- stderr draining with a bounded in-memory tail, deadlines on every request/response exchange and an independently configurable permission-policy callback, a 64-event bounded queue that fails rather than drops on overflow, and graceful stdin-close shutdown under an unnamed Windows Job Object configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`; root-process exit also triggers Job Object termination so surviving descendants do not outlive the ACP root.

The mock agent is a child process (the test executable itself) and exercises real native stdin/stdout/stderr pipes, creation-time Job Object assignment, the explicit inherited-handle allowlist, root-exit descendant cleanup, session-disposal descendant cleanup, and optional AppContainer package/workspace/descendant checks. Request deadlines and permission-policy deadlines are separate settings; a callback that ignores its cancellation token cannot hold the protocol reader indefinitely. No installed agent is launched by CI.

## Security boundary and residual risk

**ACP is a protocol, not a sandbox.** Permission requests are advisory and do not prevent the agent from performing its own operations. Without an AppContainer context, an agent process has the operating-system permissions of the account that launched it. With the optional context, the adapter creates a per-run AppContainer token with zero declared capabilities and explicit workspace ACLs, but this proves only the tested workspace boundary—not general filesystem, network, credential, plugin or host isolation. It is therefore not an H4 implementation and must not be used to approve unattended untrusted execution.

The native launcher creates the child suspended with creation-time Job Object assignment and verifies membership before resuming the primary thread; this removes the previous post-start assignment window in the ACP path. It inherits only the three stdio pipe handles. A separate mock-agent test creates an intentionally inheritable sentinel file handle and verifies that the child cannot resolve it while stdio remains functional. When an AppContainer context is supplied, the suspended process token must report the expected package SID and zero declared capabilities; the test also verifies workspace write, protected-sibling read/write denial, a descendant with the same package SID and Job Object membership, and an N1 loopback attempt against a parent listener whose positive control succeeds. Only explicit access-denied is accepted; connection success fails, while timeout/unreachable is classified inconclusive. N1 loopback denial now has a parent-positive-control runtime probe awaiting exact-head Windows CI; N2 non-loopback/outbound denial, registry/credential isolation, reparse/hardlink/TOCTOU resistance, broker IPC identity, resource limits, supervisor-crash recovery and hostile-process behavior remain unproven. No breakaway flags are enabled, so descendants created with the normal Windows process-creation path inherit job membership. Before real harness use, a profile must pass an independently verified Windows OS boundary, with authoritative DB/CAS, archive, evaluator secrets and Git credentials outside its reach.

Direct AcpProcessSession use still defaults to an empty MCP server list. BrokerBackedHarnessGroup now registers exactly one trusted per-agent stdio MCP gateway in session/new; the internal-only launch property cannot be supplied by harness JSON. No arbitrary agent file paths, URLs or content are automatically opened/fetched. Every Agent-originated string, path, permission request and event remains untrusted.

## Protocol basis

- ACP v1 JSON-RPC 2.0 request/response/notification model: https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/overview.mdx
- Initialization and optional capability semantics: https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/initialization.mdx
- Session create/load/resume capability gates: https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/session-setup.mdx
- Permission decisions and reject_once / cancelled: https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/tool-calls.mdx
- Prompt cancellation requirements: https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/prompt-turn.mdx
- ACP trust model and explicit non-sandbox statement: https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v1/security.mdx
- Machine-readable ACP v1 schema: https://github.com/agentclientprotocol/agent-client-protocol/blob/main/schema/v1/schema.json

The implementation pins protocol major version 1. It does not silently implement ACP v2 Preview.

## Remaining work

1. Run the pinned Goose real-binary ACP smoke in Windows CI, then extend the same fixture to native prompt/events/cancellation only when a no-secret deterministic provider is available. The first smoke covers initialize/session-new only.
2. Add the official ACP Test Compatibility Kit or a pinned equivalent to the adapter test gate, plus planted malformed/oversized frames, server-request interleavings, process crash, stdout contamination and timeout cases.
3. Implement the task-scoped broker separately from the native ACP session transport, following `spec/TASK-SCOPED-HARNESS-BROKER.md`; start with typed schemas, in-process authorization and idempotency before evidence/artifact APIs.
4. Make the optional AppContainer context part of a broker-approved per-run policy for untrusted harnesses; add LPAC/restricted-token composition where required, then extend the cooperative probes into hostile-process tests for file access, network access, credentials, registry, handles, process access and recovery.
5. Add product adapters only after their version-specific native method semantics and profile/permission model are reviewed.
6. Run the same frozen tasks across at least two eligible harness profiles; keep correctness, cost, recovery, observability and security scores separate.

## Verification

Run from the root with PowerShell 7 on Windows:

\`\`\`powershell
pwsh ./scripts/verify-harness-acp.ps1
pwsh ./run.ps1 verify
\`\`\`

The test agent is a controlled mock subprocess. A green run verifies the transport implementation against those fixtures only; it is not evidence that Codex, DeepSeek Harness, Antigravity, Goose, OpenCode or any other installed product passes ACP v1.
