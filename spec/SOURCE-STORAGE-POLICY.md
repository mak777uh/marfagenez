# Source storage policy: local full texts vs public graph

**Status:** owner clarification, 2026-12-25. This policy separates what may be
kept on the owner's Windows machine from what may be committed to Git/GitHub.

## 1. Local machine

- Full texts, PDFs and other source files that are legally accessible to the
  owner may be stored locally under `sources/local-fulltext/` (or another
  local-only root configured by the operator).
- This directory is ignored by Git and is not synced to GitHub. It may be
  absent or empty in a clone, CI, or an external auditor's checkout.
- Local full texts are not automatically scientific evidence: storing a file
  does not verify a passage, a claim, or a proof. Their hashes and locators
  should be recorded only when a right-gated verification step uses them.

## 2. Repository and GitHub

- Committed files, generated Markdown, public graph exports and audit briefs
  may contain only material that may lawfully be published: metadata,
  identifiers (DOI/arXiv/OpenAlex/DataCite), URLs/links, hashes, locators and
  short quotations permitted by the applicable license/law.
- Full texts/PDFs are never committed unless their license or explicit rights
  record permits public redistribution. `rights_record`/policy must be
  checked before adding any excerpt/full text to a public artifact.
- The public graph may reference local-only full texts by an opaque local
  reference or a public URL; it must not leak the local file contents or
  private paths into public exports.

## 3. External auditors

- External audits usually receive the repository snapshot and public links;
  they must not assume that `sources/local-fulltext/` exists.
- Where an audit needs source-text verification, the generated audit package
  should list the public URL/DOI and the exact locator, and optionally a
  separately shared excerpt under a clear rights statement. The owner chooses
  what local material, if any, to share outside Git.

## 4. Pipeline placement

- `sci work`/`sci version`/`sci snapshot`/`sci passage` remain the graph-level
  provenance records.
- Local full text may be used by a rights-gated verifier (future G3) to check
  a locator/quote hash. The verifier should store only the verification
  artifact and public-safe evidence, not copy full text into repository files.
- `--store-raw` provider storage remains an explicit local option with
  `--rights-basis`; publishing/exporting raw responses is a separate rights
  decision.

## 5. Non-goals

- This policy does not legalize redistribution of copyrighted material.
- It does not make the public graph depend on a local-only folder being
  present; public graph queries must work with metadata/links alone.
- It does not change DEC-0021 or the public-repository safety rules; it makes
  the local-vs-public boundary explicit.
