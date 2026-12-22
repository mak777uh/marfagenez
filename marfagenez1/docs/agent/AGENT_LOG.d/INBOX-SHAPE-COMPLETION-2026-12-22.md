# Inbox unavailable-shape completion — 2026-12-22

Cycle: 1451 (provisional).

- `71cae7f119c2` — complete the unavailable inbox contract: both connection-open and query/schema SQLite error responses now preserve the normalized department list. The first branch fixed the two observed agent-context failures; this follow-up closes the same schema inconsistency in the second error path.
- No authorization, recipient matching, read/ack semantics or database mutability behavior was changed.
- Hosted CI for the final head must be checked independently; this record is not a test receipt.
