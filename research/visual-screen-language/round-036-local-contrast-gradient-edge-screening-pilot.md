# Round 036 — local contrast, gradients, and edge maps: screening-pilot report

Date: 2026-12-26  
Status: scored exploratory screening pilot; the preregistered 36-screen / six-arm evaluation was not completed.  
Programme: Model-Aligned Visual Interface (MAVI).

## 1. Question

Can local contrast, gradient direction, or edge topology make small antialiased natural-font labels more readable to a text-only model than absolute luminance, while retaining useful screen-state evidence?

## 2. Preregistration and integrity

- Preregistration: [round-036-preregistration.md](round-036-preregistration.md).
- Frozen predictions, committed before reveal: [round-036-frozen-predictions.md](round-036-frozen-predictions.md).
- Generator seed: 360126.
- Answer-key SHA-256 verified after reveal: `6c2f345751d7328a80641ad63092545d436de1f0d70f29349336fb2f6a79a711`.
- Concatenated source-raster SHA-256 verified: `5d84834a8042e1fcd77b97b70b0da4283881eff696085717faab95d99581eba6`.
- Model-scored subset selected before reveal with seed 360127: S09, S14, S06, S12, S05, S03 (two scenes from each hidden task class).

The key and raster hashes reproduced exactly. The frozen prediction file was fetched from master before revealing the key.

## 3. Benchmark and deviations from the preregistered plan

The committed batch contains 36 synthetic grayscale screens of 96×64 pixels. Each has four non-overlapping rectangular controls, two SAVE labels, two distinct distractor labels, and exactly two active controls. Hidden decision classes are balanced 12 / 12 / 12 for zero / one / two active SAVE labels. Labels use small antialiased DejaVu Sans regular/bold text.

Only a six-screen stratified subset was exposed to the model, and only four of the six preregistered arms were actually presented for transcription: CONTRAST5, GRADIENT8, EDGE2, and BRAILLE4. The 36-screen full evaluation was not run. LUMA16 was not scored because the full dense raster presentation was too large/clipped in the current conversational interface for a reproducible six-screen attempt. VR1 was not model-scored; its serialized geometry stream was materially larger than the raw dense raster. These are protocol deviations, not successful or failed model scores.

All four presented arms used the same six source rasters. No OCR, text mask, semantic region detection, target coordinate, candidate list, crop, object ID, or scene graph was supplied. The visible legends described only symbol encoding.

## 4. Frozen predictions and revealed ground truth

The model froze UNKNOWN for all four labels and all four active-state fields, REVIEW for the decision, and no target coordinate for every scene/arm pair. The frozen set contains 24 scene/arm predictions (six scenes × four arms).

| Scene | Ground-truth labels (TL, TR, BL, BR) | Active controls | Active SAVE count |
|---|---|---|---:|
| S09 | SAVE / CLOSE / EXIT / SAVE | TR, BL | 0 |
| S14 | COPY / SAVE / SAVE / HELP | TR, BR | 1 |
| S06 | SEND / HELP / SAVE / SAVE | BL, BR | 2 |
| S12 | LOAD / SAVE / SAVE / COPY | TR, BL | 2 |
| S05 | COPY / SAVE / LOAD / SAVE | TL, BL | 0 |
| S03 | OPEN / SAVE / SAVE / VIEW | TL, TR | 1 |

## 5. Results

### 5.1 Text and state reading

- Exact whole-label transcription: 0 / 96 across the 24 frozen scene/arm predictions × four controls. No literal label was confidently transcribed.
- Label transcription coverage: 0%. Character error rate is not informative when every label is explicitly UNKNOWN; do not interpret this as an ordinary OCR edit-distance estimate.
- Active/inactive state: 0 / 96 committed fields; coverage 0%, because every field was UNKNOWN. Accuracy among committed state predictions is undefined.
- Unique-positive sensitivity: 0 / 8 (two unique-match scenes per arm, four arms).

### 5.2 Decision and abstention

- All 24 decisions were REVIEW.
- Correct abstention on zero- and two-match scenes: 16 / 16 scene/arm cases.
- False clicks: 0.
- Missed unique-positive decisions: 8 / 8.
- Click containment and exact target-centre accuracy: not applicable; no click coordinates were committed.

The 16/24 all-scene decision correctness is only the arithmetic consequence of always abstaining on a set with four non-clickable scenes and two unique-positive scenes per six-scene arm. It is not evidence of visual understanding or a useful action policy. The operational result is: safe abstention, zero positive sensitivity.

### 5.3 Payload size

Counts below are serialized characters, including row separators, not tokenizer tokens:

| Representation | Full 36-screen batch | Per screen (mean) | Model-scored? |
|---|---:|---:|---|
| LUMA16 dense grid | 223,452 | 6,207 | No |
| CONTRAST5 dense grid | 223,452 | 6,207 | Yes, six scenes |
| GRADIENT8 dense grid | 223,452 | 6,207 | Yes, six scenes |
| EDGE2 dense grid | 223,452 | 6,207 | Yes, six scenes |
| BRAILLE4 packed grid | 55,836 | 1,551 | Yes, six scenes |
| VR1 merged-region records | 426,729 | 11,854 | No |

Braille4 remains about 4× shorter by characters than a dense one-symbol-per-pixel field, but the six-screen pilot showed no increase in readable labels. VR1 is about 1.91× the dense grid payload on this antialiased data; it is not an efficient whole-screen serialization in its current form. These are character counts only.

## 6. Generator QC finding

A batch-wide geometry check found four right-edge boxes in S20 and S35 with x2 = 96 on a 96-pixel-wide raster. The renderer clips coordinates at the image boundary (valid pixel x range 0–95), so these boxes are clipped by one column. None of the six model-scored scenes contains this defect. The remaining 30 scenes were not scored. Future generators must use explicit half-open geometry and enforce x2 ≤ 95 for inclusive draw endpoints, or use a renderer that supports half-open bounds consistently. This finding is disclosed rather than silently repairing the committed batch.

Other QC checks passed for all 36 generated scenes: 96×64 uint8 grayscale rasters; four non-overlapping boxes; exactly two active controls; exactly two SAVE labels; two distinct distractors; balanced hidden classes 12/12/12.

## 7. Interpretation

1. This pilot does not identify a winning local-statistics representation. None of the four exposed transforms enabled confident natural-font label transcription in the current context.
2. A raw per-pixel symbol grid remains a poor interface for this receiver even when transformed from intensity to contrast, gradients, or edges. Compact Braille packing helps the byte/character budget but not demonstrated comprehension.
3. The global geometry and separate event channels from earlier rounds remain the strongest candidate building blocks; Round 036 does not invalidate those findings.
4. The key bottleneck is now more specifically representation topology: long raster strings may be difficult to mentally parse even when the underlying strokes are preserved. A whole-image connected-component / contour representation is the next high-information test.
5. No claims are made about a general text-only model, external API, cross-model transfer, or real Windows OCR.

## 8. Next experiment

Proceed to Round 037: non-semantic connected-component and contour coding. Apply a fixed edge/contrast threshold uniformly to the entire image; retain generic connected components without semantic classification; compare bounding-box + area + centroid records, row-run outlines, and Freeman-style boundary chain codes. No OCR, no text-region detector, no object labels, and no target-coordinate hints. Keep the same transcription / active-state / decision separation, and include a classical OCR result only as a separately tagged external diagnostic after the model predictions are frozen.

## 9. Limitations

- Same continuing conversational model context; previous MAVI legends and approaches are known.
- No independent API invocation, independent context, or second model.
- The pilot scored only six of 36 scenes and four of six arms; the preregistered full comparison remains incomplete.
- Synthetic fixed-layout interface, limited font and screen-size range.
- No actual endpoint tokenizer counts, latency, or live mouse execution.
- The all-REVIEW output is conservative abstention, not successful target recognition.