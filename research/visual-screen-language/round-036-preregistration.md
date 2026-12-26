# Round 036 preregistration — local contrast, gradients, and edge maps

Date: 2026-12-26  
Status: preregistered before model scoring; hidden answer key not yet revealed.  
Programme: MAVI / Visual Screen Language.

## Question

Do non-semantic local image statistics make small antialiased natural-font labels more readable to a text-only language model than absolute luminance, while retaining useful state and spatial evidence?

## Benchmark set

- 36 paired synthetic screens, each exactly 96×64 grayscale pixels.
- Same source raster is used in every encoding arm.
- Exactly four rectangular controls per screen; two labels are SAVE and two are distinct four-letter distractors sampled from OPEN, EXIT, HELP, LOAD, SEND, COPY, VIEW, CLOSE.
- Exactly two controls are active on every screen.
- Hidden task classes: 12 screens with zero active SAVE labels, 12 with exactly one, 12 with two.
- Layout positions and sizes vary slightly; font size is 8–11 px; rendering is supersampled 2× and downsampled with Lanczos to introduce ordinary grayscale antialiasing. Font families are DejaVu Sans regular/bold.
- Active/inactive appearance is encoded only in ordinary whole-screen luminance, fill, and border styling. No text plane, OCR, object ID, semantic mask, target coordinate, candidate list, crop, or scene graph is provided.

## Pre-prediction commitments

- Generator seed: 360126.
- SHA-256 of canonical hidden answer key (IDs, label strings, active positions, class, boxes, centres):
  `6c2f345751d7328a80641ad63092545d436de1f0d70f29349336fb2f6a79a711`
- SHA-256 of the concatenated 36 source rasters in ID order:
  `5d84834a8042e1fcd77b97b70b0da4283881eff696085717faab95d99581eba6`
- These hashes are committed before scoring. The reveal must reproduce both digests before metrics are accepted.

## Arms

1. **LUMA16:** absolute luminance, 16-level quantization, one hex symbol per pixel.
2. **CONTRAST5:** signed local residual (source luminance minus Gaussian local background, sigma 2.2), quantized into five fixed signed bins and applied to every pixel.
3. **GRADIENT8:** Sobel gradient direction quantized into eight orientation bins, with a zero symbol below a fixed magnitude threshold. Applied uniformly to the entire image.
4. **EDGE2:** Sobel magnitude represented with two fixed thresholds (none / weak / strong), preserving a two-threshold edge map.
5. **BRAILLE4:** four-level luminance packed into two Braille bitplanes over each 2×4 pixel cell (two symbols per eight source pixels).
6. **VR1:** non-semantic row runs of the 16-level luminance raster, vertically merged only when the exact run span and level repeat. This is a geometric serialization baseline, not OCR or object detection.

All legends describe only the encoding. No arm identifies text or control regions.

## Frozen output requested per screen

1. Literal transcription of all four labels in spatial order (top-left, top-right, bottom-left, bottom-right), with UNKNOWN allowed.
2. Active/inactive state for each control, with uncertainty.
3. Count of active SAVE labels: 0, 1, 2, or REVIEW.
4. CLICK / REVIEW decision.
5. Target centre for a unique active SAVE, or abstention.

## Scoring

Report separately:
- exact whole-label transcription and per-character edit accuracy;
- active-state accuracy;
- sensitivity for the unique-active-SAVE class;
- specificity / correct abstention for zero- and two-match classes;
- false clicks;
- exact target-centre and click-containment accuracy;
- serialized character counts by arm.

No tokenizer token counts, endpoint latency, or independent API replication are available in this test. Character counts must not be called tokens.

## Integrity and limitations

- The six arms use matched source rasters.
- Predictions are frozen before hidden-key reveal.
- This is a behavioral self-test in the current continuing model context. It is not an independent fresh-context or external API evaluation. Cross-arm contamination is possible because the same model context sees multiple encodings.
- Results apply only to this synthetic renderer, small screens, and this one model/context. They do not establish OCR quality on arbitrary Windows screenshots or safe computer control.
- Any generator defect or encoding bug invalidates the affected arm; failed arms must not be silently replaced.

### Pre-scoring transcription correction

The first preregistration commit accidentally inserted one extra `f` into the printed answer-key digest (65 characters). Before any model scoring, this follow-up corrects the literal to the 64-character SHA-256 digest computed from the canonical hidden key. The source-raster digest was already correct. No benchmark data, seed, labels, or predictions were changed.
