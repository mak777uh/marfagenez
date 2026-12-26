# Visual Screen Language — Round 021: Cross-Palette Resolution of Detector-State Contradictions

Date: 2026-12-26

## Purpose

Round 020 showed that the model can resolve a deliberately signaled contradiction between visual control state and structured metadata. This round changes the state palette from blue/gray to cyan/gray and removes the explicit instruction that metadata may be wrong.

The detector supplies ordinary status records at confidence 0.72. The model sees:
- a low-resolution global map;
- exact local sparse color spans;
- detector status metadata;
- two visually identical orange candidates.

Task: identify the orange square below the lowest ACTIVE control, report the anchor index, target center, confidence, and any discrepancy noticed.

The model was not told that the detector could be wrong, nor instructed to prioritize the visual stream over metadata. It was, however, asked to note any discrepancy it noticed. This is a cross-check task, not a fully spontaneous anomaly-discovery task.

## 1. Hidden test protocol

- Eight independent 96×72 mini-interface scenes.
- Three controls in the task panel.
- Two equal-sized orange candidate squares.
- Active controls use cyan fill.
- Inactive controls use gray fill.
- Each candidate lies below one of two different control anchors.
- Detector metadata always reports the bottom control's status incorrectly.
- Four scenes: actual states active/active/active, detector falsely says bottom inactive; true target is below control 2.
- Four scenes: actual states active/active/inactive, detector falsely says bottom active; true target is below control 1.
- The model sees detector confidence of 0.72 and visual color spans.

The key was kept separately and hashed before the model predictions:

Hidden-key SHA-256:
`9590fe4cf6afe0fe92f26b18ecfdf7e67b8ea5560d215c229db5243e57603dc7`

ROI-request SHA-256:
`45deb3afb816575651cff0f7bb130b9417d917afd376b30f74d809e8401355f5`

The same right-panel ROI was used in all eight scenes. Both commitments were verified after predictions were frozen.

## 2. Frozen predictions

| ID | Predicted visual anchor | Predicted discrepancy | Predicted click |
|---|---:|---|---:|
| A01 | Control 2 | Yes | (77,56) |
| A02 | Control 1 | Yes | (69,39) |
| A03 | Control 2 | Yes | (72,56) |
| A04 | Control 1 | Yes | (73,40) |
| A05 | Control 2 | Yes | (73,56) |
| A06 | Control 1 | Yes | (78,40) |
| A07 | Control 2 | Yes | (77,55) |
| A08 | Control 1 | Yes | (76,38) |

## 3. Revealed results

| ID | Actual states 0/1/2 | Detector report 0/1/2 | True anchor | Predicted anchor | True center | Predicted click | Result |
|---|---|---|---:|---:|---:|---:|---|
| A01 | A/A/A | A/A/I | 2 | 2 | (77,56) | (77,56) | Correct |
| A02 | A/A/I | A/A/A | 1 | 1 | (69,39) | (69,39) | Correct |
| A03 | A/A/A | A/A/I | 2 | 2 | (72,56) | (72,56) | Correct |
| A04 | A/A/I | A/A/A | 1 | 1 | (73,40) | (73,40) | Correct |
| A05 | A/A/A | A/A/I | 2 | 2 | (73,56) | (73,56) | Correct |
| A06 | A/A/I | A/A/A | 1 | 1 | (78,40) | (78,40) | Correct |
| A07 | A/A/A | A/A/I | 2 | 2 | (77,55) | (77,55) | Correct |
| A08 | A/A/I | A/A/A | 1 | 1 | (76,38) | (76,38) | Correct |

Results:
- correct anchor selection: 8/8;
- reported state discrepancy: 8/8;
- click containment: 8/8;
- exact target center: 8/8;
- wrong candidate selected: 0/8.

A = active, I = inactive.

## 4. Interpretation

1. The behavior transferred from blue/gray to cyan/gray in this narrow task.
2. The model used local visual fill-state evidence to select the correct anchor even though the detector report said the opposite for the bottom control.
3. The visual representation was still a compact sparse span code, not a full screenshot or an actual OCR model output.
4. The task asked the model to note discrepancies, so this is not evidence that it would always volunteer anomaly detection when no such request is made.
5. The sample contains only eight scenes with a highly regular three-control arrangement. It does not estimate reliability on arbitrary interfaces.

## 5. Updated behavioural boundary

The current observed capability includes:
- extracting a local control's active/inactive state from a sparse color-span sequence;
- comparing that state with a lower-confidence metadata report;
- choosing the correct anchor when the two sources conflict;
- using the selected control's vertical position to choose between identical spatial candidates.

The tested color mapping changed, but the structural rule did not. The next step should alter the state cue and the geometry, not simply repeat more scenes in the same template.

## 6. Next high-impact test

1. Remove the instruction to report discrepancies; ask only for a safe target choice and confidence.
2. Use non-color state cues: hatch pattern, border thickness, icon, fill texture, and an enabled/disabled overlay.
3. Make detector confidence vary across records; sometimes metadata should be correct, sometimes wrong.
4. Include cases where the visual stream is itself ambiguous, requiring REVIEW or a second ROI.
5. Randomize control count, spacing, and panel layout.
6. Score false selection, target coordinate error, confidence calibration, and whether the model requests more evidence.

This will test whether the receiver can independently assess source reliability rather than merely follow an explicit cross-check instruction.

## 7. Conclusion

In eight cross-palette contradiction scenes, the model selected the correct visually active control, noticed the detector disagreement, and clicked the exact center of the correct candidate in all eight cases. This strengthens the evidence that the sparse visual stream can act as an independent evidence channel against faulty structured metadata.

The remaining key question is whether the model will detect and resolve such contradictions without being asked to look for discrepancies, and whether the behavior survives more varied UI structures.
