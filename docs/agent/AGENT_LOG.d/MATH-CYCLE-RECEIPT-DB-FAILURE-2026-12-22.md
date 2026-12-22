# Research-cycle receipt database-failure coverage — append-only receipt

- `8b168090d22154d31e7829da4a24129cb3412ea5` — add an isolated regression test proving that a missing/unavailable Control Plane table is reported as a fail-closed validation result rather than an uncaught SQLite exception.

This is validation-only; no task authority, profile default, scientific status, or storage record is changed.
