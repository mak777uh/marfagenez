# Graph V1 pilot fixture notes (2026-12-25)

These notes define the intended V1 pilot without importing legacy statuses. They are the input for the M2/M3 graph records, not accepted assertions yet.

## DEF-11 — core Lean organization

- Source copy: [pilots/def11-organization/Organization.lean](def11-organization/Organization.lean).
- Build/check: [reports/2026-12-25-def11-lean-pilot.md](../reports/2026-12-25-def11-lean-pilot.md).
- Toolchain: Lean 4.35.0; no Mathlib import; no `sorry`/`axiom`/`native_decide`.
- `#print axioms` of six inspected declarations: `[propext, Quot.sound]`; `leanchecker Organization` and `--fresh` exit 0.
- Namespace in the archived source is `Medium.COT.*`; legacy record used `Medium.*` and an old `lean_sha256` that does not match the archived file. Only the copied source SHA-256 is used.
- Intended V1 record: Concept `cot-organization`; Assertion (definition/claim) from the old text; ProofRecord `lean_checked` with the run manifest above; acceptance only through an AcceptanceRecord.

## F-018 ↔ C-007 — corrected counterexample

Legacy C-007 text says the divergence exponent is `1/(m+1)` where `m` is the number of deletion channels. Its legacy note says “at m=2 it requires 2”; that arithmetic is wrong: `1/(2+1) = 1/3`, not `2`.

F-018 states:

> `ε = a·x^k ⇒ x ~ ε^(1/k)`, exponent = `1/(order of leading term)`.
> Two linear channels: `ε = (a+b)x ⇒ exponent 1` (NOT 1/2).

The archived Lean theorem `Medium.twoLinearChannels_refute_count_law` (in `laws/Medium/ChannelExponents.lean`, requiring Mathlib) proves `False` from the hypotheses `a,b,ε,x,x8 : ℝ`, `0<ε`, `0<a+b`, `(a+b)*x=ε`, `(a+b)*x8=8*ε`, and `x8^3 = 8*x^3`. Thus the specific claim `x8^3 = 8*x^3` (the `m=2`, exponent `1/3` case) is refuted under those assumptions; the actual two-linear-channel exponent is `1` per F-018.

**Intended corrected candidate:** do not carry the legacy note as fact. Create an Assertion candidate with explicit assumptions and the corrected `m=2 → 1/3` arithmetic; connect F-018 and this counterexample only after the Mathlib-backed PR is replayed. The legacy C-007 record remains an alias/quarantine source, not an accepted truth.

## L-042 — rights-limited literature pilot

- Legacy `L-042` is a claim/literature record, **not** a Work. The paper metadata is DOI `10.1007/s11538-006-9130-8` (Crossref: *Chemical Organisation Theory*, Bull. Math. Biol., 2007).
- The archived `full_text_examined` legacy status is non-canonical; under DEC-0021 the PDF is not copied into active CAS until rights are confirmed.
- V1 intended records: `Work`, `WorkVersion`, `ProviderSnapshot` (metadata only), `EvidencePassage` only with allowed locator/metadata/short quote, and candidate `StanceEdge` after review. No citation→support and no full-text persistence.

## F-013 — conditional median/asymptotics

- Legacy formula F-013 is `kind=formula` with `checked: none`; it is a candidate Assertion representation, not a proved theorem.
- Its own text lists assumptions (ρ<1, ±1 step, lower wall) and median/asymptotic formula; extract assumptions and formalizations separately, then check them with Mathlib. No assumptions/statuses are inherited from legacy `hypothesis` metadata.

## Pilot rule

No fixture is `accepted` or `lean_checked` merely because this note or the legacy archive says so. A real `AcceptanceRecord`/`ProofRecord` must be created in Graph V1 after the pin/cache check and negative tests.
