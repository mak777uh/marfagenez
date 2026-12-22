# Unified Verification Plane

This package is the shared planning and execution layer for agent and scientific verification.

- `registry.json` declares artifacts, their dependencies, and native check commands.
- `plane.py` maps Git changes to artifact closure and checks.
- The CLI is exposed as `python3 lab/cli/main.py verify ...`.
- Unknown executable or scientific-data paths block selective PASS.
- Changes to the canonical gate or build/toolchain contract escalate to the full gate.
- No result cache is active until exact check inputs and outputs are declared and hashed.

The first version intentionally runs in shadow mode beside `bash run.sh all`. It does not change the authoritative gate or scientific acceptance workflow.


## ActionSpec migration

- `action_audit.py` groups legacy `run.sh` command call sites by exact argv candidates while preserving wrapper, function, section and shell-control context.
- `contracts.py` validates complete, reviewed ActionSpec contracts in `actions.json`.
- `actions.json` is intentionally empty until a call-site group has a reviewed input/output, environment, toolchain, effect, determinism, resource and exit-semantics contract.
- Commands: `verify action-audit` and `verify actions`.
- Inventory is read-only. No legacy command is executed, migrated, selectively gated or cached by discovery alone.

- `contracts.py` validates explicit prerequisites and exact producer/consumer path edges, rejects duplicate output owners and cycles, and keeps caching disabled unless the declared contract meets the conservative eligibility rules.
- `agent_enter` adds a compact verification frontier; workers remain plan-only and an unavailable frontier is not green.

- Section labels are attached only when declared inside the same function as the call site. Helper runtime caller/section context remains unresolved rather than inheriting the nearest textual section.

- `verify actions --json` exposes each reviewed ActionSpec, its SHA-256, explicit/derived dependencies and topological layers; an empty registry yields an explicitly empty DAG.
- Dynamic `section "$var"` labels are not considered fixed context; they remain unresolved until a trusted runtime call graph is available.
