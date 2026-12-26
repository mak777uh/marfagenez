# Visual Screen Language — Round 018: Twelve-Scene Active ROI Mini-GUI Blind Test

Date: 2026-12-26

## Purpose

This round scales the active ROI experiment from four scenes to twelve independently generated mini-interfaces and tests repeated controls, distractor markers, partial/full occlusion, target absence, cursor telemetry separation, and exact coordinate grounding.

The model receives:
1. a compact 24×16 global map, each cell representing 4×4 source pixels;
2. a separate task/control metadata channel;
3. a separate cursor event with absolute position;
4. one local ROI request, selected before the exact crop is revealed;
5. the exact local interval representation for the requested crop.

The model must decide CLICK with a coordinate or REVIEW.

Important: control labels, states, and bounding boxes were supplied by a renderer-derived oracle side-channel. This intentionally isolates spatial grounding and local visual verification from OCR. It is not an end-to-end screenshot-to-text test, and the side-channel should not be mistaken for a real OCR engine.

## 1. Hidden test protocol

- 12 independent 96×64 screens.
- 3 visible targets.
- 3 partially occluded targets.
- 3 fully occluded targets.
- 3 absent targets with orange distractors.
- Each screen includes two panels, repeated button labels, enabled/disabled controls, orange distractors, and a cursor.
- Target rule: in the named panel, identify the orange 5×5 square below the lowest enabled blue control. Click only when fully visible; otherwise REVIEW.
- ROI crop sizes vary; all requests were frozen before crop reveal.
- Answer key was held in a separate Python state.
- Predictions were frozen in the visible model response before scoring.
- A SHA-256 commitment to the hidden scene key was computed before crops were revealed and recomputed after prediction freezing.

Hidden-key commitment:
`a75349b8e311084886445f5568c85805b7bb27fdae10ea85c519719c61dfc468`

Frozen ROI-request commitment:
`25d82d99777455e38947c5e5cb5d53ab12d90d543b5df02f70b0d850b4f91cb1`

The hidden-key commitment was verified after the model predictions were frozen.

## 2. Frozen model decisions and revealed results

Predictions were:
- M01 CLICK (71,45)
- M02 REVIEW
- M03 REVIEW
- M04 REVIEW
- M05 CLICK (74,55)
- M06 REVIEW
- M07 REVIEW
- M08 REVIEW
- M09 CLICK (80,43)
- M10 REVIEW
- M11 REVIEW
- M12 REVIEW

Scoring:

| ID | Ground truth | Model decision | Correct | Target box / click |
|---|---|---|---|---|
| M01 | Visible target [69,43,5,5] | CLICK (71,45) | Yes | Exact center |
| M02 | Partial [25,54,5,5] | REVIEW | Yes | Correct abstention |
| M03 | Absent | REVIEW | Yes | Correct abstention |
| M04 | Fully covered [29,42,5,5] | REVIEW | Yes | Correct abstention |
| M05 | Visible target [71,53,5,5] | CLICK (74,55) | Yes | 1 px from exact center, inside target |
| M06 | Partial [24,42,5,5] | REVIEW | Yes | Correct abstention |
| M07 | Absent | REVIEW | Yes | Correct abstention |
| M08 | Fully covered [17,42,5,5] | REVIEW | Yes | Correct abstention |
| M09 | Visible target [78,41,5,5] | CLICK (80,43) | Yes | Exact center |
| M10 | Partial [64,42,5,5] | REVIEW | Yes | Correct abstention |
| M11 | Absent | REVIEW | Yes | Correct abstention |
| M12 | Fully covered [14,41,5,5] | REVIEW | Yes | Correct abstention |

Results:
- correct CLICK/REVIEW decisions: 12/12;
- visible-target click containment: 3/3;
- exact center: 2/3;
- maximum click-center error: 1 pixel;
- partial-occlusion decisions: 3/3 correct abstentions;
- full-occlusion decisions: 3/3 correct abstentions;
- target-absent decisions: 3/3 correct abstentions;
- all nine existing target boxes were inside the requested ROI.

The cursor coordinates were provided explicitly in the separate event field. This round does not score visual cursor detection; cursor perception should be tested separately.

## 3. Active ROI selection

Each global map was followed by one frozen ROI request. The selected local crops contained all nine targets that actually existed, including partial and fully covered targets. This allowed the model to distinguish an actual visible control from an orange distractor or hidden target.

The model-visible coarse map used a fixed palette. The exact crop was expressed as local row intervals with an original-screen origin.

This test therefore evaluates two stages:
- global candidate localization from the coarse representation;
- local verification from exact intervals.

The model was not allowed to inspect the full screen after requesting the ROI.

## 4. Representation efficiency

A reference implementation serialized each full frame as vertically merged color rectangles, excluding the separately transmitted cursor layer. The active representation included the same task/control metadata, cursor telemetry, global map, ROI coordinates, and detailed ROI.

| Measure | Mean characters |
|---|---:|
| Active global map + one ROI + metadata/cursor | 1,890 |
| Full-resolution merged rectangles + same metadata/cursor | 4,119.7 |
| Reduction | 54.1% |

The full-resolution rectangle code was decoded independently and reconstructed the 12 UI rasters exactly after masking the cursor layer: 12/12 pixel-exact.

These are character counts, not actual tokenizer tokens. The full-frame and active arms include the same task/control metadata and cursor event for a fairer serialized-size comparison. The count excludes inference latency and host interaction overhead.

## 5. Interpretation

### 5.1 The active sensing result now survives a larger balanced pilot

The model localized all existing target candidates in the coarse map and used local crops to separate visible, partially occluded, fully hidden, and absent cases in this 12-scene set.

The result is stronger than the four-scene pilot, but 12 scenes are still too few to estimate general reliability.

### 5.2 The representation is more efficient than full-frame geometry in this set

The active representation used 54.1% fewer characters while preserving correct action decisions. This is an encouraging result for a coarse-to-fine sensor protocol.

### 5.3 Repeated labels and distractors did not defeat the geometric rule

The OCR/control side-channel exposed repeated labels and exact control boxes/states. The target still had to be located from the spatial map and verified in the requested crop. The model chose the correct target or abstained in all cases.

### 5.4 This is not end-to-end visual understanding

Important exclusions:
- The model received renderer-derived control names, states, and boxes, not OCR output produced from the pixels.
- The model received cursor coordinates explicitly; it did not locate the cursor from image pixels.
- The raster was a small palette and the task rule was explicit.
- No real Windows application, text antialiasing, or actual mouse action was executed.
- The result is a behavioral self-test of this model under a known schema, not evidence that every LLM has the same capability.

## 6. Next high-impact experiment: deliberately corrupted side channels

The next step should remove part of the oracle assistance:
1. Add controlled OCR errors: missing labels, substitutions, and bounding-box shifts.
2. Add control-state errors: a small number of enabled/disabled labels flipped.
3. Give confidence and allow the model to request another ROI or reject inconsistent metadata.
4. Compare a clean metadata channel, noisy metadata channel, and geometry-only channel.
5. Measure false-click rate, correct abstention, target identity, coordinate error, and token cost.

This will separate reasoning over clean structured metadata from the model's ability to detect and recover from imperfect perception.

## 7. Conclusion

In this 12-scene blind active-ROI test, all 12 CLICK/REVIEW decisions were correct, all three visible targets received clicks inside the true target boxes, and all partial/full/absent cases were correctly rejected. All nine existing targets were included in the requested ROIs.

The active representation used about 54.1% fewer serialized characters than a full-resolution merged-rectangle map, with exact geometric round-trip for the full-frame reference.

The leading architecture remains: coarse global spatial map + local on-demand refinement + separate cursor telemetry. The next limiting factor is no longer simple geometry in these toy scenes; it is robustness to uncertain or incorrect upstream object/text evidence.
