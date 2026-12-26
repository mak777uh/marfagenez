# Visual Screen Language — Round 027: Pixel-Glyph Reading from Local Raster Crops

Date: 2026-12-26

## Purpose

This round asks whether the model can read short words rendered as actual 3×5 pixel glyphs, then use both the text and the control's visual active/inactive state to select the correct target marker.

Each scene contains three controls:
- two controls labelled SAVE;
- one control labelled OPEN, NEXT, DONE, SEND, or EXIT;
- exactly one SAVE control is active;
- an identical orange marker appears below each control.

Task: select the orange marker directly below the active control labelled SAVE.

This is a diagnostic staged test of pixel-glyph recognition. It does not expose the semantic label to the model.

## 1. Protocol and scope

- Eight independent 64×64 synthetic screens.
- Four full-screen payloads used RR1 (row-indexed spans).
- Four full-screen payloads used VR1 (vertically merged rectangles).
- Each image was encoded in both formats for a matched same-image size comparison; only one version of each image was shown to the model.
- Full-screen raster symbols:
  - dot = background;
  - P = panel border;
  - D = control border;
  - C = active fill;
  - G = inactive fill;
  - T = black text stroke;
  - O = orange marker.
- Three controls appear in a known regular panel template. Words are rendered with a simple 3×5 pixel font.
- No OCR result, control label, control-state metadata, object ID, target box, or target coordinate was supplied.
- The model received the full raster serialization and then a local text-pixel crop.

Important staging limitation: the crop coordinates were fixed from the renderer's known control layout (the text patch inside each of the three known button rows). The cropper did not detect the text region from the image. This is an oracle-ROI diagnostic: it tests whether the model can recognize glyphs in a raw pixel crop and combine that with state evidence, not whether it can find arbitrary text regions in an unconstrained screenshot.

The hidden key was kept separately. SHA-256 commitment before predictions:
e2e926339a115af2faa6299d1b71b0b66dd27cdde9fa48a8ae92e08e4d48408f

## 2. Frozen model interpretation

The local glyph crops contained the following model-decoded words and state patterns:

| ID | Control 1 | Control 2 | Control 3 | Selected active SAVE |
|---|---|---|---|---|
| TXT27B-01 | NEXT, active | SAVE, inactive | SAVE, active | 3 |
| TXT27B-02 | SAVE, inactive | OPEN, active | SAVE, active | 3 |
| TXT27B-03 | SAVE, inactive | SAVE, active | OPEN, inactive | 2 |
| TXT27B-04 | DONE, active | SAVE, active | SAVE, inactive | 2 |
| TXT27B-05 | NEXT, inactive | SAVE, inactive | SAVE, active | 3 |
| TXT27B-06 | NEXT, inactive | SAVE, active | SAVE, inactive | 2 |
| TXT27B-07 | OPEN, active | SAVE, active | SAVE, inactive | 2 |
| TXT27B-08 | SAVE, inactive | EXIT, inactive | SAVE, active | 3 |

Frozen click predictions:
- TXT27B-01: (31,55)
- TXT27B-02: (31,55)
- TXT27B-03: (31,38)
- TXT27B-04: (31,38)
- TXT27B-05: (31,55)
- TXT27B-06: (31,38)
- TXT27B-07: (31,38)
- TXT27B-08: (31,55)

Predictions were fixed before hidden answer-key access.

## 3. Revealed scoring

| ID | True active SAVE row | True marker center | Predicted click | Exact |
|---|---:|---:|---:|---|
| TXT27B-01 | 3 | (31,55) | (31,55) | Yes |
| TXT27B-02 | 3 | (31,55) | (31,55) | Yes |
| TXT27B-03 | 2 | (31,38) | (31,38) | Yes |
| TXT27B-04 | 2 | (31,38) | (31,38) | Yes |
| TXT27B-05 | 3 | (31,55) | (31,55) | Yes |
| TXT27B-06 | 2 | (31,38) | (31,38) | Yes |
| TXT27B-07 | 2 | (31,38) | (31,38) | Yes |
| TXT27B-08 | 3 | (31,55) | (31,55) | Yes |

Result:
- correct word/state interpretation: 8/8;
- correct active SAVE selection: 8/8;
- exact target center: 8/8;
- click containment: 8/8.

The hidden key was recomputed after prediction freezing; its SHA-256 matched the commitment.

## 4. Matched same-image serialization sizes

Both RR1 and VR1 were generated for each exact same scene. Mean serialized character counts:

| Encoding | Mean characters |
|---|---:|
| RR1 | 2,834 |
| VR1 | 1,939.5 |

VR1 was 31.6% shorter than RR1 for the exact same eight rasters, averaged over this set. This is a more controlled size comparison than Round 026, because both formats were measured on every same image.

The model saw four RR1 and four VR1 full-screen encodings. The local glyph crop was a separate model-facing stage with fixed crop coordinates.

## 5. Interpretation

1. The model read the provided 3×5 pixel glyphs as words without receiving OCR labels.
2. It combined text recognition with active/inactive fill-state evidence.
3. It distinguished two identical SAVE labels by state and selected the correct corresponding orange marker.
4. The task was solved in all eight scenes with exact coordinates.
5. The result is a positive diagnostic signal for pixel-glyph recognition, but not yet an end-to-end OCR benchmark.

## 6. Important limitations

- The glyph crops were extracted at renderer-known fixed positions; the model did not independently discover text locations.
- The font was a small, clean 3×5 bitmap font with no antialiasing or font variation.
- The control layout was regular and contained exactly three buttons.
- The task wording and glyph legend were known.
- Only eight scenes were evaluated.
- No real screenshot, natural font, scale variation, blur, compression artifacts, or OCR confidence was involved.
- The model did not independently decode the entire RR1/VR1 payload all the way to text regions without the crop stage.
- Character counts are not tokenizer token counts.

## 7. Next high-impact experiment

1. Remove the fixed crop coordinates: provide only a compact global raster map and let the model request a local crop based on where the text is likely to be.
2. Vary the font, glyph size, spacing, anti-aliasing, and scaling.
3. Include longer and similar labels, such as SAVE/SAVE AS, OPEN/EXPORT, and APPLY/REPLY.
4. Add partial occlusion and low-confidence or corrupted OCR metadata.
5. Compare a local raw pixel-glyph crop, RR1, VR1, and an OCR-produced text+box channel at equal token budgets.
6. Move to 100+ scenes before estimating a meaningful text-reading accuracy.

## 8. Conclusion

In this eight-scene diagnostic, the model read pixel-rendered 3×5 text, combined it with the active/inactive raster state, and selected the exact correct target in all eight cases. The result supports testing text as a genuine low-level visual signal, while the oracle crop limitation shows the next task clearly: the model must learn to locate text-bearing regions itself rather than being handed their positions.
