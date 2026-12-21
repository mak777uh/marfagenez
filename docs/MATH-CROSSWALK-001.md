# MATH-CROSSWALK-001 — RAF, chemical organization and dynamic reachability

**Status:** candidate semantic crosswalk; not a new universal theorem.  
**Date:** 2026-12-21.  
**Inputs:** L-113 (primary literature record), MATH-PILOT-02-CLOSURE-SEPARATION.md (internal finite enumeration).  
**Automation:** lab/math_graph_scout.py emits a pinned immutable report under lab/state/math-scout/; it does not edit the KG or publish tasks.

## 1. External evidence card

**Primary source:** Wim Hordijk, Mike Steel and Peter Dittrich, “Autocatalytic sets and chemical organizations: modeling self-sustaining reaction networks at the origin of life”, *New Journal of Physics* 20, 015011 (published 2018-01-29), DOI [10.1088/1367-2630/aa9fcd](https://doi.org/10.1088/1367-2630/aa9fcd). Publisher record: [IOP Science](https://iopscience.iop.org/article/10.1088/1367-2630/aa9fcd). The paper is published under CC BY 3.0.

**Exact locator:** §3.1 “Theoretical results”, Theorem 2(ii)–(iii); further context in Discussion §4.

**Theorem-level result:** for the paper's CRS and corresponding reaction network, the molecule set associated with a closed RAF is a chemical organization. The converse is not true in general.

> “closed RAFs are chemical organizations, but that the converse is not necessarily true”

This is a qualitative logical relation, not a measured scalar. Units are not applicable. There is no statistical uncertainty, experimental control group or raw measurement table for this theorem. The method is a mathematical proof with a constructed non-converse case; the paper separately illustrates its procedure on binary-polymer reaction networks. Those computational examples are not used here as empirical evidence.

The project's existing literature node L-113 records the DOI and a fragment-read access status. This card preserves that status and does not silently promote the canonical KG claim's epistemic state or provenance. The source's theorem statement was independently checked against the publisher/primary-paper text for this crosswalk; the rest of the paper is not claimed to have been re-audited here.

## 2. Internal mathematical result used

The project's MATH-PILOT-02 exhaustively enumerated two declared finite reaction-network classes:

- 22,002 networks;
- 176,016 carrier cases;
- 176,016 pairs of independent exact Fraction LP computations;
- zero solver mismatches, with integer certificates for positive witnesses.

Within those declared classes the pilot records:

- DynamicOrg does not imply RAF: 14,603 net/food cases under the project's existing raf_source predicate;
- Organization + MassMaintaining + RAF does not guarantee step reachability: 2,357 substantive net/food cases, with 350 zero-enabled boundary cases separately reported;
- a positive control ∅ → A without a catalyst is step-reachable as an Organization (S₁={A}) but is not accepted by raf_source;
- a catalyzed ∅ → A with catalyst A can be a static Organization/MassMaintaining/raf_source carrier {A} while the empty food set never enables the reaction under step.

These are exact results only for the finite classes and definitions declared in MATH-PILOT-02. They are not universal statements about all chemical reaction systems.

## 3. The composition

The useful connection is not “RAF equals life” or “the paper proves our Rust model”. It is a separation of three questions:

1. **Static organization:** is a carrier closed and self-maintaining under the selected reaction semantics?
2. **Autocatalytic classification:** does the carrier satisfy the chosen RAF predicate?
3. **Dynamic attainability:** can the initial food set actually reach the carrier under the project's step operator?

The external theorem gives a one-way relationship between the paper's closed RAF and its COT organization. The internal finite pilot adds local counterexamples involving the project's own raf_source and DynamicOrg predicates, and distinguishes static carrier properties from reachability from the initial food set.

**Status of the crosswalk:** candidate. It is a semantic comparison of two formal vocabularies and one finite internal result. It is not a proof that the paper's RAF/Organization definitions are identical to the project's raf_source/Organization/DynamicOrg. No Lean theorem or new KG claim is created by this card.

## 4. Cheapest next falsifier

Write an explicit predicate projection between:

- the paper's CRS, closed RAF and chemical organization;
- the project's raf_source, Organization, MassMaintaining and step definitions.

Then enumerate a shared finite reaction-network class with identical input/output/catalyst and food-set conventions. The comparison must include planted positive examples for the one-way implication and planted counterexamples for the converse and for food-set reachability. If the projection cannot be stated without adding assumptions, keep the vocabularies separate.

## 5. Data and transfer limits

- **Conditions:** only the source paper's CRS/RN definitions and the project's finite A/B classes, separately.
- **Controls:** theoretical article has no experimental control arms; local pilot uses independent exact solvers and named positive/negative fixtures.
- **Uncertainty:** no sampling uncertainty for exact finite enumeration; transfer uncertainty remains because the semantic projection has not been proved.
- **Raw data:** not applicable to the external theorem; local enumeration code and exact checks are in checks/closure_separation.py.
- **Access:** DOI and publisher URL are recorded in the existing literature node; the project registry's fragment_read status is retained.
- **Limitations:** no empirical claim, no continuous Rust-dynamics claim, no perturbation-robustness claim, no organismal viability claim, and no L1–L4 claim follows.

## 6. Reproduction

    python3 lab/math_graph_scout.py --selftest
    python3 lab/math_graph_scout.py --commit "$(git rev-parse HEAD)" --dry-run
    python3 lab/math_graph_scout.py --commit "$(git rev-parse HEAD)"

The report is pinned to the exact Git commit and source-file SHA-256 values. Outputs are immutable runtime artifacts under ignored lab/state/math-scout/. The command does not query the network, edit canonical KG/literature records, alter scientific statuses, execute Lean or publish a task.
