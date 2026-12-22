# ADR-0002 — Native agent harnesses as execution runtimes

**Status:** accepted architectural direction, implementation pending  
**Date:** 2026-12-23  
**Supersedes:** recommendations to build a Marfagenez-owned inner agent loop or route all agents through a kernel-owned shared chat client.

## Decision

Agents execute inside their own native harnesses (initial candidates: DeepSeek Harness, Codex, Antigravity CLI, Goose). Marfagenez is the outer research control plane and harness orchestrator. It does not replace harness-native agent loops, model/provider integration, context compaction, memory, plugins, tools, approvals, UI or native subagent scheduling.

The kernel owns research tasks, immutable contracts, harness registry/profiles, workspace allocation, capabilities, budgets, outer lifecycle, artifact provenance, scientific validation, independent evaluation and rollback.

Each harness owns its inner agent/session behavior. Native features remain native. A thin adapter controls each harness through its best supported API.

## Why

- Reimplementing an inner loop duplicates mature and rapidly evolving software and creates an unnecessary maintenance surface.
- Harnesses differ materially in tools, context management, plugins, session storage, subagents, approval and Windows sandbox behavior. A lowest-common-denominator agent framework would discard valuable capabilities.
- ACP v1 provides a shared automation path for multiple harnesses, but not all features and not all harnesses. Vendor SDKs, app-server APIs and local HTTP/CLI protocols remain valid adapter paths.
- Same-task empirical evaluation can select a harness per workload instead of hard-coding one winner.

## Boundaries

1. Marfagenez is the only authority for task state, task permissions, budgets, artifact publication, scientific outcomes and integration.
2. Harnesses do not write directly to SQLite/CAS authoritative roots or sealed evaluation assets.
3. Every invocation gets a distinct task workspace/worktree and pinned harness profile.
4. Native session history remains with the harness; Marfagenez stores session references, exposed event/artifact records and explicit observability limitations.
5. Native agent memory is not silently copied into shared system memory. New tasks default to fresh sessions and explicit ContextBundles.
6. MCP exposes scoped Marfagenez capabilities; it is not the whole session lifecycle protocol.
7. ACP v1 is the initial common transport. ACP v2 remains Preview/not frozen and is not required.
8. OS-level isolation is independent of harness permission prompts. Job Objects are lifecycle/resource controls, not security sandboxes.
9. A harness with inadequate OS-boundary evidence is limited to disposable low-trust tasks.
10. Cross-harness handoffs use typed evidence/artifact bundles, never hidden prompts or private chain-of-thought.

## Initial candidate strategy

- **DeepSeek Harness:** first-class research candidate due plugin-composable Cordis runtime and ACP automation server; developer-preview and explicitly not security-audited, so no sensitive or unattended production use before H0–H4.
- **Codex:** first-class coding/integration candidate; use official SDK for automation or app-server for richer event/session control. MXC is the leading Windows command-isolation candidate on compatible hosts.
- **Antigravity CLI:** first-class challenger; ACP v1 and machine-readable streaming; Windows AppContainer terminal sandbox on supported Windows builds. Explicitly test unsandboxed-command escape paths.
- **Goose:** stable Apache-2.0 candidate with ACP and saved sessions; autonomous mode is documented as default, so profile must explicitly set reviewed permission behavior and OS isolation.
- **OpenCode:** candidate where its session/event API and plugin breadth add value; external OS isolation is required unless separately proven.
- **Gemini CLI:** candidate only after its Windows sandbox behavior is acceptable; documentation describes Low Integrity Level side effects requiring restoration.
- **Claude Code:** native Windows is supported but native Windows command sandboxing is not; allow only constrained/reviewed use until an external Windows boundary is proven.

## Consequences

- Add spec/HARNESS-CONTRACT.md and machine-readable harness registry/profile schemas.
- Reorder P0–P9 around harness inventory, thin adapter, task broker and same-task bake-off.
- Keep .NET 10 as the control plane, not as an agent runtime.
- Keep Python and Lean as scientific/formal workers where direct deterministic execution is required; they do not replace harnesses for agent work.
- Model gateway is not required for harness agents. Microsoft.Extensions.AI may be used for kernel-owned one-shot evaluations only.
- Multi-agent may be implemented within harnesses, across harnesses or both. The kernel coordinates outer tasks and evidence handoffs; it does not recreate inner delegation.
