# Unified Verification Plane

This package is the shared planning and execution layer for agent and scientific verification.

- `registry.json` declares artifacts, their dependencies, and native check commands.
- `plane.py` maps Git changes to artifact closure and checks.
- The CLI is exposed as `python3 lab/cli/main.py verify ...`.
- Unknown executable or scientific-data paths block selective PASS.
- Changes to the canonical gate or build/toolchain contract escalate to the full gate.
- No result cache is active until exact check inputs and outputs are declared and hashed.

The first version intentionally runs in shadow mode beside `bash run.sh all`. It does not change the authoritative gate or scientific acceptance workflow.
