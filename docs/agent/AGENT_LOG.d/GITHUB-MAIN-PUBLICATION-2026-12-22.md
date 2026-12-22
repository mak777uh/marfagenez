# GitHub main-branch publication policy — 2026-12-22

This append-only receipt records the owner's standing publication instruction and its implementation. It records repository/process changes only; it is not evidence for a scientific claim.

## Owner instruction

The owner explicitly authorized routine accepted agent work to be committed and published to the default branch `master` automatically, without asking for per-change permission. The expected delivery is the real main repository, not a chat-only result, local worktree, abandoned task branch, or unmerged draft PR.

The worker boundary remains intact: task executors submit through the canonical Control Plane and do not push independently. The main integrator owns scope review, required verification, commit/journal closure, publication, and remote verification.

## Repository changes

- `8ee746216f4c076a70839c3ca53ed878e63b2389` — merge commit for PR #26. Preserved the original 57-commit branch history rather than squashing it. Added the Verification Plane, agent research-cycle/mesh implementation, resource-clock research protocol, and current Lean bridge/audit reconciliation to `master`.
- `7b7972e80c15d648adb925dc5acdbb8aa1bc6f4b` — updated `docs/AGENT-ONBOARDING.md`: standing owner authorization, main-owned publication, verification-before-push, no force push, and a clear blocker path.
- `f1af3c8189cb8358dd98fdcb44d8489c23b6c3c3` — added the same publication contract to `docs/COMMON-OBLIGATIONS.md`, including separate accepted/integrated/pushed states and the requirement to verify the commit on `origin/master`.

## Safety and verification boundary

- Fast workflow on the PR head `5056975ddeda6a589b39bb110848b221ce55dd5c` completed successfully.
- The canonical full gate was still running at the moment PR #26 was merged; its then-visible active step was Lean/Mathlib build. This receipt does not claim that the full gate passed.
- No scientific experiments were run and no scientific result was changed by the publication-policy commits.
- Do not bypass a failing or unfinished required gate for future changes. Keep the affected work on a named branch/PR and finish automatic publication once the blocker clears.

## Verification after the publication-policy commits

The two policy commits above are named explicitly so the append-only journal checker can account for them. The file is added as a new sidecar; no previous journal entry is rewritten.
