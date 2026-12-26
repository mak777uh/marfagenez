# GOAL-QUEUE — проекция из Workbench DB

> Сгенерировано `mzf goal export-md`; канонический статус — в Workbench DB.

| ID | Цель | Тип | Приоритет | Статус | Зависимости | Источник |
|---|---|---|---:|---|---|---|
| g-wave0 | Wave 0 — integrity foundation after audit | contour | 5 | done | [] | GOAL-QUEUE.md#wave-0 |
| g-p0 | P0 — spine: typed objects/xref, event replay boundary, audit follow-up, docs sync, health | contour | 10 | done | [] | spec/NORMAL-CONTOUR-PLAN.md#p0 |
| g-g1 | G1: real Lean verification worker on DEF-11 and artifact-bound acceptance | task | 10 | done | [] |  |
| g-sci-graph-dod | Freeze minimal Graph V1 scientific DoD | science | 10 | open | [] | DoD: decision/spec fixes lifecycle axes, accepted-only-with-provenance relations, stale/retraction transition rules and rights requirements. Acceptance: decision record + executable negative tests + verify-full green. Result-ref policy: decision:<id> plus spec/commit digest; no scientific status promotion. |
| g-c3 | C3 — backup/restore, integrity and crash safety | contour | 15 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c3 |
| g-task-continuity | Task Continuity: Main -> Broker -> native DeepSeek Harness -> artifact -> recovery | task | 15 | done | [] |  |
| g-c1 | C1 — code map integration, freshness and map-digest | contour | 20 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c1 |
| g-p1 | P1 — Graph V1 semantics, Lean pin and pilot freeze | contour | 20 | done | ["g-p0"] | spec/NORMAL-CONTOUR-PLAN.md#p1 |
| g-g2 | G2: migration fixtures, canonical event envelope, and clean-DB rebuild | task | 20 | done | [] |  |
| g-sci-mathgraph-migrate | MathGraph V1 migration pilot: 20 archived claims with provenance | science | 20 | open | ["g-sci-graph-dod"] | DoD: migrate exactly 20 claims from pinned archive commit 6cacb8f7d13f7c2675c3c529e033e4782a521ccb into V1 with per-object provenance, no inherited status promotion, malformed locator negative control must produce UNKNOWN. Acceptance: dry-run + migration report + CAS/event digest + tests. Result-ref policy: artifact:<sha> plus report path; Main review. |
| g-c4 | C4 — Workbench lifecycle, ownership and context bundle | contour | 25 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c4 |
| g-g1-mathlib | G1 follow-up: Mathlib/multi-module verification and artifact replay CI | task | 25 | done | [] |  |
| g-c2 | C2 — MCP stdio facade and universal adapter | contour | 30 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c2 |
| g-p2 | P2 — first vertical scientific cycle | contour | 30 | done | ["g-p1"] | spec/NORMAL-CONTOUR-PLAN.md#p2 |
| g-g3 | G3: provider fixtures, identity cross-check, rights record, and passage verification | task | 30 | done | [] |  |
| g-sci-stance-rights | Publication-Evidence Graph rights-verified stance pilot | science | 30 | open | ["g-sci-graph-dod"] | DoD: one rights-bound full_text source, recorded semantic locator verification, passage and stance reviewed by a different cabinet, stale propagation negative test after revoke. Acceptance: verification ids + events + provenance audit. Result-ref policy: passage:<id> / verification:<id>; Main acceptance. |
| g-c5 | C5 — Audit Ledger full coverage | contour | 35 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c5 |
| g-c6 | C6 — MathGraph format from first principles and selective import | contour | 40 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c6 |
| g-p3 | P3 — ContextBundle, cold-start eval, system brief and docs sync | contour | 40 | done | ["g-p2"] | spec/NORMAL-CONTOUR-PLAN.md#p3 |
| g-eval-coding-continuity | Run scored coding-continuity benchmark per preregistration | evaluation | 40 | open | [] | DoD: execute evals/coding-agent-continuity-prereg.md unchanged, record environment, baseline score and failure taxonomy. Acceptance: reproducible eval artifact and audit ledger entry. Result-ref policy: run:<id>/artifact:<sha>; no benchmark claim without raw evidence. |
| g-c7 | C7 — Scientific/Publication graph from first principles | contour | 45 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c7 |
| g-c8 | C8 — laboratory runner and resource selection | contour | 50 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c8 |
| g-p4 | P4 — engine-aware lab runner, benchmark and closeout | contour | 50 | done | ["g-p3"] | spec/NORMAL-CONTOUR-PLAN.md#p4 |
| g-c9 | C9 — impact, practical utility and metrics | contour | 60 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c9 |
| g-c10 | C10 — queue as data and operations | contour | 70 | superseded | ["g-wave0"] | GOAL-QUEUE.md#c10 |
