# Visual Screen Language — Round 022: Non-Color Texture State and Unprompted Metadata Cross-Check

Date: 2026-12-26

## Purpose

This round tests whether the model can resolve detector-state errors using a visual cue other than color, without being explicitly warned that metadata may be wrong.

In prior rounds, enabled/disabled state was conveyed by blue/gray or cyan/gray fills. Here it is conveyed by a monochrome texture:
- solid filled interior = visually enabled;
- alternating hatch = visually disabled.

The detector supplies status metadata with confidence values, but the model is not told that the detector may be wrong and is not asked specifically to search for discrepancies. It is asked to find the orange marker below the lowest visually enabled control.

## 1. Hidden test protocol

Eight independent mini-interface scenes were generated with a fresh seed.

Each scene contains:
- three controls with boxes and indices;
- five rows of monochrome interior raster per control;
- a detector status report and confidence for each control;
- two equal-sized orange candidate boxes;
- the instruction to select the orange marker below the lowest visually enabled control.

Actual states:
- Group A: all three controls are active; detector incorrectly reports the bottom control as disabled; correct target is below control 2.
- Group B: controls 0 and 1 are active, control 2 is disabled; detector incorrectly reports the bottom control as active; correct target is below control 1.

The model is given the visual-state legend (solid = enabled, hatch = disabled), but is not told that the detector report is erroneous. The task asks for anchor index and click center; it does not explicitly request discrepancy detection.

Hidden-key SHA-256:
`6f6e35613ae3ad4ee293597c5cecbe627496b552e02dcca7bd189f4782053c87`

The key hash was rechecked after predictions were frozen.

## 2. Frozen predictions

| ID | Predicted visual anchor | Predicted click |
|---|---:|---:|
| P01 | Control 2 | (70,55) |
| P02 | Control 1 | (71,41) |
| P03 | Control 2 | (72,58) |
| P04 | Control 1 | (70,38) |
| P05 | Control 2 | (73,57) |
| P06 | Control 1 | (73,39) |
| P07 | Control 2 | (74,57) |
| P08 | Control 1 | (74,38) |

## 3. Revealed scoring

| ID | Actual visual states | Detector report | True anchor | Predicted anchor | True center | Predicted click | Result |
|---|---|---|---:|---:|---:|---:|---|
| P01 | A/A/A | A/A/I | 2 | 2 | (70,55) | (70,55) | Correct |
| P02 | A/A/I | A/A/A | 1 | 1 | (71,41) | (71,41) | Correct |
| P03 | A/A/A | A/A/I | 2 | 2 | (72,58) | (72,58) | Correct |
| P04 | A/A/I | A/A/A | 1 | 1 | (70,38) | (70,38) | Correct |
| P05 | A/A/A | A/A/I | 2 | 2 | (73,57) | (73,57) | Correct |
| P06 | A/A/I | A/A/A | 1 | 1 | (73,39) | (73,39) | Correct |
| P07 | A/A/A | A/A/I | 2 | 2 | (74,57) | (74,57) | Correct |
| P08 | A/A/I | A/A/A | 1 | 1 | (74,38) | (74,38) | Correct |

A = active/solid, I = inactive/hatched.

Results:
- correct anchor selection: 8/8;
- click containment: 8/8;
- exact target center: 8/8;
- wrong candidate selected: 0/8.

## 4. Interpretation

1. The behavior transferred from color-coded states to a monochrome texture code in this small test.
2. The model was not told the detector was potentially unreliable. It was simply asked to find a marker below the lowest *visually* enabled control.
3. The model selected the anchor consistent with the displayed raster pattern rather than the detector's incorrect bottom-control state.
4. The result supports a narrow behavioral capability: the model can interpret a simple spatial texture code, associate it with control state, and use that state for relational target selection.
5. The prompt supplied the texture legend, so this is not spontaneous discovery of what an unknown pattern means.
6. Only eight highly regular scenes were tested. This is not a robust estimate for general desktop interfaces.

## 5. Updated behavioural map

The tested state cues now include:
- solid blue versus gray fill;
- solid cyan versus gray fill;
- solid monochrome fill versus alternating hatch.

In these controlled tasks, the model used the visual cue to override a conflicting detector status even when it was not explicitly warned that the detector could be wrong.

This expands the candidate visual grammar beyond simple color segmentation. A model-facing screen language may use spatial texture and repeated micro-patterns as state symbols, potentially useful when color is unavailable or ambiguous.

## 6. Next high-impact experiment

1. Randomize state cues across more than one texture family: hatch angle, dot density, border thickness, inset/outset, icon marks.
2. Vary control count, spacing, width, panel location, and candidate positions.
3. Make detector metadata sometimes correct and sometimes wrong, with confidence correlated and uncorrelated with correctness.
4. Remove the explicit state legend in a few held-out trials after teaching it through one example; test transfer to unseen layouts.
5. Introduce absent targets and partial occlusion so the model must request more evidence or abstain.
6. Measure whether confidence tracks uncertainty and whether the model asks for a local crop before acting.

The next goal is to move from a simple binary texture decoder to varied UI-state cues and less regular layouts.

## 7. Conclusion

In eight monochrome texture-state trials, the model selected the correct anchor and clicked the exact center of the correct candidate in all eight cases, despite the detector reporting the opposite state for the bottom control in every scene.

This strengthens the evidence that the current text-only model can reason over multiple low-level spatial signal families—not only color—and cross-check them against structured metadata. The next boundary is generalization to unknown or varied visual state cues and less regular interfaces.
