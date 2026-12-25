# Normal Contour closeout — 2026-12-25

## Delivered

- **P0 spine:** typed object registry/xref and validation; versioned event envelope (hash v1 legacy/v2 new), actor/aggregate/payload-hash metadata; audit follow-up coverage and close gate; generated `GOAL-QUEUE.md`; work acceptance (`submitted` → `done` + `accepted_at`); freshness contract; health/system brief; provenance intake.
- **P1 freeze:** frozen `MATHGRAPH-V1.md` and `PUBLICATION-EVIDENCE-GRAPH-V1.md`; Lean 4.35.0 pin; Mathlib v4.35.0 cache check; DEF-11 core proof (`leanchecker`, axioms `[propext, Quot.sound]`); F-018/F-013 Mathlib proofs (axioms `[propext, Classical.choice, Quot.sound]`); corrected C-007 arithmetic; L-042 rights-limited metadata note.
- **P2 vertical cycle:** MathGraph/SciGraph V1 tables and commands; acceptance requires a kernel-verified ProofRecord artifact (`math_verification_v1` + CAS) and Main cabinet; `Work` vs `WorkVersion` (OpenAlex alias not PK); locator/hash passage verification; citation separate from stance; typed lineage/impact/conflicts; provider metadata adapters with hashed CAS snapshots (Crossref live-smoked for L-042); first canonical test cycle revision; **projection-consistency check** (`event replay --check`) for V1 row-events — **not** a clean-DB rebuild; graph digest + backup/restore round-trip.
- **P3 continuity:** ContextBundle tiers/token budget/explicit `omitted_sections`/`complete`; graph conflicts/freshness/audit-pending sections; cold-start eval 6/6; generated `SYSTEM-BRIEF.md` with drift check; MCP parity for health/brief/context/graph read/audit coverage/work accept.
- **P4 lab/benchmark:** engine/tool/protocol/env/seeds/input-hash metadata per run; timeout cancellation and resource profiles retained; coding-agent continuity benchmark preregistered with anti-Goodhart protocol.

## Verification evidence

- `./run.ps1 verify` → **exit 0**.
- **199 Workbench + 60 role + 85 stress = 344 PASS** (includes Graph V1 pilot importer smoke test, real Lean checker + approved FormalizationRecord on def11, waiver authority, `event rebuild --to`, ContextBundle memory/catch-up/section fetch, offline fixtures for all four providers, RightsRecord-gated raw storage and local source-text passage match/mismatch; backup snapshot excludes orphan CAS and derives manifest from the snapshot).
- `GOAL-QUEUE.md` and `SYSTEM-BRIEF.md` both match DB projections (`verify-workbench.ps1`).
- Lean pilot reports: [DEF-11](2026-12-25-def11-lean-pilot.md), [F-018/F-013](2026-12-25-f018-f013-lean-pilot.md), [pin/cache](2026-12-25-lean-pin-cache.md).
- Provider note: [provider adapters](2026-12-25-provider-adapters.md). Graph cycle report: [Graph V1 cycle](2026-12-25-graph-v1-cycle.md).

## Explicit boundaries / deferred follow-ups

- **Europe PMC / OpenCitations:** intentionally not enabled until benchmark coverage is measured (P4.2). Current adapters cover OpenAlex/Crossref/arXiv/DataCite metadata only; Crossref live smoke passed, other providers are implemented but not all live-smoked. Retraction/correction-driven automatic stale propagation is not claimed complete.
- **External harness/ACP conformance:** deferred until after the single-agent phase; explicitly not a gate for this contour (P4.4).
- **Coding-agent continuity benchmark:** preregistered (`evals/coding-agent-continuity-prereg.md`); scored multi-seed model runs are follow-ups, not claimed results.
- **Legacy v0 tables:** `math_node`/`publication_work` remain a separate legacy layer; some legacy CLI mutation commands can still write them, V1 event replay does not reconstruct them, and no 1644-node bulk import was performed.
- **Rights:** no unlicensed full-text PDF/body was introduced; L-042 is metadata/WorkVersion/snapshot only in the selected importer; raw provider response storage is off by default and requires explicit `--store-raw --rights-basis`.
- **Readiness gates (not claimed complete):** G1 checker-backed Lean acceptance (pinned Lean/checker execution + artifact provenance) is open; G2 full migration fixtures and clean-DB graph rebuild are not implemented; G3 positive fixtures/live smoke for OpenAlex/arXiv/DataCite are open. Infrastructure baseline is ready, scientific acceptance is not yet authorized.

## Goal-queue state

After this closeout the contour goals P0–P4 are recorded done in the DB; `GOAL-QUEUE.md` is the generated projection. Future provider/benchmark/external-harness work is a new cycle, not hidden inside this one.
