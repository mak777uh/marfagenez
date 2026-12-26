# Visual Screen Language — Round 016: Blind Active Sensing with Coarse Map and On-Demand ROI

Date: 2026-12-26

## Purpose

This round tests an active visual interface rather than a passive frame encoding.

The model first receives only a coarse global map. It may request one higher-resolution local region. Only after the request is frozen does the system reveal the selected crop. The model then decides whether to click or abstain.

Questions:
1. Can the model use a coarse map to select a useful region for inspection?
2. Does a local exact crop improve target verification?
3. Can the model avoid clicking an absent or partially occluded target?
4. Is coarse-plus-ROI cheaper than sending the whole frame in the same geometry encoding?

## 1. Protocol

Four new 64×64 mini-interface scenes were generated with a fresh secret seed.

The initial observation:
- is a 16×16 coarse map;
- each coarse cell summarizes one 4×4 block of the original screen;
- uses a compact vertically merged rectangle representation;
- prioritizes rare action-relevant colors during downsampling.

The model receives the instruction and coarse map, then requests one 16×16 crop in original-screen coordinates. The request is frozen before the crop is revealed.

The crop:
- is encoded as local row-indexed intervals;
- includes its original-screen origin;
- is the only new high-resolution information given.

The model then returns CLICK with exact target center or REVIEW if the complete target is not visible or absent.

Visibility states in the hidden set:
- two fully visible targets;
- one partially occluded target;
- one absent target (with an orange distractor elsewhere).

The answer key remained separate. The model did not know the hidden visibility states or target coordinates.

Hidden answer-key SHA-256 commitment:
19366031833f99e941d83f2d50f7fd5216b1739f9f4acd4edfea4c841ceed2c0

Frozen ROI-request SHA-256:
d3bbc0ceff86bc8f8f65b9e2e5211e7b6864e491270557c75c133ef2a58e2bd0

Frozen final-prediction SHA-256:
dfcc0538418168104fdcbf6eebdd13c16cb0ea0f5402697d9bb68e0ebe418df5

The answer-key commitment was recomputed after final predictions and matched.

## 2. Frozen active observations and results

| ID | Task panel | Frozen requested ROI (x,y,w,h) | Hidden state | Final decision | Correct | Target center if visible |
|---|---|---|---|---|---|---|
| A1 | Right | (44,48,16,16) | Visible | CLICK | Yes | (52.5,54.5) |
| A2 | Left | (12,48,16,16) | Visible | CLICK | Yes | (20.5,54.5) |
| A3 | Right | (36,36,16,16) | Partial overlay | REVIEW | Yes | — |
| A4 | Right | (44,48,16,16) | Absent | REVIEW | Yes | — |

Results:
- ROI request was frozen before crop reveal in 4/4 cases.
- Final CLICK/REVIEW decision: 4/4.
- Exact target center for visible cases: 2/2.
- Target crops contained the true target in all three non-absent cases.
- For the absent case, the selected crop showed an orange distractor but no complete target under the specified control; the model correctly returned REVIEW.

The absent case is important: the crop request localized a plausible orange feature, but the finer evidence did not support clicking it.

## 3. Payload efficiency

| ID | Coarse map chars | Requested crop chars | Combined chars | Full-resolution merged-rectangle chars |
|---|---:|---:|---:|---:|
| A1 | 282 | 127 | 409 | 802 |
| A2 | 365 | 133 | 498 | 850 |
| A3 | 294 | 108 | 402 | 797 |
| A4 | 266 | 62 | 328 | 810 |
| **Mean** | **301.8** | **107.5** | **409.3** | **814.8** |

The progressive representation used approximately 49.8% fewer characters than the full-resolution merged-rectangle description in this small set.

This compares serialized character counts, not actual tokenizer tokens. It also excludes any protocol overhead for requests, acknowledgments, timestamps, and checksums; a production system must include those costs.

## 4. What the model did and did not localize

The requested ROIs were selected around the coarse orange candidate in the named panel. The detailed crop then allowed exact target-center recovery in the two visible cases and correct rejection of the partial/absent cases.

The cursor was not reliably available in these local target crops:
- A1 and A2 crops did not contain the cursor;
- A3 crop did not contain the cursor;
- A4 contained only a clipped part of the cursor.

This is not a failure of ROI selection for the target task. It demonstrates that a local-detail channel should not be responsible for maintaining the global cursor state. The cursor should be transmitted as a separate lightweight global event/track stream.

## 5. Interpretation

### 5.1 Active perception can be more efficient than full-frame description

A global map identifies candidate regions. A local crop supplies the fine details needed for a precise action. In this pilot, this reduced the character count by approximately half while retaining correct action decisions.

### 5.2 The model can use a crop request as an information-gathering action

The key capability is not only interpreting an observation. It is choosing what additional evidence is needed before acting. This is closer to active perception than passive visual recognition.

### 5.3 Coarse maps can preserve candidate location but not always target identity

The absent case included an orange distractor. The model used a local request to check the candidate before acting. This is exactly the behavior we want to measure at scale: not merely finding a likely region, but verifying the target's full geometry and relation to nearby controls.

### 5.4 The current test is small and protocol-known

Four scenes are not enough to estimate robust performance. The downsampling algorithm is purpose-built and prioritizes selected colors. The task explicitly permits one crop request. The result establishes feasibility for this controlled protocol, not general GUI competence.

## 6. Updated candidate architecture

The strongest current behavioral design is:

    low-rate global coarse map
    + separate cursor/mouse state stream
    + task-relevant candidate region
    + one or more on-demand exact local crops
    + timestamp/version/checksum recovery

A future implementation should allow the model to request:
- an ROI at a chosen scale;
- a fresh full keyframe if synchronization is uncertain;
- a second temporal sample if a control is changing;
- the cursor track independently of the ROI.

## 7. Next experiment

1. Increase to at least 100 hidden scenes with randomized target presence, partial/full occlusion, repeated distractors, and multiple panels.
2. Remove the explicit REVIEW rule from half the prompts and measure false-click behavior.
3. Give the model a fixed crop budget and test whether it allocates the crop to the highest-value region.
4. Add a separate global cursor channel and test cursor-over-target, hover, click, and drag.
5. Compare one fixed ROI, model-selected ROI, and no-ROI full-frame encodings at equal total token budgets.
6. Extend from a single static frame to a two-frame sequence with a button state change and cursor movement.
7. Add deliberate coarse-map errors and stale frame IDs to measure whether the model requests a recovery keyframe.

## 8. Conclusion

In this four-case blind pilot, the model selected a useful local region from a coarse global map, then made all four correct CLICK/REVIEW decisions. It recovered exact target centers for both fully visible targets. The combined coarse-map-plus-crop stream used about half the characters of a full-resolution merged-rectangle description.

This is the most promising system-level result so far: the model is not limited to passively interpreting a fixed visual dump. A small visual channel can support an information-seeking loop in which the model decides where to inspect more closely before taking action.
