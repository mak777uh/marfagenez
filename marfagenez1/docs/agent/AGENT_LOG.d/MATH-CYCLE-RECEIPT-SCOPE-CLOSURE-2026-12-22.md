# Research-cycle receipt design scope reservation — 2026-12-22

The design contract now closes the write-scope gap identified by the independent review.

- `b282db4147dda9f49570820c5ba90a6962fb6690` — `docs/MATH-CONTOUR-CYCLE-RECEIPT-DESIGN.md`: reserve the exact canonical artifact path `research-cycle/receipt.json` in the immutable TaskVersion `write_scope` whenever a department-specific cycle profile is pinned. Task publication and worker entry must fail closed when that authorization is absent.

The receipt remains an ordinary bundle artifact. No exception to Control Plane write-scope, submission integrity, or independent review is introduced. Legacy TaskVersions remain unchanged.
