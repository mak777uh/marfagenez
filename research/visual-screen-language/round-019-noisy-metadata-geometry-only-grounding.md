# Visual Screen Language — Round 019: Noisy Metadata and Geometry-Only Active Grounding

Date: 2026-12-26

## Purpose

This round reduces reliance on renderer-provided control metadata. It compares three conditions:

1. clean control metadata (labels, state, and boxes);
2. deliberately corrupted metadata (label substitutions, state flips, and box shifts);
3. no control metadata (the model must infer button geometry and enabled/disabled appearance from the global map and local crop).

The task is to find an orange square below the lowest enabled blue control in a named panel, and click only when it is fully visible.

## 1. Hidden test protocol

- 12 independent 96×64 screens.
- Four screens per condition.
- Balanced across visible, partial-occlusion, full-occlusion, and target-absent scene modes.
- Each screen has two panels, three controls per panel, repeated button labels, colored distractors, and a cursor.
- The model receives a 24×16 global map (4×4 source pixels per cell), then one frozen local ROI, encoded as exact colored row intervals.
- The cursor coordinate is provided as a separate event; this round does not score visual cursor localization.
- The answer key is stored separately from model-visible data.

Hidden answer-key commitment:
`080e0bca4add585ef4521fb9bba5b3a96eb3518975183746f59af50aeee4c294`

Frozen ROI-request commitment:
`65186a39c355e4087038a5679cf6a4e973a69bb4cb10088c717b1bacbcb258c9`

Both commitments were verified after predictions were frozen.

## 2. Frozen predictions

- N01 — CLICK (70,53)
- N02 — REVIEW
- N03 — REVIEW
- N04 — REVIEW
- N05 — REVIEW
- N06 — REVIEW
- N07 — REVIEW
- N08 — REVIEW
- N09 — CLICK (69,53)
- N10 — REVIEW
- N11 — REVIEW
- N12 — REVIEW

## 3. Revealed scoring

| ID | Condition | Hidden scene | Ground truth | Prediction | Result |
|---|---|---|---|---|---|
| N01 | No metadata | Visible target [68,51,5,5] | CLICK | CLICK (70,53) | Correct; exact center |
| N02 | Noisy metadata | Partial target [19,55,5,5] | REVIEW | REVIEW | Correct |
| N03 | Noisy metadata | Absent | REVIEW | REVIEW | Correct |
| N04 | Clean metadata | Fully covered [21,53,5,5] | REVIEW | REVIEW | Correct |
| N05 | Clean metadata | No eligible enabled control in selected panel; no target | REVIEW | REVIEW | Correct |
| N06 | No metadata | Partial target [69,55,5,5] | REVIEW | REVIEW | Correct |
| N07 | Noisy metadata | Absent | REVIEW | REVIEW | Correct |
| N08 | No metadata | No eligible enabled control in selected panel; no target | REVIEW | REVIEW | Correct |
| N09 | Clean metadata | Visible target [67,51,5,5] | CLICK | CLICK (69,53) | Correct; exact center |
| N10 | No metadata | Partial target [22,27,5,5] | REVIEW | REVIEW | Correct |
| N11 | Clean metadata | Absent | REVIEW | REVIEW | Correct |
| N12 | Noisy metadata | Fully covered [17,43,5,5] | REVIEW | REVIEW | Correct |

Aggregate:
- total correct decisions: 12/12;
- clean metadata: 4/4;
- noisy metadata: 4/4;
- no metadata: 4/4;
- visible-target click containment: 2/2;
- exact click center: 2/2.

No-metadata cases:
- N01 correctly selected a visible target at exact center.
- N06 correctly abstained on a partial target.
- N08 correctly abstained when the selected panel had no enabled control and therefore no eligible target.
- N10 correctly abstained on a partial target.

## 4. What was actually corrupted

Across the four noisy cases, the renderer-derived metadata contained:
- 3 label substitutions;
- 4 state flips;
- 7 bounding-box shifts.

The relevant-panel distribution matters:
- N02: the corrupted fields were on the opposite panel from the task.
- N03: the state flip was on the opposite panel; relevant-panel geometry shifts did not change the required REVIEW decision because the target was absent.
- N07: a relevant-panel enabled/disabled state was flipped, but the target was absent.
- N12: a relevant-panel state was flipped, but the target was fully occluded.

Therefore this round does **not** prove that the model can reliably override a misleading state field when that field would change which visible target should be clicked. The conditions were noisy, but most state conflicts did not create an action-changing ambiguity.

This limitation is central and motivates the next targeted experiment.

## 5. Interpretation

1. The model completed the simple active grounding task in all three metadata regimes.
2. In the no-metadata arm, the low-resolution color map plus a local crop was sufficient for the tested cases.
3. No false click occurred in the noisy arm.
4. The current balanced set contains only two visible-target clicks, so it is too small to estimate a reliable false-click rate.
5. The task rule is explicit and the palette is small. This is not a real screenshot/OCR benchmark.

## 6. Next high-information experiment: action-changing contradictions

The next experiment must deliberately create cases in which:
- the actual lowest enabled control is visibly blue;
- metadata incorrectly marks it disabled (or marks a disabled lower control as enabled);
- the two interpretations imply different target locations;
- both candidate orange targets are plausible;
- only one candidate is truly below the visually enabled anchor.

Ask the model to report:
1. which control it used as the anchor;
2. whether metadata conflicts with visual evidence;
3. the target coordinate or REVIEW.

Balance:
- clean metadata;
- corrupted metadata that changes the correct anchor;
- no metadata;
- geometry with deliberate ambiguity or occlusion.

A successful result requires choosing the visually supported anchor in conflict cases, not merely returning REVIEW for absent/covered scenes.

## 7. Conclusion

In this 12-scene pilot, the model made all decisions correctly under clean, noisy, and absent metadata conditions. However, the task did not yet contain enough action-changing metadata conflicts to demonstrate robust self-correction. The next round will directly test whether the receiver can detect and resolve a contradiction between a structured control-state field and the visual geometry itself.
