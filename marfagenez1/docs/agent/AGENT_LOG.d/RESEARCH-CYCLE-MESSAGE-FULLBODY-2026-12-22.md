# Research-cycle handoff reliability — cycle 1449 addendum (2026-12-22)

- **Observed gap:** inbox previews truncate message bodies after 4,000 characters. Without a full-message read operation, the agent could see a pending message ID but not reliably inspect its full content.
- **Change:** added a read-only per-message fetch, addressed-recipient checks for direct, department and all-recipient messages, expiry/supersession checks, and an explicit full-body result. Fetching does not mutate read/ack receipts.
- **Agent procedure:** inspect message-inbox; when body_truncated is true, fetch the full message with message-get; mark read only after actually loading it; acknowledge only after handling, answering or recording a deferral.
- **Verification:** add a test for a 5,000-character body, read-receipt immutability, and rejection of a message addressed to another agent. This is additional protocol-level verification, not a real multi-process harness test.
- **Boundary:** message delivery remains cooperative at safe task boundaries; no preemptive cancellation, daemon, GUI terminal switching or cross-harness process startup is claimed.
