# Code-intelligence provider audit — 2026-12-23

**Purpose:** find an open-source repository intelligence component that fits Marfagenez's Windows 11 x64, native-harness, local-data architecture.

## Executive result

**Codebase Memory MCP is the leading PoC candidate, not an adopted dependency.** It is materially closer to our needs than SpannerCG: it combines a local code/document/infrastructure graph, native Windows x64 release artifacts, an MCP interface, source locators and graph-impact tools. It has a permissive MIT license and a highly active repository (about 50k stars at the 2026-12-23 metadata snapshot; latest reviewed commit 2026-12-22; stable release v0.13.0 published 2026-12-09).

Its declared 165-language parser coverage must not be confused with verified semantic quality. The README's language benchmark dates to 2026-03-01 and explicitly identifies Lean 4 and PowerShell as supported but not benchmarked. Hybrid LSP semantic type resolution is documented for a narrower set of languages and does not include Lean/PowerShell. This is why Serena is a useful complementary LSP candidate, not a substitute or mandatory layer.

No tool was installed or run on the user's actual Windows 11 host during this audit. Actual Windows host support, Defender result, ACL behavior, egress and index quality on our source mix remain UNKNOWN.

## Exact v0.13.0 release and broker-surface audit (2026-12-23)

- Stable tag: v0.13.0, published 2026-12-09; tagged source commit: 297cc707df4ec53f54e3abfe4e73713f545602a4.
- Windows x64 ZIP: codebase-memory-mcp-windows-amd64.zip, 50,189,003 bytes, GitHub Release asset digest sha256:8b73424bf60e94f74ab8a87476d69f999c6285400ef9e3e42cf391e7ad5f5f1e.
- Signature-bundle asset digest: sha256:a96c0b7f415ce88f1c8709c2c6458d3c2c388028f8936c74719356f2c6474978; checksums asset digest: sha256:c387432b405110d14bfe233f58e39f6a0780924e41ad9c3c072d479ed4c7a15b; SBOM asset digest: sha256:c85f27df6618f7c6912c47c72658bf7f6bdbd07fa723b8bac4dd0ad42b4e7e4a. These are upstream release metadata values; local cryptographic verification is pending.
- Tool names and JSON input schemas were inspected in the tagged src/mcp/mcp.c (lines 560–910); annotations in lines 915–945.
- Correction to the initial generic contract: list_projects does not accept a project filter. It can enumerate every project in the configured provider cache, so it is explicitly denied to harnesses. The upstream scout preset includes it, therefore cannot be used as the Marfagenez security boundary.
- Exact broker allowlist: search_graph, trace_path, get_file_outline, get_code_snippet, get_architecture, index_status, check_index_coverage. The Marfagenez broker injects the fixed assigned project into each call and validates returned paths against the assigned workspace.
- Explicit denials: list_projects, index_repository, delete_project, manage_adr, ingest_traces, query_graph, compare_graphs, get_graph_schema, search_code, detect_changes, and every unknown tool.
- CBM_ALLOWED_ROOT limits paths accepted by the indexing tool only; it is not filesystem isolation. Separate read-only workspace ACLs, dedicated provider-cache write scope and a verified Windows process boundary remain mandatory.
- Before server startup in the disposable provider cache, kernel configuration must set auto_index=false, auto_watch=false, watcher_enabled=false; indexing remains a kernel-authorized operation only.

Pinned profile: providers/codebase-memory-mcp.v0.13.0.profile.json (candidate disabled by default).

## Candidate comparison

| Project | License | Relevant strengths | Material limitations | Decision |
|---|---|---|---|---|
| Codebase Memory MCP | MIT | Local SQLite-backed graph, native C executable, MCP/CLI, 165 parser grammars, selected Hybrid LSP resolvers, docs/PDF/ADR/infrastructure links, source coverage and index-status tools, Windows x64 release | Lean/PowerShell not language-benchmarked; not all 165 languages have semantic resolution; solo/volunteer maintainer disclosure; README warns Defender may flag an artifact; updater makes a best-effort GitHub Releases metadata request | First isolated PoC |
| Serena | GPL-3.0-or-later application; SolidLSP component MIT | LSP-based symbol/reference/definition/hierarchy/diagnostics and symbolic editing; advertised language-server support includes Lean 4 and PowerShell | Not a persistent cross-repository architectural graph; app v2 GPL terms matter for distribution/derivatives; edits/shell utilities must not be exposed to untrusted agents | Optional read-only LSP companion |
| GitNexus | PolyForm Noncommercial 1.0 | Local knowledge graph, call flows, impact, trace, Git diff impact, MCP and visual explorer | Noncommercial license incompatible with a default commercial-compatible Marfagenez dependency; Node/LadybugDB stack and host requirements add complexity | Exclude from default candidate set |
| SpannerCG | MIT | Local SQLite mode, MCP, code-symbol/call/dependency graph; broad language parser | Windows CI/host acceptance not established in prior audit; Lean absent from its listed language support; shared graph path needs cloud Spanner or Docker/Spanner Omni | Reserve |
| CodeGraph | Apache-2.0 | 42 MCP tools, tree-sitter graph, impact/context/search, optional static embeddings | Smaller/newer project; native Windows runtime and actual quality on our stack not yet demonstrated | Watchlist |

## Codebase Memory MCP findings

### Fit

- Local processing: indexing, graph queries and MCP handling are described as local; source and graph are not uploaded and telemetry is not collected according to the security policy.
- Storage: SQLite-backed local graph; derived index can be rebuilt and must remain outside the repository and authoritative Marfagenez SQLite/CAS.
- Graph content: symbols, calls, imports, type relationships, HTTP routes, supported configuration and infrastructure, Markdown/reStructuredText/AsciiDoc sections, text-layer PDF pages, ADR metadata and selected documentation-to-code references.
- MCP capabilities include indexing/status/coverage, structural/BM25/semantic graph search, call/data-flow/cross-service/topology/deploy traces, code snippets/outlines, architecture queries and change analysis. Exact tool names/schemas must be pinned and checked on the actual release.
- It provides explicit coverage/index freshness operations. A clean coverage result means only "no recorded gap"; it is not proof that the graph is complete.
- The provider publishes a Windows x64 ZIP and MCPB; the repository has windows-latest and Windows-11-ARM release build jobs and Windows test/guard jobs. The x64 build job uses MSYS2/CLANG64 for the upstream C build and Windows-specific packaging. Our active project remains Windows-only and will consume/run only a native binary; no upstream shell is imported into our runtime.

### Language and accuracy boundary

- README reports 165 vendored parser grammars.
- The README's language benchmark was run on 2026-03-01; it reports Excellent/Good/Functional tiers and says the table is not a percentage of files parsed.
- Lean 4 and PowerShell appear in "also supported, not yet benchmarked".
- The documented Hybrid LSP resolver set includes Python, TypeScript/JavaScript, PHP, C#, Go, C/C++, Java, Kotlin, Rust, Ruby and Perl; Lean and PowerShell are not in that semantic resolver list.
- Therefore: use CBM for repository-level graph discovery only after measured accuracy; do not assume semantic correctness for Lean or PowerShell. Use Serena/native LSP to navigate those languages, then verify exact source.

### Security and operational caveats

- The SECURITY policy says source/index/query data remains local and no telemetry is collected. It also documents a best-effort external update check to GitHub Releases metadata after MCP initialization. This is a real egress edge and must be blocked or explicitly allowed/measured by our Windows network policy; blocked operation must be tested for graceful degradation.
- The project warns that Microsoft Defender may flag the release binary with Trojan:Script/Wacatac.B!ml; maintainer explanation and VirusTotal evidence are not permission to disable Defender. Record the exact host result. No broad Defender exclusions.
- The maintainer describes the project as solo/volunteer maintained and vulnerability response as best-effort. Treat signed builds, SLSA provenance, checksums, published scan evidence and source audit as supply-chain signals, not a security guarantee.
- The install command can configure many coding-agent clients, write instructions/skills/profiles/hooks and modify their configuration. Do not run this installer in our PoC; manually register a pinned binary after review.
- Do not expose all native MCP tools to harnesses. The exact v0.13.0 allowlist and explicit denials (including unscoped list_projects) are recorded above and in the pinned profile. Indexing/update/deletion/ADR mutation/trace ingestion/raw query-language access stay unavailable to agents.
- The current README reports a native test suite and the test workflow contains Windows lanes/guards, but upstream CI uses MSYS2 for some native Windows test/build steps. That does not violate our runtime policy if we consume the finished Windows executable; it does mean we must validate behavior on real Windows 11 separately.

## Planned integration (not yet implemented)

1. Define a provider-neutral contract. Do not standardize a database schema or copy every provider-specific edge into kernel tables.
2. Run Codebase Memory MCP as a separate process with a separately ACL-protected, rebuildable index root on local NTFS.
3. Expose only reviewed read-only queries through a Marfagenez broker. The broker pins one repository and verifies returned paths/locators against the indexed workspace.
4. Pin every result to repository identity, source commit/dirty-tree manifest, provider version/hash, index generation, language/parser coverage and freshness state.
5. Treat no edge / no result / unindexed source / ambiguous dispatch as UNKNOWN, not a negative fact.
6. Validate consequential results against actual files and tests. Lean theorem acceptance remains a pinned Lean replay and explicit assumptions/non-vacuity review.
7. Keep provider disabled by default; failure must degrade gracefully to native source search.
8. Add it to P-harness evaluation only for tasks where code intelligence has a plausible active channel of benefit: repository reconstruction, dependency mapping, change-impact analysis, docs-to-code navigation and test selection.

## Proposed bake-off

Use frozen, reviewed ground truth rather than upstream marketing numbers. Compare:
- Windows-native source search + exact reads (baseline);
- Codebase Memory MCP;
- Serena LSP on supported languages/queries;
- SpannerCG only if Windows/local-mode setup passes a low-cost preliminary check.

Fixtures cover C#, Python, PowerShell, Lean 4 and Markdown/docs↔code, with direct and indirect calls, imports, overloads, generics, inheritance, aliases/re-exports, dynamic/unresolved calls, false positives in comments/strings, renamed/deleted files, stale index, missing language support and deliberately ambiguous cases.

Measure symbol/reference precision/recall; call/import edge accuracy; critical-impact recall and false-negative cost; trace/path accuracy; source locator correctness; coverage/freshness; refresh time; p50/p95 query time; CPU/RAM/disk; token/tool-call cost; task rework and end-to-end correctness; egress and denied-path behavior.

Do not average away critical missed dependencies or security failures. Do not use the sealed holdout to build or refresh provider indexes.

## Sources reviewed

- https://github.com/DeusData/codebase-memory-mcp
- https://github.com/DeusData/codebase-memory-mcp/releases
- https://github.com/DeusData/codebase-memory-mcp/blob/main/SECURITY.md
- https://github.com/DeusData/codebase-memory-mcp/blob/main/.github/workflows/_build.yml
- https://github.com/DeusData/codebase-memory-mcp/blob/main/.github/workflows/_test.yml
- Pinned v0.13.0 tool schema: https://github.com/DeusData/codebase-memory-mcp/blob/297cc707df4ec53f54e3abfe4e73713f545602a4/src/mcp/mcp.c#L560-L910
- Pinned v0.13.0 tool annotations and upstream scout-profile behavior: https://github.com/DeusData/codebase-memory-mcp/blob/297cc707df4ec53f54e3abfe4e73713f545602a4/src/mcp/mcp.c#L915-L1040
- https://github.com/oraios/serena
- https://github.com/oraios/serena/blob/main/LICENSE
- https://github.com/abhigyanpatwari/GitNexus/blob/main/LICENSE
- https://github.com/cloudspannerecosystem/spannercg
- https://github.com/codegraph-ai/CodeGraph

