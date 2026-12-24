# AppContainer network-isolation probe design

**Status: N1 runtime instrumentation added; exact policy result remains pending Windows CI. N2 remains design-only. No network-denial result is claimed.**

## Why this is a separate acceptance surface

The current suspended-launch probe creates an AppContainer with an empty capability list. That is a useful launch invariant, but it does not itself demonstrate the behavior of Windows Filtering Platform (WFP) for attempted connections. Network isolation must be tested independently from filesystem ACLs and token identity.

Loopback and non-loopback traffic are distinct cases. Windows documents loopback restrictions for AppContainer endpoints separately from network capabilities. A loopback failure can therefore establish only that the tested local endpoint was not reachable; it cannot establish that all outbound network access is denied. Conversely, a timeout is not equivalent to a specific ERROR_ACCESS_DENIED result.

## Required probes

### N1 — deterministic loopback denial

- Start a parent-owned TCP listener bound only to 127.0.0.1 on an ephemeral port.
- Verify from the trusted parent that the listener is reachable before launching the AppContainer child. This is the positive control proving the endpoint and port are valid.
- Pass only the numeric loopback address and port to the child; do not grant capabilities or add a CheckNetIsolation exemption.
- The child attempts one bounded TCP connection with a strict timeout and records the actual socket outcome (connected, socket error code, or timeout).
- Acceptance requires that the child does not connect. A timeout is recorded as a blocked/unreachable outcome, not mislabeled as ERROR_ACCESS_DENIED.
- The parent independently confirms that no connection was accepted. A successful child connection is a hard failure.
- The test must never modify machine-wide loopback exemption state. It must not invoke CheckNetIsolation.

### N2 — non-loopback outbound denial

A separate test is required because loopback filtering is a distinct policy. Do not use a public Internet host as the sole oracle: DNS, routing, proxy, firewall, and CI egress policy can all make the endpoint unavailable independently of AppContainer policy.

Preferred implementation: a controlled Windows CI network fixture outside the AppContainer boundary, with an independently verified positive control from the host and a stable, explicitly allowlisted destination. The child attempts the same bounded connection without network capabilities. Record the WFP/socket error and distinguish policy denial from timeout, DNS failure, route failure, and endpoint failure. If the CI environment cannot provide a reliable positive control and policy-specific observation, mark N2 as inconclusive rather than passed.

### N3 — capability and policy inventory

- Verify the launcher supplied zero capability SIDs to SECURITY_CAPABILITIES.
- Inspect the suspended process token before resume and record AppContainer status, package SID, and capability SIDs.
- Record Windows build and probe version.
- Never infer network denial solely from an empty capability list; pair token evidence with N1/N2 runtime observations.

## Isolation and cleanup requirements

- Use a unique AppContainer profile and ephemeral listener port per run.
- Bind the listener to 127.0.0.1 only; never bind to 0.0.0.0.
- Keep the listener in the trusted parent, not in the AppContainer.
- Apply strict connection and process timeouts; terminate the Job Object on timeout.
- Do not use real credentials, production endpoints, external DNS, or broad firewall changes.
- Ensure no loopback exemption or firewall configuration is added or left behind.
- Report each probe independently as passed, failed, or inconclusive. The aggregate must not convert inconclusive N2 into a pass.

## Acceptance and non-claims

N1 can support only the claim that the tested AppContainer child could not connect to the tested parent loopback listener on the tested Windows build. N2 can support a bounded outbound-denial claim only when its positive control and policy-specific evidence are both present. Neither result alone proves comprehensive network confinement, resistance to kernel/host compromise, or H4 approval.

The eventual ACP integration must preserve the same policy: no network capabilities by default, explicit per-run capability grants only through broker authorization, and no diagnostic loopback exemptions in production.

## References

- Microsoft, [AppContainer isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation) — network access is allocated through capabilities.
- Microsoft, [Interprocess communication](https://learn.microsoft.com/en-us/windows/apps/develop/communication/interprocess-communication) — AppContainer loopback restrictions are separate from ordinary full-trust loopback behavior.
- Microsoft, [Troubleshooting UWP app connectivity issues](https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/troubleshooting-uwp-firewall) — loopback exemptions are explicit diagnostic configuration and should not be confused with ordinary network capability grants.

## Current implementation boundary

The Windows isolation probe now includes an N1 attempt against a parent-owned 127.0.0.1 listener. The parent first completes a positive-control connection; the child records `CONNECTED`, `SOCKET_ERROR` plus the numeric socket error, or `TIMEOUT`; the parent independently checks whether a connection was queued. The script fails if the child connected or the parent accepted a child connection. A non-connect outcome is reported as an observation only: timeout, refusal or other socket error is not automatically classified as policy denial. Only an explicit `WSAEACCES` / `SocketError.AccessDenied` with positive control and no accepted child connection may support the narrow N1 denial claim. Exact-head Windows CI must still establish the actual outcome. N2 remains design-only; no external egress-denial claim or H4 approval is made.
