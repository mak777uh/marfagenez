# Visual Screen Language — Round 004: ROI Budgeting and Delta Recovery

Date: 2026-12-26

## Purpose

This round operationalizes two parts of the Task-Aware Progressive Visual Telemetry (TAPVT) hypothesis:

1. allocate a constrained text budget across screen regions;
2. prevent temporal-delta updates from silently corrupting the receiver's screen state after packet loss.

This is a **synthetic engineering experiment**, not a benchmark of Windows screenshots and not an evaluation with a real text-only LLM. All numbers below come from explicit toy models. They test protocol behavior and expose assumptions; they do not establish end-to-end agent performance.

## 1. ROI allocation experiment

### Setup

- 10,000 deterministic-seed Monte Carlo scenarios.
- 16 candidate screen regions per scenario.
- 1–3 action-critical regions, selected sparsely.
- Each region can receive no detail, medium detail (12 token-units), or exact detail (an additional 24 token-units).
- Total available detail budget varies from 72 to 144 token-units.
- Critical regions sometimes require exact detail when their synthetic ambiguity is high.
- The evaluation score is the fraction of critical regions that reach their required detail level; medium detail receives partial credit when exact detail is required.

Four policies were compared:

- **Uniform:** spend the budget on a fixed spatial sweep, independent of the task.
- **Task-only:** prioritize regions by task relevance.
- **Task + uncertainty:** prioritize relevance with an uncertainty multiplier.
- **Task + uncertainty + consequence:** additionally weight the estimated consequence of a wrong action.

The adaptive policies use a greedy marginal-utility-per-token heuristic. The experiment therefore tests these particular heuristics, not every possible allocator.

### Results

| Policy | Mean critical-region score |
|---|---:|
| Uniform fixed sweep | 0.3807 |
| Task-only | 0.9742 |
| Task + uncertainty | 0.9860 |
| Task + uncertainty + consequence | 0.9852 |

Paired bootstrap intervals (2,000 resamples) for improvement over uniform:

- Task-only: +0.5935; 95% bootstrap interval [0.5865, 0.6003].
- Task + uncertainty: +0.6053; interval [0.5985, 0.6120].
- Task + uncertainty + consequence: +0.6044; interval [0.5977, 0.6113].

The mean paired gain of task + uncertainty over task-only was only +0.0118. Adding consequence weighting was slightly worse than task + uncertainty in this simulation (-0.0009).

### Interpretation

The strongest result is not that a sophisticated score wins. It is that **task-conditioned allocation dominates a task-blind fixed sweep when critical regions are sparse and the task signal is available**.

The extra uncertainty term provides a small improvement in this toy setup. The consequence term does not add value here. It would be premature to bake all three terms into a complex priority formula.

A sensible next design is therefore a small, auditable allocator:

1. retain a cheap global map;
2. rank candidate regions by task relevance;
3. request medium detail for the highest-ranked regions;
4. spend exact-detail budget only where ambiguity or an explicit verification requirement justifies it;
5. expose the ranking evidence and confidence to the LLM rather than hiding the decision.

### Important limitations

- Task relevance is supplied as a synthetic numeric signal. A real system must estimate it from the user's instruction, current agent state, recent actions, and observed screen evidence.
- The model assumes known per-region token costs and a known required-detail threshold.
- Fixed raster order is a deliberately task-blind baseline; it is not the strongest possible uniform or multiscale baseline.
- The task score is not a measured click success rate.
- Token-units are abstract units, not counts from a target model tokenizer.
- No text-only LLM was called.

## 2. Delta stream loss and resynchronization

### Setup

A scalar state sequence was used as a minimal protocol simulation:

- 10,000 sequential updates;
- independent update-loss probability of 3%;
- periodic keyframe every 30 frames;
- each delta is defined relative to the immediately preceding frame.

With no base-version check, a receiver can apply a later delta to the wrong state after a missing update. With versioning, each delta declares the exact base frame/version it expects.

### Results

Observed loss rate: 2.92% (292 lost updates).

- In the unversioned simulation, the receiver was silently divergent for 3,186 of 10,000 frames (31.86%) before periodic keyframe refresh.
- In the versioned simulation, all 292 losses were detectable by the next received delta's base-version mismatch (or by the next keyframe if no delta arrived first).

This is a deliberately simple independent-loss model. It does not simulate burst loss, reordering, duplicate delivery, concurrent capture, checksum collisions, or real transport latency.

### Protocol implication

A delta must not be interpreted without its dependency identity. Minimum envelope:

- `stream_id`
- `frame_id`
- `base_frame_id`
- `capture_timestamp`
- `screen_dimensions`
- `payload_kind` (delta / keyframe / ROI refresh)
- `payload_checksum`

Receiver rules:

1. Apply a delta only if `base_frame_id == current_frame_id`.
2. Reject stale, duplicate, or out-of-order updates unless the protocol explicitly supports reordering.
3. On base mismatch, mark the state as desynchronized; do not guess or apply the delta.
4. Request a keyframe or an independently decodable ROI refresh.
5. Verify the resulting state using a checksum or equivalent integrity check.
6. Resume deltas only from the verified new base version.

Periodic keyframes bound recovery time even if a refresh request is lost. On-demand recovery can reduce latency when a mismatch is detected quickly. Burst-loss tests are required before choosing a production policy.

## 3. Literature check: what this does and does not establish

Recent work reinforces that spatial allocation under a fixed visual-token budget is an active research question, but it does not solve our text-only receiver problem:

- **Foveated Compression: Selective High-Resolution Preservation for Token-Efficient VLMs** (2026): https://arxiv.org/abs/2610.07729 . The reported results are mixed: learned region selection can beat random/fixed allocation at some budgets, but whole-image resizing remains a strong baseline, and an oracle region selector leaves substantial headroom. This is a useful warning against assuming ROI selection always wins. Its receiver is a vision-language model, not an ordinary text-only LLM.
- **Query Independent Variable Rate Visual Token Coding** (2026): https://arxiv.org/abs/2610.00204 . This explores allocating different rates to visual tokens rather than simply discarding tokens. It is relevant to rate-distortion design, but its latent visual-token representation is not directly readable by a text-only model.
- **RFC 2032 (H.261 RTP payload format)**: https://datatracker.ietf.org/doc/rfc2032/ . It describes sequence numbers for detecting packet loss and explains how inter-frame dependencies can propagate corruption until intra-coded refresh.
- **RFC 2354, Options for Repair of Streaming Media**: https://www.rfc-editor.org/rfc/rfc2354 . It discusses sequence numbers, timestamps, and repair strategies for streams.

The useful transfer is architectural: task-aware allocation and explicit dependency/recovery metadata. The visual-token methods themselves cannot be assumed to transfer to our text serialization.

## 4. Updated working hypothesis

TAPVT should start with the simplest policy that can be falsified:

- global context is always present;
- task-relevant regions are selected first;
- uncertainty triggers additional detail only when it changes the required evidence;
- exact local evidence is emitted in a readable textual representation (coordinates, geometry, visible text, colors, overlap/order, cursor, and confidence);
- deltas are versioned and never applied to an unknown base;
- the receiver can request a keyframe or a specific ROI refresh.

Priority should initially be represented as an auditable ranking, not a supposedly universal weighted formula. We should compare learned or calibrated weights only after collecting real action outcomes.

## 5. Next experiments

1. Replace synthetic relevance with task-derived candidate ROIs from actual Windows screenshots and explicit tasks.
2. Compare fixed raster, uniform multiscale, task-only, task+uncertainty, and oracle ROI selection at exactly equal **target-tokenizer** budgets.
3. Measure target localization, text transcription, control disambiguation, and successful action/verification separately.
4. Test adjacent-region context: selecting only the target may omit labels, menus, or nearby controls needed to disambiguate it.
5. Test burst loss, reordering, duplicate deltas, stale updates, and refresh-request loss.
6. Compare periodic keyframes, on-demand keyframes, and independently decodable ROI refreshes for recovery latency and token overhead.
7. Run a blind evaluation with an actual text-only LLM API. The encoder must not leak hidden image access to the model.

## Conclusion

The synthetic evidence supports two modest engineering decisions: task-conditioned ROI allocation deserves priority over a task-blind fixed sweep, and temporal deltas need explicit base-version checks plus a recovery path. It does **not** show that TAPVT already works on real screens, that the proposed priority formula is optimal, or that a text-only LLM can successfully operate a desktop from this representation.

