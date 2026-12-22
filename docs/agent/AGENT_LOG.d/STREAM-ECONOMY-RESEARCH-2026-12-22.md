# Stream economy research objective — 2026-12-22

Cycle: 1451 (provisional; retain the repository's normal cycle-close procedure for canonical cycle numbering).

## Decision

The task-flow/resource-economy direction is an operational research layer alongside the L1–L4 scientific goal ladder, not a replacement for it. Task arrival, useful verified output, quality, resource cost, degradation, idle state and recovery must be measured separately. No universal nutrient scalar, reward, internal clock or death-on-starvation rule is assumed.

## Changes

- `9ed29d984b75` — extend GOAL.md with task flow, resource economy, internal time, graceful degradation and evidence requirements.
- `f733d059f8dd` — add staged experimental program: inventory → replay/baseline → resource scarcity → idle/resume → closed-loop adaptation → inheritance/evolution.
- `d0d128123a24` — connect the program to the three-surface agent research cycle, with applicability rules and TaskVersion evidence expectations.

## Scientific and engineering boundaries

- Task/data flow is not conflated with compute/energy resource supply.
- Useful throughput counts independently accepted outputs, not raw completion speed.
- Resource efficiency remains a vector unless justified weights are preregistered.
- Idle compute pause is not treated as evidence that a physical organism can live without material/energy exchange.
- Graceful degradation, checkpoint/resume and recovery are tested before any death/decay interpretation.
- Adaptation is compared with fixed baselines under identical workloads; held-out tasks, controls and full resource accounting are required.
- No engine, queue, model, gate or existing scientific result was changed by this documentation increment.

## Validation boundary

Documentation-only increment. Validate links, headings and current branch diff; then run the repository's canonical gate and fast workflow. This record does not claim any of the proposed scientific hypotheses has been experimentally confirmed.
