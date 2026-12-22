# Code-intelligence open evaluation corpus

This is a small, synthetic, source-grounded fixture set for evaluating optional code-intelligence providers. It is not a production benchmark and it contains no sealed evaluation data.

## Validation

Run from the repository root in PowerShell 7 on Windows:

    pwsh ./run.ps1 verify

The repository gate checks:
- manifest identity and explicit review status;
- SHA-256 and line count of every fixture and mutation file;
- repository-relative path containment;
- uniqueness of case IDs;
- exact source locators and their line ranges;
- consistency of exact, ambiguous, unresolved, no-relation and stale-index cases.

This validates corpus integrity only. It does NOT run Codebase Memory MCP, Serena, an LSP, a compiler, or a provider accuracy benchmark.

## Cases

The open corpus currently contains ten cases:
- C#: direct call and interface implementation;
- Python: direct call, dynamic ambiguity, reflective unresolved call, and a comment/string false-positive control;
- PowerShell: direct call graph;
- Lean 4: declaration reference (proof validity still requires pinned Lean replay);
- Markdown: explicit links to PowerShell, C# and Lean declarations;
- C#: source mutation requiring stale-index detection and post-refresh edge change.

manifest.json is the machine-readable source of truth for queries, expected states, normalized relations, candidate targets, locators, file hashes and line numbers. fixtures/repository/ is the exact source snapshot. mutations/ contains explicit after-edit snapshots; these files are not applied automatically.

Ground truth is marked author_reviewed_not_independently_reviewed. It was authored with the fixtures and checked for locator consistency, but a second independent reviewer must confirm semantic expectations before provider scores are treated as evidence.

## How to compare providers later

Compare at least:
1. source-only search plus exact file reads;
2. Codebase Memory MCP on its pinned Windows x64 release;
3. Serena/native LSP only for languages and queries where the server can actually answer.

Use the same fixture snapshot, query text, timeout and resource budget. Pin the provider binary/build, license, source/index generation, tool schemas, parser coverage and query output. Record raw responses and source locators. Score exact edges, ambiguity abstention, unresolved abstention, false-positive control, stale-index detection, and freshness after refresh separately.

Do not average away a missed critical dependency. Report precision/recall, impact false negatives, locator accuracy, abstention correctness, p50/p95 latency, index time, CPU/RAM/disk, tool calls/tokens, rework, process cleanup and egress. Stale or incomplete coverage must yield UNKNOWN, never a negative claim.

Do not index marfagenez1/, sealed holdout data, secrets, Git metadata or unrelated repositories. Do not expose a provider's raw MCP endpoint to a harness; use the read-only Marfagenez broker only after CI1/CI2 have passed.
