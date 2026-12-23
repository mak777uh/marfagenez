# EXP-001 — Regenerative closure under a bounded boundary disturbance

**Status:** protocol locked before the first Windows CI execution. The model implementation preceded this written protocol, so this is not a blind pre-code preregistration. The deterministic CI run is an implementation check, not empirical biological evidence.

## Protocol timing

The model code was written before this protocol document. The predictions, controls, registered parameterization and outcome rules below were fixed before the first Windows CI execution and before inspecting a CI result. This limits post-result flexibility, but it is not an independent or blind preregistration of the model design.

## Question

In a minimal open material-energy system, does directing process output toward constraints required by the process network restore operation after a bounded disturbance more effectively than an equal-capacity control that directs the same per-process repair capacities to non-critical decoy constraints?

## Working hypothesis

A process organization can remain operational after a disturbance when its active processes restore the constraints required by other processes in the same sustaining cycle, provided repair rates, energy reserve and ongoing energy balance are sufficient.

This is narrower than the project's working hypothesis about living organization. It tests one proposed maintenance mechanism only.

## Competing hypotheses

- **H1 — regenerative alignment:** at matched initial state, per-process repair rates, energy costs and first-step repair work, repair targeted at required constraints restores the cycle after the registered boundary pulse.
- **H0 — aggregate-work control:** repair-target alignment adds no recovery benefit beyond matched per-process repair capacity and initial energy.
- **H2 — reserve-only:** initial energy reserve, rather than repair alignment, determines recovery.

## System boundary and variables

The modeled system contains three critical constraints \(C_1,C_2,C_3\), three non-critical decoy constraints \(D_1,D_2,D_3\), an energy store and three processes.

- \(C_3\): boundary/exchange integrity.
- \(P_1\): boundary-mediated energy acquisition; active when \(C_3\geq\theta\), supplies net energy and repairs one constraint.
- \(P_2\): internal processing; active when \(C_1\geq\theta\) and energy is available, consumes energy and repairs one constraint.
- \(P_3\): repair process; active when \(C_2\geq\theta\) and energy is available, consumes energy and repairs one constraint.

The regenerative topology maps \(P_1\to C_1\), \(P_2\to C_2\), \(P_3\to C_3\). The control maps the same outputs to \(D_1,D_2,D_3\), leaving the critical constraints without process-generated repair.

### Units and update order

- Time: one discrete process step.
- Integrity: integer permille in [0,1000].
- Energy: integer microjoules.
- All processes evaluate prerequisites against the pre-step critical state.
- Execution/energy allocation order is fixed as \(P_1\to P_2\to P_3\).
- \(P_1\)'s intake is net of its own operating cost. Stored energy is capped at the configured maximum.
- \(P_2\) and \(P_3\) consume their configured costs in order if their prerequisites and remaining energy permit.
- Repair is applied, then baseline damage and any registered pulse disturbance are applied; integrity is clipped to [0,1000].
- The exact implementation is normative for this model version.

## Registered parameters

The machine-readable configuration is \`exp-001-regenerative-closure-v1.json\` (its exact SHA-256 is emitted by the test runner).

- threshold: 500 permille;
- baseline damage: 2 permille per step per constraint;
- each process repair output: 10 permille per active step;
- net energy intake while \(P_1\) is active: 50 microjoules per step;
- \(P_2\) cost: 20 microjoules per step;
- \(P_3\) cost: 20 microjoules per step;
- maximum stored energy: 1000 microjoules;
- initial critical/decoy integrity: 1000 permille;
- initial energy: 950 microjoules;
- pulse: subtract 600 permille from \(C_3\) in the first step;
- recovery observation horizon: 20 steps after the pulse.

## Predictions

1. Both topologies have the same active process set, energy flows and 30 permille total repair output in the pulse step. During the pre-recovery interval their activity and energy costs remain matched; cumulative work diverges only after the aligned system restores C3 and P1 reactivates.
2. In the regenerative topology, \(P_3\) continues to repair \(C_3\) while \(P_1\) is inactive; \(P_2\) maintains \(C_2\), while stored energy funds \(P_2/P_3\).
3. In the registered parameterization, the regenerative topology restores \(C_3\geq500\) in exactly 12 post-pulse steps and returns to an operational state.
4. In the misaligned control, total repair work is redirected to decoys; \(C_3\) does not recover within 20 steps and the process cycle does not return to operation.

## Analytical recovery condition for this model

Let the post-pulse boundary integrity be \(x_3<\theta\), net boundary repair be \(\rho_3=r_3-d_3>0\), and \(T=\lceil(\theta-x_3)/\rho_3\rceil\).

A sufficient recovery condition for the specified update order is:

- \(P_2\) remains enabled during recovery: \(x_1-Td_1\geq\theta\);
- \(P_3\) remains enabled: \(x_2\geq\theta\) and its net repair does not drive \(C_2\) below threshold;
- stored energy covers the disabled-\(P_1\) interval: \(E_0\geq T(c_2+c_3)\);
- after \(P_1\) resumes, net intake covers the full cycle cost: \(q\geq c_2+c_3\);
- all other critical constraints have non-negative net drift while their maintaining processes are active.

This is a sufficient condition under the stated toy-model assumptions, not a general theorem about living systems. The test runner checks a small parameter grid and a one-unit-below-reserve counterexample.

## First execution record

The first exact-head Windows CI execution of the model passed on source commit `cf84266d6f5a5cf5e1d352bb58c51cdf6429563c` (workflow run `51276485034`, conclusion `success`). All 54 scientific assertions passed.

Observed model outputs:
- regenerative topology: boundary integrity 504 permille after 12 post-pulse steps; energy reserve 480 microjoules; operational state restored;
- misaligned control: boundary integrity 358 permille after 20 steps; energy reserve 160 microjoules; not operational;
- eight analytic recovery-grid cases passed; the one-microjoule-below-reserve case was correctly rejected.

The machine-readable result is preserved in `../results/EXP-001-baseline-run-51276485034.json`, including the exact configuration SHA-256. These are outputs of the specified toy model and CI assertions, not measurements of a biological system.

## Outcomes and falsification

- If the regenerative topology fails to recover despite the sufficient conditions being met, the implementation or the stated condition is wrong.
- If the misaligned control recovers without critical repair, the proposed mechanism is falsified for this model.
- If equal-capacity topologies recover equally across broader held-out regimes, repair-target alignment has less explanatory value than H1 predicts.
- If only a narrow parameter region supports recovery, report that region rather than generalizing.
- A CI pass confirms deterministic implementation assertions only. It is not a biological observation.

## Limitations

The model is discrete, deterministic, three-process, six-constraint and uses fixed process ordering. It includes an energy flux only; it has no explicit material species or mass balance. (C_3) is a proxy for an exchange boundary, not a physical membrane model. It omits spatial structure, stochasticity, process birth/death, adaptation, evolutionary selection, waste, thermodynamic efficiency, multiple resource types, empirical parameter fitting and real organisms. It does not define life.

## Practical transfer

The next experiment must test a real task-executing agent system under injected process failure, context loss and repository perturbation. Measures must include task completion, restoration of required constraints, resource use, recovery latency and independent replay. EXP-001 alone does not satisfy the project's practical-transfer objective.
