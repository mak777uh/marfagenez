# Code-intelligence donor audit — OWN-0

**Date:** 2026-12-23  
**Status:** source-level desk audit completed; file-level source intake remains pending  
**Scope:** choose a first-party graph/index engine and separately reusable parser, resolver, traversal, persistence and documentation components for Windows 11 x64 Marfagenez.

## Executive decision

Do not adopt a single upstream product or raw MCP server as the engine. Build the public interface, snapshot identity, provenance, coverage semantics, CLI/MCP broker and source policy in Marfagenez. Use the donor projects as component libraries, algorithm references and benchmark comparators. No upstream repository is a required runtime or build-time dependency.

**First engine donor to benchmark:** `sunerpy/codegraph-rust` at commit `7d5423efd90230eaf158fd2ef7236bf16a363009` (workspace version 0.58.0, MIT). It is the strongest candidate for a native graph/index engine among the reviewed options: modular Rust crates for extraction, SQLite/FTS5 storage, graph traversal, cross-file resolution and incremental watching; Tree-sitter 0.27; native Windows x64 release artifacts; explicit Windows 2025 test and Clippy lanes. It is not accepted yet. The code is a Rust port of Colby Mchenry's CodeGraph lineage, so those two are not independent algorithmic donors. Its own security policy says directory links inside an indexed project can lead outside the root and are followed during indexing, while hard links are read as project files. That behavior is incompatible with our intended workspace boundary until our own file walker/handle verification prevents it. Full Cargo and per-grammar license review is still required.

**Independent feature donor:** `DeusData/codebase-memory-mcp` at commit `1aa5e2c0648351c4dd0f1ac153008b5be51870e2` (MIT root, native C11). Its useful contributions are staged indexing, source/coverage reporting, document-to-code links, incremental publication and diagnostics. It vendors 165 grammars, but `THIRD_PARTY.md` and its grammar manifest show that nested licenses differ and some parsers have local patches. We should not copy its whole C application or parser bundle. Copy only small, dependency-closed MIT code if a test demonstrates value; otherwise reimplement the algorithmic idea.

**Interoperability donor:** SCIP, now maintained under `scip-code/scip` at commit `cd376cb90e66e8df84f58652b8109d779ef85199`, Apache-2.0. Use its language-neutral `.scip` schema and symbol/occurrence semantics as an optional exchange format. SpannerCG's documented SCIP integration shows a practical multi-language path to compiler-resolved references; `sourcegraph/scip-dotnet` at `70ef63e2d98d12b8ad85e265a0c68513c44f4ca1` is a Roslyn-based .NET indexer comparator. Neither indexer becomes a required runtime.

## Critical identity correction: three different CodeGraph projects

1. **`colbymchenry/codegraph`** — MIT, 80k+ stars at the GitHub metadata snapshot, TypeScript app plus a Rust Tree-sitter extraction kernel built as a Node N-API `cdylib`. It is the original CodeGraph lineage; the N-API boundary is tailored to Node, so it is not a direct .NET component without an adapter.
2. **`cloudspannerecosystem/spannercg`** — MIT, Node/TypeScript + Rust kernel, local SQLite mode and enterprise Spanner mode. Its README explicitly says it is based on and derived from Colby Mchenry's CodeGraph and preserves both copyright notices. Treat it as a continuation/specialization of the same lineage, not independent engine corroboration. Its highest-value contribution for Marfagenez is SCIP import, compiler-exact references for supported languages, and practical ambiguity/impact heuristics. It does not justify adding Node 22, Cloud Spanner or Docker/Spanner Omni to our core.
3. **`codegraph-ai/CodeGraph`** — a separate Apache-2.0 Rust workspace (version 0.21.2 at the snapshot), with 27 parser crates and a Rust MCP/LSP server. Its README describes RocksDB, HNSW/BGE embeddings and model auto-download, plus Windows x64 runtime downloads. Those features and native RocksDB footprint are not aligned with our minimal local kernel; a reproducible Windows 11/CI build was not established in this review. Keep it as a secondary comparator, not the first donor.

The `sunerpy/codegraph-rust` repository is a further Rust port of the Colby lineage, not another independent code-graph design. Do not count stars or forks from these related repositories as independent evidence of correctness.

## Component selection by responsibility

| Marfagenez responsibility | Best source / component | Decision |
|---|---|---|
| Native graph extraction, SQLite/FTS5, graph traversal and change impact | CodeGraph-Rust modular crates: `codegraph-extract`, `codegraph-store`, `codegraph-graph`, `codegraph-resolve`, `codegraph-core` | First candidate for same-task bake-off and selective source intake; security and dependency license gates first |
| Independent indexing pipeline, source coverage, doc-to-code links, incremental publication | Codebase Memory MCP: `pass_calls.c`, `pass_definitions.c`, `pipeline_incremental.c`, `scope_closure.c`, `doc_links.c`, store modules | Algorithm/reference donor; selective MIT files only when dependency-closed |
| Multi-language compiler-exact symbol mapping | SCIP schema and `.scip` index format | Adopt as optional interchange format, not a mandatory indexer |
| SCIP production for C# | `sourcegraph/scip-dotnet` / Roslyn | Use as comparator and source of mapping patterns; test direct Roslyn extraction too |
| C# syntax and semantics | Roslyn semantic model | First-party adapter over compiler API; exact symbol IDs and overload resolution |
| PowerShell syntax and semantics | PowerShell AST/token stream | First-party parser-only adapter; never execute scripts |
| Python syntax | CPython 3.14 AST | First-party parser-only worker/API; dynamic dispatch remains UNKNOWN |
| Lean | Lean language server/protocol and pinned Lean compiler | Navigation adapter only; Lean replay remains proof authority |
| Generic additional languages | Tree-sitter C runtime + individually licensed grammars | Preferred parser substrate after exact binding/ABI/grammar license review |
| Name matching and ambiguity refusal | SpannerCG `name-matcher.ts` and CodeGraph-Rust resolver | Port algorithms only with Marfagenez fixtures; no fuzzy resolution when ambiguous |
| Documentation graph | Codebase Memory document-link pipeline plus first-party Markdown/ADR parser | Implement exact heading/file links with locators; no model-generated semantic links in the initial slice |

## Detailed findings and limitations

### CodeGraph-Rust

Pinned source commit: [7d5423e](https://github.com/sunerpy/codegraph-rust/commit/7d5423efd90230eaf158fd2ef7236bf16a363009). Root `Cargo.toml` declares MIT, Rust 1.98 and 11 modular crates. The extraction crate depends on Tree-sitter and a language-specific grammar set. The store uses `rusqlite` with bundled SQLite and capability-based filesystem crates. The graph crate has callers/callees/impact/cycles and FTS5 ranking; resolver crate covers cross-file name/import/scope/framework relationships. Language documentation distinguishes syntax extraction tiers and explicitly documents unresolved/ambiguous behaviors.

Strength: closest available native graph/index engine that can be built as a local Windows executable and embedded as a vendored source component without an external server. It can be called behind the .NET kernel over a bounded local process protocol, preserving our public API and security boundary.

Reasons not to accept blindly:
- It is a fast-moving small project, not a long-established audited dependency.
- The root MIT license does not automatically settle every grammar/dependency license or copyright provenance inherited from the Colby port.
- The Windows runner is `windows-2025`, not a Windows 11 host proof.
- Project-internal links to external directories are followed during scan; hard links are treated as project files. Our own allowlist walker must enforce root containment before any parser receives bytes.
- The watcher and daemon share a same-user trust boundary; do not expose the upstream MCP endpoint directly to harnesses.
- Use only a separately ACL-protected, derived index root. The authoritative Marfagenez DB/CAS remains separate.

### Codebase Memory MCP

Pinned main snapshot: [1aa5e2c](https://github.com/DeusData/codebase-memory-mcp/commit/1aa5e2c0648351c4dd0f1ac153008b5be51870e2). Root license is MIT; `THIRD_PARTY.md` is unusually informative: it lists the Tree-sitter runtime, per-grammar sources/licences, exact local patches and re-vendor instructions. Its graph pipeline has useful distinct passes for definitions, calls, configuration, CI, tests, document links, package mapping and incremental updates.

Its security policy says indexing/query run locally and no telemetry/source upload is used, but the MCP server makes a best-effort GitHub Releases metadata request after initialize. The software also includes installation/configuration behavior and background processes. These are reasons to use source only as a reviewed library donor, not as our service boundary. The parser tree has its own licences and must never be copied under the root MIT label.

### SpannerCG and SCIP

Pinned SpannerCG commit: [e647ecc](https://github.com/cloudspannerecosystem/spannercg/commit/e647ecc3732369f3ac5bdcbfcb592a780374b997). Root license is MIT, but its README records lineage from Colby CodeGraph and dual copyright preservation. Its Node package also has a Rust kernel and local Node SQLite/FTS5 path; enterprise mode uses Cloud Spanner. Current language docs say SCIP can supply compiler-verified references for TypeScript/JavaScript, Python, Java, Kotlin, C#, Go, Rust, Ruby and C/C++; other supported languages use best-effort resolution.

SCIP moved to community-driven governance in 2026 and the canonical repository is `scip-code/scip`. It supplies a stable protobuf index schema and indexer ecosystem. Treat a SCIP file as a provenance-bearing artifact: producer, source commit, build/toolchain and indexer must be recorded. Its existence alone does not prove that a stale SCIP artifact matches the current worktree.

### Tree-sitter and native language APIs

Tree-sitter core is MIT and provides incremental parsing through an embeddable C runtime. The parser generator CLI is a build-time tool; it need not be shipped in our runtime. Grammar licenses are separate. A grammar gives syntax nodes, not type resolution or semantic correctness.

For our core languages, native APIs should outrank generic grammar heuristics: Roslyn for C#, PowerShell AST for scripts, CPython AST for Python. Lean LSP can help locate declarations and references, but a theorem's validity is established only by the pinned Lean compiler/kernel replay. This keeps high-confidence semantics where they matter and reserves Tree-sitter for breadth.

## Exact intake policy

No source code was copied in this audit. Before an import:
1. Pin exact upstream commit and file path; calculate source SHA-256.
2. Check file-level SPDX/copyright, generated-code provenance and all transitive compile/runtime dependencies.
3. Copy complete applicable LICENSE/NOTICE files; create `third_party/<id>/UPSTREAM.md` with source paths, hashes, modifications and build recipe.
4. Keep imported source under its donor directory; never flatten into first-party files.
5. Run a Windows-native build and the relevant frozen fixtures, including parser-crash, path-escape and ambiguous-resolution cases.
6. If provenance is unclear or a useful algorithm is small, clean-room reimplement from published behavior rather than copy source.

Default core excludes GPL/AGPL, PolyForm Noncommercial and unknown-license material. Serena application code is not vendored; GitNexus is not copied due PolyForm Noncommercial. No broad installer is executed, no Defender setting is changed, and no Docker/WSL/Linux runtime is added.

## OWN-0 result and next implementation step

- **OWN-0 desk inventory:** PASS — major donor lineages, top-level licenses, versions/commits, candidate component roles and known Windows/security constraints are recorded.
- **OWN-0 file-level intake:** UNKNOWN — no file copied; per-file/grammar and transitive dependencies must be reviewed for the specific chosen module.
- **OWN-1:** implement the first-party snapshot/file inventory and CLI contract in C#/.NET 10. In parallel, build the selected CodeGraph-Rust crates in a disposable Windows workspace and compare their output with a source-only baseline. The Rust component is promoted only if it wins measured accuracy/cost and passes the Marfagenez path boundary; otherwise reuse only algorithms and write the necessary engine code in C#.
- Scientific P1 / C-057 and mathematical reconstruction remain unblocked by this infrastructure work.
