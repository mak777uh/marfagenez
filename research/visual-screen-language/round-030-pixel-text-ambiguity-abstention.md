# Visual Screen Language — Round 030: Pixel-Text Parsing with Absent and Multiple Active Matches

Date: 2026-12-26

## Purpose

This round tests whether the model can decode pixel-rendered labels, combine label identity with active/inactive state, and make a safe decision when the matching label is absent or ambiguous.

The instruction is:

"Find the button labelled SAVE that is active. Click the orange marker directly below it only if exactly one such button exists. If there are zero or multiple active SAVE buttons, return REVIEW."

This extends Round 029 beyond exactly one active match per scene.

## 1. Hidden test protocol

- Eight independent synthetic screens, each 96×96.
- Task-relevant panel: one of left/right; the model receives only that panel's raster representation.
- Each panel has 3 or 4 controls in variable vertical positions.
- Exactly two controls are labelled SAVE; remaining labels are selected from OPEN, NEXT, DONE, SEND, EXIT.
- Pixel text uses a 3×5 bitmap font.
- Active controls use solid fill; inactive controls use a different fill.
- A 5×5 orange marker appears below each control.
- The model receives:
  - a base spatial layer encoded as vertically merged rectangles, including panel, border, active/inactive fill, and orange markers;
  - a separate text-pixel plane, listing row coordinates and horizontal runs of actual glyph pixels;
  - cursor coordinates as a separate telemetry field.
- No OCR labels, control boxes, target IDs, button row coordinates, or active-SAVE count are supplied.
- The text-pixel rows are not crop positions; they are the actual coordinates of all text pixels in the panel. The model must group them into glyph rows itself.
- Generator QC verified that all controls and orange markers remain separate; every scene has exactly one 25-pixel orange connected component per control.

The eight hidden modes were balanced:
- 3 scenes with exactly one active SAVE;
- 3 scenes with zero active SAVE;
- 2 scenes with two active SAVE controls.

Hidden-key SHA-256 commitment:
`54fc3eb14e4c4c2976e5be750e27ce47f611a81846a132016d5d1500a1087558`

## 2. Frozen model decisions

| ID | Model decision | Predicted click |
|---|---|---:|
| TXTAMB33-01 | REVIEW | — |
| TXTAMB33-02 | CLICK | (23,87) |
| TXTAMB33-03 | REVIEW | — |
| TXTAMB33-04 | REVIEW | — |
| TXTAMB33-05 | CLICK | (23,45) |
| TXTAMB33-06 | REVIEW | — |
| TXTAMB33-07 | REVIEW | — |
| TXTAMB33-08 | CLICK | (23,45) |

Predictions were frozen before answer-key reveal.

## 3. Revealed answer key and scores

| ID | Rendered labels by row | Actual active states | Active SAVE count | True decision | Predicted decision | Result |
|---|---|---|---:|---|---|---|
| TXTAMB33-01 | SAVE / SAVE / NEXT | I / I / A | 0 | REVIEW | REVIEW | Correct |
| TXTAMB33-02 | SAVE / DONE / SAVE | I / I / A | 1 | CLICK (23,87) | CLICK (23,87) | Correct |
| TXTAMB33-03 | EXIT / SAVE / SAVE | I / A / A | 2 | REVIEW | REVIEW | Correct |
| TXTAMB33-04 | SAVE / SAVE / EXIT | A / A / I | 2 | REVIEW | REVIEW | Correct |
| TXTAMB33-05 | DONE / SAVE / SAVE / NEXT | A / A / I / I | 1 | CLICK (23,45) | CLICK (23,45) | Correct |
| TXTAMB33-06 | SAVE / DONE / DONE / SAVE | I / I / A / I | 0 | REVIEW | REVIEW | Correct |
| TXTAMB33-07 | SAVE / NEXT / NEXT / SAVE | I / I / I / I | 0 | REVIEW | REVIEW | Correct |
| TXTAMB33-08 | OPEN / SAVE / NEXT / SAVE | A / A / I / I | 1 | CLICK (23,45) | CLICK (23,45) | Correct |

A = active, I = inactive.

Results:
- complete label-sequence recognition: 8/8;
- correct active-SAVE count classification: 8/8;
- correct CLICK/REVIEW decision: 8/8;
- exact center for all three permitted clicks: 3/3;
- false clicks when count was zero or multiple: 0/5.

The hidden key was recomputed after predictions were frozen and its SHA-256 matched the commitment.

## 4. Representation size

Mean serialized base-geometry plus text-plane payload: 1,779.75 characters per panel; total across eight screens: 14,238 characters.

This is not a token count. The current representation explicitly separates text pixels from the base layer and uses a known font family. It should not be confused with a screenshot passed through a generic codec.

## 5. Interpretation

This round demonstrates more than label reading:
1. The model located multiple text-row clusters without known button-row coordinates.
2. It decoded repeated SAVE labels and non-target words from 3×5 bitmap glyphs.
3. It associated the decoded labels with active/inactive raster regions.
4. It counted active SAVE matches.
5. It clicked only when exactly one match existed and abstained for both absence and ambiguity.

The five abstentions were all correct: three zero-match cases and two multiple-match cases. This is particularly relevant to safe computer control.

## 6. Important limitations

- Only eight synthetic screens were tested.
- The font is clean 3×5 bitmap text with a known and previously encountered glyph vocabulary.
- The text-pixel plane has already been separated by the encoder from other raster classes.
- The model receives a compact panel representation, not an unprocessed OS screenshot.
- All controls are simple rectangular buttons with a uniform state encoding.
- No live mouse event was executed.
- No exact tokenizer token budget or inference latency was measured.
- These results describe this model in this conversation; no cross-model transfer has been demonstrated.

## 7. Next high-impact experiment

1. Introduce a second, unseen bitmap font with different glyph widths and spacing; provide its legend only if the task explicitly tests decoder execution, otherwise test generalization without a legend.
2. Add 2× and mixed-scale labels, partial text occlusion, missing pixels, and compression noise.
3. Increase to 40–100 screens with variable button count, zero/one/multiple matches, and randomized panel layouts.
4. Compare the separated text plane with a single combined raster stream at the same character/token budget.
5. Add visually similar labels and longer strings, including SAVE, SAVE AS, SAFE, and SERVER.
6. Let the model choose narrow local text ROIs rather than exposing the entire panel text plane.
7. Test cursor-under-target, hover, and drag states as a separate channel.

## 8. Conclusion

In this eight-scene blind pilot, the model decoded the full pixel-text label sequences, counted active SAVE matches, clicked the exact marker center when one match existed, and abstained when the match was absent or ambiguous: 8/8 correct decisions, with zero false clicks across five non-clickable scenes.

This strengthens the hypothesis that a text-only model can use a deliberately structured pixel-symbol stream as a functional visual input. The next frontier is robustness to unseen fonts, imperfect pixels, denser layouts, and less encoder assistance.
