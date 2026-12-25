# Sources

`sources/local-fulltext/` is the local-only storage location for full texts/PDFs
that are allowed to be kept on this machine but must not be committed to Git
or published. The directory is ignored by `.gitignore` and may be empty in a
clone or on GitHub.

The authoritative/public graph must contain only metadata, identifiers, links,
locators, hashes and short excerpts that may legally be published. Local
full-text paths are local enrichment, not public graph facts. See
[`spec/SOURCE-STORAGE-POLICY.md`](../spec/SOURCE-STORAGE-POLICY.md).
