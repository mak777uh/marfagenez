# EXP-004 — Open-boundary material conservation ledger

Status: preregistered implementation candidate; awaiting exact-head Windows CI.

## Question

Can the model account for material independently of energy while distinguishing internal transformation from exchange across the system boundary?

## Scope

This experiment tests a bookkeeping invariant in a deliberately abstract four-pool model. It does not test life, metabolism, biological sufficiency, optimality or empirical parameter values.

## State and units

All quantities are integer micrograms:
- raw material;
- usable material;
- structural material;
- internal waste;
- cumulative exported waste.

The state is closed under internal transformations; boundary intake and exported waste are explicit cumulative flows.

## Registered update order

For each discrete step:
1. Add the configured material intake to the raw pool.
2. Convert up to the conversion capacity from raw to usable material. Apply integer-floor yield; the remainder becomes internal waste.
3. Consume up to the repair capacity from usable material. Apply integer-floor yield; the remainder becomes internal waste, while the output enters the structural pool.
4. Export up to the export capacity from internal waste and add it to cumulative exported waste.
5. Verify the exact accounting identity.

No step may silently discard mass or use floating-point arithmetic.

## Primary invariant

Let R, U, S, W and X denote raw, usable, structural, internal waste and cumulative exported material. Let I be cumulative external intake. For every step:

`R + U + S + W + X = initial(R+U+S+W+X) + I`

The per-step residual must be exactly zero. Overflow is a failure, not saturation.

## Controls and falsification

- Zero intake and zero export: internal transformations must conserve total material.
- Positive intake: total accounted material must rise by exactly intake.
- Export: internal waste may fall, but cumulative export must rise by the same amount.
- Zero-yield transformations: consumed input must be fully represented as waste.
- Invalid negative flows and yields outside [0,1000] must be rejected.
- Any non-zero residual, negative pool, overflow or unexplained loss falsifies the implementation.

## Interpretation limits

A conserved bookkeeping total is not evidence that a system is alive or self-maintaining. This model does not yet couple material availability to process activation, constraint repair, energy costs, or survival. Those couplings require a separately registered experiment and matched controls.
