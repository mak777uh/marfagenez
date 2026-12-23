---
id: HARNESS-CONTRACT-v1
status: accepted-architecture / implementation-pending
platform: Windows 11 x64 native only
---

# Native Harness Contract v1

## 1. Purpose and non-goal

Marfagenez coordinates research work executed by agents inside their own native harnesses. It is not an agent runtime and MUST NOT implement a universal agent loop, model-turn scheduler, context compactor, plugin manager, native tool registry, or native subagent system.

A harness owns its internal:
- agent loop, prompts, model/provider integration and reasoning settings;
- context assembly, summarization, compaction and private session memory;
- native tools, plugins, skills, hooks and MCP connections;
- subagents, delegation, approvals and user interface;
- native event/session log, persistence and recovery behavior.

Marfagenez owns the outer research task, authorization, budgets, workspace, durable task state, evidence/provenance, independent validation and rollback.

This contract normalizes only the outer control boundary. It does not flatten native harness APIs or transcripts into one lowest-common-denominator representation.

## 2. Core entities

- **ResearchTask** — immutable task contract, scientific objective, scope, capabilities, budgets and acceptance.
- **Harness** — installed native agent environment identified by product, exact version/build, executable and binary digest.
- **HarnessProfile** — reviewed configuration, native plugins/extensions/skills/hooks, model policy, permission mode, environment and profile digest.
- **HarnessAdapter** — Marfagenez implementation that addresses a harness through its best supported interface.
- **HarnessRun** — one outer invocation/attempt. A task may have several runs and several candidate harnesses.
- **NativeSessionRef** — native session/thread/conversation identifier plus the harness's own storage location or opaque URI. It is a reference, not a copied memory store.
- **HarnessEvent** — an exposed lifecycle/tool/output event, preserving native type and raw payload reference where permitted.
- **ContextBundle** — compact, provenance-backed task handoff from Marfagenez to the harness. It is not a replacement for the harness's private context/memory.
- **Artifact** — immutable input/output bytes in Marfagenez CAS; writes are brokered.

The same human role (mathematician, scientist, skeptic, programmer) may use different harnesses on different tasks. Role is not statically bound to a harness.

## 3. Outer lifecycle

The kernel manages this state machine independently of any harness's internal turn states:

created → eligible → assigned → preparing → launching → active → collecting → verifying → completed

Terminal/exception states include cancelled, timed_out, crashed, blocked, failed, unknown and void. Retries create a new HarnessRun attempt with a new run identity; they do not erase the failed attempt.

Required adapter operations:

1. **InspectCapabilities** — product/version, transport, session lifecycle methods, event coverage, native tools, cancellation, resume, workspace control, sandbox features, cost visibility and limitations.
2. **Prepare** — validate the immutable task envelope, pin the HarnessProfile and create a fresh scoped workspace.
3. **LaunchOrResume** — create or resume a native session only when the task policy explicitly permits continuation.
4. **SubmitTask** — deliver the ContextBundle and requested task through the native interface. The adapter MUST NOT implement the inner agent loop.
5. **Observe** — receive native updates, tool calls, permission requests, state transitions and cost metadata that the harness exposes.
6. **Cancel** — request native cancellation; escalate to process/job termination only under the run policy.
7. **Collect** — capture native session reference, allowed event exports, final outputs, workspace diff and artifacts.
8. **VerifyBoundary** — verify that outputs stay inside the run workspace and no forbidden paths/capabilities were used.
9. **CloseOrDetach** — quiesce the addressed session/process and preserve evidence. Session deletion is never part of ordinary close.

Adapter methods are idempotent by (task_id, run_id, operation_id). A reconnect must not silently submit the task twice.

## 4. Transport strategy

The adapter chooses the most complete supported native integration for each harness:

| Transport | Preferred use | Constraint |
|---|---|---|
| ACP v1 over stdio | DSH, Antigravity CLI, Goose, Gemini CLI when their implementation passes conformance | Advertised capabilities only; process/session lifecycle still owned by adapter |
| Vendor SDK | Codex automation SDK or other officially supported SDK | Pin SDK and underlying CLI compatibility; preserve provider-native errors |
| Native app-server / JSON-RPC | Codex app-server and other documented session APIs | Avoid experimental methods unless explicitly feature-gated and tested |
| Native local HTTP/API | OpenCode server/SDK or a harness with a documented local API | Loopback only by default; require auth token and process ownership |
| CLI headless/streaming | Harness exposes machine-readable JSON/NDJSON and resumable session IDs | Final-output-only mode is lower observability; never parse human UI text as a stable protocol |

ACP v1 is the initial interoperable path. ACP v2 is currently Preview and not frozen; v1 remains required for compatible peers. Do not make v2 a required transport until the protocol is stable and dual-version conformance tests exist.

MCP is a task-scoped tool/capability interface, not a substitute for the harness lifecycle API. Marfagenez must not force a harness to use ACP or MCP if a better documented native interface exists.

The optional code-intelligence MCP is the first-party Marfagenez read-only server backed by the owned rebuildable source index described in `spec/OWNED-CODE-INTELLIGENCE.md` and ADR-0004. A harness may receive only that fixed-workspace read-only tool allowlist; indexing, rebuild, schema migration and storage administration remain kernel/operator operations. The older `spec/CODE-INTELLIGENCE-CONTRACT.md` describes a historical comparator-only provider policy, not the active runtime interface.

## 5. Task envelope

Every HarnessRun receives a signed/hashed envelope containing:

- task_id, run_id, attempt, immutable task_contract_hash;
- objective, scope, non_goals, track and expected understanding delta;
- context_bundle_digest and exact source locators;
- harness_id, exact version/build, adapter_id/version and profile_digest;
- requested model/provider/reasoning policy, or explicit harness-native selection;
- declared tools, plugins, MCP servers, skills and capability grants;
- workspace root, repository/worktree ref and write boundary;
- resource/time/disk/VRAM/network budgets;
- cancellation and retry policy;
- acceptance tests, independent evaluator route and stop conditions;
- retention policy for native session and captured artifacts.

The task may specify harness requirements or forbidden capabilities, but must not assume a particular product. The router chooses only among eligible profiles whose capability manifests satisfy the contract.

## 6. Result envelope

Every run returns:

- task_id, run_id, harness_id, native session reference and attempt;
- exact harness/adapter/profile/plugin/skill/model/provider versions or digests;
- start/end timestamps, execution status and stop reason;
- observability completeness: full, hooked, partial or final_output_only;
- observed event types and sequence coverage; missing events are explicit;
- allowed native session export references, not reconstructed hidden state;
- workspace diff, repository state and artifact hashes;
- tool/capability use, approvals, denials and boundary violations;
- wall time, token/API cost, CPU/RAM/GPU/VRAM/disk/network cost where available;
- harness self-report (untrusted until checked);
- independent verification and scientific outcome stored separately.

Do not store or request private chain-of-thought as evidence. Store observable actions, tool invocations/results, committed outputs, diffs, explicit explanations supplied as deliverables, and provenance.

## 7. Event and memory ownership

The harness remains the authoritative owner of its native session history and private memory. Marfagenez stores:
- native session ID/reference;
- harness/profile/configuration digest;
- allowed event metadata and raw event artifacts where the harness exposes them;
- captured output, tool trace, approvals/denials, diff and final artifacts;
- observability-completeness level and known gaps.

Do not silently migrate, overwrite or synchronize hidden harness memories. Cross-task reuse of a native session is a declared continuation requiring the same task lineage and policy approval. New tasks default to fresh sessions with explicit ContextBundles.

## 8. Capability and workspace boundary

A harness is trusted to run its own loop, not trusted with unrestricted host authority.

- Every run receives a distinct workspace/worktree.
- No direct write access to Marfagenez SQLite, CAS root, archive marfagenez1/, evaluator secrets or sealed holdout.
- Every authoritative artifact publication goes through the Marfagenez broker. The broker's normative authorization, idempotency, evidence-read and artifact-sealing contract is `spec/TASK-SCOPED-HARNESS-BROKER.md`; adapters must not bypass it.
- Git credentials and push rights are withheld from harness processes; kernel/integrator performs approved integration.
- Native shell/file tools must be disabled or constrained to the run workspace by a tested OS boundary.
- Network is denied by default for tool execution; only declared model/provider, MCP broker and research-service endpoints may be reachable.
- Harness plugins/extensions/hooks are pinned, reviewed and immutable during a run. Agent-driven plugin installation is a separate privileged task.
- Harness approvals are not an OS security boundary.
- Job Objects control process trees/resources; they are not a sandbox.
- Codex MXC, Antigravity AppContainer and generic AppContainer are candidate boundaries, each requiring host-specific proof. Do not assume one product's sandbox protects another harness.

When a harness cannot enforce an acceptable OS boundary, it may run only in a low-trust disposable workspace with no sensitive data, no authoritative writes and no unrestricted network.

Optional code-intelligence results supplied through the broker are untrusted derived data. Record provider/version/index/source provenance and coverage; verify source locators before use. A missing or ambiguous graph edge is UNKNOWN, and Lean validity requires pinned Lean replay, not graph navigation.

## 9. Cross-harness handoff

A harness-to-harness handoff transfers typed artifacts, not hidden prompt history:

- claim candidates and status;
- source locators, raw evidence and hashes;
- definitions, assumptions, units and proof references;
- protocol/run/result references;
- falsifiers, unresolved questions and uncertainty;
- code/workspace diff and exact reproduction instructions;
- cost vector and observability gaps.

A second harness may review, reproduce or attempt to falsify the first result. This does not automatically make the review independent: record model/provider family, harness, context, evaluator rubric, data exposure and common dependencies. A harness-native subagent sharing parent context is not an independent evaluator.

## 10. Router and benchmark policy

Harness selection is a per-task empirical decision.

The harness registry records capabilities, limitations, security tier, transports, supported task families and profile pins. The router may choose different harnesses for mathematical work, coding, literature, experiments, skeptical review and integration, but roles are not hardwired to products.

Compare equivalent frozen inputs, context budget, model/provider where practical, tools, workspace, time and resource budgets. Measure verified quality, completeness, rework, wall time, cost, recovery, event coverage, tool reliability and security failures. Use multiple seeds/tasks; report uncertainty and task-family transfer. Do not rank using stars or model self-reports.

## 11. Required tests

- H0 — inventory: release/version, license, Windows support, update channel, transports, session resume, event visibility, MCP, plugins, subagents, model auth and permission model.
- H1 — same-task bake-off: DSH and Codex first; Antigravity CLI and Goose as additional candidates; OpenCode/Gemini/Claude only after Windows and safety gates.
- H2 — broker bridge: allowed evidence read, artifact publication, progress and claim candidate tools; denied write/permission escalation.
- H3 — lifecycle: start, duplicate-submit protection, streaming, cancel, crash, resume, process cleanup and idempotent completion.
- H4 — isolation: files, archive, DB/CAS, secrets, network, child process, plugin, evaluator and holdout attempts.
- H5 — cross-harness handoff: typed artifact review/reproduction; measure contamination and independence.
- H6 — science/evolution: reproducible experiment, practical task, independent evaluation, P-world leakage and durable self-improvement.

No harness is approved for unattended autonomous use until the relevant H0–H4 profile gates pass on Windows 11 x64.


## 12. Local H0 installation discovery

The first-pass Windows discovery utility is `scripts/inventory-native-harnesses.ps1`:

~~~powershell
pwsh -NoLogo -NoProfile -File ./scripts/inventory-native-harnesses.ps1
~~~

It is a read-only discovery aid, not a harness adapter or approval gate. It checks a small explicit list of candidate command aliases and standard HKLM/HKCU uninstall metadata. PATH lookup is implemented as manual filename checks only inside already-validated local fixed directories; UNC/network, non-fixed, relative and reparse-point directories or executable files are skipped. For candidates found on the accepted local PATH it records the command path, file SHA-256 where bounded and readable, and file/product version metadata where present. It does not execute candidate harnesses or invoke `--version`. Authenticode trust-chain and revocation evaluation are deliberately not attempted because platform policy may involve network lookups; signature verification remains a separate supply-chain gate.

The inventory deliberately does not read harness configuration, model/provider settings, credentials, API tokens, plugin/skill manifests, conversation/session stores, or native logs. It performs no network access, installation, update, or machine-state change. An optional absolute `-OutputPath` writes a UTF-8 JSON copy as a new file under an already-existing local fixed directory whose ancestor chain contains no reparse point. Existing output files are refused; otherwise the report is emitted to stdout.

Candidate aliases and uninstall display names are heuristic. `NOT_FOUND_BY_THIS_DISCOVERY` is not proof that a harness is absent. No harness `--version` command or Authenticode trust evaluation was executed. File version metadata may be absent or differ from the product release version; signature trust is not established by this report. A discovery result does not establish native transport, session lifecycle, cancellation/resume, event observability, permission behavior, OS isolation or sandbox quality.

The utility's CI contract passed on Windows Server 2025 in [run #246](https://github.com/mak777uh/marfagenez/actions/runs/51217079551), commit `b3bf370f89537c0e441b8c468885e1e66e4cebb8`: the verifier checked the schema, all seven candidate identifiers, uniqueness, declared no-launch/no-config/no-credential/no-session/no-network/no-state-change constraints, and absence of credential-value fields. It also checked stdout and new local-file output, refusal to overwrite an existing report while preserving its bytes, and UNC output-path rejection. The discovery script obtains OS metadata from .NET and the local Windows CurrentVersion registry key; it does not use CIM/WMI, execute harnesses, invoke `--version`, or perform Authenticode trust/revocation evaluation. This does **not** measure which harnesses are installed on the developer's Windows 11 machine; that local report remains pending.

This utility only closes the machine-local **installation-discovery portion** of H0. The remaining H0 capability inventory still requires a reviewed, version-specific adapter/API inspection and non-destructive conformance probes. Never promote a harness to unattended use from this inventory alone.
