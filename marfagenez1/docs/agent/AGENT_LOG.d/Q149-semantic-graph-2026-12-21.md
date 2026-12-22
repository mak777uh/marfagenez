# Q-149 — semantic Lean graph preflight (2026-12-21)

- Branch: `ext/Q-149`; base: `ca54af21a67df265666b7246b1fe279ad4feda7c`.
- `6da7bb0885fbc5120e501609b5f0990ea00190f8`: `checks/lean_link_review.py` now builds a fresh commit-pinned Lean/formula index and runs the semantic graph validator from the existing quick/all preflight entrypoint. Its selftest includes `lean_graph.selftest()`.
- `c49e61465221904237252d5a0745f1f70508fb60`: PROTOCOL describes the actual preflight behaviour.
- `946df2dcea0bb0c6875fb612878b409ca48bd987`: TOOLS-REGISTRY describes the actual preflight behaviour.
- `8b22f081316cc3bcf5dc764e0cc5b7e7f2e31412`: append-only AGENT_STATE record.
- `a3cfc10780354b82d27d7999dd8022fe9ef4ab8b`: `log_check.py` supports append-only journal sidecars; commit coverage uses the primary journal and `docs/agent/AGENT_LOG.d/*.md`.
- `9168ab401ee92afb900bc57da83578b7e9a294e5`: sidecar journal text is joined with newline separators.
- Existing F-036 correction (`relation=proves_under_assumptions`) is inherited from `53a7f78bd5d0cf72f66eec0bf760e4217af76921`; it was not changed in this branch.
- No edits to `run.sh`, `.github/**`, `laws/**`, canonical KG nodes, formula records, queue, or scientific statuses. Index/validator failures are technical REDs, not scientific refutations.
- Remaining Q-149 debt: adjudicate four broken F-023 links; resolve origin/source metadata for 105 primary links; refresh and independently review the stale 308-link `LEAN-LINK-AUDIT.md`.
- NOT CLAIMED: no local test suite, local quick, hosted Actions result, or merge has been verified yet. Next gate is a draft PR and hosted CI.

## Commits covered

`6da7bb0885fbc5120e501609b5f0990ea00190f8`
`c49e61465221904237252d5a0745f1f70508fb60`
`946df2dcea0bb0c6875fb612878b409ca48bd987`
`8b22f081316cc3bcf5dc764e0cc5b7e7f2e31412`
`a3cfc10780354b82d27d7999dd8022fe9ef4ab8b`
`9168ab401ee92afb900bc57da83578b7e9a294e5`

- 42bd1346e0863f7c8ea19d825272ae7c48c50e2d — revert optional PROTOCOL wording so gate_fault_matrix freshness remains unchanged; the tool registry remains the documentation source for this partial preflight wiring.
- 41106e7ba21598f0db840651e9faef1e1d90e0b5 — exclude synthetic GitHub PR merge commits from journal backlog; all non-merge branch commits remain covered by journal receipts.

- 795008cb690eb900fcc948b1c10e3b902b041d68 — replace broad no-merges exclusion with exact GitHub synthetic PR merge subject detection; ordinary project merge commits remain journalled.
- e98240e87eb598cdf71590515a4f998910d4c5cc — correct newline-separated backlog selftest fixture.

- b2ab02887faa693846c527ca3828cb852d361974 — refresh AGENT_STATE after the final `checks/log_check.py` journal-sidecar/synthetic-merge change, resolving the hosted `agents` state-anchor failure.
