# Visual Screen Language — Round 029: Autonomous Text-Row Localization in a Pixel-Plane Hybrid

Date: 2026-12-26

## Purpose

Round 027 used renderer-known text crops. Round 028 selected a panel from a coarse map but still extracted glyph patches at known button-row positions.

This round removes the fixed button-row and glyph-crop coordinates. It tests whether the model can locate text-bearing rows within a selected panel from a low-level spatial stream, recognize the pixel glyphs, identify the active SAVE control, and choose its associated marker.

The representation splits the panel into:
- a base geometry plane: panel borders, control borders, active/inactive fills, and orange markers;
- a text-pixel plane: the actual foreground pixels of 3×5 bitmap glyphs, represented by their original local x/y coordinates as row runs.

The text plane is not OCR: no character labels or word boxes are supplied. It is also not a raw screenshot: the encoder has already separated the text-color class from the other raster symbols.

## 1. Hidden test protocol

- Four independent 96×80 synthetic screens.
- Each tested panel is 44×76 pixels and contains three controls.
- Exactly two controls are labelled SAVE; exactly one is active.
- The third label is randomly selected from OPEN, NEXT, DONE, SEND, or EXIT.
- Control vertical positions have small random jitter.
- Control horizontal position and width vary.
- Active controls use a solid fill; inactive controls use a distinct fill.
- A 5×5 orange marker appears below each control.
- The model receives the full selected panel, not a crop at any known button row.
- The text-pixel plane lists every text row and all x-runs on that row.
- The model must discover the three text clusters by their spatial coordinates, decode the words, combine them with the active/inactive fills, and return the exact center of the marker below the active SAVE button.

The generator was corrected after an earlier failed pilot: all controls are drawn before markers, control rows are separated, and marker connected components are automatically checked. Every one of the four accepted scenes contains exactly three disconnected orange components of 25 pixels each.

Hidden-key SHA-256 commitment:
`55606b71bf4c4e71d79696f7ae60b7902c6210a7738a5f8a0f74504bc82f49e6`

## 2. Frozen model interpretation

The model grouped text-plane rows by their y coordinates, reconstructed 3×5 glyphs, and aligned each text cluster with the control fill/bounds in the base plane.

| ID | Decoded labels by vertical row | Model-selected active SAVE row | Predicted marker center |
|---|---|---:|---:|
| TXTLOC32-01 | DONE / SAVE / SAVE | 2 | (72,43) |
| TXTLOC32-02 | SAVE / OPEN / SAVE | 1 | (74,22) |
| TXTLOC32-03 | NEXT / SAVE / SAVE | 2 | (21,44) |
| TXTLOC32-04 | SAVE / SEND / SAVE | 1 | (71,24) |

Rows are one-indexed from the top of the selected panel.

## 3. Revealed scoring

| ID | True labels | True active SAVE row | True marker box | True center | Predicted center | Exact |
|---|---|---:|---|---:|---:|---|
| TXTLOC32-01 | DONE / SAVE / SAVE | 2 | (70,43,5,5) | (72,45) | (72,43) | No; 2 px y error |
| TXTLOC32-02 | SAVE / OPEN / SAVE | 1 | (72,20,5,5) | (74,22) | (74,22) | Yes |
| TXTLOC32-03 | NEXT / SAVE / SAVE | 2 | (19,42,5,5) | (21,44) | (21,44) | Yes |
| TXTLOC32-04 | SAVE / SEND / SAVE | 1 | (69,22,5,5) | (71,24) | (71,24) | Yes |

Results:
- text-row localization: 12/12 text clusters across four panels;
- word recognition: 12/12 labels;
- correct active SAVE identification: 4/4;
- click containment: 4/4;
- exact center: 3/4;
- maximum coordinate error: 2 pixels on one axis.

The hidden key was recomputed after prediction freezing and its SHA-256 matched the commitment.

## 4. Matched serialization size

Both the hybrid representation and a full VR1 raster were measured on the exact same four panel images.

| ID | Hybrid base + text plane | Full VR1 |
|---|---:|---:|
| TXTLOC32-01 | 1,554 chars | 1,606 chars |
| TXTLOC32-02 | 1,557 chars | 1,626 chars |
| TXTLOC32-03 | 1,556 chars | 1,606 chars |
| TXTLOC32-04 | 1,570 chars | 1,649 chars |
| Mean | 1,559.25 | 1,621.75 |

The hybrid split reduced serialized character count by approximately 3.85%. This is a modest compression result, not a major codec win. Its main value is the ability to expose the text pixels as a distinct spatial channel while preserving their original coordinates.

Character counts are not tokenizer token counts.

## 5. Interpretation

1. The model found the text rows from their actual y/x pixel clusters; no per-button row coordinates were supplied.
2. It decoded 12 short words from raw 3×5 glyph pixels.
3. It distinguished repeated SAVE labels by the active/inactive visual state.
4. It selected the correct associated marker in all four scenes.
5. The single 2-pixel center error remained within the target box, so the simulated click would still hit the control marker.
6. This is a more autonomous pixel-text test than Rounds 027–028 because text-row locations were not renderer-provided.

## 6. Important limitations

- The raster encoder separated text pixels into a dedicated symbol plane. That is a simple color/class segmentation aid; the model did not receive an unfiltered raw screenshot.
- Glyphs use a known, clean 3×5 bitmap font and the font legend is implicit from prior examples in the conversation.
- Each panel has exactly three controls and exactly two SAVE labels.
- Active/inactive fills use a simple two-value palette.
- Four scenes are far too few to estimate robust text-recognition accuracy.
- There is no natural font, antialiasing, scale variation, compression damage, real OS screenshot, or live mouse execution.
- Character counts are not token costs and no inference latency was measured.

## 7. Next high-impact experiment

1. Increase to 40–100 screens with varied control counts, panel positions, row spacing, and widths.
2. Randomize fonts, glyph scales, and spacing; include visually similar labels such as SAVE/SAVE AS and OPEN/OPENS.
3. Mix text-plane and full-raster arms to measure whether explicit text-pixel separation helps enough to justify an extra channel.
4. Introduce partial text occlusion, missing glyph pixels, and compression noise.
5. Remove the implicit fixed template: vary the number of buttons and permit zero or multiple SAVE controls.
6. Add a cursor event and require the model to identify whether the cursor is over the target.
7. Test a coarse map followed by a model-selected text-region ROI rather than giving the full panel at once.

## 8. Conclusion

In this four-scene diagnostic, the model independently localized all twelve text rows in the selected panels, decoded every word, identified the active SAVE control in all four scenes, and selected a marker inside the correct target in all four cases. Three click centers were exact; one had a 2-pixel y error but remained inside the target.

The most important result is not compression: separating a text-pixel plane from the base geometry allowed the model to discover text-row positions without fixed crop coordinates. The next step is to test how robust that behavior is when the font, layout, and label vocabulary change.
