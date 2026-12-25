# GRAPH DESIGN — POINT-BY-POINT RECOMMENDATIONS (2026-12-25)

**Status:** independent recommendation draft; not an owner-approved decision and not a frozen V1 schema.  
**Question source:** [GRAPH-DESIGN-OPEN-QUESTIONS.md](GRAPH-DESIGN-OPEN-QUESTIONS.md), blob SHA d9785d7d28f007f31e110f603e4696d5460393c3.  
**Scope:** every ID is covered: M-01…M-78, S-01…S-43, X-01…X-22, L-01…L-20.

## How to read

Every item states plausible options, the recommended choice, and the reason/evidence. Recommendations do not silently amend DECISIONS.md. Any change to an existing owner decision must be recorded with an explicit supersedes relation.

### Authority and evidence hierarchy

1. Current Marfagenez decisions and constraints take precedence over external precedents: Windows 11; .NET 10/C#; SQLite + CAS; one Main harness; roles through cabinets/CLI/MCP; read-only legacy archive; no inherited legacy status; design graph semantics before scientific population; no mandatory internal second reviewer (DEC-0008); Main owns queue and workflow.
2. Keep logically distinct: mathematical assertion, formal proof, empirical evidence, bibliographic citation, verification/review, acceptance, lifecycle and provenance.
3. Prefer reproducible identifiers, snapshots, revisions, actors, timestamps and hashes.
4. Use external standards as semantic references and exchange formats, not as compulsory internal infrastructure.
5. Keep V1 small: SQLite tables, typed relations, validators and CAS; no graph DB/RDF reasoner unless a measured need appears.

### Standards and primary references used

- [W3C PROV-O](https://www.w3.org/TR/prov-o/): Entity, Activity, Agent; used, wasGeneratedBy, wasDerivedFrom, wasAssociatedWith, wasAttributedTo.
- [Nanopublication Guidelines](https://nanopub.net/docs/guidelines/): separates assertion, provenance, publication info and head.
- [CiTO 2.9.2](https://sparontologies.github.io/cito/current/cito): citation intent between scholarly works; not a claim-level evidence standard.
- [OpenAlex link types](https://help.openalex.org/data/link-types/): citations, reviews, translations, formalizations and notices. Its formalization relation does not assert completeness, successful checking or correctness.
- [Crossref REST](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) and [DataCite relations](https://support.datacite.org/docs/connecting-to-works): metadata, identifiers, versions and update relations.
- [RO-Crate 1.2](https://www.researchobject.org/ro-crate/specification/1.2/): portable research packages and contextual metadata.
- [OpenMath 2.0 Revision 2](https://openmath.org/standard/), [MathML 4.0 Working Draft, 22 Dec 2026](https://www.w3.org/TR/mathml4/) and [OMDoc](https://www.omdoc.org/format/): mathematical expression semantics and mathematical documents. MathML 4.0 is a Working Draft, not a final Recommendation.
- [Lean Lake manifest documentation](https://lean-lang.org/doc/reference/latest/find/?domain=Manual.lakeCommand&name=cache+get) and [Lean axioms](https://lean-lang.org/doc/reference/latest/Axioms/): pinned transitive dependencies and proof axiom inspection.
- [SQLite recursive CTE](https://www.sqlite.org/lang_with.html) and [FTS5](https://www.sqlite.org/fts5.html): graph traversal and full-text search.
- [RFC 8785 JCS](https://www.rfc-editor.org/rfc/rfc8785.html): deterministic JSON serialization for hashing, not semantic equivalence.
- [W3C SHACL](https://www.w3.org/TR/shacl/): graph-shape validation precedent.
- [QUDT](https://qudt.org/doc/2026/11/DOC_SCHEMA-SHACL-QUDT.html): quantities, units, dimensions and quantity kinds.

---

# 1. MathGraph — every M-ID

## 1.1 Ontology and granularity

### M-01 — Node ontology
**Options:** (A) seven V0 node types; (B) only Concept/Assertion/ProofRecord/Evidence; (C) hybrid typed core plus Assertion subtypes.  
**Recommend C:** Concept, Assertion, ProofRecord, Assumption, CounterexampleRecord and Question; Definition/Theorem/Lemma/Conjecture/Bound/Observation are Assertion subtypes. EvidencePassage remains in Evidence, RunEvidence in Experiment.  
**Basis:** the V0 seven-type scheme risks duplicated fields and incompatible relation rules; a four-type scheme hides assumptions, counterexamples and questions. OMDoc and nanopublication patterns support separating statements from supporting records.

### M-02 — Definition as object or version
**Options:** (A) independent Definition node; (B) mutable text on Concept; (C) Concept plus one or more immutable Definition Assertions.  
**Recommend C.** A Concept identifies the mathematical notion; each definition is its own Assertion subtype with scope, assumptions, language, source and revision. Distinct definitions must not be silently merged.  
**Basis:** preserves competing, historical and domain-specific definitions without changing the meaning of every dependent theorem.

### M-03 — Formula representation
**Options:** (A) LaTeX only; (B) one AST/MathML/OpenMath canonical format; (C) multiple linked representations.  
**Recommend C.** Preserve original notation/LaTeX, add structured AST/OpenMath/Content MathML when semantics can be parsed, and store Lean term as a separate formal representation. Record parser/tool version and correspondence state.  
**Basis:** LaTeX is often ambiguous; OpenMath models semantics, MathML handles notation/content, and Lean is tied to a formal environment. No one format is universal.

### M-04 — Kinds of mathematical statement
**Options:** (A) separate entity tables for each kind; (B) one Assertion with subtype; (C) kind plus unconstrained tags.  
**Recommend B, with controlled subtype vocabulary.** Use definition, axiom, theorem, lemma, proposition, corollary, conjecture, hypothesis, observation and bound. Tags classify; they do not replace logical kind.  
**Basis:** common lifecycle/provenance/revision fields should not be duplicated; validators may still vary by subtype.

### M-05 — What is a proof?
**Options:** (A) proof is an edge; (B) text field on Assertion; (C) standalone ProofRecord targeting Assertion.  
**Recommend C.** Allow multiple ProofRecords per Assertion: informal derivation, Lean proof, external formalization or computational argument. Give each its own artifact, assumptions, dependencies and verification result.  
**Basis:** a proof can be revised, refuted or rechecked independently of its statement. OpenAlex formalization links do not certify successful checking.

### M-06 — Assumptions and applicability conditions
**Options:** (A) all inline text; (B) every condition is a node; (C) reusable assumptions are objects, local scope conditions are structured fields.  
**Recommend C.** Create Assumption objects when shared or independently referenced; keep simple local quantifiers/domain constraints inline but typed.  
**Basis:** inline-only hides shared premises; node-per-condition creates needless graph noise.

### M-07 — Counterexample
**Options:** (A) Assertion subtype; (B) generic Evidence; (C) CounterexampleRecord with target and witness.  
**Recommend C.** Store target Assertion, assumptions, witness/value/model, construction method and verification type: symbolic, Lean-checked, exhaustive finite, computational or empirical.  
**Basis:** a mathematical counterexample is a concrete witness violating a statement, not merely a negative citation or an empirical disagreement.

### M-08 — Question / Gap
**Options:** (A) graph node; (B) only WorkItem; (C) Question is the persistent knowledge gap and WorkItem is work to resolve it.  
**Recommend C.** Only durable mathematical questions become Question records; tasks link to them. Missing proof alone should not automatically create a Question.  
**Basis:** a question can outlive one task and be addressed by several attempts.

### M-09 — Symbol, Unit, Model, Applicability
**Options:** (A) all are attributes; (B) all are graph nodes; (C) structured attributes plus shared objects where identity matters.  
**Recommend C.** Symbols carry scope/binding/display. Units and quantity kinds use typed identifiers and dimensions; QUDT is a candidate vocabulary. Model/Applicability become objects only when reused or independently versioned.  
**Basis:** symbols are context-sensitive; dimensional comparability is safety-critical; isolated metadata does not need its own node.

### M-10 — MathGraph vs Scientific Graph
**Options:** (A) all scientific claims in MathGraph; (B) all claims in Scientific Graph; (C) mathematical assertions in MathGraph, empirical claims/evidence in Scientific Graph, typed cross-links.  
**Recommend C.** A theorem belongs in MathGraph; a biological statement about measured systems belongs in Scientific Graph with population/method/conditions. Mathematical models and formalizations link across contexts.  
**Basis:** logical entailment and empirical evidence have different validity criteria.

### M-11 — Canonical statement and edits
**Options:** (A) mutable canonical_text; (B) source quote is canonical; (C) immutable statement revisions with original, normalized form and translations.  
**Recommend C.** Preserve original wording/language and a separate normalized statement; substantial meaning change creates a new revision or Assertion with supersedes and scope.  
**Basis:** quotations, translations and normalized formulations are different representations.

### M-12 — Proof granularity
**Options:** (A) top-level theorems only; (B) all proof steps/tactics; (C) reusable declarations and meaningful obligations in graph, full proof artifact outside it.  
**Recommend C.** Graph significant theorems/lemmas, premises, declaration dependencies and proof obligations with independent meaning. Store tactic traces and detailed build state in Lean artifacts/CAS.  
**Basis:** graph serves navigation and impact, not duplication of compiler state.

### M-13 — Mathlib declarations
**Options:** (A) copy all used Mathlib objects; (B) store names only; (C) versioned external declaration references, local objects only when needed.  
**Recommend C.** Store fully qualified declaration, module, package revision, manifest reference and signature/hash where available.  
**Basis:** importing all of Mathlib creates a mirror; a bare name without version is not reproducible.

### M-14 — Informal theorem vs Lean formalization
**Options:** (A) one Assertion with Lean field; (B) two Assertions with formalizes; (C) Assertion plus ProofRecord/formalization artifact and explicit mapping.  
**Recommend C as default; B only when formal work is independently a scholarly object.** Record mapping quality: exact, partial, stronger, weaker, different model or unknown.  
**Basis:** OpenAlex formalization is a relation between works, not proof of equivalence or successful verification.

### M-15 — uses / depends_on / derived_from / extends / equiv
**Options:** (A) one generic dependency; (B) historical relation names without definitions; (C) separate semantic relation types.  
**Recommend C.** Distinguish logical premise dependency, symbol/reference use, derivation/provenance, generalization/specialization and equivalence.  
**Basis:** these relations have different transitivity, endpoints and impact semantics.

### M-16 — Models, applications and examples
**Options:** (A) always attributes; (B) always nodes; (C) independent objects only where reusable/versioned.  
**Recommend C.** A model with equations/parameter domain and multiple uses is an object; application/instantiation belongs in Scientific/Experiment context; a one-off example can be structured inline or artifact.  
**Basis:** avoid both duplicated model descriptions and node proliferation.

## 1.2 Relations and topology

### M-17 — Relation vocabulary
**Options:** (A) eight V0 relations; (B) all 18 legacy names; (C) bounded vocabularies per context.  
**Recommend C.** MathGraph: defines, uses, depends_on, qualifies, proves, refutes, formalizes, equivalent_to, generalizes, specializes, supersedes, contradicts. Publication owns cites/reviews/updates; Evidence owns passage supports/refutes; Experiment owns generated_by/replicates/has_data. Cross-context links are typed references.  
**Basis:** legacy vocabulary mixes logic, citations, provenance and experiments; CiTO and OpenAlex separate scholarly links from claim-level evidence.

### M-18 — Extra relations
**Options:** (A) adopt all immediately; (B) retain V0 only; (C) include relations only with defined semantics and validators.  
**Recommend C.** Pilot generalizes, specializes, instance_of, implies, contradicts/incompatible_with and computed has_counterexample. Defer dual_to and part_of until a concrete model requires them. independent_of requires an actual proof of independence, not merely no stored edge.  
**Basis:** every canonical relation needs endpoint types, inverse semantics, cycle policy and tests.

### M-19 — Direction and inverse edges
**Options:** (A) store both directions; (B) store one canonical direction and derive inverse views; (C) duplicate only when independently asserted.  
**Recommend B.** Store one src–relation–dst record; derive inverse views in queries.  
**Basis:** prevents duplicate edges and update drift.

### M-20 — Transitivity and cycles
**Options:** (A) all dependencies transitive; (B) none transitive; (C) declare semantics per relation and validate subgraphs separately.  
**Recommend C.** Proof dependency closure may be transitive; symbol use and citation are not proof inheritance; supports/refutes are not transitive. Forbid cycles in the proof-dependency projection; permit conceptual cycles only when defined semantics allow them.  
**Basis:** transitivity is a relation property, not a graph-wide property.

### M-21 — Equivalence
**Options:** (A) one generic equivalent_to; (B) separate relations for logical equivalence/definitional equality/isomorphism/numerical agreement; (C) generic typed relation with basis and scope.  
**Recommend C.** Require equivalence_kind, assumptions/scope, method/proof and review decision. Numerical agreement on sampled points is not functional identity.  
**Basis:** one word otherwise hides mathematically different claims.

### M-22 — Supersedes
**Options:** (A) replaces entirely; (B) replaces within explicit scope; (C) same-record revision only.  
**Recommend B plus C.** Editorial change can be a revision; semantic replacement creates a new Assertion with supersedes and scope. Keep the old record.  
**Basis:** revised claims may only supersede within some assumptions or domains.

### M-23 — measured_by / tested_by
**Options:** (A) MathGraph edges; (B) only Scientific Graph; (C) experiment-owned cross-links and read-only views.  
**Recommend C.** Experiments, protocols and measurements belong to Experiment; MathGraph may display a projection from Assertion to relevant Run/Evidence.  
**Basis:** mathematical dependency must not be confused with empirical measurement.

### M-24 — Strength/confidence
**Options:** (A) legacy strong/weak/full ordinal; (B) universal numerical confidence; (C) evidence type, review and provenance fields without universal score.  
**Recommend C.** Domain-specific calibrated metrics may be added with named scale/version; preserve legacy values raw and uninterpreted.  
**Basis:** legacy strength may have meant source quality, extraction confidence or support strength; no common calibration exists.

### M-25 — Endpoint types and validation
**Options:** (A) application-only validation; (B) JSON Schema alone; (C) relation registry + database constraints + transactional validator.  
**Recommend C, fail closed.** Registry specifies src/dst types, required metadata, cardinality, inverse and cycle rules. Invalid proposals are rejected/quarantined, never silently active.  
**Basis:** SHACL is a useful shape-validation precedent; SQLite can enforce equivalent typed rules without adopting RDF.

### M-26 — qualifies
**Options:** (A) arbitrary claim-to-claim edge; (B) inline assumptions only; (C) Assertion is qualified by typed Assumption/Condition/Domain.  
**Recommend C.** Distinguish applicability restriction from logical proof dependency.  
**Basis:** a theorem's premise and a model's domain of application are related but not identical.

### M-27 — Who can support/refute in MathGraph?
**Options:** (A) any object can support anything; (B) only Proof/Counterexample in MathGraph; (C) mathematical proof in MathGraph, literature/empirical stance in Evidence.  
**Recommend C.** ProofRecord proves Assertion; CounterexampleRecord refutes Assertion. EvidencePassage links through Scientific Graph. MathGraph can show read-only aggregate evidence.  
**Basis:** empirical evidence does not prove a universal theorem; citation is not proof.

### M-28 — analogous_to / related_to
**Options:** (A) canonical free edges; (B) disallow; (C) exploratory candidate annotations.  
**Recommend C.** Keep outside the core logical vocabulary; require rationale and subtype of analogy; exclude from proof impact by default.  
**Basis:** useful discovery signal, but vague relation risks becoming an unvalidated garbage bin.

### M-29 — Dependencies on assumptions/axioms
**Options:** (A) JSON list; (B) graph edges only; (C) explicit graph dependencies plus Lean-reported dependencies.  
**Recommend C.** ProofRecord links to project assumptions/axioms and captures machine-extracted Lean declaration dependencies and axiom report.  
**Basis:** exposes dependence on unproven assumptions; #print axioms alone does not provide project-level conceptual dependencies.

### M-30 — Hyperedges and relation context
**Options:** (A) arbitrary JSON edge metadata; (B) general hypergraph; (C) first-class relation record with typed qualifiers/context.  
**Recommend C.** Store assumptions, conditions, model and scope as typed references from relation record; defer general hyperedges.  
**Basis:** retains inspectable context without introducing a second graph engine.

## 1.3 Statuses, proof and acceptance

### M-31 — Status axes
**Options:** (A) one overall status; (B) five V0 axes on Assertion; (C) minimal independent states owned by the relevant object.  
**Recommend C.** Lifecycle and review belong to records/proposals; formal verification belongs to each ProofRecord; empirical and literature evidence are owned by Scientific Graph and shown as read-only summaries.  
**Basis:** formal, empirical, literature and lifecycle are not one scale; proof status is per proof.

### M-32 — accepted vs lifecycle
**Options:** (A) accepted is lifecycle; (B) accepted is review; (C) lifecycle, review and validation are separate.  
**Recommend C.** Lifecycle: active/quarantined/superseded/orphan/archived. Review: proposed/reviewed/accepted/rejected. Verification: not_run/passed/failed/unknown per target artifact. An accepted catalogue record may still be a conjecture with no proof.  
**Basis:** catalog acceptance is not truth.

### M-33 — Meaning of accepted
**Options:** (A) accepted means true; (B) accepted means a person agrees; (C) accepted means record conforms to declared rules and is admitted to active workspace.  
**Recommend C.** Record exactly what was reviewed: identity, wording, scope, source, proof mapping or stance. Never expose accepted as an unqualified truth assertion.  
**Basis:** avoids false binary certainty.

### M-34 — Who may accept?
**Options:** (A) owner only; (B) record author; (C) role/capability-scoped authority with Main as workflow authority.  
**Recommend C, respecting DEC-0008.** No universal internal second reviewer. Main may accept within delegated capabilities; every proposal, verification and acceptance is a distinct event with actor and rationale. Owner can audit/change policy.  
**Basis:** mandatory dual control would contradict the current autonomy decision; provenance still needs distinct stages.

### M-35 — Acceptance with sorry/assumptions
**Options:** (A) forbid acceptance of such statements; (B) allow unrestricted acceptance; (C) accept as conjecture/conditional record but never as checked proof.  
**Recommend C.** Assertion may be admitted as hypothesis under explicit conditions; ProofRecord cannot be kernel_checked if sorryAx remains.  
**Basis:** Lean documents sorryAx as an axiom capable of proving arbitrary propositions.

### M-36 — formal_status
**Options:** (A) status only on Assertion; (B) status only on ProofRecord; (C) ProofRecord state plus derived Assertion summary.  
**Recommend C.** Each proof is independently checked; Assertion summary lists checked/failed/stale proof records without promoting the whole statement blindly.  
**Basis:** multiple formalizations can differ in toolchain, axioms and completeness.

### M-37 — Lean statuses and axioms
**Options:** (A) compiles boolean; (B) one enum; (C) staged verification plus structured report.  
**Recommend C.** Stages: absent, stated, elaborated, kernel_checked, failed, incomplete, stale. Capture sorryAx, native-evaluation axioms, custom axioms and standard axioms separately. Do not treat Classical.choice/propext/Quot.sound as automatic errors.  
**Basis:** compilation alone does not reveal incomplete dependencies; native evaluation has a distinct trust boundary.

### M-38 — Required lean_checked fields
**Options:** (A) Lean version/path only; (B) reproducible verification manifest; (C) CI badge only.  
**Recommend B.** Store Lean toolchain, mathlib revision, lakefile/lake-manifest hashes, repo commit/tree, file/module/declaration, source hash, command, #print axioms output, non-vacuity result, artifact hash, runner environment and time. CAS stores complete logs.  
**Basis:** Lake manifest pins transitive dependencies and should be version-controlled.

### M-39 — Informal ProofRecord
**Options:** (A) unrestricted prose; (B) citation only; (C) versioned derivation artifact with premises and review metadata.  
**Recommend C.** Allow informal proofs but label kind and review level; link exact source/document and assumptions. Never label as Lean kernel checked.  
**Basis:** mathematical progress must be representable before formalization, without conflating proof standards.

### M-40 — Computational evidence
**Options:** (A) numerical match is proof; (B) all computation is only hint; (C) typed computational result with reproducibility and scope.  
**Recommend C.** Distinguish kernel-checked proof term, exhaustive finite check, bounded numeric calculation, stochastic simulation and exploratory computation. Save seed, code commit, parameters, tolerances, runtime and hardware. Floating-point agreement alone is not universal proof.  
**Basis:** reproducible computation and mathematical proof are different epistemic products.

### M-41 — Empirical status
**Options:** (A) retain empirical axis in MathGraph; (B) move fully to Scientific Graph; (C) Scientific Graph owns it, MathGraph shows projection.  
**Recommend C.** Empirical support/refutation stays with datasets, methods and measurements; MathGraph displays references but leaves formal proof status untouched.  
**Basis:** sampling, uncertainty and measurement model are scientific evidence semantics.

### M-42 — Literature status
**Options:** (A) statuses on Assertion; (B) passages plus stance objects; (C) both with summary.  
**Recommend B with read-only summary in MathGraph.** Inspection belongs to a source version/passage; support relation belongs to a specific target claim.  
**Basis:** one paper can support one claim, refute another and only mention a third.

### M-43 — Truth axis
**Options:** (A) true/false/unknown; (B) scalar truth score; (C) no global truth axis.  
**Recommend C.** Show proof results, evidence, assumptions, source status, conflicts and lifecycle separately.  
**Basis:** avoids false precision and represents conditional/model-dependent statements.

### M-44 — Legacy status mapping
**Options:** (A) inherit established/hypothesis/refuted/bounded; (B) discard old values; (C) preserve raw values but recompute all current statuses.  
**Recommend C.** verified_agent remains a historical provenance label, not verification. The old human_confirmed empty list is not evidence of human approval.  
**Basis:** DEC-0019 and V0 explicitly reject status inheritance.

### M-45 — Legacy evidence strength
**Options:** (A) convert strong/weak/full into score; (B) discard; (C) keep raw plus re-evaluate selected items.  
**Recommend C.** Store legacy_strength_raw with source record; only create new verified stance after current evidence review.  
**Basis:** the old labels have no guaranteed common calibration.

### M-46 — accepted_with_assumptions / conditional
**Options:** (A) new lifecycle states; (B) boolean flag; (C) assumptions/scope are semantic links, lifecycle and review remain separate.  
**Recommend C.** Show “valid under assumptions A/B” as derived display, not as a new lifecycle status.  
**Basis:** conditionality belongs to statement meaning, not record lifecycle.

### M-47 — Contradictory accepted assertions
**Options:** (A) forbid two accepted records; (B) pick newest; (C) preserve both and expose conflict/contradiction view.  
**Recommend C.** Compare assumptions, domains, model versions and definitions before adjudication; preserve unexplained contradictions visibly.  
**Basis:** conflict may reveal missing scope conditions, not simple error.

### M-48 — Statement without proof/source
**Options:** (A) reject; (B) allow candidate hypothesis; (C) only Question.  
**Recommend B when author, scope, rationale and creation provenance exist; otherwise C.** Novel conjectures need not cite an external source, but their origin must be traceable.  
**Basis:** supports original research without allowing unattributed noise.

### M-49 — Question vs WorkItem
**Options:** (A) everything is WorkItem; (B) everything is Question; (C) Question is knowledge gap, WorkItem is action.  
**Recommend C.** A Question persists across multiple tasks and attempts; task closure does not automatically close the scientific gap.  
**Basis:** workflow state and epistemic problem are different records.

### M-50 — stale/outdated
**Options:** (A) cascade-refute all dependents; (B) ignore dependencies; (C) computed affected/stale view after revision events.  
**Recommend C.** Mark direct/transitive dependents as needs_review with reason; do not infer falsehood merely from changed premise.  
**Basis:** dependency change requires reassessment, not automatic refutation.

### M-51 — Superseded lifecycle
**Options:** (A) delete; (B) mutate same row; (C) preserve history and supersedes link with current projection.  
**Recommend C.** Default view shows active records; explicit history/as-of can inspect old, quarantined and superseded revisions.  
**Basis:** scientific corrections must remain auditable.

## 1.4 Identity, versions and provenance

### M-52 — ID scheme
**Options:** (A) hand-written prefixes only; (B) UUID; (C) internal opaque unique ID plus human aliases.  
**Recommend C.** Use stable UUIDv7 or ULID after library evaluation; optional short display key. Legacy C/F/L/DEF/EXP identifiers live in alias registry.  
**Basis:** prefixes collide and should not encode identity.

### M-53 — Content hash
**Options:** (A) canonical text; (B) whole DB row; (C) canonical semantic payload plus separate artifact hashes and stable ID.  
**Recommend C.** JCS/RFC 8785 + SHA-256 for JSON payload; exclude volatile identity/time/actor fields. Hash raw source bytes separately. JCS canonicalizes serialization, not mathematical meaning.  
**Basis:** deterministic imports require stable serialization; semantic equivalence requires separate validated logic.

### M-54 — Deduplication
**Options:** (A) manual only; (B) auto-merge exact/embedding matches; (C) automated candidates, merge/split only by explicit decision.  
**Recommend C.** Exact identifiers and hashes are strong signals; title/name/embedding/normalized formula are only candidate signals. Merge event records rationale, IDs, aliases and reversible mapping.  
**Basis:** same wording may have different assumptions; semantic similarity is not equivalence.

### M-55 — One Concept, multiple definitions
**Options:** (A) rewrite one definition; (B) create unrelated Concepts; (C) one Concept with multiple Definition Assertions/senses.  
**Recommend C.** Preserve distinct schools, domains and historical definitions; synonyms/translations are lexical labels with provenance.  
**Basis:** avoids silent changes to conceptual meaning.

### M-56 — Immutable records and history
**Options:** (A) mutable row only; (B) immutable row per every event; (C) mutable read projection backed by immutable revisions/events.  
**Recommend C.** Support as-of event sequence. Defer full bitemporal engine until a real valid-time query requires it.  
**Basis:** history and audit are essential; current projection keeps SQLite reads simple.

### M-57 — Mandatory provenance
**Options:** (A) same fields for every record; (B) URL/hash only; (C) shared minimum plus typed origin-specific fields.  
**Recommend C.** Common core: origin kind, actor/role, activity, UTC time, source/artifact ref, content hash, schema/revision. Imports add commit/tree/path/locator/extractor; providers add endpoint/query/page/cursor/license; Lean and Run add environment/manifests.  
**Basis:** PROV-O separates entity/activity/agent; a flat free-text provenance field is not queryable.

### M-58 — Exact legacy source commit/tree
**Options:** (A) one global commit; (B) importer default commit; (C) exact per-file snapshot provenance.  
**Recommend C.** Verify commit/tree/blob for each source file; record repository, commit, tree, path, blob SHA and computed content hash. kg and recovered snapshots may differ.  
**Basis:** a hardcoded default is not evidence that every file came from that commit.

### M-59 — Full source in CAS or locator only
**Options:** (A) copy every source; (B) hash+URL only; (C) store immutable bytes where permitted, otherwise locator/hash/access policy.  
**Recommend C.** Preserve own files and permitted provider payloads in CAS. Do not store paywalled/copyrighted full text without rights; retain lawful short quote, locator, hash and access metadata where allowed.  
**Basis:** reproducibility does not override copyright, license or provider terms.

### M-60 — Language and translations
**Options:** (A) one canonical language; (B) translate everything to English; (C) original plus separately versioned translations.  
**Recommend C.** Use BCP 47 tags. Translation records translator/model/tool version, time and review; it links to original and is never represented as verbatim source.  
**Basis:** preserves original scientific wording and supports Russian/English.

### M-61 — Legacy aliases
**Options:** (A) reuse old IDs as primary; (B) discard; (C) namespaced alias registry.  
**Recommend C.** Alias key = source namespace + raw identifier; store target, mapping status, snapshot and rationale. Multiple old IDs may map to one target; ambiguous mappings remain candidates.  
**Basis:** collisions and merges/splits cannot be expressed safely with a single legacy_id column.

### M-62 — Formula with no text / Lean name only
**Options:** (A) reject; (B) create complete formula with blank expression; (C) unresolved external declaration/reference candidate.  
**Recommend C.** Keep exact Lean module/name/commit and known metadata; label incomplete and do not treat as active formula Assertion until content is obtained.  
**Basis:** preserves a useful pointer without fabricating mathematical content.

## 1.5 Import, pilot and views

### M-63 — First MathGraph pilot
**Options:** (A) arbitrary 3–5 IDs; (B) largest legacy kinds; (C) adversarial fixture set covering semantic risks.  
**Recommend C.** Select after read-only source inspection: one definition, one conditional Assertion, one formula with domain/units, one Lean declaration and one evidence-linked claim. Old IDs such as DEF-11/C-001/F-* are candidates only until their bytes and meanings are checked.  
**Basis:** pilot must test the model, not just demonstrate easy migration.

### M-64 — Source import order
**Options:** (A) nodes.jsonl first; (B) primary authored claims/definitions/formula docs first; (C) import all archive content.  
**Recommend B.** Inventory first, then selected claims/definitions, formula docs, verified Lean declarations and finally evidence leads. nodes/graph/index/meta are cross-checks, not authority.  
**Basis:** consistent with V0 source hierarchy and DEC-0019.

### M-65 — Other legacy kinds
**Options:** (A) force every kind into MathGraph; (B) discard all non-claims; (C) classify by real semantics.  
**Recommend C.** formula → expression payload or unresolved reference; experiment → Experiment/Protocol/Run; archived_run → Run; evidence → passage/run-evidence candidate; correspondence → communication/provenance artifact; gap → persistent Question or ordinary WorkItem; unknown → quarantine.  
**Basis:** old kind is a serialization category, not proof of ontology.

### M-66 — Old evidence ready to import?
**Options:** (A) trust all; (B) discard all; (C) import as candidate and upgrade after source inspection.  
**Recommend C.** Exact quote + versioned source + reliable locator + hash permits revalidation; URL-only is a source lead; missing source/quote is quarantined.  
**Basis:** a link alone does not let a reviewer reproduce the passage.

### M-67 — nodes.jsonl / graph.json authority
**Options:** (A) generated graph is canonical; (B) authored claims/definitions are canonical; (C) source hierarchy plus reconciliation.  
**Recommend C with authored primary material first.** Generated dumps are derived cross-checks. Unexplained content found only in derived data becomes an audit candidate, not auto-promoted knowledge.  
**Basis:** derived exports may contain stale status or extractor artifacts.

### M-68 — Legacy scripts
**Options:** (A) execute migration scripts; (B) inspect source only; (C) clean-room port a tested subset.  
**Recommend B now; C only after independent tests.** Do not execute legacy kg.py/migrate.py/regress.py/run.sh. Record any borrowed mapping idea and source commit.  
**Basis:** archive is read-only and old format is explicitly non-canonical.

### M-69 — Accounting unit
**Options:** (A) every archive file; (B) every selected record/source/edge; (C) aggregate counts only.  
**Recommend B.** For each actually selected legacy object, edge or source, record imported/merged_into/quarantined/orphan/superseded/not_selected, reason and target. No full 1644-node accounting gate.  
**Basis:** DEC-0019 removed full-archive accounting as a prerequisite; accounting applies to actual imports.

### M-70 — Required Math CLI
**Options:** (A) all V0 commands immediately; (B) SQL only; (C) compact role-oriented views plus validate/proposal actions.  
**Recommend C.** V1 read views: list/show/search/depends/impact/evidence/questions/delta/validate. Mutation flow: proposal/revision/review/accept behind role checks. Preserve useful mzf math namespace.  
**Basis:** agent retrieval is the target; a graph GUI is not required.

### M-71 — Meaning of impact
**Options:** (A) ranking of importance; (B) direct dependents only; (C) explainable dependency closure classified by relation.  
**Recommend C.** Show direct/transitive impact, premise changes, proof dependencies and syntactic references separately; distinguish proven from heuristic relevance. Importance ranking is a separate optional feature.  
**Basis:** graph distance is not scientific importance.

### M-72 — delta/cursor
**Options:** (A) timestamps; (B) last object ID; (C) monotonic event sequence with stable event ID.  
**Recommend C.** Each page carries high-water sequence; subsequent request reads events after cursor. Timestamps remain provenance data, not ordering authority.  
**Basis:** clock skew and equal timestamps make timestamp-only deltas unreliable.

### M-73 — Graph and WorkItem
**Options:** (A) every graph write auto-creates task; (B) task auto-accepts graph record; (C) link explicit proposals and work items.  
**Recommend C.** Task may generate proposal; accepted record may trigger follow-up through Main policy. No hidden bidirectional side effects.  
**Basis:** knowledge lifecycle and task lifecycle must remain independent.

### M-74 — MathGraph in ContextBundle
**Options:** (A) whole graph on every bootstrap; (B) no automatic graph context; (C) relevant neighborhood plus delta cursor.  
**Recommend C.** Bootstrap supplies schema rules, active task-local objects, open conflicts/questions and last-seen cursor; deep neighborhoods are on demand. Report truncation and continuation cursor.  
**Basis:** full graph wastes context; no graph loses continuity.

### M-75 — Invariants and negative tests
**Options:** (A) happy-path only; (B) schema tests only; (C) golden, negative, property, migration and restore tests.  
**Recommend C.** Test no dangling refs; endpoint compatibility; no status escalation on import; no active invalid relations; no proof-dependency cycle; verified passage requires locator/hash; deterministic re-import; immutable revisions; merge requires decision; backup/restore; unauthorized acceptance.  
**Basis:** graph safety is defined by invalid cases as much as valid examples.

### M-76 — Embeddings
**Options:** (A) embeddings are evidence/edges; (B) discard entirely; (C) optional rebuildable retrieval index.  
**Recommend C.** Store model/version, preprocessing, source revision, index generation and score. Similarity only proposes candidates; never sets status or truth.  
**Basis:** vector similarity changes with model and is not scientific evidence.

### M-77 — RDF/OWL/JSON-LD/SKOS
**Options:** (A) RDF/OWL internally now; (B) prohibit interoperability; (C) typed internal model with later adapters.  
**Recommend C.** SQLite/C# stays canonical; add JSON/JSONL deterministic export. Consider PROV-O/JSON-LD/RO-Crate/Nanopub exports when a real consumer needs them. No OWL reasoner in V1.  
**Basis:** platform/scale do not justify another runtime; export mappings preserve interoperability.

### M-78 — V1 non-goals
**Options:** (A) implement all ambitions; (B) static minimal database; (C) explicit bounded core with extension seams.  
**Recommend C.** Defer full legacy migration, global citation mirror, truth scoring, RDF reasoner, automatic proof search, auto-merge, auto-acceptance, graph UI and full proof-step capture.  
**Basis:** protects scientific-contour delivery from speculative platform scope.

---

# 2. Scientific / Publication–Evidence Graph — every S-ID

## 2.1 Entities and boundaries

### S-01 — Required V1 entities
**Options:** (A) all listed entities now; (B) Work/WorkVersion/Citation/Passage/Stance only; (C) core plus provider snapshots and reduced author/venue refs.  
**Recommend C.** Core: Work, WorkVersion, ExternalIdentifier, ProviderSnapshot, Citation, EvidencePassage, StanceRelation. Experiment/Run stays in Experiment; Dataset/Software may start as typed external references.  
**Basis:** independent records should exist only where they have independent identity and lifecycle.

### S-02 — One graph or several
**Options:** (A) universal graph; (B) separate databases; (C) separate bounded contexts in one Workbench with typed xrefs.  
**Recommend C.** Publication/Citation, Evidence/Stance, MathGraph and Experiment remain logically distinct but transactionally linked.  
**Basis:** one database does not require one ontology.

### S-03 — Work vs WorkVersion
**Options:** (A) every version is separate Work; (B) one mutable Work; (C) Work groups verified related versions, each immutable.  
**Recommend C.** Preprint/published/revised/translated/retracted versions link only after identity review; preserve separate Work records if uncertain.  
**Basis:** DataCite version relations and OpenAlex work links demonstrate distinct version/notice semantics; title similarity is not identity proof.

### S-04 — External identifiers
**Options:** (A) DOI primary key; (B) OpenAlex ID primary; (C) local ID plus typed external identifier registry.  
**Recommend C.** DOI, arXiv, PMID/PMCID, OpenAlex, DataCite, URL and SWHID are aliases/locators with source and verification state.  
**Basis:** providers can be incomplete, conflicting or refer to versions/supplements.

### S-05 — Internal Work ID
**Options:** (A) DOI as DB key; (B) generated local ID; (C) stable local opaque ID plus external aliases.  
**Recommend C.** Canonical locator is a preferred URL, not identity.  
**Basis:** works without DOI and erroneous metadata must remain representable.

### S-06 — Authors
**Options:** (A) inline names only; (B) global researcher graph; (C) ordered WorkAuthor relation plus optional Author identity.  
**Recommend C.** Preserve displayed names and order per version; attach ORCID/other identifier and affiliation snapshots where available. Do not merge name-only identities automatically.  
**Basis:** author disambiguation is uncertain and not needed for first evidence workflow.

### S-07 — Venues
**Options:** (A) detailed venue/publisher hierarchy; (B) raw text only; (C) minimal Venue metadata with provider provenance.  
**Recommend C.** Keep name/type/publisher/IDs where available. Peer-review state is not inferred solely from venue.  
**Basis:** venue metadata aids discovery but is not a truth score.

### S-08 — Citation vs stance
**Options:** (A) citation is support; (B) no relationship; (C) separate relation classes and views.  
**Recommend C.** Citation is Work→Work. Stance is Passage/RunEvidence→specific Assertion/Claim. A citation may create a lead, never a support relation automatically.  
**Basis:** CiTO captures citation intent between works, not evidence for a specific claim.

### S-09 — mentions / cited_as
**Options:** (A) full mention graph; (B) omit; (C) optional low-authority annotation.  
**Recommend C.** Store only where useful for discovery, with exact locator and extractor provenance; exclude from support and impact by default.  
**Basis:** high-volume mention data is useful but weakly evidential.

## 2.2 Providers and snapshots

### S-10 — Provider order
**Options:** (A) OpenAlex only; (B) Crossref only; (C) complementary adapters by role.  
**Recommend C:** Crossref for DOI/member-deposited metadata and update relations; OpenAlex for discovery, citation/link graph and formalization links; arXiv for preprints; DataCite for dataset/software records. Europe PMC is an early second wave if biology corpus requires it; OpenCitations later.  
**Basis:** coverage and authority vary by provider; current OpenAlex link docs provide typed formalization and pull-notice links.

### S-11 — Snapshot unit
**Options:** (A) full API response; (B) normalized row only; (C) immutable raw response per request/page plus normalized projection.  
**Recommend C.** Save provider, endpoint, sanitized query, cursor/page, retrieval time, adapter version, raw hash/ref, status, license/cost and completeness.  
**Basis:** permits reproducible reprocessing when provider schemas or adapters change.

### S-12 — Rate limit, keys and cost
**Options:** (A) store provider rules in graph; (B) ad hoc retry; (C) adapter policy and external secret handling.  
**Recommend C.** Secrets stay outside DB/CAS/logs. Adapter implements timeout, backoff, Retry-After, user-agent/contact, request budget and paid-call approval; snapshot records partial/blocked/empty response.  
**Basis:** limits and terms change; they are operational policy, not scientific facts.

### S-13 — Search attempts
**Options:** (A) successful works only; (B) missing row means not found; (C) explicit SearchAttempt/ProviderQuery record.  
**Recommend C.** Distinguish not_searched, no_match, provider_error, blocked, partial, ambiguous and match_found. Store query/filter/date and rank as provider metadata only.  
**Basis:** negative search results require coverage context.

### S-14 — Refresh policy
**Options:** (A) overwrite; (B) never refresh; (C) immutable snapshots plus current projection.  
**Recommend C.** Refresh on triggers or bounded schedule; create new snapshot and diff event; retain historical metadata and notices.  
**Basis:** publications, corrections and retractions evolve.

### S-15 — Full text storage/licensing
**Options:** (A) download all PDFs; (B) metadata only; (C) policy-aware storage based on rights and source.  
**Recommend C.** Default to metadata/locator. Store full text only if license/permission permits. Record rights, access, retention, retrieval date and allowed uses; do not infer redistribution rights from public URL.  
**Basis:** reproducibility and copyright/provider terms must both be respected.

### S-16 — Paywall and abstract-only
**Options:** (A) exclude; (B) abstract = full text; (C) explicit access levels per inspected material.  
**Recommend C.** metadata_only, abstract_read, fragment_read, full_text_examined, secondary_only, inaccessible. An abstract passage supports only what it directly says.  
**Basis:** paywall does not make metadata worthless, but abstract is not methods/results inspection.

## 2.3 Evidence, passage and stance

### S-17 — EvidencePassage granularity
**Options:** (A) sentence; (B) whole page/section; (C) smallest sufficient context-bearing passage with stable compound locator.  
**Recommend C.** Quote plus WorkVersion/source artifact, page/section/paragraph/figure/table/supplement ID and optional offsets. For figure/table include caption/legend and cell/region where needed.  
**Basis:** one sentence can omit context; whole page is too broad.

### S-18 — Quote normalization/hash
**Options:** (A) normalize and overwrite; (B) raw quote only; (C) immutable original plus separately normalized/OCR/translated representation.  
**Recommend C.** Hash exact quote and source bytes, record encoding/locator/extraction version. OCR requires tool/version and review status; translation has a separate hash.  
**Basis:** reviewers must reproduce exactly which words were inspected.

### S-19 — Stance vocabulary
**Options:** (A) only supports/refutes; (B) many untyped relation names; (C) small controlled vocabulary separating epistemic stance from rhetorical/use relations.  
**Recommend C.** Core stance: supports, refutes, qualifies/limits, contradicts, reports_no_effect, replicates, fails_to_replicate. Non-stance relations: uses, defines, mentions. Validate target kinds.  
**Basis:** failed replication is not necessarily logical refutation; mention/use is not support.

### S-20 — Prevent citation status escalation
**Options:** (A) citation gives weak support; (B) never process citations; (C) citation creates candidate discovery only.  
**Recommend C.** No Citation→verified stance path. Passage/target interpretation needs an explicit proposal and review.  
**Basis:** citation counts or links do not prove an assertion.

### S-21 — decision_delta
**Options:** (A) mandatory for each passage; (B) delete; (C) optional structured decision impact.  
**Recommend C.** Keep assumption/prediction/counterexample/queue/none and explanation; include before/after references where a real decision changes.  
**Basis:** gives traceability without pretending every mention changes the research plan.

### S-22 — Verified stance criteria
**Options:** (A) quote+locator; (B) always two independent sources; (C) evidence-tiered checks and review provenance.  
**Recommend C.** Minimum: inspected source version, quote checked against source, stable locator, source+quote hashes, explicit target mapping, rationale and verifier. Second reviewer is risk-based, not universal; authoring and verification are separate recorded events.  
**Basis:** universal second review conflicts with DEC-0008; quote/hash alone does not validate interpretation.

### S-23 — verified vs accepted
**Options:** (A) same status; (B) verified means truth; (C) separate verification of relation and acceptance into active graph.  
**Recommend C.** Verified is scoped to a passage-target stance; accepted is workflow admission. Neither means global truth.  
**Basis:** explicit scope avoids status inflation.

### S-24 — Conflicting sources
**Options:** (A) pick strongest; (B) merge conclusions; (C) preserve opposing stances and expose conflict view.  
**Recommend C.** Compare population, model, method, conditions and version; do not auto-adjudicate by venue, date, citation count or LLM confidence.  
**Basis:** conflict may reveal genuine boundary conditions or method differences.

### S-25 — Retraction/erratum
**Options:** (A) delete work and passages; (B) freeze status forever; (C) preserve history and update current validity projection.  
**Recommend C.** Model retraction, withdrawal, removal, correction, erratum and expression-of-concern only where source provides the notice. Emit event and mark related stances for reassessment; never erase history.  
**Basis:** notice does not logically negate every statement in the work.

### S-26 — Multilingual quotes
**Options:** (A) English-only; (B) source language only; (C) original plus separately attributed translations.  
**Recommend C.** Original remains authoritative locator; translation links to it and stores language, author/model, version and review. Translation is not independent evidence.  
**Basis:** retains fidelity while supporting multilingual research.

### S-27 — Secondary sources and webpages
**Options:** (A) ban all secondary sources; (B) treat equally with primary; (C) allow with source-kind and access tier.  
**Recommend C.** Reviews/textbooks/webpages can orient or synthesize; primary sources preferred for methods/results. Blogs and LLM text are leads unless independently verified. Require attribution/version/retrievability.  
**Basis:** secondary sources are useful but source distance must remain visible.

### S-28 — Peer-review/preprint
**Options:** (A) map peer review to quality score; (B) ignore; (C) separate publication-process metadata.  
**Recommend C.** Track preprint/published/peer_reviewed/revised/retracted with timestamp/provenance. Do not translate peer review into verified or truth.  
**Basis:** publication process and evidence validity are independent.

### S-29 — Passage and Run
**Options:** (A) runs are publications; (B) copy run output into passage; (C) Experiment owns Run and evidence links to exact artifact.  
**Recommend C.** RunManifest owns protocol/environment/seed/input/output; RunEvidence points to artifact hash/locator and a stance. README summary is not the raw output.  
**Basis:** prevents duplicated run data and supports reproducibility.

### S-30 — Negative results and failed replications
**Options:** (A) discard non-support; (B) automatically refute; (C) first-class outcome/stance with design, power and scope.  
**Recommend C.** Distinguish tested, null/no effect, inconclusive, failed replication and refutation. Require protocol, sample/power/measurement context and artifact.  
**Basis:** mitigates publication bias without overinterpreting null results.

## 2.4 Local results and legacy Scientific

### S-31 — Local findings/reports
**Options:** (A) pretend they are external publications; (B) every report is a passage; (C) ResearchOutput/LocalFinding linked to claims, runs and artifacts.  
**Recommend C.** Local finding is its own authored, versioned output; passages/data link to it. Later publication can link to external Work without merging identities.  
**Basis:** internal report is neither necessarily a paper nor a source quote.

### S-32 — FINDING/EXP/archived_run
**Options:** (A) all become Work; (B) all become Run; (C) map by artifact semantics.  
**Recommend C.** FINDING → LocalFinding/ResearchOutput; EXP design → Protocol/Experiment; concrete execution → Run; archived_run → historical Run candidate. Reuse blob hashes to avoid duplicate bytes.  
**Basis:** legacy IDs reflect workflow, not necessarily entity type.

### S-33 — Recovered LAWS-FROM-LITERATURE
**Options:** (A) import as canonical laws; (B) discard; (C) quarantine as synthesis/lead list and re-extract selected items from primary sources.  
**Recommend C.** Preserve old document hash and citation trail; inspect each chosen primary source, extract passage, reconstruct scope and create a fresh assertion.  
**Basis:** synthesis is not primary evidence and its statuses do not transfer.

### S-34 — L- records/literature schema
**Options:** (A) every L ID becomes Work; (B) every L ID is a passage; (C) classify candidate Work/WorkVersion/source lead and preserve alias.  
**Recommend C.** Access/inspection/bibliographic fields are historical metadata; duplicate_of/downgrade_reason become review leads, not automatic merge or current evidence state.  
**Basis:** one legacy record may combine bibliographic and passage semantics.

### S-35 — candidates/bridges/paths/conflicts/reachability
**Options:** (A) import as truth; (B) discard; (C) candidate hints and recompute.  
**Recommend C.** Keep derived snapshots for audit and queue generation only. Accepted relations must be rebuilt from primary source and fresh provenance.  
**Basis:** old derivations may depend on obsolete schema, rules or embeddings.

### S-36 — literature-overrides
**Options:** (A) trust; (B) discard; (C) preserve as historical decisions and re-review.  
**Recommend C.** Keep original override, author/automation identity, reason and commit; no semantic effect transfers until understood.  
**Basis:** overrides may contain valuable corrections or unexplained automation.

### S-37 — L-xxx to C/F links
**Options:** (A) make them verified stance; (B) keep aliases only; (C) create candidates and verify source passage and target.  
**Recommend C.** Resolve WorkVersion, locator, quote and target meaning; absent locator remains a citation/source lead.  
**Basis:** old links do not necessarily meet current stance evidence requirements.

### S-38 — Required CLI
**Options:** (A) build full library interface; (B) SQL/MCP only; (C) minimum role-facing views.  
**Recommend C.** V1: works/search/show/versions/citations/evidence/stance/proposals/conflicts/delta/provider status with cursors. No GUI until use-case proves value.  
**Basis:** the literature agent needs retrieval and proposal flow, not a dashboard.

### S-39 — Literature agent permissions
**Options:** (A) all write authority; (B) read-only; (C) sources/passages/candidate stance only.  
**Recommend C.** Agent may create Work/WorkVersion/ProviderSnapshot/EvidencePassage and candidate stance; cannot change MathObject assumptions/status, queue priorities or owner goals.  
**Basis:** matches Publication/Evidence V0 and role boundaries.

### S-40 — Metadata vs evidence acceptance
**Options:** (A) ingest and accept everything atomically; (B) require human second reviewer universally; (C) separate ingestion, interpretation and acceptance stages.  
**Recommend C.** Provider adapter writes attributed snapshot; literature role proposes stance; Main/authorized role accepts. Additional review for high-impact cases, not a mandatory global gate.  
**Basis:** metadata and scientific interpretation differ; DEC-0008 excludes mandatory internal reviewer.

### S-41 — First-year scale
**Options:** (A) mirror all OpenAlex; (B) hand-curate only; (C) task/topic ego-graph bounded by demand.  
**Recommend C.** Start with active research questions, relevant citing/cited neighborhood and data/software. Measure actual scale/latency before considering another DB.  
**Basis:** global ingestion increases cost and noise without improving current tasks.

### S-42 — Metrics
**Options:** (A) none; (B) one composite score; (C) separate operational and quality metrics.  
**Recommend C.** Track passage-to-target precision by spot audit, locator precision, quarantine reasons, correction/retraction lag, source coverage, decision deltas, retrieval latency and usage. Report denominators; do not optimize for acceptance rate.  
**Basis:** adoption alone rewards volume; precision alone hides poor coverage.

### S-43 — Scientific Graph non-goals
**Options:** (A) universal scholarly KG; (B) metadata library only; (C) evidence-first bounded publication graph.  
**Recommend C.** Defer global citation mirror, truth ranking, broad scraping, automated scientific adjudication, paywall bypass, storing all PDFs, RDF reasoning runtime, recommendation ranking and full graph UI.  
**Basis:** V1 objective is traceable evidence for current research.

---

# 3. Shared system — every X-ID

### X-01 — Storage
**Options:** (A) same SQLite; (B) separate SQLite per graph; (C) graph DB/RDF store.  
**Recommend A.** One Workbench database with bounded-context tables, typed xrefs and FKs; CAS stores large immutable bytes.  
**Basis:** DEC-0001/V0 already establish SQLite; SQLite supports recursive CTE and FTS5.

### X-02 — Fate of V0 tables
**Options:** (A) permanent compatibility; (B) drop immediately; (C) prototype tables replaceable through migration and backup.  
**Recommend C.** Preserve snapshot/backup and dependent-code inventory; rebuild or migrate only through tested procedure.  
**Basis:** V0 is a skeleton, but recoverability remains mandatory.

### X-03 — CLI names
**Options:** (A) freeze every V0 command; (B) freely rename; (C) stable namespace, revise semantics before V1 freeze.  
**Recommend C.** Keep useful mzf math/lit command roots and aliases; document contract version.  
**Basis:** agent interface stability matters, but premature freeze would preserve wrong semantics.

### X-04 — IDs and aliases
**Options:** (A) one human-prefix namespace; (B) unrelated IDs per graph; (C) global opaque IDs + typed aliases.  
**Recommend C.** Stable internal IDs, namespace-qualified aliases and typed cross references.  
**Basis:** avoids collisions and supports many external identifiers per entity.

### X-05 — Time model
**Options:** (A) mutable current only; (B) full bitemporal engine; (C) immutable revisions/events plus current projection.  
**Recommend C.** Track source/valid time where meaningful and system-recorded time; event sequence supports as-of reads. Defer full bitemporal queries.  
**Basis:** audit needs history; SQLite implementation should remain proportional.

### X-06 — Shared provenance
**Options:** (A) flat JSON blob; (B) URL/hash only; (C) common core plus typed origin-specific detail.  
**Recommend C.** Core: origin kind, actor/role, activity, recorded time, source/artifact ref, content hash and schema/revision. Extend for imports, provider calls, Lean and runs.  
**Basis:** PROV-O's Entity/Activity/Agent model; typed provenance is queryable.

### X-07 — Write authority
**Options:** (A) agent direct DB writes; (B) Main-only; (C) role-scoped application service with proposals and explicit acceptance.  
**Recommend C.** No agent direct writes to DB; CLI/MCP calls shared service carrying actor, role, capability and task.  
**Basis:** centralizes authorization and invariant checks.

### X-08 — AI attribution
**Options:** (A) store all prompts; (B) model name only; (C) minimum reproducibility metadata with privacy controls.  
**Recommend C.** Provider/model/deployment version, tool/adapter version, actor/role, task/session reference, prompt-template hash when material, timestamps and artifact hashes. No secrets or unrelated private conversation.  
**Basis:** provenance requires attribution but full logs can leak sensitive material and are not always reproducible.

### X-09 — ContextBundle
**Options:** (A) full graph; (B) manual lookup only; (C) task-local neighborhood, compact summaries and delta cursor.  
**Recommend C.** Include relevant assertions, assumptions, checked proofs, evidence/conflicts and high-water cursor; disclose truncation and allow paging.  
**Basis:** continuity without wasting agent context.

### X-10 — CLI/MCP parity
**Options:** (A) duplicate logic; (B) MCP direct SQL; (C) one service exposed through both adapters.  
**Recommend C.** Same authorization, validation, pagination and audit behavior; begin with read/validate/propose, role-gated acceptance.  
**Basis:** prevents interface drift and database bypass.

### X-11 — CodeGraph/MathGraph/SciGraph
**Options:** (A) merge all nodes; (B) string IDs only; (C) typed cross-references with canonical ownership.  
**Recommend C.** Lean declaration→ProofRecord; source symbol→code artifact; Work/Passage→claim; Run→Experiment; model→implementation/protocol.  
**Basis:** different source domains need their own validators and revision semantics.

### X-12 — Task/WorkItem links
**Options:** (A) every task is a graph node; (B) no link; (C) WorkItem references proposals/results.  
**Recommend C.** Closing task does not accept Assertion; accepted record may spawn new task only through Main policy.  
**Basis:** work tracking and scientific knowledge are separate lifecycles.

### X-13 — Audit/integrity
**Options:** (A) audit only important changes; (B) giant raw DB dump per event; (C) append-only semantic events with artifact hashes.  
**Recommend C.** Store event, actor, target revision, before/after hash, rationale, sequence, time and schema version; verify event chain and CAS refs after restore.  
**Basis:** integrity and provenance without duplicating raw files in event log.

### X-14 — Import/export
**Options:** (A) Markdown only; (B) DB only; (C) deterministic JSONL packages/manifests plus generated Markdown views.  
**Recommend C.** Versioned schemas, stable normalization, mapping manifest, round-trip tests; add RO-Crate/JSON-LD adapters when needed.  
**Basis:** machine portability and human review.

### X-15 — Untrusted sources
**Options:** (A) source text can instruct agents; (B) strip all external text; (C) treat content as untrusted data and never execute it.  
**Recommend C.** Sanitize display; no code execution from graph text; paper/PDF instructions never override system policy. Extracted code requires explicit run authorization and artifact policy.  
**Basis:** prompt injection is a data-boundary problem.

### X-16 — Licenses/access
**Options:** (A) store all public text; (B) metadata only; (C) per-artifact rights/access/retention policy.  
**Recommend C.** Record rights holder, license, allowed operations, access level and policy revision; default to minimum necessary. Public URL is not redistribution permission.  
**Basis:** protects durable research operations.

### X-17 — Language
**Options:** (A) English-only; (B) translated canonical text; (C) original plus language-tagged derivative forms.  
**Recommend C.** Use BCP 47; separate translation, transliteration and search normalization; preserve original title/quote.  
**Basis:** avoids losing original scientific meaning while supporting Russian/English.

### X-18 — Tests
**Options:** (A) schema unit tests; (B) live API tests only; (C) golden, negative, property, migration and restore tests.  
**Recommend C.** Include conflicting evidence, retraction, duplicate candidates, missing locator, sorryAx, missing manifest, unauthorized mutation, deterministic re-import and round-trip. Keep live provider smoke tests bounded and separate.  
**Basis:** external APIs are unstable fixtures; negative tests enforce semantic invariants.

### X-19 — Performance/graph DB threshold
**Options:** (A) introduce graph DB now; (B) promise SQLite forever; (C) benchmark representative workloads and set trigger thresholds.  
**Recommend C.** Measure import throughput, p50/p95 query latency, recursive depth, DB/CAS size, write contention, backup time, context latency. Prototype another DB only when measured limits are exceeded.  
**Basis:** graph-shaped data alone is not justification for another runtime.

### X-20 — V1 freeze
**Options:** (A) freeze after prose review; (B) freeze after coding; (C) freeze after schema, validator and end-to-end pilot pass.  
**Recommend C.** Require relation registry, status definitions, role matrix, provenance/revision rules, golden/negative fixtures, migration/restore, deterministic round-trip, CLI/MCP parity and pilot source→passage→stance→Assertion→ProofRecord.  
**Basis:** schema semantics are not validated until implemented.

### X-21 — Role context
**Options:** (A) everyone sees all; (B) strict silos; (C) shared project core plus role-specific views.  
**Recommend C.** All roles receive project goal/queue read-only; Math sees proofs/assumptions; Literature sees works/passages and read-only targets; Lab sees protocols/runs; Main sees integrated conflicts/impact.  
**Basis:** consistent with DEC-0012, while reducing context overload.

### X-22 — Success criteria
**Options:** (A) graph size; (B) adoption only; (C) independent retrieval, integrity, evidence and decision metrics.  
**Recommend C.** Measure dangling refs, schema violations, locator precision, deterministic hashes, retrieval latency, stale impact detection, proposal cycle time and decision utility. No composite truth score.  
**Basis:** a large graph can still be misleading or unusable.

---

# 4. Legacy archive — every L-ID

### L-01 — Read-only boundary
**Options:** (A) execute old tools; (B) never inspect; (C) read/inspect only, no old runtime.  
**Recommend C.** marfagenez1 remains immutable; recovered-historical-intake remains quarantine; never execute legacy scripts.  
**Basis:** DEC-0002/0019.

### L-02 — Legacy statuses
**Options:** (A) inherit statuses; (B) discard all raw values; (C) preserve raw but recompute current status.  
**Recommend C.** No current review/formal/evidence state is inherited. verified_agent is historical provenance only.  
**Basis:** DEC-0019 and empty human_confirmed field in old metadata.

### L-03 — Legacy kind mapping
**Options:** (A) map by old kind name; (B) import claims only; (C) classify by semantics.  
**Recommend C.** claim→Assertion candidate; definition→Concept+Definition Assertion; formula→expression payload/ref; experiment→Experiment/Protocol/Run; evidence→Passage/RunEvidence candidate; archived_run→Run; correspondence→communication provenance; gap→Question or WorkItem. Unknown→quarantine.  
**Basis:** old categories are heterogeneous and may be derived.

### L-04 — Legacy relations
**Options:** (A) activate all 18; (B) discard all; (C) preserve raw relation and map only after semantic validation.  
**Recommend C.** qualifies/uses/derived_from/supersedes may map after endpoint checks; supports/refutes remain candidates until evidence verification; tested_in/has_data/generated_by/replicates belong to Experiment/Provenance; bridges/maps_to/analogous_to remain exploratory.  
**Basis:** relation labels cannot be mechanically renamed.

### L-05 — epistemic and verified_agent
**Options:** (A) migrate as current status; (B) discard; (C) preserve raw and re-evaluate selected objects.  
**Recommend C.** Keep legacy_epistemic_raw and legacy_provenance_raw; never map established→accepted, refuted→refuted or verified_agent→verified.  
**Basis:** no current verification contract exists for those old labels.

### L-06 — Legacy context fields
**Options:** (A) one untyped JSON blob; (B) normalize all fields immediately; (C) raw payload plus pilot-driven normalization.  
**Recommend C.** Preserve source bytes/hash; normalize scope/parameters/conditions/model/task/design/falsification only where pilot needs them; unknown fields remain namespaced raw metadata.  
**Basis:** avoids data loss and premature schema complexity.

### L-07 — Legacy evidence entries
**Options:** (A) all ready as Passage; (B) none usable; (C) quality-tiered revalidation.  
**Recommend C.** Exact quote+source version+locator+hash becomes candidate for inspection; URL alone is a source lead; no source/quote is quarantine.  
**Basis:** new EvidencePassage requires reproducible location.

### L-08 — lines/communities/labels
**Options:** (A) adopt as canonical taxonomy; (B) drop; (C) preserve as namespaced legacy tags.  
**Recommend C.** Convert only when a controlled vocabulary is justified by pilot retrieval use.  
**Basis:** old labels may encode an earlier workflow rather than stable scientific categories.

### L-09 — Old Lean fields
**Options:** (A) trust lean=true/name; (B) discard; (C) preserve historical pointers and recheck selected declarations.  
**Recommend C.** Store source hash, name, toolchain if known and source commit as historical; recompile against pinned stable Lean/mathlib before creating checked ProofRecord.  
**Basis:** Lean validation is toolchain-specific.

### L-10 — L- records
**Options:** (A) every L is Work; (B) every L is passage; (C) classify Work/WorkVersion/source lead after inspection.  
**Recommend C.** Keep L ID alias; bibliographic fields may seed Work; inspection/access remain historical provenance; duplicate/downgrade are review candidates.  
**Basis:** old records may mix work identity and evidence inspection.

### L-11 — recovered-historical-intake
**Options:** (A) ingest all; (B) ignore forever; (C) keep quarantined, sample after V1 pilot.  
**Recommend C.** Revisit selected high-value claims against primary sources only after new schema works. Preserve snapshot hash/commit.  
**Basis:** DEC-0019 says it is reference/quarantine, not active root.

### L-12 — Derived candidates/bridges/paths
**Options:** (A) import as truth; (B) delete; (C) hints only, recompute from primary sources.  
**Recommend C.** Use only to seed candidate review; each accepted relation gets new evidence and provenance.  
**Basis:** derived files may depend on old schema or embeddings.

### L-13 — Runs/lab/results/findings
**Options:** (A) all are Work; (B) all are Evidence; (C) classify protocol, Run, artifact and finding separately.  
**Recommend C.** Preserve run manifests where complete; otherwise historical Run with explicit missing fields. Result artifacts link to Run; FINDING becomes ResearchOutput; reuse identical CAS blobs.  
**Basis:** process, output and interpretation are different objects.

### L-14 — Old IDs
**Options:** (A) make old IDs primary; (B) delete; (C) namespaced alias registry.  
**Recommend C.** Persist alias for imported/merged/quarantined referenced objects; do not create active entities for unused IDs.  
**Basis:** backward traceability without old schema authority.

### L-15 — Commit/tree ambiguity
**Options:** (A) select one listed SHA globally; (B) trust importer default; (C) verify per-file blob provenance.  
**Recommend C.** Resolve commit/tree/blob for each imported file; record repo, commit, tree, path, blob SHA and calculated byte hash.  
**Basis:** listed snapshots may differ; provenance must be verifiable at file level.

### L-16 — embeddings.bin
**Options:** (A) import as evidence; (B) delete; (C) keep optional/rebuildable retrieval artifact only.  
**Recommend C.** Never use vector values as graph truth. If reused, record model, dimensions, preprocessing, source IDs and index generation.  
**Basis:** embedding similarity is model-dependent retrieval, not evidence.

### L-17 — Accounting statuses
**Options:** (A) full archive accounting is a gate; (B) no accounting; (C) account for every selected item only.  
**Recommend C.** Manifest per selected old record/source with imported/merged_into/quarantined/orphan/superseded/not_selected, reason, target and event.  
**Basis:** DEC-0019 explicitly removes full 1644-object reconciliation as a prerequisite.

### L-18 — Can V0 tables be cleared?
**Options:** (A) drop immediately; (B) keep forever; (C) disposable prototype with tested backup/migration/rebuild.  
**Recommend C.** V0 graph tables may be replaced after inventory of code dependencies and verified DB backup/restore; never delete active data as an untested shortcut.  
**Basis:** V0 is non-canonical, but recoverability and migration provenance matter.

### L-19 — Old AGENTS/GOAL/docs reading
**Options:** (A) don't read; (B) current policy; (C) historical reference only.  
**Recommend C.** Use for understanding legacy records, label source path/commit and never apply old instructions to active root.  
**Basis:** archive has context value, not operational authority.

### L-20 — PR #125/#120 and old audits
**Options:** (A) revive; (B) delete; (C) keep as frozen archive, reuse only independently validated ideas.  
**Recommend C.** Do not reactivate old off-target branches/audits; restate rationale and retest any reused proposal in current architecture.  
**Basis:** DEC-0019 and archive disposition.

---

# 5. Consolidated target design

## 5.1 Bounded contexts and canonical ownership

| Context | Owns | Does not own |
|---|---|---|
| MathGraph | Concepts, Assertions, assumptions, definitions, ProofRecords, counterexamples, mathematical dependencies | Provider metadata, full texts, experimental raw outputs |
| Publication | Works, versions, external IDs, authors/venues, citations, provider snapshots | Truth or support status of scientific claims |
| Evidence | Passages, RunEvidence, stance relations, source inspection and conflicts | Lean proof checking or task lifecycle |
| Experiment | Protocol, Experiment, RunManifest, measurements and outputs | Bibliographic identity or claim acceptance |
| CodeGraph | Source symbols, files, declaration mapping and build snapshot | Mathematical validity or empirical evidence |
| Workbench | IDs, revisions, roles, events, queries, cross-references and task integration | Unbounded domain interpretation |
| CAS | Immutable source and output bytes by hash | Ontology, search and status semantics |

## 5.2 End-to-end pilot chain

1. ProviderSnapshot or authored source creates Work/WorkVersion.
2. Inspected version yields EvidencePassage with exact quote, locator and source hash.
3. Passage is linked to a Scientific Claim or MathGraph Assertion through candidate StanceRelation.
4. Authorized Main workflow verifies the mapping and records a review event.
5. Assertion may have ProofRecords; a Lean proof points to exact declaration, source revision and Lake manifest.
6. Run/Experiment provides separate empirical evidence, never automatic formal proof.
7. New source version/retraction emits events and a reassessment view, not destructive edits.

## 5.3 Proposed minimum V1 entity set

**Must-have:** Concept, Assertion, Assumption, ProofRecord, CounterexampleRecord, Question, Work, WorkVersion, ExternalIdentifier, ProviderSnapshot, Citation, EvidencePassage, StanceRelation, typed Experiment/Run references, Revision, ProvenanceActivity, CrossReference, Proposal, Event.

**Defer:** global Author disambiguation, detailed Venue hierarchy, general hypergraph, global citation mirroring, canonical vector store, truth score, OWL reasoning runtime.

## 5.4 Independent status ownership

| Concern | Owner | Illustrative values |
|---|---|---|
| Lifecycle | Entity/Revision | candidate, active, quarantined, superseded, orphan, archived |
| Review | Proposal/Assertion/Relation | proposed, reviewed, accepted, rejected |
| Proof verification | ProofRecord revision | absent, stated, elaborated, kernel_checked, failed, incomplete, stale |
| Passage inspection | EvidencePassage | not_accessed, metadata_only, abstract_read, fragment_checked, full_text_examined |
| Stance verification | StanceRelation revision | candidate, verified, rejected, needs_reassessment |
| Publication status | WorkVersion | preprint, published, corrected, retracted, withdrawn, removed |
| Experiment outcome | Run | use existing OUTCOME-TAXONOMY |

Do not create a composite truth score.

---

# 6. Owner decisions vs decisions Main can make

## 6.1 Semantic/authority decisions to confirm

1. **Acceptance:** accepted means admitted/curated record, not truth.
2. **Authority:** role-scoped Main acceptance without universal second-reviewer gate, consistent with DEC-0008.
3. **Boundary:** mathematical assertions and empirical scientific claims remain distinct but linked.
4. **Legacy:** no old epistemic/review status is inherited; selected content is revalidated.
5. **Rights:** full-text snapshots only with documented license/permission; metadata/locators are default.
6. **Formalization:** Lean formalization is a linked ProofRecord, not automatic equivalence or proof of an entire paper.
7. **Non-goals:** no global citation mirror, RDF reasoner, truth ranking, auto-merge or automatic acceptance in V1.

Record as DEC changes only if they modify existing commitments or reserve new authority to the owner.

## 6.2 Technical choices Main can settle after tests

Exact table names/indexes; UUIDv7 vs ULID; JCS/hash domain separation; inverse-edge queries; recursive CTEs; provider retry/backoff; FTS tokenizer; migration mechanics; CLI aliases; JSON Schema and validator implementation; fixture layout.

Document long-lived interface changes as ADRs. No owner form is needed for routine SQL or implementation choices.

---

# 7. Recommended sequence

1. Draft MATHGRAPH-V1 and PUBLICATION-EVIDENCE-GRAPH-V1; leave semantic disagreements explicitly OPEN.
2. Build relation registry, status definitions and role matrix.
3. Add validators and golden/negative fixtures before population.
4. Implement one SQLite vertical slice with CLI/MCP, proposals, review events, revisions and CAS.
5. Run pilot: source→passage→stance→Assertion→ProofRecord; add a counterexample/conflict case and a RunEvidence case.
6. Test false citation support, wrong locator, changed source, retraction, changed assumptions, reused alias, duplicate title, sorryAx, missing manifest and unauthorized mutation.
7. Freeze V1 only after pilot, round-trip, restore and owner-reviewed decision log pass.
8. Only then selectively extract legacy content from primary files; no bulk migration by default.

---

# 8. Source register

Checked 25 December 2026 unless otherwise dated. Standards are references, not mandatory dependencies.

1. W3C PROV-O — https://www.w3.org/TR/prov-o/
2. Nanopublication Guidelines — https://nanopub.net/docs/guidelines/
3. CiTO 2.9.2 (2026-11-12) — https://sparontologies.github.io/cito/current/cito
4. OpenAlex Link Types — https://help.openalex.org/data/link-types/
5. OpenAlex Links — https://help.openalex.org/data/links/
6. Crossref REST API — https://www.crossref.org/documentation/retrieve-metadata/rest-api/
7. DataCite Connecting to Works — https://support.datacite.org/docs/connecting-to-works
8. DataCite Versioning — https://support.datacite.org/docs/versioning
9. RO-Crate 1.2 — https://www.researchobject.org/ro-crate/specification/1.2/
10. OpenMath 2.0 Revision 2 — https://openmath.org/standard/
11. MathML 4.0 WD, 22 Dec 2026 — https://www.w3.org/TR/mathml4/
12. OMDoc — https://www.omdoc.org/format/
13. Lean Lake manifest — https://lean-lang.org/doc/reference/latest/find/?domain=Manual.lakeCommand&name=cache+get
14. Lean axioms/sorryAx — https://lean-lang.org/doc/reference/latest/Axioms/
15. Lean #print axioms — https://lean-lang.org/doc/reference/latest/find/?domain=Verso.Genre.Manual.section&name=The-Lean-Language-Reference--Validating-a-Lean-Proof--The-Blue-Double-Check-Marks--Significance
16. RFC 8785 JCS — https://www.rfc-editor.org/rfc/rfc8785.html
17. SQLite recursive CTE — https://www.sqlite.org/lang_with.html
18. SQLite FTS5 — https://www.sqlite.org/fts5.html
19. W3C SHACL — https://www.w3.org/TR/shacl/
20. QUDT schema — https://qudt.org/doc/2026/11/DOC_SCHEMA-SHACL-QUDT.html

---

# 9. Final recommendation

Adopt the **hybrid bounded-context model**. MathGraph owns mathematical meaning and formal proof records; Publication owns works/versions/citations; Evidence owns inspected passages and stance; Experiment owns protocols/runs/measurements; CodeGraph owns source/declaration mapping. Shared Workbench provenance, revisions, events and typed cross-references connect them. Keep SQLite + CAS as the baseline.

This is the smallest coherent model that prevents the central category errors without delaying the scientific workflow with a universal RDF/OWL platform.

**This document freezes no V1 schema, promotes no legacy status and silently makes no owner decision.**
