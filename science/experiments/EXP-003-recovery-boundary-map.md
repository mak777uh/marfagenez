# EXP-003 — Finite-grid challenge of the regenerative recovery bound

**Status:** executable deterministic model challenge; not an empirical or biological experiment.

## Question

Does the conservative sufficient recovery bound derived from EXP-001 ever predict re-entry when the actual discrete simulator fails to return to an operational state? How much recovery occurs outside the sufficient region, especially when an upstream prerequisite starts below threshold but can be restored by an already-active upstream process?

## Hypothesis

For every parameter combination in the registered finite grid, if the bound says re-entry is sufficient, the exact simulator will be operational after the predicted number of recovery steps. If the bound also predicts sustained operation, the simulator will remain operational for the registered post-recovery observation window.

The bound is deliberately one-sided. Failure to satisfy it does not imply that recovery is impossible.

## Model and exact update

The model is regenerative-cycle-v1 from EXP-001. It retains the same process prerequisites, order P1 -> P2 -> P3, energy intake/cost ordering, repair-before-damage update and clipping to [0,1000] permille. Only the parameter values and boundary pulse vary across the grid.

## Registered finite grid

The exact machine-readable values are in exp-003-recovery-boundary-map-v1.json. The Cartesian product contains 26,244 cases:

- threshold: 300, 500, 700 permille;
- baseline damage: 1, 2, 4 permille per step;
- each of the three process repair rates independently: 1, 3, 6 permille per step;
- boundary pulse: 300, 600, 900 permille;
- initial energy: 0, 300, 800 microjoules;
- net intake while P1 is active: 0, 20, 50 microjoules per step;
- P2 and P3 energy costs: 10 microjoules each per step;
- energy capacity: 1,000 microjoules;
- initial C1 and C2 integrity independently: 300 or 1,000 permille;\n- initial C3 and all decoy constraints: 1,000 permille;
- simulator horizon: 1,000 post-pulse steps;
- sustained-operation observation: 100 additional steps after any predicted sufficient re-entry.

All parameter combinations are validated by the model before execution.

## Conservative sufficient bound

After the pulse step, let the state be (C1', C2', C3', E'), the threshold be θ, baseline damage be d, process repairs be r1,r2,r3, cycle cost be k=c2+c3, and net intake be q.

If C3'<θ and r3-d>0, the number of disabled-P1 recovery steps is:

T = ceil((θ-C3')/(r3-d)).

The sufficient re-entry conditions are:

- C1' - T*d >= θ;
- min(C2', C2' + T*(r2-d)) >= θ;
- E' - T*k >= 0;
- min(Emax, E' - T*k + q) >= k.

The initial pulse step must have all three processes active. If the boundary is already above threshold after the pulse, T=0.

These conditions guarantee that P2 and P3 remain enabled and funded while P1 is disabled, that C3 reaches threshold, and that P1 can fund the full process cycle when it resumes.

A sufficient condition for sustained operation adds:

- r1 >= d;
- r2 >= d;
- r3 >= d;
- q >= c2+c3.

This is a sufficient bound for this model and update order, not a general law.

## Registered measurements

The runner records:
- total cases;
- number of sufficient re-entry predictions;
- number of simulator re-entries within the finite horizon;
- contradicted sufficient predictions (must be zero);
- recoveries outside the sufficient region (conservative misses);
- sufficient sustained-operation predictions;
- sustained-operation failures (must be zero);
- exact SHA-256 of this configuration.

The grid also varies initial C1/C2 integrity independently, so it includes cases where not all processes are active before the pulse. A recovery outside the bound is not a failure: it demonstrates that the sufficient conditions are conservative rather than necessary. A contradicted positive prediction falsifies the bound or exposes a simulator/analyzer mismatch.

## Reproducibility

The Windows scientific-core verification runs this sweep alongside EXP-001. The report is deterministic for the same source revision, configuration bytes and runtime semantics. The CI assertion count is a software check, not an independent scientific replication.

## Limitations

This finite synthetic grid is not a biological parameter survey. It does not include material species or mass balance, spatial organization, stochasticity, adaptive parameter change, process birth/death, selection, waste, thermodynamic efficiency or empirical data. It tests a mathematical sufficient condition against one discrete implementation only.
