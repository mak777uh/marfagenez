# ADR-0003 — Optional external code-intelligence providers

**Status:** superseded for target architecture by ADR-0004; retained as historical provider audit/evaluation policy  
**Date:** 2026-12-23  
**Related:** spec/CODE-INTELLIGENCE-CONTRACT.md, ADR-0002, spec/HARNESS-CONTRACT.md

## Context

Native harnesses are good at operating on source trees, but repeated symbol/call/dependency exploration through raw file search is costly and may miss structural relationships. A local code graph and language-server interface can improve repository understanding, change-impact analysis and documentation-to-code navigation.

This is a distinct concern from the Marfagenez scientific graph. A graph of functions/imports/doc sections does not encode the epistemic semantics of claims, assumptions, units, formulas, proofs, counterexamples, protocols, empirical results or causal mechanisms.

Current leading candidates:
- Codebase Memory MCP: MIT, native Windows x64 release, local SQLite-backed graph, MCP/CLI, broad Tree-sitter parsing and a partial Hybrid LSP layer. Latest reviewed stable release v0.13.0 (2026-12-09), pinned source commit 297cc707df4ec53f54e3abfe4e73713f545602a4. The Windows x64 ZIP is pinned by release SHA-256 in providers/codebase-memory-mcp.v0.13.0.profile.json; bundle/checksum/SBOM digests are recorded there but have not yet been locally verified. Its own README reports unbenchmarked support for Lean 4 and PowerShell, while its language benchmark tiers are older and do not establish accuracy on our source mix. Windows host verification is still pending.
- Serena: strong LSP-oriented semantic retrieval and editing toolkit; application v2 is GPL-3.0-or-later, although SolidLSP component is MIT. Its advertised LSP language support includes Lean 4 and PowerShell. Use only a reviewed read-only profile; its support does not replace pinned compiler/Lean checks.
- SpannerCG: reserve only; its local SQLite MCP mode is attractive, but Windows-native CI/support and language fit were not established in the prior audit.
- GitNexus: exclude from default candidate set due PolyForm Noncommercial 1.0 license, despite strong graph capabilities and adoption.
- CodeGraph: watchlist; Apache-2.0 but much smaller and Windows host/runtime acceptance not established.

## Decision

1. Define a provider-neutral CodeIntelligenceProvider boundary and an exact version-bound profile, without introducing a graph database or vector database into the kernel.
2. Run Codebase Memory MCP as the first isolated Windows PoC candidate.
3. Keep Serena as an optional LSP companion, especially for Lean 4 and PowerShell symbol/reference/definition navigation where the code graph's quality is unproven.
4. Keep both disabled by default until the Windows host, security, accuracy and cost gates pass.
5. Expose an exact v0.13.0 read-only tool subset through a Marfagenez broker: search_graph, trace_path, get_file_outline, get_code_snippet, get_architecture, index_status, check_index_coverage. The broker injects the assigned project and validates paths. Explicitly deny list_projects: it has no project filter and can enumerate all projects in one provider cache. Upstream scout still exposes it and is not a security boundary. Provider indexing/admin/mutation, raw query-language and all unknown tools remain unavailable to harnesses.
6. Treat each provider index as disposable derived cache tied to an exact source snapshot, provider build and index generation. The scientific graph and authoritative SQLite/CAS remain owned by Marfagenez.
7. Do not make CBM/Serena installation or availability a prerequisite for P0–P7 scientific work. Source-only search and deterministic compiler/Lean paths must remain functional.

## Consequences

- Add spec/CODE-INTELLIGENCE-CONTRACT.md and an auditable provider evaluation.
- Add CI0–CI3 in P1/P1.5/P2/P3; CI3 is opt-in and only follows successful host and benchmark gates.
- Record provider version/license/hash, source revision, index generation, language coverage, exclusions, freshness, query evidence and cost.
- Treat missing, ambiguous or stale edges as UNKNOWN. Never infer absence from incomplete graph coverage.
- Never index or modify marfagenez1/ directly. Use an approved disposable copy when historical source inspection is necessary.
- Do not run broad installers or let a provider rewrite agent configuration, skills, hooks or repository instructions.
- Provider source/index data and MCP output are untrusted; broker checks all paths, query tools and response locators.
- Pin exact provider release, artifact digests, source commit, tool schemas and allowed/denied tools in providers/codebase-memory-mcp.v0.13.0.profile.json.
- Provider cache settings must disable auto_index, auto_watch and watcher_enabled before MCP startup. The kernel alone indexes the assigned disposable workspace and provider cache. CBM_ALLOWED_ROOT constrains index targets but is not an OS filesystem sandbox.
- Do not disable Defender or use wide exclusions to force a binary to run. A blocked or suspicious artifact is a failed/unknown PoC unless independently resolved.

## Revisit criteria

Revisit only if another provider materially outperforms CBM on the frozen benchmark, provides better Windows security/provenance, or if CBM's license/platform/accuracy/cost ceases to fit. A higher star count alone is not a reason to switch.
