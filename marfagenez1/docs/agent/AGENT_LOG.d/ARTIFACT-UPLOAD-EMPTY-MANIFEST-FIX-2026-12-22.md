# Artifact upload CLI — empty-manifest guard correction

- `3774ad397ad7007e4a2ba4f72cb901cde39c7365` — add the missing explicit empty-list rejection to `bundle-hash`. The earlier journal entry and test had claimed this behavior, but the code replacement from the earlier commit had not persisted; the independent review correctly caught the mismatch. The current source was fetched after the correction and verified to contain the guard immediately after JSON array validation.

This correction does not change submission authority or weaken bundle validation.
