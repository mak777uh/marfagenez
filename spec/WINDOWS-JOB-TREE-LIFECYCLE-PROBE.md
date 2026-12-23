# Windows Job Object process-tree lifecycle probe

Status: the separate WindowsIsolation JobTreeProbe contains a runtime child/grandchild membership, explicit termination, last-handle-close and breakaway probe. The ACP adapter additionally gains per-harness process and memory limits in this change; exact-head CI evidence is pending.

## Purpose

Prove the narrow lifecycle property needed before an ACP process adapter can rely on a Windows Job Object: after a broker-owned job is terminated or its final handle is closed, the launched process and every descendant still assigned to that job have exited. A parent-only exit check is insufficient.

This probe is separate from the existing AppContainer token/ACL probe. It must not be used to claim filesystem, registry, network, credential, UI, or general H4 isolation.

## Required process topology

The test launches a disposable child as a suspended process with the intended Job Object assigned at creation time through `PROC_THREAD_ATTRIBUTE_JOB_LIST`. The job is configured with `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`; breakaway is not enabled.

The child launches one grandchild using a deterministic probe mode. Both report their process IDs and a unique run nonce to a broker-owned report channel, then wait on a bounded release signal. The broker retains process handles for both processes where possible; PID-only observation is not accepted as the primary proof because PIDs can be reused.

The test must establish all of the following before termination:
1. The root child is in the expected job.
2. The grandchild is in the same expected job.
3. Both processes reached the ready state for the current nonce.
4. The broker holds the only job handle; the handle is not inherited or duplicated into either child.
5. Breakaway is not enabled in the job limits.

## Termination cases

Run two separately reported cases:

- **Explicit job termination:** call `TerminateJobObject`, then wait for both process handles to signal.
- **Last-handle close:** close the broker's final job handle without first terminating the job, then wait for both process handles to signal.

The second case is the direct test of `KILL_ON_JOB_CLOSE`. Do not accidentally keep a duplicate job handle alive in a helper, attribute buffer, or child process. The test harness must make ownership explicit and dispose of the handle exactly once.

For each case, fail if either process remains alive after a bounded deadline. Record the wait result and exit code for both processes. A timeout is a failure, not a pass.

## AppContainer interaction

First prove the Job Object process-tree property with a minimal non-AppContainer child topology. Then attempt the same topology inside the existing no-capability AppContainer probe as a separate test.

If AppContainer policy prevents the child from creating a grandchild, report that case as `blocked_by_policy` or `inconclusive`; do not convert it into a successful process-tree proof. The non-AppContainer result must remain clearly distinguished from the AppContainer result.

Do not add capabilities or relax the AppContainer policy merely to make the grandchild launch. Any policy change requires a separately reviewed security decision.

## Failure and cleanup requirements

- Every wait is bounded; no unbounded sleeps or waits.
- On setup failure, terminate the job before releasing the final handle if the process topology may already exist.
- On timeout, terminate the job, wait again within a second bounded cleanup deadline, and report cleanup failure distinctly.
- The broker must not delete the temporary report/workspace until all process handles are signaled.
- Validate nonce, expected parent-child relationship, and report schema; reject stale or duplicate reports.
- Child and grandchild must not receive the job handle, broker handles, or unrelated inheritable handles.
- The child must not be allowed to break away from the job.
- Tests must verify that no process remains after both termination modes and that cleanup is idempotent.

## Integration boundary

This probe does not replace the current `AcpProcessSession` launch path. That adapter currently calls `Process.Start()` and assigns a Job Object afterward, leaving a post-start interval. A successful lifecycle probe does not remove that race.

Before ACP integration, implement a native suspended launcher that:
- creates the Job Object and configures limits before process creation;
- uses `STARTUPINFOEX` and `PROC_THREAD_ATTRIBUTE_JOB_LIST` so assignment occurs at creation;
- uses an explicit `PROC_THREAD_ATTRIBUTE_HANDLE_LIST` for only the three ACP stdio pipe handles;
- verifies token/package SID and job membership before `ResumeThread`;
- closes all parent/child pipe ends correctly and retains broker ownership of the job handle;
- fails closed if any pre-resume verification fails.

The native launcher then needs end-to-end ACP tests for initialize, session creation, prompt, notifications, stderr draining, cancellation, malformed output, child crash, descendant cleanup, and repeated disposal.

## Acceptance matrix

| Case | Required result |
|---|---|
| Child + grandchild assigned at creation | Both report membership in the same job |
| Explicit `TerminateJobObject` | Both process handles signal before deadline |
| Close final job handle | Both process handles signal before deadline |
| Child attempts breakaway | Breakaway is unavailable or operation is denied |
| Child cannot create grandchild in AppContainer | Explicit blocked/inconclusive result; no false pass |
| Stale or wrong nonce report | Rejected |
| Timeout during setup | Job cleanup attempted and bounded |
| Cleanup repeated | No exception and no surviving process |
| Job handle accidentally inherited | Test fails; handle ownership invariant violated |

## Non-claims

A pass proves only the tested Windows Job Object process-tree lifecycle behavior on the CI runner and tested process topology. It does not prove AppContainer filesystem or network confinement, restricted-token properties, parser safety, broker IPC authorization, or H4 readiness.


## Breakaway probe extension (2026-12-23)

The runtime probe now attempts to create a suspended child with `CREATE_BREAKAWAY_FROM_JOB` from the process already assigned to the probe Job Object. If the original CI runner was not itself in an outer Job Object, the attempt must fail with `ERROR_ACCESS_DENIED (5)`; an unexpected successful creation is terminated while still suspended and fails the gate. If the original runner was already in an outer Job Object, the result is explicitly marked `inconclusive-parent-already-in-job` rather than attributing the denial to the probe Job Object. The outer-job state is sampled by the unsandboxed parent before it creates the probe job. This is a narrow cooperative policy test, not a proof against hostile kernel/native attacks or an H4 boundary.


## Resource-limit extension (2026-12-24)

The ACP launch policy now configures each Job Object with three limits: KILL_ON_JOB_CLOSE, ACTIVE_PROCESS, and JOB_MEMORY. The default profile is 64 active processes and 4 GiB job memory. The launch spec allows 1–256 active processes and 256 MiB–64 GiB job memory; invalid or non-representable limits fail before process creation. Breakaway remains disabled.

A runtime regression test launches a mock ACP root with an active-process limit of one and asks it to create a child. The child creation must be denied by Windows while the root remains active. This proves the configured active-process limit on the tested runner. The job memory limit is now configured but does not yet have an independent memory-pressure/commit-limit acceptance test; do not mark memory enforcement verified until that probe exists.

These are per-harness process-tree limits, not whole-machine reservations. CPU rate, per-process memory, disk usage, handle count, and I/O bandwidth remain separate controls and are not claimed as enforced by this extension.
