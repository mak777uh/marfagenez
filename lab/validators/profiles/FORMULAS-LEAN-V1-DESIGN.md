# Design only: formulas-lean-v1

**Status: NOT REGISTERED / NOT EXECUTABLE.** This document is a validator contract proposal, not a runnable profile. Do not pin tasks to this profile until a trusted runner and sandbox have been implemented and independently tested.

## Inputs pinned by task and candidate
- canonical base commit and complete Git tree identity;
- exact statement text/hash and target declaration/module;
- Lean toolchain, Mathlib revision/manifest, lakefile and dependency closure;
- candidate bundle hash, approved write scope and source formula/opportunity IDs;
- fixed sandbox image digest and trusted runner/gate-script hashes.

## Required checks
1. Bundle intake: exact hashes, path safety, no symlink/hardlink escape, size limits.
2. Protected scope: candidate cannot replace runner, profile, `checks/`, `run.sh`, `laws/lakefile.toml`, `lean-toolchain` or manifest.
3. Build target module with pinned dependencies in isolated candidate overlay.
4. Build full impacted dependency closure; final integration still runs `bash run.sh all`.
5. No `sorry`, `admit`, `sorryAx`, unapproved user axioms or `debug.skipKernelTC`; inspect `#print axioms` against the approved allowlist.
6. Statement identity: exact declaration type matches pinned normalized statement; reject weakening, hidden extra premises or drift.
7. Capture declaration full name, normalized type, source file/range, dependency list, axioms, source commit, candidate hash and logs.
8. Separate mechanical result from human Lean steward review and main Decision.

## Result taxonomy
- `passed`: all required mechanical checks completed.
- `proof_hole`: forbidden proof hole found.
- `statement_drift`: target declaration does not prove the pinned statement.
- `axiom_policy_violation`: unapproved axiom or kernel escape found.
- `build_failure`: Lean/Lake compilation failed; not a scientific refutation.
- `environment_failure`: pinned toolchain/dependency/sandbox unavailable.
- `timeout`: resource budget exhausted.
- `needs_data`: statement is not yet mathematically/semantically ready; return to formula workcell.

No task or runner may map any result above to scientific `refuted` automatically.
