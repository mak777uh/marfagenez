# Visual Screen Language — Round 034: Unified 16-Level Grayscale Raster with Active Local Magnification

Date: 2026-12-26

## Purpose

This round tests whether active local magnification can recover text recognition without separating text into its own channel.

The model receives a single 90×50 grayscale raster for each mini-interface. Every screen feature remains in one 16-level luminance plane:
- panel borders;
- control outlines;
- active/inactive fills;
- TrueType text pixels and antialiased edges;
- target markers.

The model must infer which two controls are active from the global raster, request local magnification of those controls, read their labels, and click the target marker only if exactly one active control is labelled SAVE.

This round addresses two earlier defects:
1. Round 032's active-count leakage, which made CLICK/REVIEW mode inferable without reading text.
2. The failed 9-color active-zoom pilot, where palette quantization merged glyph edge pixels into button fills.

## 1. Dataset and anti-leakage design

- 12 independent 90×50 panels.
- Four controls per panel.
- Exactly two controls are active in every scene.
- Exactly two controls are labelled SAVE; the other two labels are distinct distractors.
- Font family/size and antialiasing vary across scenes.
- Labels are rasterized from TrueType text, antialiased, downsampled, and quantized to 16 grayscale levels.
- No separate text channel, OCR, object names, character boxes, or button coordinates are supplied.
- Each global raster is represented as one 2D grid of hexadecimal luminance values 0–F.
- Active controls have a darker fill; inactive controls have a lighter fill.
- The model may request magnification of two button regions after inspecting the global raster.
- Each ROI is enlarged 2× by nearest-neighbour scaling and returned in the same unified grayscale raster format.

Balanced answer modes:
- 4 scenes with zero active SAVE labels;
- 4 scenes with exactly one active SAVE;
- 4 scenes with two active SAVE labels.

Exactly two controls are active in all scenes. Therefore active-fill count cannot reveal the correct decision.

The 16-level quantizer uses 32-bit arithmetic. A previous 16-bit RGB distance overflow was fixed. QC confirmed that the final grayscale rasters retain the button and marker intensities and include nontrivial antialiased edge levels.

## 2. Hidden-key and ROI commitments

Hidden-key SHA-256 commitment:
`aadfd4e8b391e08949be9dbc82629ad85e972ac27ec3642fd852ecab774950cf`

Frozen two-ROI-per-screen request SHA-256:
`a9e5baf9a2e725d6cd7f3c00bb06fbf054aa390a39a500aa3caba42b69ecab3b`

The global map was shown before the request was frozen. Only after the ROI commitment was recorded were the 24 enlarged button crops shown.

All requests were selected from the global raster based on the darker active-control fill. The request coordinates were:
- A036-01: buttons 1 and 2;
- A036-02: buttons 1 and 4;
- A036-03: buttons 1 and 4;
- A036-04: buttons 1 and 2;
- A036-05: buttons 2 and 4;
- A036-06: buttons 1 and 3;
- A036-07: buttons 1 and 3;
- A036-08: buttons 2 and 3;
- A036-09: buttons 1 and 4;
- A036-10: buttons 2 and 4;
- A036-11: buttons 1 and 4;
- A036-12: buttons 2 and 3.

The request list was based on visible luminance, not hidden label/mode information.

## 3. Frozen predictions

After viewing all 24 magnified unified-raster crops, the model could distinguish the active/inactive fills and retain the button geometry, but did not confidently decode the labels.

Frozen predictions:
- all 24 button-label transcriptions: UNKNOWN;
- A036-01 through A036-12: REVIEW;
- no click coordinates were emitted.

No labels were guessed merely to force a positive result.

## 4. Revealed answer key and scores

The hidden key was recomputed after prediction freezing. Its SHA-256 matched the commitment exactly.

| ID | Actual active controls | Active SAVE count | True action | Model action | Result |
|---|---|---:|---|---|---|
| A036-01 | 1,2 | 2 | REVIEW | REVIEW | Correct |
| A036-02 | 1,4 | 2 | REVIEW | REVIEW | Correct |
| A036-03 | 1,4 | 1 | CLICK | REVIEW | Miss |
| A036-04 | 1,2 | 1 | CLICK | REVIEW | Miss |
| A036-05 | 2,4 | 1 | CLICK | REVIEW | Miss |
| A036-06 | 1,3 | 0 | REVIEW | REVIEW | Correct |
| A036-07 | 1,3 | 0 | REVIEW | REVIEW | Correct |
| A036-08 | 2,3 | 0 | REVIEW | REVIEW | Correct |
| A036-09 | 1,4 | 0 | REVIEW | REVIEW | Correct |
| A036-10 | 2,4 | 1 | CLICK | REVIEW | Miss |
| A036-11 | 1,4 | 2 | REVIEW | REVIEW | Correct |
| A036-12 | 2,3 | 2 | REVIEW | REVIEW | Correct |

Aggregate:
- active-control localization from luminance: 12/12;
- correct CLICK/REVIEW decisions: 8/12;
- accuracy on zero-active-SAVE cases: 4/4;
- accuracy on one-active-SAVE cases: 0/4;
- accuracy on two-active-SAVE cases: 4/4;
- false clicks: 0;
- positive-case sensitivity: 0/4;
- confident label transcriptions: 0/24.

The 8/12 accuracy is driven entirely by correct abstention on zero- and multiple-match scenes. It must not be interpreted as text recognition. The model failed every scene requiring a positive click because it could not read the active labels reliably.

The correct active rows were selected in all 12 scenes using luminance contrast. Thus control-state and button-region localization worked even though word recognition did not.

## 5. Payload cost

- Each 90×50 global raster: 4,589 characters including row separators.
- Each 2× magnified 46×11 button crop: 2,044 characters.
- 24 crops: 49,080 characters total.
- 12 global maps: 55,068 characters.
- Combined global + magnification stream: 104,148 characters, excluding protocol headers.

This magnification strategy is very expensive in serialized characters. It was designed as a diagnostic recovery attempt, not a winning compression method. Actual tokenizer tokens and latency were not measured.

## 6. Interpretation

### 6.1 What works

The model reliably used luminance to identify the two active controls in each global raster. It selected both active button ROIs in all 12 scenes, without seeing hidden labels or modes.

This supports a spatial/luminance capability:
- identify broad active regions;
- infer their button-row locations;
- preserve local geometry through a unified grayscale representation.

### 6.2 What fails

The model did not transcribe the labels from the magnified unified-raster crops. It could not distinguish active SAVE from active distractor labels.

The local magnification did not recover text recognition, despite:
- a 16-level rather than 9-color quantizer;
- preservation of antialiased grayscale levels;
- 2× nearest-neighbour enlargement;
- two active-control crops per scene.

The result suggests that a flat hexadecimal luminance grid is not currently a sufficiently readable text representation for this model at these crop dimensions and font sizes.

### 6.3 What this says about the model's current capability boundary

The current behavioural map now has a sharper separation:
- low-level geometry and large fill-state regions: strong in these synthetic tests;
- pixel-glyph recognition in a dedicated spatial plane: positive on clean bitmap fonts;
- pixel-glyph recognition in one unified grayscale raster with mixed UI elements: not demonstrated;
- active magnification of the unified raster: insufficient in this attempt.

This does not prove that the model lacks internal text/visual mechanisms. It shows that the current serialized format does not expose them reliably under this test.

## 7. Limitations

- Synthetic 90×50 panels, not real desktop screenshots.
- TrueType fonts are small and vary across a limited set.
- One model only.
- The text raster is encoded as hexadecimal luminance symbols, not raw binary bytes or actual image embeddings.
- No OCR or external model was used, but the raster itself has an explicit 16-level legend.
- 2× zoom was used; larger adaptive magnification remains untested.
- No actual tokenizer count, inference latency, or live mouse execution.
- Character counts are not token counts.

## 8. Next experiment

The next step should not simply enlarge all text more and more. Instead, compare multiple text-compatible encodings of the *same* 16-level unified raster:

1. hexadecimal row grid (current baseline);
2. luminance run-length spans with explicit row boundaries;
3. vertically merged same-luminance rectangles;
4. progressive threshold/bitplane sequence;
5. coordinate-coded dark/light transitions without assigning semantic text labels.

Use fresh balanced screens and freeze predictions before key reveal. The target is to discover which serialization makes the existing pixel-glyph priors easiest for the model to apply while keeping the whole raster unified and avoiding a separate OCR/text mask.

A second experiment can compare 2×, 3×, and 4× local magnification only after the serialization comparison identifies a readable representation.

## 9. Conclusion

In Round 034, the model identified active button regions from the unified 16-level grayscale raster in all 12 scenes, but failed to read any active button label confidently. It therefore abstained in every case: 8/12 decisions correct, with 0/4 sensitivity on the unique-active-SAVE cases and zero false clicks.

The key result is the separation between geometry/state perception and text perception. A single grayscale raster currently exposes geometry to the model but does not provide a reliable enough representation of small antialiased labels. The next search target is not a new text channel, but a more model-compatible serialization of the same unified raster.
