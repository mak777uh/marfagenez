# External audit package template

This file is the reusable outline for the document **Main must prepare whenever
the owner requests an external audit**. The owner is not expected to explain
the code, mathematics, or history manually; Main writes a self-contained brief
with links and pinned hashes. External auditors should be able to understand
the project and find every claim without prior chat context.

Use the actual snapshot commit in all links; never link only to `master` when a
specific audited revision matters.

## 1. Package header

- Date, repository URL, branch, pinned commit SHA and short title.
- Exact commands that produced the claimed test/eval results; clearly separate
  local Windows results from GitHub Actions results.
- Explicit method statement: what was executed and what was only inspected
  statically. State whether Lean, live providers, or production DB were used.
- One-paragraph owner request: what questions the audit should answer.

## 2. Project in plain language

- What Marfagenez is: external coordination, durable memory, provenance and
  verification layer for native harness agents (currently DeepSeek Harness);
  it is not an inner agent runtime.
- The scientific goal in one paragraph: what research/theory/model the project
  is trying to establish; what success means.
- Three layers: (a) control plane/Workbench; (b) MathGraph and formal
  verification; (c) Scientific Graph/evidence/providers; plus CAS/event ledger.
- Diagram or table showing Main, native harness agents, Broker, Workbench,
  graph tables, CAS, derived projections.
- Explicit non-goals and constraints: Windows 11, .NET 10, SQLite, CAS,
  one Main, no graph DB/microservices unless justified, no automatic LLM
  acceptance.

## 3. Scientific path and history

This is a narrative of the actual research trajectory, not a commit log:

- initial questions/hypotheses and why they mattered;
- formulas/models/definitions discovered or corrected (show formulas and
  notation, with links to source/revision records);
- failed hypotheses, negative results, counterexamples and why they were kept;
- decisions to narrow, revise, or abandon directions;
- current main line of investigation and what remains open;
- known legacy mistakes and how they were quarantined/corrected (e.g. C-007).

For each item link to the relevant assertion revision, decision, report,
artifact or probe file. Keep past results as history; do not silently rewrite
them.

## 4. Current MathGraph snapshot

- Link to/pinned read-only export or report of:
  - definitions/concepts with revisions and content hashes;
  - assertions with kind, statement, assumptions, revision and current
    lifecycle/freshness;
  - proof records, verification artifacts/status, axiom sets, toolchain and
    Lean/Mathlib pin;
  - acceptances (Main cabinet), revoked/superseded accepted revisions;
  - formalization bindings: natural-language statement → formal statement →
    declaration → proof/verification artifact;
  - dependency links and known stale/unknown items.
- Clearly mark what is **kernel-checked**, what is **declared/claimed**, what is
  **structurally valid only**, and what is **needs external review**.
- Include the exact formulas/definitions an auditor should check against the
  source literature or mathematical intuition.

## 5. Current Scientific Graph snapshot

- Works/versions, identifiers (DOI/arXiv/OpenAlex/DataCite), provider
  snapshots and source_mode (fixture/live), rights/access level;
- evidence passages and locators; whether source-text comparison has actually
  been performed (be explicit if only structural/hash verification exists);
- citations/stances and their candidate/accepted status, separate from
  operational dependencies;
- L-042 or other concrete examples with links to public source URLs and
  metadata; never include restricted full text in a public package.

## 6. What has been verified vs what is open

Use a table with columns: claim | status (verified/partial/deferred/open) |
evidence/command | remaining gap | link.

Always include:

- test/eval counts and exact commands;
- CI run identifier and whether Lean/Mathlib ran;
- default DB V1 row counts (normally 0 until G1/G2 gates pass);
- open gates G1/G2/G3 and deferred findings (F-07, F-15, F-21, F-22, F-23,
  backup, actor/authority, etc.);
- known overclaims/formerly ambiguous statements that were corrected.

## 7. Current questions for the external auditor

Number every question. Separate:

1. **Hard correctness/security questions** with expected evidence;
2. **Scientific/mathematical interpretation questions** — is the formalization
   faithful to the stated natural-language claim? Are assumptions/units/domain
   honest? Are there alternative models or counterexamples?
3. **Architecture/approach questions** where the owner wants options and
   cost/benefit comparisons;
4. **Verification strategy questions** — what independent checks would raise
   trust (Lean kernel replay, multiple checker implementations, negative
   controls, external reproduction)?

Each question should say what a good answer looks like and what would count as
a defect. Include `deferred` questions separately from blockers.

## 8. Evidence and probe index

Links to:

- source files with line references where useful;
- key reports and audit responses;
- tests/fixtures and tiny reproduction commands on **temporary DBs**;
- pins: Lean toolchain, Mathlib revision, lake manifest hash, fixture hashes;
- CI workflow files and latest run URLs;
- data/source locations: public URLs/metadata; local-only full text is **not**
  included unless separately shared under explicit rights.

## 9. Constraints for external agents

- Do not modify the repository or the main DB; do not run imports/backup/
  cleanup against `C:\MarfagenezData\workbench.db`.
- Use temporary DBs for reproductions; report exact commands and results.
- Respect rights: no copying restricted full texts into the repo or audit
  answer; cite public metadata/links/locators.
- Distinguish confirmed defect / unclear / deferred-correct / question, with
  file+line or command evidence and severity.
- Return the requested structured verdict; do not pad with general summaries.

## 10. Suggested answer template for the auditor

```
Q<N>: confirmed | defect | unclear | deferred-correct | rejected
Evidence: file:line / commit / command / fixture
Severity: blocker | high | medium | low | question
Reproduction (if defect): exact minimal steps on a temp DB
Recommendation: smallest concrete fix or next experiment

Overall: what is verified, what is not, what should be fixed before the next gate.
```

The Main agent should save the completed package under `audits/` with the date
and commit, and link it from the audit response when results arrive.
