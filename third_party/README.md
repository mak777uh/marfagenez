# Third-party component policy

The active engine is first-party Marfagenez code. This directory is reserved for source components intentionally copied into the repository after OWN-0 review.

No upstream code has been copied yet. Candidate research is recorded in `COMPONENT-LEDGER.json`; see `audits/2026-12-23-code-intelligence-donor-audit.md`.

When a component is imported, place it under `third_party/<component-id>/` and include:
- the complete applicable upstream license and copyright notices;
- `UPSTREAM.md` with repository URL, exact commit, original file paths, file hashes, SPDX status, dependencies, and modifications;
- exact file-level provenance, including generated grammar/scanner provenance;
- a local patch or modification record for every changed upstream file.

Do not flatten external source into first-party directories. Do not copy unknown-license, GPL/AGPL or PolyForm Noncommercial code into the default core. A root repository badge is not sufficient to license nested grammars or generated files. The PowerShell gate checks every imported source record in the ledger.
