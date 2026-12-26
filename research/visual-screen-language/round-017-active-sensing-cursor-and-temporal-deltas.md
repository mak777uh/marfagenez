# Visual Screen Language — Round 017: Active ROI Refinement, Cursor Telemetry, and Temporal UI Deltas

Date: 2026-12-26

## Purpose

This round advances two system-level hypotheses:

1. A text-only model can use a coarse global screen map to request local detail, while keeping cursor state in a separate lightweight channel.
2. A text-only model can maintain a simple screen state from a base geometry map plus sparse pixel/state deltas and pointer events, without receiving a second full frame.

The experiments use synthetic mini-interfaces and a hidden Python-side answer key. The active-ROI and temporal experiments are separate batches.

## Executive results

### Active sensing batch
- 8 scenes: 3 visible targets, 2 partially occluded targets, 3 absent targets.
- Correct CLICK/REVIEW decisions: 8/8.
- Click coordinates correct on visible targets: 3/3.
- Cursor coordinates decoded from a separate event stream: 8/8.
- All five existing targets were eventually inspected; four were inside the first ROI and one required a second request.
- Mean active payload: 615.25 characters, compared with 1,134.25 characters for a full-resolution merged-rectangle map, about 45.8% fewer characters in this small pilot.

### Temporal batch
- 8 independent before/after interface transitions.
- Changed-control identification: 8/8.
- Click hit/miss classification: 8/8.
- Final cursor coordinates: 8/8.
- Delta reconstruction: 8/8 exact pixel-for-pixel.
- Mean second-frame delta payload was 83.9% shorter than the full second-frame geometry map.
- Base + delta + pointer averaged 686.1 characters, compared with 1,120.5 characters for two full geometry maps plus the same pointer events (38.8% lower total serialized character count).

These are pilot results from one model on synthetic interfaces. Character counts are not tokenizer token counts.

## Part A — Active sensing with a separate cursor channel

### A1. Scene construction

Eight independent 128×96 scenes were generated with a random seed kept inside the Python experiment state. The scenes contained:
- two panels;
- three horizontal controls per panel, each blue (enabled) or gray (disabled);
- small orange candidates and distractors;
- optional magenta overlay;
- a cursor cross.

The target instruction was relational: find the orange square below the lowest enabled blue control in the named panel. Click only if the target is present and not materially occluded; otherwise review.

A 16×12 global map represented 8×8 source-pixel blocks using a compact symbol palette. The model was shown the named panel and map, then requested one 32×32 ROI. Q07 required a second ROI because the first crop did not cover the candidate suggested by the coarse map.

The ROI requests were frozen before crop reveal. The cursor was sent separately as an absolute starting point plus a movement delta and button state.

Important protocol qualification: the answer key was stored in a separate hidden Python variable during prediction, but this active batch did not have a cryptographic commitment emitted before the predictions. A post-hoc audit digest is recorded below. The temporal batch in Part B did use a pre-prediction commitment. Future active batches must also precommit the answer key.

Post-hoc active-key digest (not a precommitment):
363cb3964749d622b903121dc68b1218d2b39f81c54bce0ff6992382d7d19019

### A2. Frozen decisions and scoring

The target boxes are recorded with inclusive raster endpoints. The cursor is treated as an independent layer: its pixels do not count as UI occlusion once the separate pointer channel is available.

| ID | Hidden UI state | Model decision | Predicted target center | True target center | Cursor decoded | Result |
|---|---|---|---:|---:|---:|---|
| Q01 | Absent | REVIEW | — | — | (120,21) | Correct |
| Q02 | Visible; one edge pixel under pointer | CLICK | (83,69) | (83,69) | (87,70) | Correct |
| Q03 | Absent | REVIEW | — | — | (23,69) | Correct |
| Q04 | Visible | CLICK | (23,55) | (23,55) | (120,82) | Correct |
| Q05 | Absent | REVIEW | — | — | (8,25) | Correct |
| Q06 | Partially occluded | REVIEW | — | — | (6,70) | Correct |
| Q07 | Visible; first ROI missed vertically | CLICK after second ROI | (23,41) | (23,41) | (99,46) | Correct |
| Q08 | Partially occluded | REVIEW | — | — | (113,63) | Correct |

Results:
- CLICK/REVIEW decision: 8/8.
- Exact target center for visible cases: 3/3.
- Cursor final coordinate: 8/8.
- Existing targets covered by the first crop: 4/5.
- Existing targets covered after Q07's second crop: 5/5.

Q02 requires a clear scoring convention: the cursor cross covers one pixel at the edge of the orange target. The target's own UI pixels are otherwise fully visible. Because cursor telemetry is separate, the pointer can be masked as a separate layer rather than misclassified as a permanent UI overlay.

### A3. Active-sensing payload budget

The active payload count includes the coarse map, cursor telemetry, ROI request coordinates, one detailed ROI for every case, and the extra second ROI for Q07.

| ID | Active stream chars | Full-resolution rectangle map chars |
|---|---:|---:|
| Q01 | 449 | 1,163 |
| Q02 | 665 | 1,158 |
| Q03 | 621 | 1,066 |
| Q04 | 522 | 1,074 |
| Q05 | 494 | 1,022 |
| Q06 | 653 | 1,160 |
| Q07 | 926 | 1,220 |
| Q08 | 592 | 1,211 |
| **Mean** | **615.25** | **1,134.25** |

Mean character reduction: approximately 45.8%.

The Q07 second request is included in the active cost. The comparison does not include tokenizer segmentation, inference latency, or host round-trip overhead. Both must be measured when a specific text-only model endpoint and tokenizer are available.

### A4. Interpretation

1. A coarse map plus a separate pointer channel can carry useful global state.
2. The model selected a useful ROI in four of five target-present scenes on its first request.
3. In Q07, the first crop missed the target because the relevant control/target was higher than the fixed lower crop. The model noticed from the coarse map that there was a plausible candidate above and requested a second crop. This is a meaningful active-perception behavior.
4. The separate pointer stream gave exact final cursor coordinates in all eight scenes. It is preferable to relying on a tiny cursor glyph embedded in a downsampled global map.
5. The 45.8% saving is promising, but the task was deliberately limited to a small palette and a simple relational target.

### A5. Renderer caveat

The generator calls PIL ImageDraw.rectangle with inclusive end coordinates. Although the nominal target was described as a 4×4 square, the rendered square is actually 5×5 pixels. The scoring table uses the true rendered pixel geometry. The next renderer version must use half-open boxes or subtract one from right/bottom endpoints so requested and rendered target sizes agree.

## Part B — Temporal state updates from deltas and mouse events

### B1. Protocol and precommitment

A separate batch generated eight 96×64 interfaces with four blue controls. Each trial included:
- a base screen geometry map;
- pointer telemetry: absolute start, movement delta, button-down, button-up;
- a sparse pixel delta from frame F0 to F1.

If the click landed inside a control, its interior changed from blue (palette 3) to green (palette 8). Misses produced no pixel changes.

The model was asked to identify:
- final cursor coordinates;
- whether a button changed;
- which button changed, if any;
- whether the click landed inside a control.

The answer key commitment was computed before the encoded payloads were shown:

b6ae900224c82529f156b992fcc8f35a39977b1aacb9ebf8b76eb42e93c4a186

After predictions were frozen, the canonical hidden key was recomputed and the commitment matched.

### B2. Frozen predictions and revealed results

| Trial | Predicted changed control | True changed control | Predicted hit/miss | True hit/miss | Predicted final cursor | True final cursor | Result |
|---|---|---|---|---|---:|---:|---|
| T01 | Top-right | Top-right | Hit | Hit | (68,19) | (68,19) | Correct |
| T02 | None | None | Miss | Miss | (59,33) | (59,33) | Correct |
| T03 | Top-right | Top-right | Hit | Hit | (72,25) | (72,25) | Correct |
| T04 | None | None | Miss | Miss | (38,15) | (38,15) | Correct |
| T05 | Top-right | Top-right | Hit | Hit | (57,24) | (57,24) | Correct |
| T06 | None | None | Miss | Miss | (79,55) | (79,55) | Correct |
| T07 | None | None | Miss | Miss | (6,32) | (6,32) | Correct |
| T08 | None | None | Miss | Miss | (44,48) | (44,48) | Correct |

Results:
- Changed-control identification: 8/8.
- Click hit/miss: 8/8.
- Cursor coordinate: 8/8.

### B3. Exact delta reconstruction

A reference decoder applied the sparse old-to-new pixel runs to the base frame. All eight reconstructed F1 frames matched the generated post-action state pixel-for-pixel.

| Measure | Mean characters |
|---|---:|
| Base frame geometry | 518 |
| Full second-frame geometry | 518 |
| Sparse delta | 88.5 |
| Pointer event stream | 84.5 |
| Two full frames + pointer | 1,120.5 |
| Base + delta + pointer | 686.1 |

The delta is approximately 83.9% shorter than a full second-frame geometry description. Including the base frame and pointer event stream, the total payload falls by approximately 38.8% compared with sending two full geometry descriptions.

On hit trials, the current row-run delta repeats the same horizontal change for nine consecutive rows, requiring 158 characters. A vertically merged delta rectangle could reduce this further. On misses, the explicit NO_PIXEL_CHANGE record requires 39 characters including the protocol header.

### B4. Interpretation

1. A base geometry map plus a compact pixel delta can preserve screen state exactly in this controlled case.
2. Cursor motion and button state are easier to track when sent as a separate event channel.
3. The model correctly linked the click endpoint, base control geometry, and post-click state delta.
4. The model could distinguish a true state change from a click in empty space.
5. This still tests a simple deterministic color transition, not arbitrary application semantics, animations, scroll behavior, or a real operating system.

## 3. Combined architecture evidence

The strongest current candidate is now:

    low-rate global coarse map
    + separate cursor/mouse event track
    + task-selected local ROI
    + base screen state plus sparse temporal deltas
    + versioned keyframe recovery

The streams have distinct roles:
- the global map answers "where should I look?";
- the ROI answers "what is actually there?";
- the pointer stream answers "where is the input device and what state is it in?";
- the delta stream answers "what changed since the previous state?";
- the model chooses when to request more evidence.

This is a functional sensor interface hypothesis, not a claim that the model has acquired biological vision or a common internal visual circuit.

## 4. Next high-impact experiments

1. Repeat active sensing with at least 100 scenes and a pre-prediction hash commitment. Balance visible, partial, fully hidden, and absent cases. Correct the 4×4/5×5 renderer mismatch.
2. Compare one fixed ROI, model-selected ROI, and up to two adaptive ROIs at equal total character and tokenizer budgets.
3. Add a target-absent condition without explicitly announcing that absence is possible. Measure false-click rate and confidence calibration.
4. Extend pointer events to hover, drag, scroll, and button-held intervals; test trajectories with multiple intermediate points.
5. Add temporal distractors: a button changes for reasons unrelated to the click, a popup appears after a delay, and an event is dropped. Test whether the model requests a refresh rather than hallucinating state.
6. Compare row-delta, vertically merged delta rectangles, and object-state deltas.
7. Increase to 128×96 and introduce repeated labels, small icon-like controls, overlapping windows, and more realistic text shapes.
8. Keep the next stage synthetic until a strong, reproducible protocol is established; then test a controlled set of real Windows screenshots.

## 5. Conclusion

This round adds two important pieces to the emerging visual interface:

- Active ROI refinement plus separate cursor telemetry supported correct decisions on all eight pilot scenes; one scene required a second crop because the first request missed the relevant vertical region.
- A base screen plus sparse temporal delta and mouse events supported exact state reconstruction and correct hit/miss inference on all eight temporal trials.

The next research frontier is not simply a more compact static screen code. It is a synchronized, active, temporal visual channel that lets the model maintain a useful world state and ask for evidence before acting.
