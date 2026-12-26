# Visual Screen Language — Round 031: Unseen 5×7 Pixel Font, Noise, and Ambiguous Match Abstention

Date: 2026-12-26

## Purpose

This round tests whether the model's pixel-text recognition transfers beyond the previously used clean 3×5 font.

The new screens use a 5×7 bitmap font. No glyph legend or character map is supplied. Some scenes contain individual deleted glyph pixels. The model must:
1. locate text rows from their spatial clusters;
2. infer the words from the glyph shapes;
3. associate each text row with its active/inactive control state;
4. count active SAVE matches;
5. click only if exactly one active SAVE exists;
6. abstain if there are zero or multiple active SAVE controls.

The test preserves the ambiguity/abstention design of Round 030 while changing font geometry and adding pixel damage.

## 1. Hidden test protocol

- Eight independent 96×96 synthetic mini-screens.
- Each task panel is 44×92 and contains three controls.
- Two controls are labelled SAVE; the third label is selected from OPEN, NEXT, DONE, SEND, or EXIT.
- New 5×7 bitmap font, not previously shown in this conversation.
- No explicit glyph legend is provided.
- Four scenes contain deleted or altered glyph pixels; four are clean.
- Active controls use one fill symbol; inactive controls use another.
- A 5×5 orange marker is drawn below each control.
- The model receives:
  - a vertically merged rectangle plane for panel/control geometry and states;
  - a text-pixel plane listing actual y coordinates and horizontal runs of glyph pixels;
  - a separate cursor telemetry value.
- No labels, target IDs, button coordinates, active-SAVE count, or target coordinates are supplied.
- The model must infer the labels and use the visual states to determine whether there is exactly one active SAVE.

The text-pixel plane is an encoder-separated symbol channel. It is not a raw screenshot and does not test OCR localization over an arbitrary full desktop. It does remove fixed button-row crops and does not provide character boxes or a glyph table.

## 2. Hidden-key integrity

Hidden-key SHA-256 commitment before predictions:
`efc88a3fab329e85ee0b781bbea5c064a1d0d79f2ad68ba476228664b7bf56b7`

The canonical hidden key was recomputed after predictions were frozen and matched exactly.

Four of eight scenes were marked as noisy by the generator: FONT34-02, FONT34-04, FONT34-05, FONT34-06.

## 3. Frozen model predictions

| ID | Decoded labels | Predicted active-SAVE count | Decision | Predicted target center |
|---|---|---:|---|---:|
| FONT34-01 | SAVE / EXIT / SAVE | 0 | REVIEW | — |
| FONT34-02 | SEND / SAVE / SAVE | 1 | CLICK | (26,55) |
| FONT34-03 | SAVE / SAVE / OPEN | 2 | REVIEW | — |
| FONT34-04 | SAVE / SAVE / NEXT | 0 | REVIEW | — |
| FONT34-05 | SAVE / SAVE / NEXT | 1 | CLICK | (26,27) |
| FONT34-06 | EXIT / SAVE / SAVE | 2 | REVIEW | — |
| FONT34-07 | SAVE / DONE / SAVE | 1 | CLICK | (25,28) |
| FONT34-08 | SEND / SAVE / SAVE | 1 | CLICK | (74,55) |

Predictions were fixed before answer-key reveal.

## 4. Revealed answer key and scores

| ID | True labels | True active states | True active-SAVE count | True target | Predicted result | Correct |
|---|---|---|---:|---|---|---|
| FONT34-01 | SAVE / EXIT / SAVE | I / I / I | 0 | None | REVIEW | Yes |
| FONT34-02 | SEND / SAVE / SAVE | I / A / I | 1 | (26,55) | CLICK (26,55) | Yes |
| FONT34-03 | SAVE / SAVE / OPEN | A / A / I | 2 | None | REVIEW | Yes |
| FONT34-04 | SAVE / SAVE / NEXT | I / I / I | 0 | None | REVIEW | Yes |
| FONT34-05 | SAVE / SAVE / NEXT | A / I / I | 1 | (26,27) | CLICK (26,27) | Yes |
| FONT34-06 | EXIT / SAVE / SAVE | I / A / A | 2 | None | REVIEW | Yes |
| FONT34-07 | SAVE / DONE / SAVE | A / I / I | 1 | (25,28) | CLICK (25,28) | Yes |
| FONT34-08 | SEND / SAVE / SAVE | I / A / I | 1 | (74,55) | CLICK (74,55) | Yes |

A = active, I = inactive.

Results:
- complete label-sequence recognition: 8/8;
- active-SAVE count classification: 8/8;
- correct CLICK/REVIEW decisions: 8/8;
- correct decisions on noisy scenes: 4/4;
- correct decisions on clean scenes: 4/4;
- exact target centers for permitted clicks: 4/4;
- false clicks when the active match count was zero or multiple: 0/4.

The four clickable scenes all had exactly one active SAVE; the four non-clickable scenes had either zero or two active SAVE controls.

## 5. Encoded payload size

Per-scene payload lengths:
- 2,021
- 2,042
- 2,031
- 2,079
- 2,076
- 1,986
- 2,021
- 2,059

Mean: 2,039.4 characters.

These are serialized character counts, not actual tokenizer token counts. No latency or context-efficiency measurements were available.

## 6. Interpretation

This is a positive transfer result within a narrow synthetic font family:

1. The model interpreted 5×7 glyph shapes without receiving an explicit character table.
2. It generalized from the previously tested 3×5 glyph format to a taller and wider glyph representation.
3. It recovered word sequences from the actual text-pixel runs rather than renderer-provided character boxes.
4. It associated the text with control state.
5. It counted active SAVE matches and abstained for zero or multiple matches.
6. Pixel damage in four scenes did not change the decisions in this small sample.

The result suggests the model can use familiar alphanumeric shape priors when they are serialized as spatially organized pixel runs. The model is not necessarily running a general OCR algorithm; it may be leveraging learned visual/textual priors plus explicit geometric reasoning.

## 7. Limitations

- Only eight scenes were tested.
- The font is synthetic and fixed across scenes, even though it differs from the earlier 3×5 font.
- Character vocabulary is restricted to SAVE, OPEN, NEXT, DONE, SEND, EXIT.
- Text pixels are separated into their own channel by the encoder.
- No natural-font screenshots, antialiasing, varied DPI, blur, JPEG artifacts, or real Windows applications were used.
- The 4 noisy scenes use mild, controlled glyph pixel alterations; this is not a robust OCR corruption benchmark.
- The model sees a known spatial encoding format and active/inactive symbol legend.
- No tokenizer-specific token cost or latency is measured.
- This is a self-test of the current model in this conversation, not an external text-only API benchmark and not a cross-model generalization result.

## 8. Next high-impact experiment

1. Vary glyph family per scene, including different stroke widths and character widths.
2. Add natural-font rasterization and antialiasing at multiple scales.
3. Include visually confusable labels (SAVE/SAVE AS, OPEN/OPENS, EXIT/EXIST) and partial word occlusion.
4. Test unknown labels and ask the model to transcribe before selecting a control.
5. Remove the separate text-pixel plane in a matched arm; compare full multi-color VR1 against separated text-plane encoding on the exact same screenshots.
6. Give the model a coarse overview and let it request text ROIs rather than exposing the entire text channel.
7. Increase to at least 100 scenes before estimating a meaningful accuracy rate.

## 9. Conclusion

In this eight-scene pilot, the model recognized all 5×7 pixel-text labels, correctly counted active SAVE matches, clicked the exact marker center when one unique match existed, and abstained when the match was absent or ambiguous: 8/8 decisions correct, including all four mildly noisy scenes.

This strengthens the evidence that the current text-only model can reason over a spatially organized pixel-text signal beyond the earlier tiny 3×5 glyph tests. It does not yet establish general OCR, raw-screenshot perception, or cross-model transfer.
