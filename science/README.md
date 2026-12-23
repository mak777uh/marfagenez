# Scientific vertical

This directory contains a first-principles research program for testing how an organization maintains and reproduces the constraints required for its processes to continue.

## Working hypothesis (not a definition or established law)

A living organization is provisionally modeled as an open material-energy system whose interdependent processes reproduce or restore constraints required for those processes to continue.

This is a research hypothesis. The code in this first vertical is a deliberately small mechanism model; it does not establish that the model is biological, sufficient for life, or empirically calibrated.

## Two coupled research tracks

1. **Mechanistic science:** define state variables, units, boundaries, competing hypotheses, predictions, controls and falsification conditions; run deterministic experiments; formalize only results that survive counterexamples and independent replay.
2. **Practical transfer:** test the same organizational ideas on real agent tasks. The first intended benchmark is a coding agent that must preserve task continuity, repository invariants and testability through injected failures and context loss. This benchmark is not implemented yet; it must not be replaced by simulation-only success.

## Experiment 001

\`experiments/EXP-001-regenerative-closure.md\` preregisters a three-process cycle and an equal-capacity misalignment control (same per-process rates and pulse-step work). Its machine-readable parameters are in \`experiments/exp-001-regenerative-closure-v1.json\`. The executable model is \`src/Marfagenez.Science.Core/RegenerativeCycleModel.cs\`; its deterministic tests emit a JSON report containing the config SHA-256.

The model uses integer fixed-point state:
- constraint integrity: permille, 0..1000;
- energy: microjoules;
- time: one discrete process step.

No biological parameter values are claimed. Values are selected to create a transparent test case and are not fitted to an organism.

## Evidence discipline

- Keep hypotheses, model assumptions, predictions, observations and interpretations separate.
- A theorem about the toy model is not evidence that the toy model describes biology.
- Do not infer survival from total energy alone; report process activity, constraint state, energy flow and recovery separately.
- Preserve exact config bytes and SHA-256, deterministic output, code revision and test result.
- Literature claims require primary DOI/PMID/arXiv sources, object/number/units/conditions and a verifiable locator.
- Promote a result only after competing models, held-out parameter regimes and independent reproduction have been tested.

## Practical-transfer pilot

`experiments/EXP-002-engineering-loop-recovery-pilot.md` records an observational analysis of three real repository engineering tasks and their exact CI evidence. It is not a controlled comparison and does not demonstrate autonomous subagent coordination or self-evolution.

## Durable task state

`../spec/TASK-JOURNAL-CONTRACT.md` defines the kernel-owned task journal for restart recovery, structured checkpoints, main/subagent state and context compaction. `../spec/TASK-JOURNAL-TRANSACTIONAL-API-CONTRACT.md` specifies the next transactional mutation, integrity-verification and fail-closed recovery layer; it is a contract, not an implemented runtime. `../src/Marfagenez.Harness.Broker/BrokerTaskJournalRules.cs` implements the pure v1 checkpoint validator and state-transition rules. `../src/Marfagenez.Harness.Broker/BrokerTaskJournalSchema.cs` now initializes versioned SQLite tables and constraints for task runs, agent identities/leases, immutable checkpoints/events and file claims; transactional mutation APIs and restart recovery remain unimplemented.

## Experiment 003 — recovery-boundary map

`experiments/EXP-003-recovery-boundary-map.md` registers a 26,244-case finite Cartesian grid. `src/Marfagenez.Science.Core/CycleRecoveryBound.cs` computes a conservative sufficient condition for re-entry and sustained operation; the scientific-core runner compares every positive prediction with the exact simulator over the registered horizon and challenges sustained-operation predictions for an additional observation window. Contradicted positive predictions are failures; recovery outside the sufficient region is a conservative miss, not a contradiction. This remains a finite synthetic model check, not a theorem over all parameter values or biological evidence.

## Next steps

1. Extend EXP-003 with adversarial update-order variants, asymmetric damage, reserve limits, stochastic disturbances and topology-preserving controls; do not silently change the registered v1 model.
2. Derive and mechanically verify the sufficient recovery conditions for the model; search for counterexamples to necessity claims.
3. Build the practical agent-task benchmark and test whether a system can restore its own task-execution constraints after real injected failures.
4. Connect validated formulas and evidence to the research graph and Lean formalization without treating theorem counts as scientific support.


## EXP-003 indexer regression correction

The repository-wide index smoke test exposed an oversized Roslyn display string for a JsonSerializer.Serialize call whose argument was a large anonymous report type. Relation metadata is now bounded to 1,024 characters at extraction time; symbol IDs, resolution state and source byte/line locators are unchanged. A regression fixture with 80 long anonymous-type properties checks the bound. This is a metadata-size correction, not a relaxation of source validation.


## EXP-004 — open-boundary material accounting

The registered four-pool material ledger tracks raw, usable, structural and waste material plus cumulative exported waste, all in integer micrograms. Its exact invariant is initial accounted material plus cumulative intake equals all current pools plus cumulative export. The 250-step deterministic test also checks closed-boundary transfer, zero-yield waste accounting, non-negative pools and overflow rejection. The test reads the immutable EXP-004 JSON configuration and reports its SHA-256 digest and final pools. This is bookkeeping validation only: it is not biological evidence and does not yet couple material availability to process activation, energy costs or constraint repair.
