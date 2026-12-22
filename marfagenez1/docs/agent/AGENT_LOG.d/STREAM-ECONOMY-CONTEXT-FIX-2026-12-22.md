# Stream-economy context integration and inbox contract fix — 2026-12-22

Cycle: 1451 (provisional; canonical cycle close remains owned by the normal project procedure).

## Additional integration

- `5bded9c6166f` — agent operating-frame section registry now includes the new GOAL.md stream-economy section and the new research-cycle/common-obligation sections. Without this, the fail-closed context compiler would reject the new headings rather than expose them.
- `7b527d4261be` — common obligations route only relevant performance/learning/resource/idle/recovery tasks to the dedicated stream-economy protocol.
- `73d35489437c` — unavailable inbox snapshots now preserve the normalized department scope in both error paths. The hosted fast workflow on pre-fix head `1878836b8dbe` found two KeyErrors because tests expected this stable field while the SQLite-open-error response omitted it.

## Validation

The regression was identified from hosted run `50964883368` (108 tests; 2 errors, both missing `agent_inbox.departments`). The fix adds the same normalized scope field to the two unavailable response variants; it does not weaken inbox authorization or read-only behavior.

The previous full gate run `50964883326` was cancelled during Lean cache setup, before the canonical repository gate. The documentation and code updates after that run have not yet received a new hosted CI result. Do not claim a green result or merge on the basis of the earlier head.
