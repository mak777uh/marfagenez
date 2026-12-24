# AppContainer broker named-pipe peer identity probe

**Status:** runtime probe implementation; exact-head Windows CI pending. This is a narrow transport-identity primitive, not a production Broker IPC endpoint and not an H4 pass.

## Probe behavior

The Windows isolation probe now creates a local named pipe under the `LOCAL` namespace with a package-SID-only client DACL (plus SYSTEM), and sets `PIPE_REJECT_REMOTE_CLIENTS`. A same-user non-AppContainer client is actively tested and must receive access denied. It sets `PIPE_REJECT_REMOTE_CLIENTS` and creates the server endpoint before resuming the suspended AppContainer child.

The AppContainer child connects using the inherited per-run pipe name and performs a fixed eight-byte challenge/ack handshake. The broker-side parent does not trust a PID supplied in the message. It obtains the client PID from `GetNamedPipeClientProcessId`, opens that process, and independently verifies:

- the OS-reported client PID equals the suspended child PID;
- process creation FILETIME equals the retained original process handle's creation time;
- the process token contains the exact expected AppContainer package SID;
- the client belongs to the exact Job Object assigned at process creation;
- the bounded handshake completed.

The pipe rejects remote clients by configuration and uses an unguessable per-run name. The probe does not yet test a remote connection attempt, cross-agent connection races, multiple clients, malicious message framing, pipe squatting under a hostile same-user process that discovers the random name before creation, or reconnect after host restart.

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
