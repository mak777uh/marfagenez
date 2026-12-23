---
id: CODE-INTELLIGENCE-CONTRACT-v1
status: historical external-provider candidate contract / superseded by spec/OWNED-CODE-INTELLIGENCE.md and ADR-0004
platform: Windows 11 x64 native only
---

# Code Intelligence Provider Contract v1

> **Historical scope:** this file records the earlier external-provider broker contract for disposable Codebase Memory MCP/Serena comparisons. ADR-0004 and `spec/OWNED-CODE-INTELLIGENCE.md` define the current target: the first-party Marfagenez engine. Do not implement the external-provider adapter as the default code-intelligence architecture.

## 1. Purpose and non-goals

A Code Intelligence Provider supplies optional, source-grounded navigation over a repository: symbols, declarations, references, calls, imports, dependency paths, architecture summaries, documentation links and change-impact candidates.

It is **not**:
- the Marfagenez scientific knowledge graph;
- the source of truth for claims, formulas, assumptions, proofs, experiments or outcomes;
- a compiler, Lean kernel, test runner or proof checker;
- a task/harness runtime or a replacement for native harness tools;
- a required dependency for kernel startup, scientific work or source-only recovery.

Provider outputs are retrieval hints and derived graph assertions. They are untrusted until checked against exact source and the relevant deterministic validator.

## 2. Candidate portfolio and status

| Component | Planned role | Status / constraint |
|---|---|---|
| Codebase Memory MCP | First repository-level graph/impact/docs↔code PoC | Preferred candidate, **not adopted** until CI1–CI3 gates pass. MIT, native Windows x64 release, local SQLite-backed graph, MCP and CLI. |
| Serena | Optional language-server semantic navigation | Companion/fallback, not a graph database. Serena application v2 is GPL-3.0-or-later; inspect component license before reuse/distribution. Read-only profile only. |
| SpannerCG | Reserve for a later code-heavy workspace | Prior audit found a local SQLite MCP mode, but no confirmed Windows CI/support and narrower graph/language fit for this project. |
| CodeGraph | Watchlist | Apache-2.0; Windows host/runtime evidence and benchmark fit are not yet sufficient for adoption. |
| GitNexus | Excluded from the default candidate set | PolyForm Noncommercial 1.0; not suitable as a default dependency for a project that may have commercial use. |

Popularity, stars, release cadence and vendor benchmarks are discovery signals, not acceptance criteria.

## 3. Ownership and process boundary

Marfagenez owns:
- provider registry/profile and exact binary/version/license pins;
- source scope and access grant;
- indexing job authorization and budget;
- broker allowlist and result validation;
- index snapshot metadata, freshness/coverage status and provenance records;
- the decision to retain, disable, rebuild or remove the provider.

The provider owns only its derived index/cache and native process state. Its index is disposable and rebuildable. It MUST NOT write to:
- Marfagenez authoritative SQLite or CAS;
- marfagenez1/**;
- Git metadata/credentials or working-tree source;
- evaluator, sealed-holdout or secret roots;
- another repository not explicitly allowlisted.

Use a separate provider data root on local NTFS, outside the repo and outside the authoritative data root. A provider may read only the exact allowlisted source workspace. Its write ACL is restricted to its own derived index directory. Never point it directly at the immutable archive; if archived material is required for analysis, create an explicitly approved disposable copy outside marfagenez1/ and index that copy only.

## 4. Provider MCP exposure

Harnesses MUST NOT receive a raw provider MCP endpoint with the full native tool set.

A Marfagenez broker exposes a task-scoped read-only subset after inspecting the exact pinned provider version and tool schemas. Initial Codebase Memory MCP profile is pinned to v0.13.0, source commit 297cc707df4ec53f54e3abfe4e73713f545602a4. Its exact artifact/build and tool notes live in providers/codebase-memory-mcp.v0.13.0.profile.json. This is a candidate pin, not evidence that the binary has been installed or verified on the target host.

The initial Marfagenez broker allowlist is exactly:
- search_graph;
- trace_path;
- get_file_outline;
- get_code_snippet;
- get_architecture;
- index_status;
- check_index_coverage.

All listed operations that take a project identifier have the broker inject the one assigned project name. The harness must not choose, override or enumerate projects. The broker validates every returned path/locator against the assigned workspace. It clamps page/output/depth limits and rejects unknown arguments/tools. The exact v0.13.0 JSON schemas are pinned to the tagged source; changes to provider versions require a new profile and schema review.

Important v0.13.0 exception: list_projects has no project-scope argument and can enumerate every project in the provider cache. Although upstream marks it read-only and its built-in scout tool profile includes it, it is explicitly DENIED by Marfagenez. Upstream scout is a convenience profile, not a security boundary.

The following v0.13.0 tools are explicitly denied to harnesses (as are all tools not on the allowlist):
- list_projects (unscoped project enumeration);
- index_repository (kernel-authorized indexing only);
- delete_project;
- manage_adr;
- ingest_traces;
- query_graph (raw Cypher-like query interface);
- compare_graphs;
- get_graph_schema;
- search_code;
- detect_changes.

Provider admin/mutation operations (including indexing, deletion, ADR writes, trace ingestion, update/config/install) are kernel-only or unavailable to the broker. Unknown tools fail closed. No direct provider-to-provider trust.

Serena uses the same principle: expose read-only symbol overview, definition, reference, hierarchy and diagnostics operations only where their exact LSP semantics are understood. Do not expose symbol/file edits, shell execution or unrestricted filesystem tools through the provider broker.

## 5. Source and index provenance

Each query and returned result must be attributable to:
- provider name, exact version/build, executable SHA-256 and license;
- repository identity and canonical root;
- source commit SHA;
- dirty/untracked source manifest digest when the workspace is not clean;
- index generation/build digest and last successful refresh;
- parser/semantic coverage and excluded/skipped path manifest;
- query/tool name, normalized query digest and request timestamp;
- exact source locator(s): repository-relative path, symbol identity, line/range or byte range where available;
- relationship kind, resolution method, confidence/ambiguity and evidence status;
- index freshness state and any coverage gap.

A clean coverage report means only that the provider recorded no gap. It is not proof of completeness. A missing edge, unresolved dynamic call, ambiguous symbol or unindexed file must be reported as UNKNOWN/ambiguous, never as proof that no dependency or behavior exists.

When the worktree is dirty, the broker must not label a result as belonging to HEAD unless the indexed file set is byte-identical to that commit. Bind the index to a dirty-tree manifest or rebuild before relying on it.

## 6. Verification policy

For every consequential use:
1. open the exact source locator returned by the provider;
2. verify symbol, edge and relevant code in canonical source;
3. check provider coverage/freshness for every path used;
4. run the relevant compiler, tests or static checker;
5. for Lean, replay with the pinned Lean/mathlib toolchain (e.g. lake env lean or project test command).

Provider results may guide where to look, but cannot establish compilation success, proof validity, non-vacuity, empirical adequacy or causal role. A successful graph query is not a scientific outcome.

Negative claims ("no callers", "no dependency", "no reference", "nothing uses this") require an explicit coverage audit plus source/compiler-level confirmation; otherwise report UNKNOWN.

## 7. Windows-native operation and supply-chain gates

Before a provider is enabled on the target machine:
- exact Windows x64 release or audited source build is pinned;
- SHA-256, release signature/bundle, build provenance, SBOM/notices and license are captured where available;
- the candidate v0.13.0 Windows x64 ZIP is pinned by its GitHub Release SHA-256 digest in the provider profile; the bundle, checksum asset and SBOM digests are recorded there. Marfagenez has not yet verified the signature bundle or executed the binary; those remain CI1 tasks;
- Defender outcome is recorded on the exact artifact; do not disable Defender, add broad exclusions or treat a detection as harmless based only on maintainer explanation;
- install scripts and auto-configuration are not run by default; manually register an exact executable and minimal config after review;
- process starts via .NET ProcessStartInfo with explicit arguments, restricted environment and working directory;
- provider process runs in its own Job Object/process profile and least-privilege identity where available;
- source read scope, derived-index write scope, child processes and symlink/reparse-point behavior are tested;
- outbound network is denied by default. Any update check or other runtime egress is recorded; blocking it must fail closed or degrade gracefully without sending repository data;
- provider works with WSL, Docker, Linux runtime and POSIX shell unavailable; our active CI remains Windows-only;
- clean shutdown, crash/restart, file locks, incremental update and index rebuild are tested on actual Windows 11 x64.

The upstream Codebase Memory MCP documentation describes local indexing/querying with no repository upload or telemetry, but also documents a best-effort GitHub Releases update check after MCP initialization. Treat that as a real network edge and verify actual behavior; do not infer zero egress.

## 8. Evaluation gates (CI0–CI3)

- **CI0 — desk inventory:** source, license, release/build provenance, Windows artifact, exact versioned tool schemas and broker allowlist, language coverage tiers, known limitations and runtime network behavior. CI0 has been completed as a desk audit only; the v0.13.0 tool-scope audit specifically excludes the unscoped list_projects tool.
- **CI1 — isolated Windows PoC:** no installer auto-configuration; disposable workspace; separate index root; Defender, process, ACL, symlink, egress, incremental update and restart checks. No access to archive or authoritative stores.
- **CI2 — same-task accuracy/cost benchmark:** compare provider with filesystem search + exact reads and language-native LSP/Lean commands on frozen C#, Python, PowerShell and Lean 4 fixtures. Ground truth is reviewed before runs. Include positive, negative, ambiguous, stale and deliberately unresolved cases.
- **CI3 — brokered opt-in profile:** only after CI1/CI2 pass, add an optional provider profile and read-only broker integration. Default-off; failure/staleness transparently falls back to source-only operation.

Required metrics:
- symbol definition/reference precision and recall;
- call/import edge precision and recall, including ambiguous/dynamic-call abstention;
- change-impact precision and recall (missed critical dependencies are separately reported);
- documentation-to-code locator precision;
- exact source locator fidelity;
- coverage/freshness and post-edit refresh correctness;
- p50/p95 query latency and initial/incremental index time;
- peak CPU/RAM, disk growth, cleanup and crash recovery;
- agent tool calls/tokens, rework and end-to-end task correctness;
- egress, ACL and unauthorized tool/path denials.

No single aggregate score may hide critical missed dependencies, stale-index errors or security violations.

## 9. Promotion and removal

Provider promotion requires:
- CI0–CI2 evidence;
- Windows 11 host acceptance (not just GitHub Actions);
- no broad Defender exception or unsupported platform dependency;
- exact source/index provenance;
- read-only broker negative tests;
- measured improvement over source-only baseline on a relevant task family;
- no critical false-negative impact result within the tested scope;
- acceptable full cost and no regression to the main scientific path.

Keep provider activation optional and reversible. Rebuild indexes when source/provider/parser version changes; stale indexes return UNKNOWN and are not queried for negative claims. Disable/remove the provider if it leaks outside scope, requires unsafe exclusions, corrupts/replaces authoritative data, loses provenance, or does not beat the baseline after fair evaluation.

## 10. Primary upstream references

- Codebase Memory MCP: https://github.com/DeusData/codebase-memory-mcp
- Windows release and install instructions: https://github.com/DeusData/codebase-memory-mcp/releases
- Codebase Memory MCP security policy: https://github.com/DeusData/codebase-memory-mcp/blob/main/SECURITY.md
- Codebase Memory MCP language coverage / Hybrid LSP: https://github.com/DeusData/codebase-memory-mcp#language-support
- Serena: https://github.com/oraios/serena
- Serena licensing: https://github.com/oraios/serena/blob/main/LICENSE
- GitNexus: https://github.com/abhigyanpatwari/GitNexus
- GitNexus license: https://github.com/abhigyanpatwari/GitNexus/blob/main/LICENSE
- SpannerCG: https://github.com/cloudspannerecosystem/spannercg
- CodeGraph: https://github.com/codegraph-ai/CodeGraph


> Historical note (2026-12-23): this document describes the earlier external-provider design for isolated benchmark use only. The target architecture is now the Marfagenez-owned engine in `spec/OWNED-CODE-INTELLIGENCE.md`; external binaries are disposable comparators, not required runtime components. The old CBM v0.13.0 allowlist remains a benchmark profile, not the live harness API.
