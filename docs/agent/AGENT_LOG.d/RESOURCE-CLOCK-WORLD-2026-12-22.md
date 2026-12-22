# Resource-clock worlds and indirect task coupling — 2026-12-22

### Цикл 1451 [research/maintenance] — 22.12, resource-clock protocol and Lean graph audit reconciliation

## Conceptual correction

The resource stream is not merely an incoming workload. It is a candidate *world clock / enabling flow*: the artificial world may run its own endogenous processes while resource is available, slow as the flow is reduced, and become quiescent/frozen when the flow is absent and internal reserves are exhausted. The exact response curve is an empirical question (smooth ramp-down, threshold, buffer, hysteresis, separate maintenance/activity flows, hard pause).

The world need not know the human task. Its behavior is translated by a fixed, versioned external adapter into a task result. An independent evaluator measures quality and total cost. A bounded regulator can map verified quality/cost to the next resource-flow profile; the world receives the flow, not the task label, reward, answer key or error gradient. This is indirect selection pressure, not selection-free evolution.

## Repository changes

- `c0ea90d11b93` — add section 9A to the research program: three separate ports (resource, behavior/output, external task evaluator/regulator), candidate internal-time equation, competing flow-to-clock response models, feedback loop, leakage controls, open-loop/shuffled/equal-budget/frozen-world controls, and a lossless compression example.
- `7091acc5c37f` — revise GOAL.md section 10.4 and restore correct section numbering: resource flow as a candidate world clock, task-blind internal world, external adapter and indirect resource feedback.
- `974c1efb4562` — update common agent obligations to require the three-port distinction and controls.
- `19a42575511a` — add resource-clock/task-blind world requirements to the agent research cycle.
- `e2d8229fd4ac`, `673de497ef0a`, `78674ae3b4bf` — register canonical goal sections in the fail-closed context compiler and align the idle-time heading.
- `3cc70c78da24` — correct GOAL.md heading after section renumbering.

## Experimental guardrails

- Do not assume the resource is one scalar or call it food before mechanism discovery.
- Do not assume linear clock scaling or immediate stop; test ramp-down, reserves, thresholds and restart.
- Do not leak the human objective into the world through adapter inputs, rewards or labels.
- Do not call the result self-evolution if only the external regulator/adapter improved; compare frozen world, fixed adapter, equal total budgets and held-out tasks.
- For lossless compression, any round-trip mismatch invalidates the result regardless of apparent compression ratio.
- No scientific result is claimed. This is a research design and operating contract.

## Validation

Documentation and context-contract changes only. The latest branch head requires fresh hosted fast and canonical gate runs. Prior CI results do not validate these new commits.


## Follow-up clarification

- `3cf8b65541b1` — GOAL.md now explicitly separates the external human task, the resource stream, and the observation/evaluation interface. The world is not assumed to receive the task data.
- `0a922ba88551` — reordered the experimental queue around resource-clock characterization, zero-flow freeze/resume and task-blind mapping, then closed-loop indirect selection.
- `e285db83152c` — added time-resolved progress measurement: windowed useful work, quality vector, measured resource cost, efficiency trajectory, transient peaks/plateaus and held-out persistence. Compression requires exact round-trip and counts only correctly recovered source bytes as useful work.
- `68c175be4770` — registered all seven section headings of GOAL.md section 10 in the fail-closed agent-context compiler.

The resource stream is the candidate enabling flow / clock of the artificial world, not merely the external task queue. The external task is a measurement target coupled through a fixed adapter and an outside evaluator. This distinction is now explicit in both the goal and the agent-facing research protocol.


## Follow-up audit and bridge repair

- `05acc13f812472e64e0aad7dd24668044ee7693f` — made the main-inbox scope regression assertion independent of result ordering; this commit is part of the journal backlog since the previous sidecar.
- `e5a923523567fe2df9293613b8cb55b3a2730581` — fixed `tools/lean_kg_bridge.py`: canonical review states `broken` and `weaker` are accepted and preserved as provenance; selftest covers both. Neither state is promoted to accepted.
- `cff30f5a291a32e5eced8635812b24e8b31147f3` — reconciled Q-149/Q-171 with the current tree: the F-036 relation and semantic preflight are already corrected; the remaining audit/provenance debt is stated with current counts.
- `bf7f8431d07b311db74ac261d332613028ff0145` — added an explicit current-registry reconciliation above the historical 02.12 audit, preserving the old verdicts without presenting 308 historical rows as a complete current audit.

## Validation boundary

No scientific experiments were run and no new scientific result is claimed. The fast workflow and canonical full gate must be checked on the final branch HEAD after these changes; earlier successful runs do not validate this commit. The 39 current link pairs not covered by the historical audit and missing origin/source provenance remain open review work.
