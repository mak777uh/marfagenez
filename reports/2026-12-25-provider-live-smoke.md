# Provider adapters — live smoke (2026-12-25)

Optional network check, not part of deterministic `run.ps1 verify`:

`./scripts/smoke-provider-adapters.ps1`

Results on 2026-12-25 local Windows run:

| Provider | Query id | HTTP | source_mode | Result |
|---|---|---|---|---|
| OpenAlex | `W2741809807` | 200 | live | PASS |
| Crossref | `10.1007/s11538-006-9130-8` | 200 | live | PASS |
| arXiv | `0704.0001` | 200 | live | PASS |
| DataCite | `10.5281/zenodo.3727209` | 200 | live | PASS |

Raw response SHA-256 observed in the smoke run:

- OpenAlex: `46c731583fa11b8d3eab97a65c1d4d31a12c77f4201061751b55e74f0edbdc73`
- Crossref: `4dd190d5b1d592d2d1889568a438842a10953fb92d3c833e0e92633238b5d8b4`
- arXiv: `dae44e0f69e80e7d027f098ade155ae5d13900714ddbe00c93e4370f74bfcb1f`
- DataCite: `3fe5bdf39bea00fdc3f5ee8d8e3e3e1f8c3ddc218bc5cee636a0d4935cb4ecdf`

No raw provider response is stored by this smoke (`--store-raw` is not passed); each run uses a temporary database and deletes it. Deterministic unit fixtures remain the default verified path.
