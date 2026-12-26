# First scientific core analysis — what to add first around the heart

**Date:** 2026-12-26  
**Authority:** project goal `GOAL.md` ladder L1–L4; DEF-11 pilot provenance; audit-009 Q-044; owner direction: Main works autonomously, external audits are periodic non-blocking feedback.

## Heart of the goal

The main project goal is not "make a graph" or "add many claims". Its first level asks:

> **L1 — Preservation:** What minimal conditions allow an organization to maintain itself in a flux of matter and energy it does not control, such that stopping the flux means dissolution?

The heart is therefore **organization as a formal predicate of a closed, self-maintaining set of molecules/reactions** — not a peripheral channel-count example. The rest (reproduction L2, evolution L3, open evolution L4) should grow outward from this core.

## First core object

**DEF-11 (chemical organization theory, COT)** is the strongest first mathematical core:

- Concept: `organization_cot` — a chemical organization / semi-organization in COT.
- Definition: a set of molecules is an **organization** when it is **closed** and **self-maintaining** (`Closed ∧ SelfMaintaining`), formalized in `pilots/def11-organization`.
- Lean theorem/formal core already kernel-verified in this repo: `Medium.COT.organization_iff_organizationB` (real Lean 4.35.0, artifacts exist), with supporting lemmas/negative controls:
  - `closed_not_selfmaintaining` — closure alone is not self-maintenance;
  - `raf_organization` — positive finite reaction-network witness;
  - `raf_catalyst_dropped_rejects` — negative catalyst control;
  - `union_not_organization` / `union_join_is_closure` — why organizations join by closure, not union;
  - tested empty/inert/negative cases, without `sorry`/`axiom`/`native_decide`.

This is foundational, already proven, and directly answers L1. It is better first than F-018/F-013 (channel exponents), C-007 (refuted count law), or experimental runs: those assume or illustrate organization and should become descendants once the definition core is admitted.

## First real source

Primary source candidate: **L-042 — Dittrich & Speroni di Fenizio, "Chemical Organisation Theory"** (arXiv `q-bio/0501016v1`, published Bull. Math. Biol. 2007, DOI `10.1007/s11538-006-9130-8`). It supplies the primary definitions used by DEF-11: closed set, self-maintaining set, semi-organization/organization. The archived Lean file quotes these definitions verbatim in its header and cites the audit read of the paper.

Important honesty rules for the first canary:

1. **L-042 is the primary conceptual source, not proof of the Lean theorem.** The Lean kernel proves the formal predicate/theorem; the paper supplies definitions and scientific scope. Do not label the stance `supports` as if the paper independently proved `organization_iff_organizationB`.
2. **Rights first:** verify the arXiv version's license/terms and whether the repository may store full text or only metadata/abstract/short permitted quotes. DEC-0022 currently restricts L-042 PDF to metadata/citation; do not store full PDF without permission. If full text is not permitted, use allowed metadata + exact bibliographic locator and a permitted short definition quote, or find a permissive/OA equivalent source stating the same definitions.
3. **Fallback honesty:** owner-authored CC0 notes are acceptable only for technical rehearsal; if they are used for a canary, the literature axis must be `UNKNOWN` with `literature_source_independence=self_authored_or_unknown` and Q-060 item 15 disclosure, never independent `supported`.

## Ordered first V1 additions (vertical slice)

1. `math concept add organization_cot`
2. `math assertion add def11_organization_definition --kind definition --concept organization_cot` (statement/context recording closed + self-maintaining definition with source provenance if permitted; otherwise source pointer/metadata)
3. `math assertion add def11_organization_theorem --kind theorem` with the real DEF-11 formal statement checked by Lean; `math proof add` + `math proof verify` using `pilots/def11-organization`, retaining CAS artifact
4. `math formalization add/review` with exact informal→Lean mapping and reviewer separation; Main records acceptance (`math accept assertion`)
5. Real L-042 Work + WorkVersion + rights (or permitted/OA alternative) + passage with exact quote/locator + `sci passage verify --record`
6. One stance targeting the accepted core assertion: use `mentions`/`uses`/`defines` appropriately for source provenance; `supports/refutes` only if the source truly supports/refutes that assertion with decision delta and independent source. Do not force `literature_axis=supported` from a definitional source
7. `math v1 show` readback: admission=`admitted`, formal_axis=`lean_checked`, assumption_axis=`unconditional`, formalization_axis=`approved`, empirical_axis=`not_tested`, literature_axis honest (`unknown`/supported only with independent evidence); stale_flags=[]
8. Optional lab/empirical L1 checks follow as descendants; full scientific canary is not blocked on lab if formal+literature core is approved.

## What grows after the heart

- First: L1 minimal self-maintenance core accepted in V1, with a real rights-cleared source and real DEF-11 Lean proof.
- Then: L1 empirical/model preservation evidence and negative controls around `Closed ∧ SelfMaintaining`.
- Then: L2 reproduction/heritable description results; L3 evolution only after reliable reproduction evidence; L4 open evolution last.
- F-018/F-013/C-007 become obtained examples/negative counterexamples downstream, and 20-claim migration follows DoD sign-off.

## Why not start with everything else

Live providers, PDF/OCR, Python worker, mutating MCP, extra math relations, and a 20-claim migration are deferred; they add surface but do not establish the central minimal organization core. Main proceeds autonomously on the DEF-11/L-042 core; external audits may correct the course but are not gates.
