# Source storage policy — public graph vs private research copies

**Authority:** owner direction 2026-12-26, recorded in `DECISIONS.md` DEC-0024 (refines DEC-0021).

## Public repository / graph / evidence packs

- Prefer open-access / permissive / public-domain sources for stored passages, quotes and full texts.
- Store only material whose license/terms permit redistribution, or permitted metadata, short verbatim quotes, locators and hashes.
- Do not commit restricted full PDFs/full texts into Git, public CAS, public evidence packs or backups published with the repo.
- Rights records state the actual content type (`abstract`, `metadata_only`, `fragment`, `full_text`/`pdf` only when permitted) and ownership/scope; never relabel restricted full text as open.

## Private research store (local machine only)

Owner explicitly allows keeping complete texts locally for our own scientific reading/analysis. Root:

`C:\MarfagenezData\private-sources\`

Current entries:

- `L-042\L-042-arxiv-0501016.pdf` — private research copy of Dittrich & Speroni di Fenizio, arXiv:q-bio/0501016v1; SHA-256 `729aafad73a495e7dbd8f9b3ef7a18e55b103d80cce60abd44e7f0fcfb629391`;
- `L-042\README.txt` — provenance and do-not-publish notice.

Rules:

1. Private copies stay outside the Git worktree and outside `C:\MarfagenezData\cas` used by public evidence packs.
2. Code, scripts and reports may cite the private path/reading result as research notes, but public artifacts may include only permitted quotes/metadata/hashes, never the full text.
3. Any passage used in public scientific claims still needs an explicit rights record, locator and hash/verification; private reading does not automatically upgrade public rights.
4. Prefer an open/permissive source when it can support the same claim; private full text is for understanding and for checking what a source actually says.
5. This is project policy, not legal advice; per-source terms remain controlling.
