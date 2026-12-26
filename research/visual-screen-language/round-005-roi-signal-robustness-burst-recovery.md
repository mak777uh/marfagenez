# Visual Screen Language — Round 005: ROI Signal Robustness and Burst-Loss Recovery

Date: 2026-12-26

## Purpose

Round 004 suggested that task-conditioned region-of-interest (ROI) allocation is much better than a task-blind spatial sweep in a toy model, and that temporal deltas need base-version checks. This round asks two harder questions:

1. How sensitive is ROI allocation to errors in the task-relevance signal?
2. How much does recovery behavior change when update losses arrive in bursts rather than independently?

This remains a **synthetic protocol/algorithm experiment**. No real Windows screenshots, real tokenizer, or text-only LLM were used. The results are not desktop-agent success rates.

## 1. Main ROI policy comparison

### Setup

- 20,000 Monte Carlo scenarios.
- 16 candidate screen regions per scenario.
- 1–3 action-critical regions.
- Budget uniformly sampled from 72 to 144 abstract token-units.
- Medium detail costs 12 units; upgrading a region to exact detail costs 24 additional units.
- Critical regions require medium or exact detail depending on a sampled ambiguity variable.
- Task-relevance scores are noisy: noncritical regions are sampled around 0.22, critical regions around 0.78, clipped to [0,1].
- Uncertainty and consequence scores are independently sampled.
- Score: mean achieved detail credit across critical regions (0 to 1).

Compared policies:

- Uniform fixed spatial sweep.
- Task relevance only.
- Task relevance multiplied by an uncertainty factor.
- Task relevance, uncertainty, and consequence factors.
- Oracle ranking using the hidden critical-region labels (upper bound, not deployable).

### Results

| Policy | Mean critical-region detail score |
|---|---:|
| Uniform fixed sweep | 0.4119 |
| Task relevance only | 0.8966 |
| Task + uncertainty | 0.9220 |
| Task + uncertainty + consequence | 0.9074 |
| Oracle | 0.9938 |

Paired bootstrap (1,000 resamples) for task + uncertainty minus task-only: +0.0254, 95% percentile interval [+0.0237, +0.0271].

### Interpretation

In this particular setup, task-conditioned allocation substantially outperforms a task-blind sweep. Adding uncertainty improves the score by about 2.5 percentage points. Adding a separately sampled consequence multiplier makes the result worse than task + uncertainty.

The oracle gap is small in this constructed setup, but this should not be read as evidence that real task relevance can be estimated nearly perfectly. The score generator deliberately gives critical regions higher relevance on average.

The next implementation should therefore remain simple and inspectable:

- task relevance ranks candidate regions;
- uncertainty may request additional detail;
- consequence should not be included as a separate multiplier until it is calibrated against observed action failures;
- the system should expose why it selected each region.

## 2. Robustness to noisy task relevance

### Setup

A separate sweep used 5,000 scenarios per noise level. The relevance signal for critical regions was sampled around 0.78 with increasing standard deviation; noncritical regions retained the same background distribution. The same 16-region budgeted allocation and detail score were used.

### Results

| Critical-region relevance noise (standard deviation) | Uniform | Task-only | Task + uncertainty |
|---:|---:|---:|---:|
| 0.08 | 0.278 | 0.834 | 0.883 |
| 0.18 | 0.296 | 0.829 | 0.850 |
| 0.30 | 0.295 | 0.782 | 0.787 |
| 0.45 | 0.300 | 0.715 | 0.723 |
| 0.60 | 0.290 | 0.662 | 0.672 |

### Interpretation

As the task-relevance signal becomes less discriminative, the task-aware policies degrade. They still outperform this fixed spatial sweep under the tested distributions, but the margin narrows.

This is the key weakness to investigate on real interfaces: if the system initially identifies the wrong panel, window, or control, allocating more detail to that wrong region can make the representation confidently wrong in a resource-efficient way.

Required safeguards:

1. Preserve a low-cost global overview independently of ROI selection.
2. Keep a small exploration budget for regions not currently ranked highly.
3. Allow the LLM to request a named region or a fresh global scan when evidence conflicts.
4. Record missed-target cases, not only successful ROI hits.
5. Test implicit instructions and visually similar controls, where relevance estimation is difficult.

## 3. Burst-loss and delta recovery simulation

### Setup

A 100,000-update stream was generated with a two-state Gilbert–Elliott loss process:

- Good state: low per-update loss probability.
- Bad state: high per-update loss probability.
- State transitions create correlated loss bursts.
- Observed aggregate loss rate: 2.168% (2,168 lost updates).

Compared:

- **Periodic keyframes:** keyframe every 30 updates; receiver remains divergent after a missed delta until a periodic keyframe is successfully received.
- **Version check + refresh:** a delta whose base version does not match the receiver is rejected; receiver requests a keyframe after a simulated two-update delay, retrying after five updates if the refresh is also lost.

### Results

| Recovery policy | Fraction of updates with divergent receiver state |
|---|---:|
| Periodic keyframe every 30 updates | 15.188% |
| Version check + requested refresh | 4.626% |

The second policy reduces divergence duration by about 69.5% in this specific simulation.

### Important caveats

- The model is a simplified Gilbert–Elliott channel, not a measured network trace.
- It assumes a keyframe can restore the full state and does not model its byte/token cost.
- The receiver detects a mismatch on a subsequent delivered update; exact protocol timing is simplified.
- It does not model reordering, duplication, multiple in-flight bases, partial ROI refreshes, or checksum collision probability.
- The chosen transition probabilities and retry delays are illustrative, not tuned to a target environment.

### Protocol implication

Keep the Round 004 requirements: `stream_id`, `frame_id`, `base_frame_id`, capture timestamp, dimensions, payload kind, and integrity check. Add explicit recovery state:

- `sync_state = synchronized | desynchronized | recovering`
- `recovery_request_id`
- `requested_base_or_keyframe`
- `last_verified_frame_id`

Never silently apply a delta to an unknown base. While desynchronized, the receiver should not treat the displayed state as current; it should request an independently decodable keyframe or ROI refresh.

## 4. Literature and benchmark implications

The recent benchmark literature strengthens the need for realistic evaluation rather than weakening it:

- **UI-I2E-Bench / UI-E2I-Synth (Microsoft Research, 2025)** argues that common GUI grounding benchmarks can overstate performance because targets are too large, instructions too explicit, and UI element types too narrow. Its evaluation includes typical 1080p/1440p displays and implicit instructions. This directly motivates small-target and implicit-instruction cases in our future test set: https://www.microsoft.com/en-us/research/articles/ui-e2i-synth-realistic-and-challenging-ui-grounding-benchmark-for-computer-use-agents/
- **ScreenParse / ScreenVLM (2026)** explores dense screen parsing and a structured ScreenTag representation with element boxes, types, and text. This supports the value of explicit geometry and text structure, but ScreenVLM is a vision-language model; it does not demonstrate that a conventional text-only LLM can infer the representation from pixels: https://arxiv.org/abs/2602.14276
- **PointerBench (2026)** targets fine-grained grounding such as thin spreadsheet sub-elements and character-level text grounding. It reports that fine text grounding remains difficult even for multimodal systems. This is a warning that our test suite must include character-level and thin-target localization, not just button centers: https://arxiv.org/abs/2610.31274
- **ScreenPlay (2026)** compares screenshot-based interaction with natural-language state abstractions on matched tasks and reports that changing the observation/action interface can change model rankings. This supports evaluating the interface as its own variable rather than assuming a text abstraction is automatically easier: https://arxiv.org/abs/2612.22981

These sources motivate test design; they do not validate TAPVT.

## 5. Next experiments

1. Build a deterministic synthetic GUI benchmark with ground-truth boxes, labels, z-order, cursor, occlusion, tiny controls, and task instructions.
2. Generate realistic task descriptions: explicit, relational, and implicit.
3. Include decoy controls with similar labels and colors, overlapping panels, tooltips, menus, and transient notifications.
4. Compare fixed sweep, uniform multiscale, task-only, task+uncertainty, exploration-mixed, and oracle ROI under equal emitted-text budgets.
5. Measure target recall, coordinate error, text exact-match, disambiguation accuracy, and verification success separately.
6. Inject ROI-selection mistakes and test whether the global overview/exploration budget catches them.
7. Test burst loss, reordering, duplication, stale deltas, dropped refresh requests, and recovery overhead.
8. Move to actual Windows screenshots and a blind text-only LLM evaluation only after the synthetic protocol is stable.

## Conclusion

The experiments support a cautious design direction: task-conditioned ROI allocation is promising, uncertainty can help modestly, and an independent consequence multiplier is not justified by this toy model. More importantly, the allocator's quality depends on the relevance signal; a wrong initial selection can starve the correct region of detail.

For temporal updates, explicit version checks plus requested refresh substantially reduced divergence in the simulated burst-loss channel compared with periodic keyframes alone. This is a protocol result under chosen synthetic parameters, not a production reliability guarantee.

The central open question remains unchanged: can a text-only LLM use a compact, explicit screen representation to perform real computer actions more accurately per token than simpler alternatives? This round does not answer that question.
