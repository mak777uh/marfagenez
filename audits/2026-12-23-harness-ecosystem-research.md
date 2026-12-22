# Harness ecosystem research for Marfagenez

**Date:** 2026-12-23  
**Research ID:** HARNESS-ECOSYSTEM-2026-12-23  
**Decision context:** ADR-0002, Native agent harnesses  
**Scope:** Windows 11 x64 native only; official sources and upstream release metadata checked 2026-12-23. No installation or local execution was performed.

## Executive conclusion

A multi-harness architecture is feasible and preferable to a Marfagenez-owned inner agent loop. The correct abstraction is **one outer research control plane + several native harness adapters**. Use ACP v1 where the harness supports it well, but retain vendor-native SDK/app-server/HTTP adapters where they provide richer lifecycle, events or controls.

No single candidate is best for every workload. The initial evaluation set should be:
1. Codex — strong native Windows command sandbox and automation SDK/app-server.
2. DeepSeek Harness — plugin-composable runtime and automation-only ACP, but developer-preview and explicitly not security-audited.
3. Antigravity CLI — ACP v1, headless structured streaming and Windows AppContainer sandbox.
4. Goose — stable, Apache-2.0, ACP and session persistence; requires careful permission-mode configuration.
5. OpenCode — useful documented API/server and session SDK; external OS isolation remains necessary.
6. Gemini CLI — useful ACP/subagents, but its documented Windows sandbox uses Low Integrity Level changes that need lifecycle testing and restoration.
7. Claude Code — native Windows install, but official docs say native Windows command sandboxing is not supported; exclude from unattended untrusted execution until externally isolated.

## 1. Harnesses are not just model providers

A harness may own the agent loop, native tools, context/memory, compaction, plugin registry, subagents, approval flow, UI, event log and session recovery. Replacing these with one home-built loop or a universal chat abstraction would discard the feature differences that are the reason to use the harness.

Marfagenez should normalize only the outer operations: inspect, prepare, launch/resume, submit, observe, cancel, collect, verify, close. Each adapter advertises a capability manifest. All native semantics and raw event references remain available; unavailable events are never fabricated.

## 2. Candidate comparison

| Harness | Current evidence checked | Control surface | Windows boundary | Main strengths | Main blockers / status |
|---|---|---|---|---|---|
| **Codex** | Official SDK + app-server docs; CLI supports Windows MXC on compatible hosts | TypeScript/Python SDK for automation; app-server JSON-RPC for rich session, approvals and events | MXC when host capabilities/policy allow; legacy elevated/unelevated fallbacks have different strength | Best initial coding/control benchmark; explicit SDK; workspace+network permission profiles; child process containment | MXC availability depends on Win11 24H2/25H2 build/capability; app-server methods may evolve; test local process lifecycle |
| **DeepSeek Harness** | Release dsh-v0.3.0-rc.4 (2026-12-17), MIT; package.json 0.3.0-rc.4; Node engine ^24.22.3 or >=26.13.1 | Cordis plugins; automation-only ACP v1 stdio server with persistent session list/resume/cancel; DSH SDK/plugin APIs | Windows desktop build exists, but official SAFETY.md says developer preview and not security audited; built-in approval/sandbox is not sufficient | Very composable; model adapter, tool registry, session log and agent loop are replaceable plugins; strong candidate for research-specific profiles | Prerelease/high churn; ACP server says trusted client/no auth; no transcript replay/fork/additional directories; plugin runtime increases trust surface; use isolated disposable workspace only until H0–H4 |
| **Antigravity CLI** | Official CLI docs describe headless JSON/stream-JSON, ACP v1 and process-per-session | agy acp stdio; stream-json mode; session continuation and process-per-session | Windows AppContainer process security environment; requires Windows 11 24H2+ with August 2026 update or later; terminal commands default no network, allowlisted domains; agent may request unsandboxed commands based on mode | Strong mix of ACP, observability and OS-level command boundary; compelling challenger to Codex | Need disable/deny unsandboxed escapes for unattended tasks; Windows behavior and credentials/profile access need host PoC; outside-user-profile folders remain readable according to docs |
| **Goose** | v1.64.0 stable release 2026-12-17, Apache-2.0; ACP guide and persistent sessions | ACP stdio or goose serve HTTP/WebSocket; streamed updates/tool activity/permission requests | Windows native support exists, but Goose permission modes are application-level; autonomous is documented default | Mature general-purpose harness, extension ecosystem, recipes, subagents and saved conversations | Force manual/review mode in profile; OS isolation must be supplied externally; HTTP server requires secret/origin control |
| **OpenCode** | v2.6.7 stable release 2026-12-22, MIT; official Windows x64 distribution; API/SDK docs | Local server/API and TypeScript SDK; session and event APIs | No equivalent built-in MXC/AppContainer boundary established in this review | Strong configurable coding agent, custom agents, plugin/MCP ecosystem, observable API | Bun-hosted SDK is not a .NET embedding; use subprocess/API; app-level permissions require external OS isolation |
| **Gemini CLI** | v0.74.1 stable release (2026-12-17) plus previews/nightlies; Apache-2.0; ACP mode | ACP v1 stdio, native subagents/MCP/extensions | Windows sandbox docs describe Low Integrity Level via icacls; integrity changes persist after the run unless restored | Valuable model/provider diversity and clean ACP integration | Persistent host ACL/integrity side effects are a blocker for unattended adoption until the restore protocol is proven |
| **Claude Code** | Current official Windows setup and sandboxing docs | Native CLI, hooks, plugins, subagents, MCP | Native Windows shell command sandbox is documented as unsupported; supported sandbox path requires macOS/Linux/WSL2 | Mature coding workflow and useful reviewer/provider diversity | WSL is disallowed; do not run untrusted autonomous tasks without a separately proven Windows boundary |

Stars, forks and release frequency were checked as rough adoption signals, not used as technical quality scores. Approximate GitHub metadata snapshot from 2026-12-23: DSH ~299k stars, Codex ~140k, Goose ~58k, OpenCode ~235k, Gemini CLI ~110k. Popularity does not prove security, correctness or task fit.

## 3. Recommended adapter portfolio

### First adapters
- Codex adapter: official SDK for normal automation; app-server only where its richer event/session controls are needed and pinned. Do not use removed codex-mcp-server.
- DSH adapter: ACP v1 stdio first; pin exact build, Node, profile bundle and every plugin. Treat its ACP endpoint as a trusted local child process; it does not authenticate the ACP client.
- Antigravity adapter: ACP v1 stdio with process-per-session; use stream-json only for explicitly headless tasks. Make sandbox mode, permission preset and unsandboxed command policy part of the immutable profile.

### Second wave
- Goose ACP adapter: validate manual-review profile, saved-session resume, tool and extension events, child process cleanup and server authentication.
- OpenCode adapter: local API/SDK process boundary; capture event stream and exact server build. Use a task-specific profile and separate external sandbox.
- Gemini CLI: candidate after Low Integrity Level cleanup and restore PoC. Never assume that sandboxing is on simply because CLI supports a sandbox command.
- Claude Code: only human-supervised or isolated read-only work until native Windows security boundary passes.

## 4. ACP is a transport option, not the architecture

ACP v1 is the initial common integration. DSH, Antigravity CLI, Goose and Gemini CLI document ACP v1 endpoints. Codex has a richer official SDK/app-server. OpenCode exposes its own HTTP/SDK API. Claude Code's native integration is CLI/hooks/plugins/MCP.

ACP v2 is in Preview and explicitly not frozen. The migration guide documents breaking semantics: v1 prompt response waits for turn completion, while v2 prompt response acknowledges insertion and completion arrives via state updates. v2 also removes client filesystem/terminal APIs and changes the update model. Do not hard-code v2 semantics or silently translate them to v1.

The internal Harness Adapter contract is transport-independent. Every adapter negotiates and records exact protocol version, advertised capabilities and unsupported features.

## 5. Security interpretation

A harness's approval UI is not a security boundary. Its native sandbox may protect terminal children but not every plugin, extension, provider process or session-store operation.

- Codex MXC is the leading Windows command-isolation option on compatible Win11 hosts. Official docs report process isolation, file/network profiles and child-process containment. Availability must be checked on the actual device.
- Antigravity CLI uses AppContainer-backed process security environments for terminal commands on supported Win11 builds. Commands outside the sandbox can still be requested; unattended profiles must deny or block escape paths, not assume a prompt is a safe gate.
- DSH's own SAFETY.md explicitly says developer-preview, not security audited/production-ready; its permissions/sandbox cannot be the sole control.
- Goose defaults to autonomous permission mode. Pin manual/review mode and add external OS isolation.
- Gemini CLI's Low Integrity Level approach has persistent icacls side effects. No adoption before guaranteed restoration and recovery tests.
- Claude Code native Windows command sandbox is not supported per official docs.

The host must isolate the actual command execution surface, including descendants. Job Objects provide cleanup/resource limits, not file/network isolation. Keep DB, CAS write root, archive, credentials, Git tokens and sealed holdout outside every harness workspace. If a candidate cannot be isolated, classify it low-trust and do not give it sensitive data or authoritative tools.

## 6. Workload-to-harness hypotheses (not final assignments)

| Workload | Candidate hypotheses | Required differentiating evidence |
|---|---|---|
| Mathematical reconstruction / Lean work | Codex, DSH, Antigravity | exact Lean build/replay, assumptions and witness extraction, tool correctness, state continuity |
| Literature/evidence reconstruction | DSH, Antigravity, Goose | source locator fidelity, citation provenance, extraction quality, network/tool reliability |
| Coding / runtime integration | Codex, OpenCode, DSH | verified diff, tests, rollback, sandbox enforcement, rework |
| Experiment orchestration | Codex or DSH with deterministic Python/Lean tools | seeds, process recovery, artifact/protocol hashes, no hidden state dependence |
| Independent skeptical review | Different model family/provider and distinct harness/context | evaluator blindness, no shared workspace writes, contamination analysis |
| Multi-step browser/network research | Antigravity, Goose, DSH | source capture, policy-bounded egress, stable trace, evidence integrity |
| System self-improvement | Proposer harness + separate evaluator harness | durable diff, cold-start, held-out transfer, regression, full cost, rollback |

These are hypotheses for H1; no role is permanently assigned to a product before measurement.

## 7. Same-task bake-off protocol

1. Freeze a task, inputs, ContextBundle, acceptance rubric, source set, tool capabilities and workspace fixture.
2. Run the same task on at least two eligible harness profiles, with the same model/provider where possible. If model/provider differs, report it as an additional factor.
3. Repeat across multiple tasks and seeds. Randomize run order where practical.
4. Score independently: correctness, completeness, quality of evidence/proofs, rework, tool reliability, wall time, full cost, recovery, event coverage, permission violations and reviewer disagreements.
5. Preserve raw native session references/events where available and artifact hashes. Keep self-reported quality separate from independent score.
6. For cross-harness review, transfer only typed artifacts; do not expose hidden prompts or private memory.
7. Report confidence intervals or distribution, task-family transfer and UNKNOWN items. Avoid one aggregate score that hides security failures.

## 8. Primary upstream sources checked

### DeepSeek Harness
- https://github.com/deepseek-ai/deepseek-harness
- https://github.com/deepseek-ai/deepseek-harness/releases/tag/dsh-v0.3.0-rc.4
- https://github.com/deepseek-ai/deepseek-harness/blob/master/SAFETY.md
- https://deepseek-harness.github.io/deepseek-harness/en/reference/subsystems/core
- https://github.com/deepseek-ai/deepseek-harness/blob/master/packages/acp/acp/README.md

### Codex
- https://learn.chatgpt.com/docs/codex-sdk
- https://learn.chatgpt.com/docs/app-server
- https://learn.chatgpt.com/docs/windows/windows-sandbox
- https://github.com/openai/codex/blob/main/codex-rs/mxc-sandbox/README.md
- https://openai.com/index/inside-the-codex-sandbox/

### Antigravity CLI
- https://antigravity.google/docs/cli/acp/
- https://antigravity.google/docs/cli/headless/
- https://antigravity.google/docs/sandbox/?tab=cli
- https://antigravity.google/docs/subagents/
- https://antigravity.google/docs/cli/reference/

### Goose
- https://goose-docs.ai/docs/gdk/acp/
- https://goose-docs.ai/docs/guides/goose-permissions/
- https://goose-docs.ai/docs/guides/subagents/
- https://goose-docs.ai/docs/guides/sessions/session-management/
- https://github.com/aaif-goose/goose/releases

### OpenCode, Gemini CLI, Claude Code
- https://opencode.ai/docs/build/sdk/
- https://opencode.ai/docs/
- https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/acp-mode.md
- https://github.com/google-gemini/gemini-cli/blob/main/docs/cli/sandbox.md
- https://code.claude.com/docs/en/setup
- https://code.claude.com/docs/en/sandboxing

### ACP
- https://github.com/agentclientprotocol/agent-client-protocol
- https://github.com/agentclientprotocol/agent-client-protocol/blob/main/docs/protocol/v2/migration.mdx
- https://agentclientprotocol.github.io/typescript-sdk/

## 9. Audit limits

No harness was installed or run on the target Windows 11 machine. Release metadata, documentation and source code describe capabilities but do not prove local host compatibility, security isolation, API quotas, provider cost, or task-family superiority. Those remain UNKNOWN until H0–H6.
