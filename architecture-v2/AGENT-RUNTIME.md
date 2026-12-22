# Architecture v2 — agent runtime contract

## Design target

The environment should feel direct to an agent: one clear task, one bounded workspace, explicit tools, current state, and a reliable way to publish results. Agents should not need to infer hidden conventions from chat history or discover which files are safe to edit.

## Runtime components

1. **Orchestrator** — decomposes objectives, schedules tasks, tracks dependencies, assigns capabilities, and resolves completion.
2. **Task service** — validates task contracts, issues leases, enforces budgets, and accepts structured results.
3. **Workspace manager** — provisions isolated worktrees or artifact-only workspaces from pinned snapshots.
4. **Tool broker** — exposes only task-authorized tools and records calls/results.
5. **Artifact service** — stores immutable content-addressed outputs and checks ownership/scope.
6. **Context builder** — assembles only the task contract, relevant project knowledge, dependencies, and recent artifacts.
7. **Reviewer** — independently checks work and may accept, request changes, or reject it.
8. **Project memory/index** — searchable derived views over durable artifacts; never the sole source of truth.

These may initially be modules in one local service. Avoid premature microservices and network boundaries.

## Task lifecycle

A task moves through explicit states:

    queued → leased → running → submitted → reviewed → accepted
                     ↘ blocked     ↘ failed       ↘ changes_requested
                     ↘ lease_expired

Cancellation is an explicit event with an actor and reason. A worker restart does not erase the task or its prior attempts.

Each lease has:
- worker identity;
- expiry;
- monotonically increasing fencing token;
- task version and input snapshot hash.

A worker can publish only while its fencing token is current. An expired worker may retain its local worktree, but cannot update canonical task state or publish accepted artifacts.

## Workspace policy

- Read-only tasks receive immutable snapshots, not a writable checkout.
- Code tasks receive one isolated Git worktree and a bounded write scope.
- Data/analysis tasks receive artifact-only inputs and a separate output directory.
- Two workers never share a writable worktree.
- Main/master integration is a separate operation with explicit conflict resolution.
- Workspaces are garbage-collected only after their task is terminal, outputs are registered, and no active lease references them.

## Context construction

Context is built from structured data, not a giant manually maintained prompt.

Priority order:
1. task contract and acceptance criteria;
2. exact input snapshot and referenced artifacts;
3. relevant source/claim/model records;
4. recent task events and reviewer feedback;
5. general project instructions.

Every injected item has a source ID and version. Context size is budgeted; large files are retrieved by relevant ranges. Summaries are derived and carry links to the source records they summarize.

## Tool permissions

Permissions are capability-based and task-scoped. A tool call must pass:
- tool allowlist check;
- input schema validation;
- workspace/scope validation;
- budget check;
- actor identity and lease-token check.

External side effects require explicit task authority and a separate confirmation policy. Reading a source, editing a worktree, writing an artifact, and changing a scientific claim are different permissions.

## Structured result

A worker submits:
- task ID and version;
- input snapshot hash;
- changed paths and artifact hashes;
- concise result;
- commands/tools used;
- checks actually performed and their statuses;
- deviations from the task contract;
- unresolved questions and risks;
- proposed next task(s).

A reviewer sees the exact diff, artifact hashes, task contract, and checks. The review decision is a durable record. The author cannot set the task to accepted.

## Parallel work

Parallelize independent work, not shared mutations. The orchestrator builds a dependency graph and schedules tasks with disjoint workspaces. When tasks touch overlapping outputs, merge is serialized and conflicts are explicit. A task may consume another task's output only after its artifact is published and its required review state is satisfied.

## Memory and continuity

Persistent knowledge is stored as artifacts, records, and event history. Agent context is reconstructible from those records. Chat transcripts may help search, but they are not the canonical project memory.

The system must answer:
- What is the current task state?
- Which inputs and source revisions did it use?
- What has changed?
- What was checked?
- Who reviewed it?
- What remains uncertain?
- Can another worker continue without asking the previous worker what it meant?

If these questions cannot be answered from durable records, the task is not complete.
