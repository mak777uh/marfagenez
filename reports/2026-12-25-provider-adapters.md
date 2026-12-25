# Provider metadata adapters — 2026-12-25

- Added `sci provider fetch <snapshot-id> --provider openalex|crossref|arxiv|datacite --id ID [--file FILE] [--endpoint URL]`.
- Provider responses are SHA-256 hashed and extracted title/year/DOI/container are stored in the snapshot payload. Raw response bytes are **not** stored in CAS by default; `--store-raw --rights-basis TEXT` is required for explicit raw storage. No PDF/full text is downloaded.
- Offline fixture test: Crossref JSON fixture parsed title/year/DOI (`sci provider fetch file`, PASS); fixture snapshots record `source_mode: fixture`, `fixture_sha256`, and `http_status: null`. Invalid/malformed/oversized provider responses rejected.
- Live smoke: Crossref DOI `10.1007/s11538-006-9130-8` → HTTP 200; extracted title `Chemical Organisation Theory`, year `2007`, DOI/URL, container `Bulletin of Mathematical Biology`; raw SHA-256 `4dd190d5b1d592d2d1889568a438842a10953fb92d3c833e0e92633238b5d8b4`.
- OpenAlex/arXiv/DataCite endpoints and extraction paths are implemented but not all live-verified in this checkpoint; Europe PMC/OpenCitations are intentionally not enabled.
