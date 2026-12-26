# Round 037 — generic connected components and local shape tiles

Date: 2026-12-26  
Status: six-scene exploratory screening pilot; predictions frozen before key reveal.  
Programme: Model-Aligned Visual Interface (MAVI).

## 1. Research question

Can a generic, non-semantic decomposition of an entire screen into connected foreground components make natural-font glyph shapes more interpretable to a text-only model than long pixel-symbol grids, without using OCR or a text-region detector?

## 2. Preregistration and benchmark integrity

- Preregistration: [round-037-preregistration.md](round-037-preregistration.md).
- Frozen predictions: [round-037-frozen-predictions.md](round-037-frozen-predictions.md).
- Generator seed: 370126; 36 synthetic screens, 96×64 uint8 grayscale.
- Full hidden-key SHA-256 verified after prediction freeze: `ce5857a2261ea94858038097c93dde0906d6c165709c2c2d93726edf89a084d3`.
- Full source-raster SHA-256 verified: `e23b767197a50e25fb51cff3a07aeead3a85f57e857f442091015a02929ced6e`.
- Final six-scene subset (balanced two per hidden mode), selected with seed 370129: T30, T10, T18, T09, T14, T29.
- Subset key digest verified: `b295a8a85bdcaf6de05ca4d89a79f5c8461880fb0d06fa10380c020ae8342c8f`.
- Subset raster digest verified: `988e19f4e4cbb6dd86d09b44cdb4001e46aa3c4681f4d5602fc5fd1f2e3ea8e8`.

A first tentative subset was discarded before any component image was exposed because class membership had been revealed in the analysis trace. Those scenes were excluded. The final subset above was drawn from the remaining scenes; this correction is recorded in the preregistration. The hashes reproduced exactly.

## 3. Encoder and representation arms

Each screen was thresholded globally at grayscale <130 and split into 8-connected components. Every component was retained: no OCR, morphology, text detector, semantic segmentation, text-row detection, ROI selection, or component-size filtering. The encoder did not classify any component as a letter, word, button, or target.

Four encodings of the same components were considered:

1. **CC-BASIC:** absolute bounding box, width, height, area, and centroid.
2. **CC-RUNS:** every exact foreground interval on every local row, with the absolute component origin and dimensions.
3. **CC-CHAIN8:** generic outer/hole contours as Freeman 8-direction chains, with absolute bounds and area.
4. **CC-TILES:** each component's entire local threshold mask represented as `#` / `.` rows with its absolute origin and dimensions. All components retained, including large button-outline components and small glyph strokes.

CC-RUNS and CC-TILES reconstructed the thresholded masks exactly. CC-CHAIN8 reproduced the contour sets on the six selected screens. The six scenes contained 137 generic connected components (21, 24, 24, 21, 23, 24; mean 22.8 components/screen).

## 4. Exposure and prediction-freeze limitation

All four representations were exposed sequentially in one continuing model context. The conversational workflow did not freeze an independent prediction table after CC-BASIC, CC-RUNS, and CC-CHAIN8 before showing the next arm. The final prediction table was frozen after the CC-TILES view. Therefore **no arm-specific accuracy comparison is valid**. The result is a composite same-context test of the representation sequence, with the local component tiles being the final and most directly interpretable view. This does not isolate a causal CC-TILES effect.

Predictions were frozen in [round-037-frozen-predictions.md](round-037-frozen-predictions.md) before the hidden key was revealed and before scoring.

## 5. Frozen predictions vs ground truth

| Scene | Predicted labels (TL, TR, BL, BR) | Ground-truth labels | Predicted active controls | Ground-truth active controls |
|---|---|---|---|---|
| T30 | SAVE / UNKNOWN / UNKNOWN / VIEW | SEND / EXIT / SAVE / SAVE | TL, BR | TL, TR |
| T10 | UNKNOWN / UNKNOWN / UNKNOWN / UNKNOWN | SAVE / SAVE / EXIT / OPEN | TL, BR | TL, BR |
| T18 | SAVE / UNKNOWN / UNKNOWN / VIEW | SAVE / CLOSE / SAVE / OPEN | TL, BR | TL, BR |
| T09 | UNKNOWN / SAVE / UNKNOWN / SAVE | COPY / SAVE / CLOSE / SAVE | TR, BR | TR, BR |
| T14 | SAVE / SAVE / SEND / CLOSE | SAVE / SAVE / SEND / CLOSE | TL, TR | TL, TR |
| T29 | SEND / SAVE / HELP / SAVE | SEND / SAVE / OPEN / SAVE | TL, BL | TL, BL |

## 6. Results

### 6.1 Label transcription

- 14 of 24 labels received a literal prediction; 10 of those 14 were exact.
- Precision among committed labels: 10/14 = 71.4%.
- Coverage: 14/24 = 58.3%.
- Exact recovery across all labels (coverage-adjusted recall): 10/24 = 41.7%.
- The other 10 labels were explicitly UNKNOWN, not silently counted as correct.

This is the first positive natural-font label-reading signal after the unified raster tests, but it is a small synthetic pilot. The improvement is associated with the whole component-representation sequence; because predictions were not frozen per arm, it cannot be attributed specifically to CC-TILES.

### 6.2 Active-state inference

- Correct active/inactive fields: 22/24 = 91.7%.
- The only state mistakes were in T30: the model predicted TL+BR active, while TL+TR were active.
- The other five screens had the active-control pair exactly right.

### 6.3 Action decisions

| Metric | Result |
|---|---:|
| Correct decisions | 4/6 (66.7%) |
| True positive unique-SAVE clicks | 1/2 (50% sensitivity) |
| Correct non-click decisions on zero/two-match scenes | 3/4 (75% specificity) |
| False clicks | 1 |
| Missed unique-positive cases | 1 |

T30 produced a false click: its active controls were inferred incorrectly and the committed SAVE/VIEW labels were wrong. T10 was a missed unique-positive: the true active set was inferred correctly, but the model abstained because it could not read the labels. T18 was the one correct unique-positive click. T09 and T14 correctly abstained on two active SAVE labels; T29 correctly abstained when no active SAVE existed.

### 6.4 Coordinate performance

- T18 predicted centre: (23, 15); true centre: (23.5, 15.5); Euclidean error ≈0.71 px. The click falls inside the true active SAVE control.
- T30 predicted centre: (25, 15), on an active control, but that control was SEND rather than SAVE and the scene contained no active SAVE. It is a semantic false click, not a successful target localization.
- Correct target containment: 1/2 attempted clicks. Exact target-centre matches: 0/2.

### 6.5 Character cost

| Encoding | Characters across six scenes |
|---|---:|
| CC-BASIC | 5,677 |
| CC-RUNS | 13,722 |
| CC-CHAIN8 | 11,609 |
| CC-TILES | 28,364 |
| Dense 1-symbol-per-pixel grid | 37,242 |

CC-TILES is about 23.8% shorter than the dense raster stream in this six-scene set, but about 5× longer than CC-BASIC. These are serialized character counts, **not tokenizer tokens**. Compactness alone does not establish a system winner.

## 7. Interpretation

1. **Promising capability signal:** generic connected-component decomposition made at least some small natural-font glyphs recoverable from local binary shapes. The model committed 14 labels and read 10 exactly.
2. **Important distinction:** the encoder supplied connected-component boundaries and local crops. The model was not doing end-to-end screenshot segmentation. This is a pixel-derived geometric representation with no semantic text extraction.
3. **State and text are separable channels:** active state was inferred correctly on 22/24 controls, while label reading was incomplete. A future MAVI protocol should preserve state uncertainty separately from text uncertainty.
4. **False-action risk remains:** one false click in six scenes is unacceptable for live control. A good transcription precision on a small pilot is not enough; abstention, context, and verification must be improved.
5. **No causal ranking yet:** because arms were sequential and no per-arm prediction freeze occurred, CC-BASIC, CC-RUNS, CC-CHAIN8, and CC-TILES cannot be ranked by accuracy.

## 8. Next experiment: Round 038

Test progressive, model-selected refinement using the generic connected-component representation:

- First provide only a compact global inventory of all generic components (bounds, area, centroid), without glyph tiles or semantic labels.
- Ask the model to request the components or spatial region it needs to inspect; the encoder must resolve those requests back to original screen coordinates.
- Return CC-TILES only for requested generic components, preserving neighbouring context and exact source coordinates.
- Allow one second refinement request when uncertain; compare 1×/2×/3× local detail under an equal character budget.
- Freeze the model's requested IDs/ROI, transcriptions, active states, and final action before revealing the key.
- Include explicit zero-match, multiple-match, partial/occluded, and ambiguous cases. Add more negative cases before any click policy is considered.

The immediate goal is not to maximize click rate. It is to reduce the false click from Round037 while retaining label coverage and reducing total payload through active sensing.

## 9. Limitations

- Six of 36 scenes model-scored; synthetic fixed mini-GUI only.
- Same continuing conversational model context, known code legends, and sequential representation exposure.
- No independent API evaluation, fresh context, second model, endpoint tokenizer, latency, or live Windows action.
- Component extraction is an encoder operation; the model sees the resulting geometry/tiles.
- A six-scene result with one false click cannot support a safe-control claim.