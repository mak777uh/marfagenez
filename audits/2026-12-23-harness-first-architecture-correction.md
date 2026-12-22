# Architecture correction: agents run inside native harnesses

**ID:** SELF-AUDIT-HARNESS-FIRST-001  
**Date:** 2026-12-23  
**Applies to:** audits/2026-12-23-independent-self-audit-stack.md  
**Supersedes:** recommendations to build a Marfagenez-owned agent loop as the normal execution runtime, and to route every agent request through a common kernel-owned chat client.

## 1. Corrected requirement

Agents are expected to run inside their own native harnesses, including (but not limited to) DeepSeek Harness and other suitable harness environments. Marfagenez must not force all agents into one home-grown agent loop.

A harness is an execution environment, not merely a model provider. It may own:
- agent loop and turn/step lifecycle;
- model/provider selection and credentials;
- local context assembly, compaction and session memory;
- tools, plugins, skills and MCP connections;
- subagents, delegation and background jobs;
- approvals, terminal/filesystem interaction and UI;
- its own event/session log and recovery behavior.

Harness-specific features should be retained, not flattened into a lowest-common-denominator in-house agent framework.

## 2. Revised architecture

Marfagenez is the **research control plane and harness orchestrator**, not the agent runtime. The kernel owns outer task lifecycle and scientific authority. Each harness owns its inner agent lifecycle.

    Owner / research task
             |
             v
    Marfagenez .NET Kernel
    task contract / state / provenance / policy / budget
    scientific gates / independent evaluation / rollback
             |
    Harness Registry + thin Adapters
       /             |               \
      v              v                v
    DeepSeek DSH   Codex CLI      Claude Code /
    Cordis plugins native harness other harnesses
    own loop       own loop       own loop
    own tools      own tools      own tools/context
       \             |               /
        +------------+--------------+
                     |
       Scoped Marfagenez capabilities
          (MCP / native plugin / hooks)
                     |
        Isolated per-run workspace/worktree
                     |
        Marfagenez validation and evidence

There is no requirement to reimplement a universal inner loop.

## 3. What remains in the Marfagenez kernel

Keep the existing .NET/SQLite/CAS decision as a candidate for the research control plane. The kernel remains responsible for:
- durable research task state and idempotent assignment;
- immutable task contracts and acceptance criteria;
- harness registry, version/config/plugin pinning;
- per-task workspace/worktree allocation;
- capabilities and access policy;
- resource/time/disk/VRAM budgets;
- cancellation, timeout, crash classification and retry policy;
- collecting harness session references, event traces and artifacts;
- verification, scientific outcome taxonomy and independent evaluation;
- provenance across harnesses and cold-start replay.

Do **not** make the kernel responsible for:
- the model-call loop inside DSH/Codex/Claude Code;
- each harness's native context management or compaction;
- each harness's plugin manager and tool registry;
- native subagent scheduling that the harness already supplies;
- provider API semantics when the harness owns that integration.

Microsoft.Extensions.AI/IChatClient may still be useful for kernel-owned one-shot evaluations or utilities, but it is not the common execution API for all agents. Do not put an IChatClient wrapper between a harness and its native model adapter unless a measured need exists.

## 4. Harness adapter contract

Implement one thin adapter per harness. The common contract is deliberately about task lifecycle, not model turns:

1. **InspectCapabilities** — supported launch mode, APIs, hooks, event visibility, workspace policy, cancellation and artifact export.
2. **Prepare** — bind an immutable task envelope, context bundle, harness profile, model/provider selection and capability manifest.
3. **Launch** — start or address a harness session using its supported native interface.
4. **Observe** — capture available session events, tool actions, state transitions and cost metadata.
5. **Cancel** — request graceful stop, then apply OS-level process/job termination when required.
6. **Collect** — preserve transcript/session reference, tool trace where available, diffs, outputs and raw artifacts.
7. **Verify** — check workspace boundary, artifact hashes, acceptance tests and uncommitted changes.
8. **Close** — release process/job/resources without deleting evidence.

A harness that cannot expose complete internal events is still usable, but its observability level must be explicit: full, hooked, partial or final-output-only. Do not fabricate missing provenance.

### Common task envelope

- task_id and immutable task contract hash;
- objective, scope, non-goals, expected understanding delta;
- context bundle digest and source locators;
- harness/profile/config/plugin lock digests;
- requested model/provider (or harness-native policy);
- permitted tools and capabilities;
- workspace root and write boundary;
- deadlines and resource budget;
- acceptance tests and independent evaluator route;
- output schema and required artifact references.

### Common result envelope

- task/run/harness/session identifiers;
- actual harness version, profile, plugin digests and model/provider;
- start/end, execution status and stop reason;
- available event/tool trace plus observability completeness;
- workspace diff and repository/worktree state;
- artifact hashes and provenance references;
- resource and API cost vector;
- self-reported result (untrusted until checked);
- independent verification and scientific outcome stored separately.

## 5. Integration strategy: MCP is a capability interface, not the whole harness API

Use the narrowest supported integration per harness:
- **DSH:** Cordis plugin for native lifecycle/events where needed; MCP client for external kernel capabilities; SDK/API only where it gives a supported session boundary.
- **Codex:** native CLI/app/harness interfaces, hooks and MCP where exposed.
- **Claude Code:** native CLI/hooks/plugins/MCP interfaces.
- **Other harnesses:** add only after a Windows-native smoke and a clear integration contract.

MCP is suitable for scoped tools such as:
- get_task_context;
- read_evidence by immutable locator;
- publish_artifact;
- record_claim_candidate;
- request_capability (kernel decides);
- report_progress;
- submit_result.

MCP does not by itself provide the full outer task lifecycle, process isolation, durable cancellation or provenance completeness. The adapter handles those pieces.

Never give a harness direct write access to the authoritative SQLite database or CAS root. It receives task-scoped tool capabilities and a separate writable workspace. Artifact publication goes through the broker.

## 6. Important DeepSeek Harness findings

Current upstream documentation and repository metadata establish:
- DeepSeek Harness is an open-source MIT-licensed agent harness.
- Its Cordis architecture makes the model adapter, tool registry, session log and agent loop replaceable plugins.
- Its event/session model distinguishes durable session/event data from live agent coordination.
- It supports MCP clients; documentation also describes a profile that serves MCP to another harness.
- Official DeepSeek download page advertises a Windows 64-bit Desktop build.
- The checked repository package.json was version 0.3.0-rc.4, with Node engine ^24.22.3 or >=26.13.1.
- Its own SAFETY.md explicitly says developer-preview software, not security-audited, and not production-ready; sandboxing/approval prompts are not guaranteed isolation.

Consequences:
1. DSH is a high-priority candidate harness to evaluate, not an already-approved secure kernel.
2. Run it in a per-task restricted workspace and OS boundary.
3. Review/pin plugins and profile composition; do not let task content install or modify privileged plugins.
4. Treat DSH's session log as a valuable raw execution record, but not as the Marfagenez source of truth.
5. Verify native Windows desktop/CLI behavior, child-process lifecycle and MCP integration before adoption.
6. Do not let DSH's local permission prompts replace the independent Marfagenez capability policy.

## 7. Other candidate harnesses

Initial Windows-native candidates for comparative evaluation:
- **Codex harness/CLI** — official native Windows workflow and documented Windows sandbox (MXC on compatible devices); it has its own loop, tools, approvals and subagent facilities.
- **DeepSeek Harness** — plugin-composable Cordis runtime, session event log, MCP and Windows 64-bit desktop; developer-preview/security limitations above.
- **Claude Code** — hooks, plugins/subagents and MCP integration; test its exact Windows execution path and policy behavior.
- **OpenCode or another harness** — only include after proving native Windows support, lifecycle API, event visibility, permission boundary and maintenance.

This is not a popularity contest. Compare concrete versions and configurations against the same frozen workloads. One harness may be best for coding, another for research, another for formal math or review. Do not assume one harness must win all domains.

## 8. Security and isolation invariants

A harness is trusted to implement its own agent loop, not trusted with unrestricted host authority.

Required invariants:
- each invocation gets a distinct workspace/worktree and a manifest of permitted roots;
- no direct access to Marfagenez DB, CAS write root, archive marfagenez1/, evaluator secrets or sealed holdout;
- all writes outside the workspace pass through a brokered capability;
- network access is denied by default for tasks that do not require it; approved endpoints are task-scoped;
- model/provider credentials are scoped to the harness invocation and are never copied into general worker environments;
- harness plugins/configuration are pinned and reviewed; dynamic plugin installation by an agent is a separately approved action;
- child processes inherit the same OS restrictions and resource budget;
- Job Objects control lifecycle/resources but are not the security boundary;
- AppContainer / Codex MXC / another verified Windows isolation mechanism must be tested for actual process behavior;
- tool calls, approvals, denied actions, artifacts and session IDs are recorded when the harness exposes them;
- if a harness cannot provide an enforceable boundary, it can only run on a disposable low-trust workspace, never on authoritative project paths.

## 9. New comparative PoCs

### H0 — Harness inventory
For each candidate, record exact release/commit, Windows support evidence, install method, license, plugin model, credentials storage, session persistence, MCP, hooks, cancellation, subagents, telemetry/export and known safety limitations.

### H1 — Same-task harness bake-off
Run identical frozen tasks in DSH and Codex first; add Claude Code/OpenCode if native Windows path qualifies. Use the same model/provider where possible, equivalent context and identical workspace fixtures. Compare correctness, rework, tool reliability, wall time, cost, recovery, provenance coverage and security.

### H2 — Marfagenez tool bridge
Expose a small task-scoped MCP server; register it natively in each harness. Prove that a harness can read only allowed evidence and publish only to its own task. Attempt denied writes and unauthorized tools.

### H3 — Lifecycle and event recovery
Start a task, observe events, cancel, crash the harness, restart it, resume or classify the task, and recover its final outputs. Verify adapter idempotency and no duplicate completion.

### H4 — Isolation
Run each candidate under the supported Windows sandbox/security boundary. Test file, network, process, secrets, child-process, archive and sealed-holdout access. A harness's own approval dialog is not a substitute for OS denial.

### H5 — Cross-harness handoff
Harness A produces a typed result/evidence package; Harness B reviews or tries to falsify it using its own native loop. Only the verified handoff crosses. Do not synchronize hidden prompt state or private memory; pass explicit evidence/context bundles.

### H6 — Scientific and evolutionary workloads
Run W4 (reproducible experiment), W7 (practical task), W9 (independent evaluator) and W10 (durable system improvement with cold start, held-out transfer, regression gate and rollback). Add a separate P-world leakage task.

## 10. Revised adoption order

1. **P0:** keep Windows host manifest, archive gate and task contract. Add a harness registry/config schema, but do not build any agent loop.
2. **P1:** prototype one native harness adapter and scoped MCP capability service; keep DB/CAS authority in the kernel.
3. **P1.5:** integrate DSH and Codex as the first two contrasting harnesses; capture sessions and artifacts; use isolated worktrees.
4. **P2:** run identical benchmark tasks across the two harnesses. Add further harnesses only if they bring measurable capability diversity.
5. **P3:** complete OS-level isolation and cancellation/recovery tests before broad permissions.
6. **P4–P7:** build scientific/math/provenance verticals independent of harness identity. Preserve L1–L4 statuses and import T1–T7 with proof/evidence provenance.
7. **P9+:** use native subagents within harnesses where valuable; coordinate across harnesses only through explicit typed task contracts and evidence artifacts.

## 11. What this correction changes

The previous audit's phrase "one coordinator loop + workers" is replaced by "one research control plane + multiple native harness runtimes." The recommendation to use Microsoft.Extensions.AI as the primary model gateway is downgraded: it is optional for kernel-owned direct model operations, not the path for agents running through native harnesses.

The earlier recommendations about .NET kernel, Windows-only boundary, SQLite/CAS, Lean/Python, scientific provenance and deferred vector/graph databases remain unchanged, subject to their own PoCs.

## 12. Sources

- https://github.com/deepseek-ai/deepseek-harness
- https://github.com/deepseek-ai/deepseek-harness/blob/master/SAFETY.md
- https://deepseek-harness.github.io/deepseek-harness/en/reference/
- https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/core
- https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/mcp
- https://www.deepseek.com/en/harness/
- https://developers.openai.com/blog/codex-as-a-platform
- https://learn.chatgpt.com/docs/windows/windows-sandbox
- https://github.com/openai/codex
- https://code.claude.com/docs/en/plugins/install
- https://code.claude.com/docs/en/hooks

## 13. Audit limits

No harness was installed or run on the owner's machine. The presence of Windows installers, SDKs, MCP support or session logs does not prove that the exact version/configuration is safely controllable through the Marfagenez outer task boundary. Those claims remain UNKNOWN until H0–H4 pass on Windows 11 x64.
