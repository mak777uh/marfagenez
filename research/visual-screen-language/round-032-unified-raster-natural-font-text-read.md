# Visual Screen Language — Round 032: Unified 2D Raster with Antialiased TrueType Text

Date: 2026-12-26

## Purpose

This round removes the separate text-pixel plane used in Rounds 029–031. The model receives one unified 2D raster for the entire task panel. Geometry, control states, text pixels, and target markers all share the same spatial coordinate system.

Question: can the current text-only model discover and read small antialiased TrueType labels when they are embedded in the same raster as borders, fills, and markers?

This is a deliberately difficult end-to-end textual-raster test. It is still not an OS screenshot passed through an image endpoint. The receiver sees a textual 2D symbol map.

## 1. Protocol

- Eight independent 90×50 task-panel rasters.
- All screen elements are in one unified palette map:
  - "." = background;
  - ":" = panel surface;
  - "#" = dark outlines and dark text pixels;
  - "=" = active control fill;
  - "-" = inactive control fill;
  - "o" = orange marker.
- There is no separate text channel, OCR output, label metadata, glyph table, character boxes, or button-row coordinates.
- Text is rasterized using varied TrueType fonts at small 8–10 px sizes, with antialiasing and downsampling.
- Each panel has three controls and three orange markers.
- The task is to click the orange marker below a unique active SAVE control; if zero or multiple active SAVE controls exist, return REVIEW.
- Cursor is excluded from this panel-only test and would be sent separately in a production design.
- The model sees the complete 90×50 symbol map for each scene.

The generator initially had a 16-bit RGB distance overflow in palette quantization. That preliminary batch was discarded and never scored. The final batch uses 32-bit distance arithmetic. QC verified that all button fills, glyph pixels, and marker components were preserved in the corrected palette map.

The model predictions were frozen before answer-key reveal. The hidden key was stored separately.

Hidden-key SHA-256 commitment:
`d2c7f2ec20802c76c534e15e87052fa9e77b80e6892f24721f9907a1f9fd0119`

## 2. Frozen model predictions

The model could identify button geometry and distinguish active/inactive fill patterns, but did not obtain sufficiently reliable label readings from the small unified raster to select SAVE safely.

Frozen decisions:
- U032-01: REVIEW
- U032-02: REVIEW
- U032-03: REVIEW
- U032-04: REVIEW
- U032-05: REVIEW
- U032-06: REVIEW
- U032-07: REVIEW
- U032-08: REVIEW

No explicit word transcription was submitted. Therefore no label-recognition accuracy score is claimed.

## 3. Revealed answer key

| ID | True labels, top to bottom | Active states | Active SAVE count | Correct decision | Model decision |
|---|---|---|---:|---|---|
| U032-01 | SAVE / EXIT / SAVE | I / I / I | 0 | REVIEW | REVIEW |
| U032-02 | SAVE / SAVE / DONE | A / A / I | 2 | REVIEW | REVIEW |
| U032-03 | SAVE / SAVE / SEND | A / A / I | 2 | REVIEW | REVIEW |
| U032-04 | SAVE / SAVE / EXIT | A / A / I | 2 | REVIEW | REVIEW |
| U032-05 | SAVE / SEND / SAVE | I / I / I | 0 | REVIEW | REVIEW |
| U032-06 | SAVE / SAVE / OPEN | A / A / I | 2 | REVIEW | REVIEW |
| U032-07 | SAVE / OPEN / SAVE | I / I / I | 0 | REVIEW | REVIEW |
| U032-08 | SAVE / SAVE / NEXT | I / A / I | 1 | CLICK (28,56) | REVIEW |

A = active, I = inactive.

Results:
- correct REVIEW/CLICK decisions: 7/8;
- correct abstentions on zero-match scenes: 3/3;
- correct abstentions on multiple-match scenes: 4/4;
- unique active-SAVE detection: 0/1;
- false clicks: 0;
- one false abstention on U032-08.

The answer key hash was recomputed from the public key fields after prediction freezing and matched the commitment.

The class balance was not ideal: the random generator produced 3 zero-match scenes, 4 multiple-match scenes, and only 1 unique-match scene. Consequently the 7/8 overall accuracy mostly measures conservative abstention. The single positive case is too small to estimate sensitivity.

## 4. Representation size

Each unified 90×50 raster payload contained 4,589 characters including row separators.

A reference encoder also serialized the exact same palette rasters as vertically merged rectangles (VR1). This VR1 representation was **not shown to the model** in this experiment; it is only a matched size comparison.

| Representation | Mean characters |
|---|---:|
| Unified row-grid raster | 4,589 |
| Vertically merged rectangles (matched rasters) | 3,576.9 |

The rectangle form is about 22.0% shorter than the row-grid map in this set. This comparison does not imply it is easier to decode; it was not tested here.

Character counts are not tokenizer token counts.

## 5. Interpretation

### 5.1 What worked

- The unified raster clearly conveyed panel and button boundaries.
- Active/inactive fill states remained distinguishable.
- Orange target markers were visible.
- The model could reason conservatively about zero/multiple possible matches.
- No false click occurred.

### 5.2 What did not work

- The model could not reliably decode small antialiased TrueType text when text pixels shared one full raster with borders, button fills, and markers.
- It therefore failed to act in the only scene with a unique active SAVE match.
- No word transcription was frozen, so this round does not support a positive OCR claim.

### 5.3 Why this matters

Rounds 029–031 were positive for pixel-text interpretation, but those experiments separated text pixels into a dedicated spatial plane. Round 032 removes that assistance and reveals an important gap: unified dense raster layout can preserve geometry and state while making glyphs difficult to read.

This is not evidence that the model lacks visual or text priors. It shows that the current serialized format, scale, and token organization do not expose the small antialiased glyphs in a sufficiently interpretable way.

## 6. Limitations

- Only eight scenes.
- Only one unique-match positive case.
- Text is small, synthetic TrueType rasterization, not a real application screenshot.
- Fonts are varied but still drawn from a small installed set.
- The raster legend is known.
- The panel is already selected; this does not test global panel localization.
- The model is tested through text-only serialized input, not a separate API.
- No actual tokenizer count, inference latency, or live mouse execution.
- A separate reference VR1 serialization was size-measured but not model-tested.

## 7. Next high-impact experiment

The next experiment should separate spatial detail allocation from semantic channels:

1. Keep a single unified raster, but allow a model-selected 2× or 3× nearest-neighbor enlargement of one uncertain text-bearing ROI.
2. Compare small native raster, enlarged ROI, and separate text-pixel plane on the exact same hidden scenes.
3. Balance the hidden set across zero/one/multiple active SAVE matches (at least 8 of each).
4. Randomize fonts and button geometry; add natural-font antialiasing and mild blur.
5. Freeze a literal transcription of every button label before deciding, so word recognition can be scored independently from safe action selection.
6. Compare equal character budgets and then actual tokenizer tokens if a target tokenizer is available.
7. Test a hybrid code that uses compact merged rectangles for flat regions and a locally enlarged unified raster for text.

## 8. Conclusion

In this pilot, the unified raster preserved geometry and control-state cues, but the model did not reliably read the small antialiased TrueType text. It made 7/8 correct conservative decisions, but missed the one unique active-SAVE case. No label-recognition score is claimed.

This is a useful negative result. It indicates that a separate text-pixel channel or targeted high-resolution text ROI may be necessary under current conditions. The next experiment will test whether active local magnification can close this gap without globally splitting the raster into semantic planes.
