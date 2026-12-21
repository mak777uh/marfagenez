# MATH-CROSSWALK-001 — RAF, chemical organization and dynamic reachability

**Status:** bounded computational crosswalk with an unresolved predicate projection; not a new universal theorem.  
**Date:** 2026-12-21.  
**Inputs:** L-113 and FINDING-2030–2035; checks/closed_raf_organization.py; MATH-PILOT-02-CLOSURE-SEPARATION.md.  
**Automation:** lab/math_graph_scout.py emits a pinned immutable report under ignored lab/state/math-scout/. It never edits the KG, changes scientific statuses, runs Lean, publishes tasks or retrieves papers from the network.

## 1. External primary-source result

**Source:** Wim Hordijk, Mike Steel and Peter Dittrich, “Autocatalytic sets and chemical organizations: modeling self-sustaining reaction networks at the origin of life”, *New Journal of Physics* 20, 015011 (published 2018-01-29), DOI [10.1088/1367-2630/aa9fcd](https://doi.org/10.1088/1367-2630/aa9fcd). Publisher record: [IOP Science](https://iopscience.iop.org/article/10.1088/1367-2630/aa9fcd). The paper is published under CC BY 3.0.

**Exact locator:** §2.2, closure property (CP); §3, Theorem 2(ii)–(iii), plus the opening of the proof.

The relevant one-way result is:

- if a RAF subset R' is closed under the paper's CP, then its corresponding molecule set O(R') is a chemical organization in the corresponding reaction network RN;
- the converse is not true in general.

> “closed RAFs are chemical organizations, but that the converse is not necessarily true”

This is a qualitative logical result, not a measured scalar. Units and statistical uncertainty are not applicable. The theorem is proved mathematically; the paper also contains computational illustrations on binary-polymer reaction networks, which are not treated here as empirical measurements.

**Prior project reading and provenance.** The project already recorded this paper in L-113. FINDING-2030 states that the 14-page local PDF papers/hordijk18-raf-cot.pdf (1,159,597 bytes, SHA-256 4003cb107da8b334bee638a028843b88e906c53fb24b9373e34ccd0a0e33ad42) was present since December 5 and that §2.2 and §3, including the opening of the proof, were read on December 10. The remaining pages were not reviewed. The KG record's access level remains fragment_read; this document and the scout do not silently promote it to full-text examined or change its epistemic/provenance fields.

## 2. What the earlier project check actually established

The project has already investigated the theorem; this is not a fresh discovery.

- **FINDING-2030:** identified the paper's exact closure property (CP) and distinguished it from two earlier project approximations.
- **FINDING-2032:** implemented the paper's reaction-network construction for a first bounded comparison. An apparent unionNet violation remained when RN was built from the whole source network.
- **FINDING-2033:** added the paper's flow-based self-maintaining condition S·v ≥ 0 alongside the project's combinatorial predicate. Two sets among 92 differed, without changing the reported Theorem 2 verdicts on those fixtures.
- **FINDING-2034:** corrected an intermediate description of the theorem's domain. A spontaneous source ∅ → x with x outside the food set is not the paper's food inflow ρ_F.
- **FINDING-2035:** corrected the decisive projection: the paper constructs RN from the selected RAF subset R', not from the entire source network. With RN built from R', the check reported zero Theorem 2(ii) violations across the six named fixtures and 800 small random networks; the earlier whole-network comparison had 27 violations in the 4×3 random sample. The report explicitly states this is a computational check, not a Lean proof or a reproduction of the paper's proof.

The current checker checks/closed_raf_organization.py retains distinct implementations/readouts, including closed_raf_cp, expand_to_rn(..., only=R'), org.raf_source, flux_organization and the corresponding baselines. Its result must be read with the exact selected R' and RN projection, not as a blanket statement that all possible RAF/COT definitions are identical.

## 3. The new internal mathematical result: static predicates versus reachability

MATH-PILOT-02 exhaustively enumerated two explicitly declared finite reaction-network classes:

- 22,002 networks;
- 176,016 carrier cases;
- 176,016 pairs of independent exact Fraction LP computations;
- zero solver mismatches, with integer certificates for positive witnesses.

In those declared classes the pilot reports:

- DynamicOrg ⇏ RAF: 14,603 net/food cases under the project's existing raf_source predicate;
- Organization + MassMaintaining + RAF does not guarantee step reachability: 2,357 substantive net/food cases plus 350 separately reported zero-enabled boundary cases;
- a positive dynamic control: uncatalyzed ∅ → A is reached in one step and gives an Organization (S₁={A}), but is not accepted by raf_source;
- a static non-bootstrap witness: catalyzed ∅ → A with catalyst A can be a static Organization/MassMaintaining/raf_source carrier {A}, while the empty food set never enables it under the project's step.

Here DynamicOrg is a project-specific reachability proxy: the full carrier reached by repeated step from the initial food set is nonempty and satisfies the project's Organization predicate. It is not SurvivesStep, long-term persistence, perturbation robustness, continuous Rust dynamics or organismal viability.

The bounded classification means that in classes A/B the project's raf_source predicate is neither necessary nor sufficient for DynamicOrg. This is a new separation of the project's static classification and food-set reachability axes; it does not contradict Theorem 2(ii), which concerns a different static relation in RN constructed from R'.

## 4. The composition

The useful composition is a three-layer map:

1. **Paper-level static theorem:** closed RAF R' → COT organization O(R') in the corresponding RN built from that same R'.
2. **Project-level static predicates:** local raf_source, Organization and MassMaintaining, with their own definitions and finite witness sets.
3. **Project-level dynamic reachability:** DynamicOrg under repeated step from a stated food set.

The older check provides a bounded computational bridge for layer 1 under the paper's CP/RN projection. MATH-PILOT-02 measures layer 3 against the project's existing static predicates. The result is not “RAF equals life”, not “the article proves our Rust model”, and not a universal equivalence between the definitions.

**Composition status:** bounded_computational_result_with_unresolved_projection. No new Lean theorem, canonical KG claim, literature status or scientific claim is created by this card.

## 5. Cheapest next falsifier

Construct one shared finite class with explicit, machine-readable definitions for:

- the paper's CRS, RAF, closed-RAF CP, O(R') and RN projection from R';
- the project's raf_source, COT Organization, MassMaintaining and step semantics;
- the initial food set and the exact full-carrier reachability predicate.

On every member of that common class, compute the paper-level theorem check and the project's static/dynamic predicates side by side. Include planted witnesses for the one-way static relation, the static converse counterexample, and the difference between static existence and food-set reachability. Then search exhaustively for a candidate extra condition that would connect static RAF/COT structure to DynamicOrg; retain the first counterexample if the condition fails. A Rust-scale or biological confirmatory run is not yet justified.

## 6. Evidence and transfer limits

- **Conditions:** the external theorem is only read at its cited sections; the local CP/RN check has its recorded finite fixtures and random small-network samples; MATH-PILOT-02 covers only finite classes A/B.
- **Controls:** the paper theorem has no experimental control arms. The internal checks use exact finite enumeration, independent exact solvers, named positive/negative fixtures and explicit projection variants.
- **Uncertainty:** no sampling uncertainty for exact finite enumeration; transfer uncertainty remains because the common semantic projection to dynamic reachability has not been established.
- **Raw data:** not applicable to the external theorem; local executable checks are checks/closed_raf_organization.py and checks/closure_separation.py.
- **Access:** DOI and publisher URL are recorded in L-113; prior project reading scope is preserved in FINDING-2030.
- **Limitations:** no empirical claim, no continuous Rust-dynamics claim, no perturbation-robustness claim, no organismal viability claim, no open-ended-evolution claim, and no theorem outside the declared finite classes follows.

## 7. Reproduction

    python3 lab/math_graph_scout.py --selftest
    python3 lab/math_graph_scout.py --commit "$(git rev-parse HEAD)" --dry-run
    python3 lab/math_graph_scout.py --commit "$(git rev-parse HEAD)"

The scout pins kg/nodes.jsonl, the local pilot, FINDING-2030–2035 and the actual checker to the exact commit and records SHA-256 values. Outputs are immutable runtime artifacts under ignored lab/state/math-scout/. It does not create a parallel memory graph or publish a task.
