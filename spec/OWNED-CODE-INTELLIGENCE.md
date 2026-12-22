# Owned Code Intelligence Engine — implementation specification

**Status:** accepted direction / OWN-0 desk audit completed / file-level intake pending  
**Target:** Windows 11 x64, C#/.NET 10, local NTFS  
**Primary ADR:** `ADR/0004-owned-code-intelligence.md`

## 1. Product boundary

Build one Marfagenez-owned engine that answers source-grounded questions for native harnesses and the operator. It is not an agent, does not own model turns or private agent memory, and does not replace compiler, tests or Lean.

The engine owns repository/source snapshot identity, file inventory, parser coverage, normalized symbols and typed edges, rebuildable SQLite code index, exact source locators, deterministic search/trace/impact queries, PowerShell CLI, brokered MCP surface, and donor source/license manifest.

It does not own scientific claims/formulas/proofs/results, authoritative research DB/CAS, harness sessions, Git credentials or unrestricted shell execution.

## 2. Component reuse and licensing

A donor repository is not a component. Every reuse request names exact repository, commit, file, source SHA-256, SPDX license, copyright holder, notice obligations, modifications, transitive dependencies and the benchmark it is expected to improve. The current component source ledger records reviewed pins and explicitly has an empty imports array.

Default-core intake: MIT, Apache-2.0 and BSD-family components after notice/dependency review; public-domain/CC0 with provenance. GPL/AGPL, PolyForm Noncommercial, source-available custom terms and unknown-license material are excluded from the default distributed core. Do not infer file license from repository badge if grammar/generated files have separate licenses.

Candidate roles (exact source commits and current dispositions are pinned in `third_party/COMPONENT-LEDGER.json` and explained in `audits/2026-12-23-code-intelligence-donor-audit.md`):

- **First engine donor to benchmark — CodeGraph-Rust** (`sunerpy/codegraph-rust`, MIT, workspace v0.58.0, commit `7d5423efd90230eaf158fd2ef7236bf16a363009`). Review its `codegraph-core`, `codegraph-extract`, `codegraph-store`, `codegraph-graph` and `codegraph-resolve` crates. It already combines Tree-sitter 0.27, SQLite/FTS5, typed graph traversal and cross-file resolution in a native Windows build. It is a Rust port of Colby's CodeGraph lineage, not independent evidence. No source intake before Cargo dependency/grammar license review and a Marfagenez path-boundary patch.
- **Independent feature donor — Codebase Memory MCP** (`DeusData/codebase-memory-mcp`, MIT root, commit `1aa5e2c0648351c4dd0f1ac153008b5be51870e2`). Inspect staged extraction passes, coverage/freshness, doc-to-code links and incremental publication. Nested Tree-sitter runtime/grammars have distinct licenses and local patches documented upstream; never copy them under the root MIT license alone.
- **SCIP and graph-resolution reference — SpannerCG** (`cloudspannerecosystem/spannercg`, MIT, commit `e647ecc3732369f3ac5bdcbfcb592a780374b997`). Its README explicitly states that it derives from `colbymchenry/codegraph`; treat it as the same lineage. Inspect SCIP ingestion, name-matcher/ambiguity refusal and traversal, not Node/Cloud Spanner as runtime dependencies.
- **Lineage reference — `colbymchenry/codegraph`** (MIT, commit `6b9839fe13e62d8ea2836f49dbd043b0ef05b398`): TypeScript application plus a Rust N-API extraction kernel. Its N-API boundary is Node-specific, so do not adopt the whole app or count it as a separate graph-engine family.
- **Separate Rust watchlist — `codegraph-ai/CodeGraph`** (Apache-2.0, commit `ae4b2e54fc8ce1c074523943fc750b20f68bf8aa`): a distinct 27-parser Rust workspace, but its documented RocksDB/HNSW/BGE model auto-download and unverified Windows build path make it a secondary comparator, not the initial engine.
- **Tree-sitter core** (`tree-sitter/tree-sitter`, MIT, commit `5d7262f1ac64dd61f7c3f5f4306412d5ae0fffbc`): preferred generic syntax substrate candidate. Every grammar is an independent license/provenance item.
- **SCIP protocol** (`scip-code/scip`, Apache-2.0, commit `cd376cb90e66e8df84f58652b8109d779ef85199`): optional interoperable index format, not a required external daemon. Use compiler-indexer provenance to qualify exact semantic edges.
- **Native semantic adapters:** Roslyn for C#, PowerShell AST/token stream, CPython 3.14 AST, and Lean LSP for navigation. A language server or parser never replaces compiler/Lean replay.
- **Codebase Memory MCP:** inspect graph/indexing/coverage/locator ideas and selected MIT source files. Do not copy whole app, updater, installer, MCP transport or cache schema.
- **SpannerCG:** inspect local SQLite adapter, symbol/edge modeling and MCP patterns; selectively reuse MIT files only if they outperform first-party alternatives and npm transitive licenses are acceptable. Do not inherit Node or Cloud Spanner.
- **CodeGraph:** inspect graph algorithms and MCP design; Apache-2.0 components only after Windows and dependency audit.
- **Tree-sitter:** parser engine/ABI and selected grammar repositories; grammar licenses tracked separately.
- **SCIP:** stable interchange schema for symbol occurrences/relationships where useful; no requirement to run every SCIP indexer.
- **Serena/LSP ecosystem:** use protocol semantics as reference. Do not copy Serena application GPL code into core; separately MIT-licensed components can be assessed independently.
- **Language-native APIs:** Roslyn, PowerShell AST, CPython AST and Lean server/compiler provide higher-confidence semantic slices than generic parsing when available.

Imported source goes under `third_party/<component>/` with unmodified notices, `UPSTREAM.md`, exact commit, file manifest, license and modification patch. Do not flatten donor code into first-party directories. A source-intake check rejects missing/unknown license records.

## 3. Architecture

1. **Snapshot:** canonical root, Git commit, dirty/untracked manifest, file identity, excluded paths and reparse-point policy.
2. **Parser:** Tree-sitter and language-native adapters; every file reports parser/version/status and byte/line locator map.
3. **Semantic resolver:** language-specific symbols, imports, declarations, references, calls, inheritance/type relations and unresolved/ambiguous states.
4. **Graph:** normalized nodes/edges with source evidence, resolution method and coverage.
5. **Storage:** SQLite index in dedicated local NTFS root, separate from authoritative research DB/CAS.
6. **Query:** symbol lookup, lexical/BM25 retrieval, references, callers/callees, bounded trace, change-impact candidates and documentation links.
7. **Broker:** fixed workspace binding, path validation, output limits, read-only tools, audit events and kernel-only admin capabilities.
8. **Interfaces:** operator CLI and MCP tools for approved native harnesses.

## 4. Initial data model

- `RepositorySnapshot(snapshot_id, repo_id, commit_sha, dirty_manifest_sha256, created_at, root_identity)`
- `IndexGeneration(generation_id, snapshot_id, engine_build, schema_version, parser_manifest_sha256, coverage_state, freshness_state, created_at, completed_at)`
- `FileRecord(file_id, snapshot_id, relative_path, content_sha256, size_bytes, language_id, parse_status, exclusion_reason)`
- `Symbol(symbol_id, file_id, qualified_name, kind, signature, byte_start, byte_end, line_start, line_end, language_id)`
- `Edge(edge_id, snapshot_id, source_symbol_id, target_symbol_id, edge_kind, resolution_state, resolver_id, evidence_file_id, evidence_start, evidence_end)`
- `CoverageRecord(generation_id, language_id, files_seen, files_parsed, files_skipped, symbols_extracted, unresolved_count, diagnostics_digest)`
- `DocLink(link_id, snapshot_id, doc_file_id, heading_locator, target_file_id, target_symbol_id, link_kind, resolution_state)`
- `QueryAudit(query_id, generation_id, tool_name, query_digest, result_count, duration_ms, caller_task_id, created_at)`

Prefer deterministic IDs derived from snapshot and canonical source identity. Edge confidence is categorical, not a probability unless calibrated: `exact`, `compiler_resolved`, `syntactic_candidate`, `ambiguous`, `unresolved`. Never collapse unresolved into missing.

## 5. Query envelope and uncertainty

Every result includes repository/snapshot, commit or dirty digest, engine/parser/schema build, index generation, freshness/coverage, exact relative path and line/byte locator, relationship kind and resolution state. Unsupported, stale, ambiguous or incomplete results return UNKNOWN.

A negative query is only `NO_MATCH_WITHIN_DECLARED_COVERAGE` when scope has complete, current coverage for the relevant language/query class. Otherwise it is UNKNOWN. Critical impact lists unresolved dynamic dispatch and excluded files.

## 6. Interfaces

Operator CLI:
- `code status`
- `code index --workspace <assigned-workspace>` (kernel capability only)
- `code search <query>`
- `code symbol <qualified-name>`
- `code references <qualified-name>`
- `code trace <qualified-name> --direction callers|callees`
- `code impact --changed <path>`
- `code coverage`

Harness read-only tools: `code.search`, `code.symbol`, `code.references`, `code.trace`, `code.impact`, `code.status`, `code.coverage`.

Kernel-only tools: `code.index`, `code.rebuild`, `code.gc`, schema administration. Do not expose raw SQL, arbitrary query language, arbitrary paths, filesystem writes, project enumeration or command execution. Broker injects assigned workspace and checks returned locators.

## 7. Language plan

| Language/content | First resolver | Acceptance boundary |
|---|---|---|
| C# | Roslyn semantic model | definitions/references and overload-aware calls |
| PowerShell | PowerShell AST + token stream | AST-grounded declarations/references; dynamic invocation may be UNKNOWN |
| Python | CPython AST | imports/static calls first; dynamic dispatch UNKNOWN |
| Lean 4 | Lean language server + pinned compiler | navigation hints only; Lean replay remains proof authority |
| Markdown/ADR | heading/link parser | exact heading and path locators |
| Other languages | Tree-sitter syntax adapter | syntax-only until resolver fixtures pass |

Language support is a vector of parser, symbol, reference, call and type-resolution coverage, not one boolean.

## 8. Reliability and security

Source workspace is read-only; index root is separately writable and outside repo/archive/authoritative DB-CAS/evaluator/holdout. Canonicalize paths and reject NTFS reparse-point escapes, ADS, device paths, UNC/network/sync roots and traversal. Bind content hashes to snapshot. Build into staging and publish a complete generation atomically; crash leaves prior generation usable. Watcher notifications are hints; reconcile with manifest and periodic rescan. Same snapshot/build/config should produce equivalent graph digest. Queries are bounded by count, depth, time, output bytes and task budget. Source comments/provider output are untrusted data and never executed.

## 9. Gates

- **OWN-0 desk audit:** pinned donor/component inventory, lineage, repository-level license evidence, version/commit and known platform/security limitations. This desk phase is recorded; it does not authorize copying.
- **OWN-0 intake:** per-file SPDX/copyright, generated grammar provenance, dependency license closure, retained notices, source SHA-256 and exact modification record. This sub-gate remains UNKNOWN until a concrete module is selected; no source copy before it.
- **OWN-1:** C# solution, CLI, snapshot manifest, SQLite schema, status/coverage.
- **OWN-2:** small parser slice and exact locators.
- **OWN-3:** graph edges/queries with explicit UNKNOWN.
- **OWN-4:** brokered MCP + main-harness registration; negative authorization tests.
- **OWN-5:** same-task benchmark vs source search and donor comparators; Windows security/recovery.
- **OWN-6:** measured language expansion and promotion.

## 10. First vertical slice

1. Select the CodeGraph-Rust engine slice for a fair comparison with a minimal first-party .NET slice; complete per-file and Cargo/grammar dependency license closure before importing either.
2. Create `src/Marfagenez.CodeIntelligence/` and `tests/Marfagenez.CodeIntelligence.Tests/` with .NET 10 pins.
3. Implement immutable snapshot manifest and path policy.
4. Implement SQLite schema/migrations and deterministic index generation.
5. Implement one parser adapter and exact source locators.
6. Implement search/status/coverage CLI commands.
7. Add one semantic resolver only after parser fixtures pass.
8. Add brokered MCP tools and main-harness registration.
9. Add incremental update, impact, docs links and more languages only when each has tests.
10. Vendor donor components only when they demonstrate a measured advantage.

The first slice must answer: "Which files and declarations are in this exact workspace snapshot, where are they, and what coverage is known?" It must not pretend to have a complete call graph before resolver coverage exists.


## 11. Current donor-audit status

The desk audit and source pins are in `audits/2026-12-23-code-intelligence-donor-audit.md`; machine-readable ledger: `third_party/COMPONENT-LEDGER.json`. The open import ledger is intentionally empty. `pwsh ./run.ps1 verify` validates the donor ledger. OWN-0 is PASS at the desk-inventory level and UNKNOWN at file-level intake. The CodeGraph-Rust candidate has a known link-following behavior that must be closed by the Marfagenez snapshot walker before it is used on untrusted workspaces.
