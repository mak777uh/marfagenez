# EXP-002 — Practical engineering-loop recovery pilot

**Status:** completed observational pilot; not a controlled experiment and not evidence of autonomous self-evolution.

## Question

Can a persistent task/evidence/verification loop carry a real engineering task through multiple repository changes, CI feedback, correction and merge while preserving explicit safety and evidence constraints?

## System boundary

The observed system was this ChatGPT-assisted engineering workflow plus GitHub branches, pull requests, Windows CI and the canonical architecture plan. It was **not** a locally installed autonomous harness, and it did not use persistent subagents.

The operational boundary included:
- task and architecture state carried in the canonical repository plan;
- branch-scoped code changes and exact PR-head SHAs;
- Windows CI as the required executable verifier;
- inspection of failing/inconclusive results before changing acceptance claims;
- merge only after exact-head CI success;
- a durable result artifact for EXP-001.

## Observed task sequence

| Task | Exact-head Windows CI | Observed outcome | Merge |
|---|---|---|---|
| PR #71 — optional AppContainer context in ACP | Run 51272455290, success | 39 ACP assertions; token/package SID/capability checks, workspace ACL boundary, descendant identity and teardown | e1a71bb411bab2ee7f2a2304bb452ab8ec1fc92f |
| PR #72 — N1 loopback probe | Run 51273833309, success | 40 ACP assertions; parent positive control succeeded, AppContainer attempt returned INCONCLUSIVE_TIMEOUT; correctly not counted as policy-denial proof | ad8e27c18af0c1ed67deec303d53e30cc72b56ef |
| PR #73 — EXP-001 scientific vertical | Run 51276977195, success | 54 scientific assertions; deterministic model report preserved with config digest and source/run identifiers | 24532d32e9d3df510acf7ad3badabe6424cbb222 |

Master push CI after PR #71 passed on run 51272902324; after PR #72 passed on run 51274314030. Master push CI after PR #73 was run 51277398230 and was still in progress when this pilot record was written.

These assertion counts belong to different test suites and must not be added or interpreted as a common performance score.

## Observations

1. **State continuity:** the canonical architecture plan, branch names, PRs and exact commit identifiers retained the task sequence across multiple changes.
2. **External verification:** Windows CI exposed a compile/analyzer issue during the ACP work; the code was corrected and rerun before merge.
3. **Evidence discipline:** the N1 loopback test produced a timeout, not explicit access denial. The outcome was changed to INCONCLUSIVE, rather than treating absence of a connection as proof of isolation.
4. **Controlled change boundary:** each engineering change was branch-scoped; exact PR-head CI was required before merge.
5. **Durable scientific output:** EXP-001's first model run was committed with its config SHA-256, source commit and workflow run ID.

## Interpretation

This pilot demonstrates that a repository-backed engineering workflow can use persistent state and external verification to continue a multi-step task and correct its own acceptance criteria after observing a real test result.

It does **not** demonstrate:
- a causal advantage over an ephemeral-agent baseline;
- main-agent plus persistent-subagent coordination;
- process-crash or context-loss recovery;
- autonomous self-modification or improved held-out task performance;
- H4 security or unattended execution;
- any biological proposition.

The pilot is therefore evidence about the engineering workflow only. It is not evidence that the full Marfagenez agent architecture already works.

## Falsifiable next experiment

The next controlled practical-transfer experiment should use a pinned native harness that has passed host compatibility and lifecycle probes, then run matched real repository tasks under three conditions:

- **A0 — ephemeral:** one agent, no durable task journal.
- **A1 — checkpointed:** one agent with durable task/evidence checkpoints and restart recovery.
- **A2 — regenerative team:** one main agent plus three persistent subagents, scoped task ownership, durable checkpoints, independent review and verification.

Inject process termination and transient-context loss at preregistered task phases. Hold model, harness build, task, tool permissions and resource budget constant within each matched task set. Measure acceptance-test success, invariant restoration, recovery latency, resource use and policy violations. Evaluate any workflow self-modification on held-out tasks.

Do not run the live experiment until the selected harness is pinned, its ACP lifecycle is verified on the target Windows host, the required AppContainer/network profile is explicit, and the task pack plus acceptance tests are frozen. Current registry entries are documentation-reviewed candidates, not host-verified installations.
