# ADR-0004 — First-party Code Intelligence Engine

**Status:** accepted direction; implementation staged behind evidence gates  
**Date:** 2026-12-23  
**Supersedes:** provider-as-target-architecture portions of ADR-0003

## Context

Marfagenez must retain code understanding if an upstream repository disappears, changes license, stops building for Windows or changes its MCP schema. New native harnesses need one stable Marfagenez-owned interface. A wrapper around a third-party runtime does not meet the ownership requirement.

Rewriting every parser, resolver and graph algorithm from scratch would also waste effort. Useful components should be evaluated individually, not by adopting entire products.

## Decision

1. Build and own a first-party Code Intelligence Engine in the active Marfagenez repository.
2. Use C#/.NET 10 for orchestration and public APIs; SQLite for the rebuildable code index on local NTFS, separate from authoritative research SQLite/CAS.
3. Own normalized graph model, repository snapshot identity, index generation, provenance, coverage/freshness semantics, query API, CLI and MCP bridge.
4. Evaluate donor components from Codebase Memory MCP, SpannerCG, CodeGraph, Tree-sitter/grammar repositories, SCIP and language-server projects. Pin exact commits and review license per file/component before copying.
5. Do not vendor whole applications, installers, update services, external agent integrations or upstream storage schemas as default dependencies. Reimplement small algorithms cleanly when cheaper or provenance is uncertain.
6. No GPL/AGPL, PolyForm Noncommercial or unknown-license source enters the default distributed core. Preserve MIT/Apache/BSD notices and record modifications.
7. Expose read-only search/navigation/impact tools to native harnesses through a stable Marfagenez broker. Operator uses PowerShell CLI. Indexing/rebuild, cache deletion and schema administration require kernel authorization.
8. Bind every result to source commit or dirty-tree digest, engine/parser/schema build, index generation, coverage/freshness and exact source locators. Missing/unresolved edges are UNKNOWN, never evidence of absence.
9. Scientific graph, Lean proof replay and empirical validation remain separate and authoritative.
10. External donor projects remain disposable comparators; none is required for startup or scientific work.

## Initial component strategy (hypotheses)

| Concern | Candidate | Direction | Gate |
|---|---|---|---|
| Parsing | Tree-sitter core + individually licensed grammars | Reuse parser ABI/library where license and Windows build permit | grammar corpus, ABI, crash and license tests |
| Cross-language symbol interchange | SCIP schema/index format | Adopt stable interchange format where useful; no mandatory external indexer | schema/version and locator fidelity |
| C# semantics | Roslyn APIs | Prefer official compiler semantic model | overload/reference fixtures + dependency audit |
| PowerShell | PowerShell AST/SDK | AST-grounded declarations/references, not regex-only parsing | Windows API and scope fixtures |
| Python | CPython AST | Imports/static calls first; dynamic dispatch UNKNOWN | Python 3.14 fixtures |
| Lean 4 | Lean language server/compiler protocol | Specialized adapter; Lean replay remains proof authority | pinned Lean toolchain fixture |
| Graph storage | SQLite | First-party schema and queries | migration, crash/rebuild, determinism |
| Retrieval | BM25 + structural ranking | Deterministic ranking before embeddings | recall/latency/cost vs lexical baseline |
| Docs | Markdown/ADR parser | Exact heading and source links | locator and false-link fixtures |
| Harness surface | First-party CLI + MCP | Stable broker contract for every approved harness | authorization and hostile-input tests |

## Staged delivery

- **OWN-0:** pinned donor/component inventory, per-file SPDX, notices, modifications, transitive dependency/license review. No copy before this gate.
- **OWN-1:** C# solution, CLI, snapshot manifest, SQLite schema, read-only status/coverage.
- **OWN-2:** small parser slice and exact source locators.
- **OWN-3:** normalized graph, imports/calls, bounded trace/impact and explicit UNKNOWN.
- **OWN-4:** brokered MCP + main-harness registration; negative authorization tests.
- **OWN-5:** same-task benchmark against source search and donor comparators; Windows 11 security/recovery tests.
- **OWN-6:** measured language expansion and promotion.

## Main-agent and operator interface

Proposed operator commands:

```powershell
pwsh ./run.ps1 code status
pwsh ./run.ps1 code files --contains "NamespaceOrFileName" --limit 50
pwsh ./run.ps1 code index --workspace <assigned-workspace>
pwsh ./run.ps1 code search "symbol or concept"
pwsh ./run.ps1 code symbol "Namespace.Type.Method"
pwsh ./run.ps1 code references "Namespace.Type.Method"
pwsh ./run.ps1 code trace "Namespace.Type.Method" --direction callers
pwsh ./run.ps1 code impact --changed <path>
pwsh ./run.ps1 code coverage
```

The main native harness receives equivalent task-scoped MCP tools: `code.search`, `code.symbol`, `code.references`, `code.trace`, `code.impact`, `code.status`, `code.coverage`. A separate kernel-only capability owns `code.index`, `code.rebuild`, `code.gc` and schema administration. These are design targets, not implemented commands.

## Consequences

The engine can outlive every donor repository and can change parser/resolver components without changing the harness-facing contract. The first implementation stays narrow: no embeddings, visual UI, global cross-repository graph or second agent runtime before a measured need. A grammar is not semantic resolution. Unsupported or ambiguous syntax must be surfaced, not guessed. Source-only fallback remains permanently available.


## OWN-0 donor decision addendum (2026-12-23)

The source-level audit is recorded in `audits/2026-12-23-code-intelligence-donor-audit.md`; exact pins and dispositions are machine-readable in `third_party/COMPONENT-LEDGER.json`.

- Benchmark first: `sunerpy/codegraph-rust` (MIT, 0.58.0, `7d5423efd90230eaf158fd2ef7236bf16a363009`) as a possible native extraction/store/graph/resolver core. It is not adopted; its path-link behavior and Rust dependency/grammar license closure are unresolved.
- Independent feature reference: `DeusData/codebase-memory-mcp` (MIT root, `1aa5e2c0648351c4dd0f1ac153008b5be51870e2`) for pipeline passes, coverage and document links. Each vendored grammar has its own license.
- SCIP interchange: `scip-code/scip` (Apache-2.0, `cd376cb90e66e8df84f58652b8109d779ef85199`).
- SpannerCG is a derivative of `colbymchenry/codegraph`, not an independent engine family; inspect its SCIP import and name-resolution algorithms only.
- `codegraph-ai/CodeGraph` is a separate Apache-2.0 Rust project and remains a secondary comparator due to its RocksDB/vector/model-download stack and unverified Windows build path.
- Tree-sitter core is MIT, but every grammar/runtime/generated parser is individually pinned and licensed.

The donor ledger currently contains **zero imported source files**. OWN-0 desk inventory is complete; source intake remains UNKNOWN until the selected component's exact files, transitive dependencies, notices and Windows tests are closed.
