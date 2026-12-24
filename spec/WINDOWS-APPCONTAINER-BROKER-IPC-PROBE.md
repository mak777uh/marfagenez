# AppContainer broker named-pipe peer identity probe

**Status:** runtime probe implementation; exact-head Windows CI pending. This is a narrow transport-identity primitive, not a production Broker IPC endpoint and not an H4 pass.

## Probe behavior

The Windows isolation probe now creates a local named pipe under the ordinary local named-pipe namespace created by the full-trust host with explicit SYSTEM, current logon SID, `ALL APPLICATION PACKAGES` and expected AppContainer package-SID ACEs, and sets `PIPE_REJECT_REMOTE_CLIENTS`. The logon SID is read from the trusted host token using `TokenLogonSid`; a plain user SID is not substituted. The package-group ACE is a transport prerequisite only; the host still authenticates the exact package SID, PID, creation time and Job Object before accepting any request. The user and package SIDs are both required for the AppContainer restricted-token access check. A same-user non-AppContainer peer is deliberately connected first and rejected after the host inspects its token and confirms it is outside the expected Job Object. It sets `PIPE_REJECT_REMOTE_CLIENTS` and creates the server endpoint before resuming the suspended AppContainer child.

The AppContainer child connects to the full-trust host's ordinary local pipe name (without a `LOCAL\` component). This is intentional: for an unpackaged full-trust server, the `LOCAL\` client path resolved to a different namespace and produced `ERROR_FILE_NOT_FOUND`. The DACL includes the logon SID and `ALL APPLICATION PACKAGES`, then the host authenticates the exact package SID. and performs a fixed eight-byte challenge/ack handshake. The broker-side parent does not trust a PID supplied in the message. It obtains the client PID from `GetNamedPipeClientProcessId`, opens that process, and independently verifies:

- the OS-reported client PID equals the suspended child PID;
- process creation FILETIME equals the retained original process handle's creation time;
- the process token contains the exact expected AppContainer package SID;
- the client belongs to the exact Job Object assigned at process creation;
- the bounded handshake completed; and the Job Object is confirmed to have zero active processes before the disposable workspace is removed.

The pipe rejects remote clients by configuration and uses an unguessable per-run name. The probe does not yet prevent a same-user process from causing denial of service by racing the random pipe name; it proves rejection of a connected non-AppContainer peer, not resistance to hostile same-user pipe squatting. Remote connection attempts, cross-agent races, malicious framing and reconnect after host restart remain open.

## Evidence interpretation

A successful run proves that this specific AppContainer child can connect to a package-SID ACL-protected local named pipe and that the trusted parent can bind the connected client to OS-derived PID, process creation time, package SID and exact Job Object membership.

It does **not** prove:
- that an arbitrary process cannot impersonate the agent;
- that a production named-pipe endpoint is correctly lifecycle-bound to Broker leases;
- that a per-agent MCP server is implemented;
- that the broker database is inaccessible through every possible channel;
- complete IPC isolation or H4 certification.

## Required next tests

1. Negative client with a different AppContainer package SID.
2. Same-package process outside the expected Job Object.
3. Wrong PID/start-time and PID-reuse rejection.
4. Pipe squatting / unauthorized same-user connection before the intended client.
5. Multiple-client, malformed-frame, oversize-message, deadline and disconnect behavior.
6. Cross-run/cross-agent endpoint confusion and stale/revoked lease denial.
7. Supervisor crash, pipe cleanup and restart recovery.
8. Independent review of the production endpoint DACL and process-token inspection.
