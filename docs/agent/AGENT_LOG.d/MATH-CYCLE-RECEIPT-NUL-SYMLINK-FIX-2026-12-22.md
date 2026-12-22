# Research-cycle receipt hardening — follow-up regression fix

- `119ef4b65fad52497672252ebaf28d8f21db35d9` — reject actual NUL characters in artifact paths (rather than the literal two-character sequence `\\x00`) and make the symlink rejection diagnostic explicit. This aligns the path validator and blob-store negative test with their intended security boundary.

No schema, profile default, task authority or scientific status changed.
