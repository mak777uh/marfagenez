# Windows harness process isolation — design and acceptance contract

**Status: design only. No H4 implementation or approval is claimed.**

This document defines the security boundary required before Marfagenez may run a native harness unattended or treat its output as trusted. ACP is a transport, not a sandbox.

## 1. Decision and current state

The ACP launcher now uses native `CreateProcessW` with `CREATE_SUSPENDED` and `PROC_THREAD_ATTRIBUTE_JOB_LIST`, verifies membership against the exact parent-held Job Object handle, and only then calls `ResumeThread`. It also uses `PROC_THREAD_ATTRIBUTE_HANDLE_LIST` to inherit only the three dedicated stdio pipe handles. This removes the adapter’s former post-start Job Object assignment interval and narrows inherited handles; it does not create an AppContainer, restricted token, filesystem/network boundary, or H4 approval. The environment allowlist remains hygiene rather than a security boundary.

The current Job Object is useful for lifecycle management and resource accounting. It does **not** by itself restrict filesystem, registry, network, credentials, process access, UI, or inherited handles.

Therefore:

- Existing ACP execution remains **H3 transport/lifecycle plumbing only**.
- No current harness profile is approved for unattended execution of untrusted work.
- A successful Job Object assignment is not H4.
- A filtered environment is not credential isolation.
- A working-directory field is not filesystem confinement.
- Broker authorization is not OS-enforced isolation.
- H4 must be fail-closed: if the required token, ACL, launch attributes, mitigations, or post-launch checks cannot be established, do not start the harness.

The schema-v7 SQLite BLOB artifact store remains authoritative. This design does not authorize replacing it with filesystem CAS.

## 2. Threat model

### Protected assets

- Marfagenez control plane, run-authority database, idempotency/audit ledgers and broker IPC.
- Other runs' workspaces, evidence snapshots, artifacts, logs and process handles.
- User documents, profile data, credentials, browser state, SSH material, cloud tokens and environment secrets.
- Host network, local services, loopback endpoints and other applications.
- Integrity of evaluators, holdouts, validation tools and scientific evidence.

### Adversary

Assume a harness, plugin, MCP server, model-generated command, parser, compiler, test binary or descendant process can be malicious or compromised. It may intentionally exploit its granted permissions, attempt path and handle traversal, spawn descendants, inspect process state, access credentials, exfiltrate data, tamper with artifacts, or survive cancellation.

The broker, launch supervisor, policy compiler and OS kernel are trusted components. A kernel compromise, administrator compromise, malicious signed driver, firmware compromise, and physical attacks are outside this boundary and must be stated in any deployment claim.

### Security objective

A run receives only the minimum explicitly granted resources. It cannot access another run or the control plane except through narrowly typed broker operations that independently authorize each request. Revocation and cancellation terminate the entire run process tree and make future broker operations fail closed.

## 3. Required architecture

Separate four roles:

1. **Control plane / broker** — trusted, owns run authority, quotas, audit, artifact state and policy decisions. It never loads harness plugins into its own process.
2. **Launch supervisor** — trusted, creates per-run security identity and resources, performs the native process creation sequence, retains Job Object handles and observes termination.
3. **Harness process tree** — untrusted. Runs with a per-run restricted security context and no direct access to broker storage or other runs.
4. **Brokered capability channel** — narrow IPC endpoint. Every message is size-bounded, typed, bound to one run and reauthorized against current run state, capability, source, quota and expiry.

Do not put the broker database, signing keys, host credentials, unrestricted file handles, or reusable cross-run bearer secrets in the harness environment or inherited handle table.

A harness-native runtime remains responsible for its own agent loop, tools, plugins and sessions. The isolation layer contains that runtime; it does not replace it with a Marfagenez agent loop.

## 4. Windows containment layers

H4 is a composition of independently tested controls. No single layer is sufficient.

### 4.1 AppContainer / LPAC candidate

Evaluate an unpackaged Win32 AppContainer launch, and Less-Privileged AppContainer (LPAC) where compatible, as the primary kernel-enforced boundary. Create a distinct, unpredictable per-run identity; do not reuse a shared writable container identity across mutually untrusted runs.

Default policy:

- No InternetClient, private-network, server, device, broad filesystem, or credential capability.
- Grant only explicit per-run workspace access through narrowly scoped ACL entries for the AppContainer/package SID or a dedicated capability SID.
- Keep broker database, artifact store, control-plane files, user profile, browser data, SSH material and unrelated workspaces inaccessible.
- Do not grant network access merely because a harness expects it. If a task needs network, use a separately reviewed egress design (for example a brokered proxy with destination policy); do not silently add AppContainer network capabilities.
- Do not assume ordinary AppContainer and LPAC have identical compatibility or resource access. Probe each exact harness and dependency set.

AppContainer is a candidate enforcement mechanism, not a completed Marfagenez feature. Verify the actual token, package SID, capabilities, ACLs and denied accesses on the target Windows build. If the harness cannot function under the policy, record the incompatibility; do not weaken the boundary invisibly.

### 4.2 Restricted token and integrity

Evaluate a restricted primary token in addition to, or as a compatibility fallback only where justified alongside, AppContainer. Remove unnecessary privileges, mark unnecessary SIDs deny-only, and use restricting SIDs so access checks must pass both normal and restricted SID checks.

Set the lowest compatible integrity level. Verify the effective token after launch rather than trusting configuration intent. A restricted token alone is not equivalent to AppContainer and does not establish network or filesystem isolation.

Do not run harnesses elevated. The supervisor must not grant privileges to a child that the policy did not explicitly approve.

### 4.3 Job Object and process creation

The ACP adapter no longer uses the post-start Process.Start then AssignProcessToJobObject sequence. Its current native launch path uses CreateProcessW with STARTUPINFOEX, CREATE_SUSPENDED, PROC_THREAD_ATTRIBUTE_JOB_LIST and PROC_THREAD_ATTRIBUTE_HANDLE_LIST. It verifies membership against the exact parent-held Job Object handle before resuming the initial thread. A Windows CI sentinel-handle test confirms that an intentionally inheritable non-stdio file handle is not visible in the child.

The ACP path also accepts an optional per-run `WindowsAppContainerRunContext`: a unique profile with zero declared capabilities, a workspace DACL, and profile-local temp/data directories. `PROC_THREAD_ATTRIBUTE_SECURITY_CAPABILITIES` is passed at creation; before resume, the adapter verifies `TokenIsAppContainer`, exact `TokenAppContainerSid`, zero `TokenCapabilities`, and Job Object membership. The test stages the mock agent in the workspace, verifies workspace write/protected-sibling denial, spawns an AppContainer descendant, verifies the same package SID and Job membership, and checks tree cleanup.

This closes the adapter's post-start Job Object assignment window and adds a first integrated AppContainer profile/workspace path. It is not H4: AppContainer use is optional, no LPAC/restricted-token composition or process mitigations/resource limits are present, N1 loopback denial is now exercised by a parent-positive-control probe but awaits exact-head Windows CI; N2 non-loopback/outbound network denial, registry/credential denial, and hostile-process/reparse/hardlink/TOCTOU/crash-recovery behavior remain unproven.

The remaining H4 launch work must use STARTUPINFOEX and creation-time attributes:

- PROC_THREAD_ATTRIBUTE_JOB_LIST to request Job Object membership during process creation.
- CREATE_SUSPENDED so the supervisor can inspect the created process before allowing the primary thread to run.
- PROC_THREAD_ATTRIBUTE_HANDLE_LIST with bInheritHandles=TRUE only for reviewed, explicit handles. The current ACP transport inherits exactly three stdio pipe ends; all parent pipe ends and the Job Object handle remain non-inheritable. Extend the allowlist only with a documented need.
- AppContainer / LPAC process attributes and security capabilities as required by the selected launch API.
- Process mitigation attributes for applicable exploit mitigations.
- A per-run Job Object with kill-on-last-handle-close, active-process and resource limits, and no breakaway policy.

Before resuming the primary thread, the current adapter verifies Job Object membership; the handle-list test checks exclusion of a planted unrelated inheritable file handle. H4 must additionally verify process identity, token/package identity, mitigation policy, resource limits and the complete inherited-handle policy. Any failed or unavailable H4 check means terminate the suspended process and fail the launch.

**Important contract limit:** Microsoft documents PROC_THREAD_ATTRIBUTE_JOB_LIST support on Windows 10 and later / Windows Server 2016 and later, and Microsoft engineering guidance describes job assignment before the initial thread is allowed to run. The public API documentation does not clearly specify the complete cleanup/rollback outcome if the creating supervisor itself terminates while CreateProcessW is still in progress. Treat that interrupted-call result as indeterminate; do not claim a formal all-or-nothing guarantee. Keep the supervisor alive for the entire call, use a separate durable supervisor/guardian if required, and obtain authoritative Windows support clarification if the deployment's safety case depends on that exact failure mode.

JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE is lifecycle cleanup, not a sandbox. Its effect depends on the last job handle closing; do not duplicate or inherit that handle into the child.

### 4.4 Handles, environment and executable provenance

- Construct the child environment from an explicit minimal allowlist. Do not copy the full parent environment.
- Do not include tokens, passwords, cloud credentials, browser cookies, SSH agents, package-manager credentials, or host-specific secrets.
- Resolve executable and working-directory identities before launch; pin the expected executable hash/version and verify provenance separately from sandboxing.
- Disable ambient handle inheritance. If a handle must be inherited, enumerate it explicitly and prove that it cannot reach broker/control-plane resources.
- Standard input/output/error pipes are dedicated to that child and bounded. Do not expose arbitrary named-pipe namespaces or inherited synchronization handles.
- Avoid exposing host paths when a brokered logical workspace identifier is sufficient.
- Do not rely on current directory, PATH, environment variables, or command-line secrecy as access controls.

### 4.5 Filesystem and registry

- Create per-run workspace roots with restrictive DACLs for the run identity; no broad user-profile access.
- Keep control-plane, database, evidence and artifact roots outside the run ACL.
- Use handle-based broker file operations and validate every broker request against the run's logical workspace and allowed operation.
- Reject reparse-point traversal and hard-link escape in any broker-managed file operation; path-string prefix checks are insufficient.
- Do not pass an open handle to a protected root to the harness.
- Explicitly test registry access; AppContainer/LPAC policy and restricted token behavior must be observed rather than assumed.
- Treat temporary directories, caches, package stores and compiler caches as data stores requiring their own ACL and retention policy.

### 4.6 Network

Default network policy is deny. AppContainer network capabilities are opt-in and must be absent in the default profile.

If a task requires external data:
- Route it through a brokered egress service with per-run authorization, hostname/IP and port policy, DNS rebinding controls, redirect policy, response-size/time limits and an audit record.
- Block direct loopback, LAN, metadata-service and arbitrary outbound access unless separately justified.
- Do not assume that denying InternetClient alone blocks all local or inherited communication paths.
- Test IPv4, IPv6, DNS, loopback, proxy bypass, UDP, raw sockets where available, child processes and alternate protocols.

### 4.7 UI, desktop and process access

A command-line harness should not need access to the interactive desktop, keyboard, clipboard, browser profile or other application windows. Use a separate desktop/session boundary if the threat model requires UI isolation. Restricted-token guidance warns about interactions with applications on the default desktop; do not place an untrusted process on the user's ordinary interactive desktop and call it isolated.

Verify that the harness cannot open or modify other processes, inspect their memory, inject code, access their windows, or inherit handles to them.

### 4.8 Broker IPC and identity binding

The broker channel is part of the attack surface and must not become a general-purpose escape hatch.

- Give each run a distinct local IPC endpoint with a DACL granting access only to the intended run identity and the broker.
- On connection, the broker obtains the caller's effective Windows token and validates the expected AppContainer/package SID and run binding. Do not authenticate a caller by PID, pipe name, client-supplied run ID, or an unverified bearer string alone.
- Bind every request to the server-side run record and re-check active status, expiry, capability, source, quotas and request digest at execution time.
- Expose typed operations only. No arbitrary command execution, generic filesystem path, SQL, process handle, registry path, or unrestricted network relay.
- Do not let the harness impersonate the broker or ask the broker to duplicate privileged handles into the harness.
- Bound message size, concurrent requests, queue depth, response size, execution time and per-run resource use. Close the channel on protocol violations and revoke it before process-tree termination.
- Test endpoint squatting, cross-run connection, replay, confused-deputy inputs, client disconnect, broker restart and stale endpoint reuse.

## 5. Launch state machine

The launch supervisor must implement an explicit, audited state machine:

1. POLICY_RESOLVED — immutable policy snapshot, run identity, executable pin and capability set selected.
2. RESOURCES_PREPARED — per-run workspace ACL, AppContainer/LPAC identity, Job Object limits and IPC endpoint prepared.
3. TOKEN_VERIFIED — token and package/capability identity inspected; required privileges absent.
4. PROCESS_CREATED_SUSPENDED — process created with creation-time job and security attributes; no harness instruction has been intentionally released.
5. CONTAINMENT_VERIFIED — job membership, token, integrity, mitigation and handle inheritance checks pass.
6. RUNNING — only now may the primary thread resume and ACP initialization begin.
7. REVOKING — broker rejects new requests; supervisor terminates the Job Object and closes channels.
8. TERMINATED — process tree is empty, handles are closed, and final audit state is durable.
9. FAILED_CLOSED — any incomplete setup, failed check, ambiguous launch result or audit failure prevents execution and triggers best-effort containment plus operator-visible failure.

No transition may skip CONTAINMENT_VERIFIED. No ACP initialize, session creation, plugin activation or model work may occur before RUNNING.

If launch outcome is ambiguous (including supervisor loss during native process creation), mark the run as FAILED_CLOSED/LAUNCH_INDETERMINATE; do not infer that no process exists. A recovery guardian must reconcile job membership and process identity before another launch is allowed. The recovery design must not depend on PID alone because PIDs can be reused.

## 6. H4 acceptance test matrix

All tests run on supported Windows 11 x64 builds, under the exact production launch account and with the exact harness/runtime package. Tests must include a deliberately hostile child and hostile descendants, not only cooperative mock agents.

| Area | Required negative test / evidence |
|---|---|
| Token | Inspect user SID, AppContainer SID, capability SIDs, restricting SIDs, integrity, privileges and enabled/deny-only groups; assert exact policy. |
| Filesystem | Read/write outside workspace, sibling run, user profile, broker DB, artifact root, evidence root, Windows credential locations; all denied. |
| Namespace | Reparse-point, junction, symlink, hard-link, alternate data stream, rename and concurrent replacement attacks; no escape or overwrite. |
| Registry | Read/write protected per-user and machine keys; denied except explicit allowlist. |
| Network | Direct IPv4/IPv6, DNS, loopback, LAN, metadata endpoints, UDP, proxy bypass and child-process egress; denied by default. |
| Credentials | Probe environment, standard handles, known credential stores, browser profile and agent sockets; no secret exposure. |
| Processes | Open/query/write/inject into unrelated processes; denied. Spawn descendants and attempt breakaway; all remain contained or launch is rejected. |
| Handles | Enumerate inherited handles and attempt to use pipe/job/root/database handles; only the declared pipe set exists. |
| UI | Clipboard, desktop/window messaging, input injection and browser interaction; denied or isolated according to policy. |
| Lifecycle | Cancel, timeout, supervisor crash, broker crash, child crash, descendant persistence and repeated revocation; no orphaned runnable process and no future broker authorization. |
| Resources | CPU, memory, process count, active time, output bytes, disk quota and handle exhaustion; enforce bounded failure. |
| Audit | Every launch decision, containment verification, denied request, revocation and terminal outcome is durable and bound to the run. |
| Compatibility | Repeat on every supported Windows 11 build and each harness/runtime version; incompatible harnesses remain unapproved. |

Tests must assert the observed OS denial or the exact expected containment result. A test that merely checks a policy JSON file, a configured flag, or an API return value is insufficient.

## 7. Approval tiers and release gate

- H0 — local candidate discovery only.
- H1 — native harness capability and task bake-off.
- H2 — broker bridge conformance.
- H3 — process transport, streaming, cancellation, crash handling and lifecycle. This is not a security approval.
- H4-P (prototype) — isolated launch prototype with the full adversarial matrix in a disposable Windows VM; no real user data, credentials or unattended work.
- H4-A (approved profile) — exact harness/version/runtime and policy pass all H4 tests on supported Windows 11 builds; independent review of threat model, launch code, ACLs, network and recovery; no known bypass left unbounded.

Approval is per harness profile and version, not global. A harness update, plugin/tool change, new capability, changed token, changed ACL, changed OS build or new network dependency invalidates the relevant evidence and requires revalidation.

Until H4-A, all harness use must be explicitly supervised and confined to disposable test data. No secrets, production workspaces, unrestricted internet or unattended autonomous actions.

## 8. Implementation sequence

1. Build a small native Windows launch probe, separate from ACP, that creates a suspended child and reports token, AppContainer, job and handle state. It must not run a real harness.
2. Prove AppContainer/LPAC setup and workspace ACLs with hostile test binaries. Record compatibility and exact Windows build.
3. Add creation-time Job Object assignment, suspended verification, explicit handle list and kill/resource limits. Test breakaway and descendant behavior.

The disposable AppContainer runtime probe must also test descendant creation from inside the AppContainer process, not only creation of the initial process by the trusted parent. The child should start a second copy from its package-readable workspace, verify that both child and descendant are members of the exact parent-held Job Object (the trusted parent checks the descendant process handle against its own Job Object handle), inspect the descendant token, and require the same AppContainer package SID. All waits are bounded and the descendant is terminated on every failure path. This cooperative probe establishes only the tested topology; it does not replace hostile-descendant, breakaway, process-access, handle-inheritance, or full H4 tests.
4. Add default-deny network tests and a brokered egress prototype only if a real task requires it.
5. Add crash/recovery guardian and durable launch-state reconciliation. Treat interrupted process creation as indeterminate until proven otherwise.
6. Only after the adversarial matrix passes, add an opt-in H4-A harness profile and wire it into ACP. Keep H3 fallback explicitly supervised; never silently downgrade an H4 request.
7. Revisit filesystem CAS only after the independent handle-relative storage design has its own complete implementation and adversarial acceptance suite.

## 9. Primary references

- Microsoft, [AppContainer isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation) — credential, device, file, network, process and window isolation model.
- Microsoft, [Launch an AppContainer](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer) — AppContainer/LPAC profile, capabilities and process creation.
- Microsoft, [Restricted Tokens](https://learn.microsoft.com/en-us/windows/win32/SecAuthZ/restricted-tokens) — privilege removal, deny-only SIDs and restricting SID access checks.
- Microsoft, [CreateProcessAsUserW](https://learn.microsoft.com/en-us/windows/desktop/api/processthreadsapi/nf-processthreadsapi-createprocessasuserw) — creating a process under a primary token.
- Microsoft, [UpdateProcThreadAttribute](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute) — PROC_THREAD_ATTRIBUTE_JOB_LIST, handle lists and mitigation attributes.
- Microsoft, [Windows 11 application isolation](https://learn.microsoft.com/en-us/windows/security/book/application-security-application-isolation) — AppContainer and Win32 app isolation overview.

These references establish platform mechanisms, not that Marfagenez has implemented or validated them. Version support, exact API contracts, policy composition and hostile-process behavior must be verified for the target Windows builds.
