# Round 037 preregistration — connected components, row runs, and contour chains

Date: 2026-12-26  
Status: registered before model exposure; hidden labels and decisions not yet revealed.  
Programme: MAVI / Visual Screen Language.

## Question

Can a generic, non-semantic decomposition of the whole screen into connected foreground components make small antialiased labels more interpretable than long pixel-symbol grids, while retaining enough geometry to infer active state and safe action?

## New benchmark batch

- 36 synthetic screens, each 96×64 uint8 grayscale.
- Four non-overlapping rectangular controls per screen.
- Exactly two SAVE labels and two distinct four-letter distractors per screen (from OPEN, EXIT, HELP, LOAD, SEND, COPY, VIEW, CLOSE).
- Exactly two active controls per screen; balanced hidden classes: 12 zero, 12 one, 12 two active SAVE labels.
- DejaVu Sans and Liberation Sans regular/bold; nominal font sizes 9–12 px; 2× supersampling and Lanczos downsampling.
- Corrected geometry generation: every inclusive right/bottom drawing endpoint remains within the 96×64 raster. QC passes for all 36 screens: dimensions, class balance, two-active/two-SAVE invariant, distinct distractors, boxes inside frame, and no box overlap.

## Pre-exposure commitments

- Generator seed: 370126.
- Full hidden answer-key SHA-256: `ce5857a2261ea94858038097c93dde0906d6c165709c2c2d93726edf89a084d3`.
- Full source-raster SHA-256: `e23b767197a50e25fb51cff3a07aeead3a85f57e857f442091015a02929ced6e`.
- Six-screen subset-selection seed: 370129.
- Selected scene IDs in randomized presentation order: T30, T10, T18, T09, T14, T29.
- Selected-subset key SHA-256: `b295a8a85bdcaf6de05ca4d89a79f5c8461880fb0d06fa10380c020ae8342c8f`.
- Selected-subset raster SHA-256: `988e19f4e4cbb6dd86d09b44cdb4001e46aa3c4681f4d5602fc5fd1f2e3ea8e8`.

These values are committed before model predictions. The model-visible payload contains none of the labels, active-mode class, target coordinates, control boxes, ground-truth centers, or candidate targets.

## Shared low-level extraction

On the entire 96×64 image, apply one fixed global threshold `gray < 130`, then 8-connected component labelling. No OCR, morphology, text detector, semantic segmentation, text-row detection, component-size filter, or ROI selection is allowed. Retain every foreground component, including button outlines and glyph strokes. Sort deterministically by topmost then leftmost pixel, then area. Component indices are serialization order only, not semantic object IDs.

Components are encoder-extracted generic geometry. The experiment asks whether the language model can infer visual meaning from those records; it is not raw-pixel screenshot perception. No component is identified as a character, word, control, or target.

## Matched representations

1. **CC-BASIC:** each component's absolute bounding box, width, height, area, and centroid. This is a shape-summary / geometry-only control and does not preserve exact contours.
2. **CC-RUNS:** for every component, its absolute origin, dimensions, area, and every exact foreground interval on each local row. This is lossless with respect to the thresholded binary mask.
3. **CC-CHAIN8:** for every component, its absolute bounding box and area plus Freeman 8-direction contour chain codes for all outer and hole contours. Directions: E=0, SE=1, S=2, SW=3, W=4, NW=5, N=6, NE=7. Contour starts and orientation are canonicalized deterministically.
4. **CC-TILES:** for every component, emit its complete local threshold-mask crop as rows of `#` (foreground) and `.` (background), with the component's absolute origin and dimensions. Emit every component, including large button-outline components and tiny specks; do not filter or classify. This is a local bitmap tiling of generic connected components, not a text crop.

All four arms are extracted from exactly the same six source rasters. Component ordering and coordinate convention are identical. A legend may describe the generic code, but must not identify text or UI semantics.

## Frozen model output per scene

1. Literal transcription of all four labels in top-left, top-right, bottom-left, bottom-right order; UNKNOWN allowed.
2. Active/inactive state for each control, with uncertainty.
3. Count of active SAVE labels: 0, 1, 2, or REVIEW.
4. CLICK / REVIEW.
5. Target centre for a unique active SAVE, or abstention.

## Metrics

- Exact whole-label transcription and per-character edit accuracy.
- Label coverage and UNKNOWN rate.
- Active-state coverage and accuracy.
- Unique-positive sensitivity; correct abstention on zero/multiple classes; false clicks.
- Coordinate accuracy and click containment, where a click is made.
- Component count and serialized character count by arm.
- Reconstruction check: CC-RUNS and CC-TILES must exactly reconstruct the thresholded binary mask; CC-CHAIN8 must reproduce each component's contour set. No model-reading score may be replaced by a reconstruction score.

## Validity limits

- This is a same-context conversational self-test, not an independent API call, fresh context, or second-model replication. Cross-arm contamination remains possible.
- Only six of 36 scenes are model-scored in this screening pilot; no population-level claims.
- Character counts are not tokenizer token counts. Latency and endpoint costs are unavailable.
- No live Windows screenshot or mouse action is included.
- If all arms return UNKNOWN / REVIEW, report the negative result and proceed to a different representation family rather than claiming success from abstention.
## Selection audit correction before scoring

A first tentative six-ID draw was discarded before any component representation was shown to the model because the analysis trace exposed the hidden class membership alongside those tentative IDs. Those six scenes are excluded from this test. The final IDs above were drawn with seed 370129 from the remaining scenes, balanced internally by class; only their IDs and subset hashes are recorded here. No labels or mode assignments for this final subset have been disclosed to the model. This correction was made before predictions and does not change the full batch or its hashes.

## Pre-scoring extension

Before any prediction was frozen or the hidden key revealed, a fourth serialization arm (CC-TILES) was added. The initial geometric records showed that the core question may be whether the receiver can interpret interval/chain notation, rather than whether generic component isolation helps. CC-TILES emits every thresholded component crop as a tiny binary grid, preserving the same components and coordinates without adding text detection or semantic filtering. This changes neither the source batch, subset, extraction threshold, nor hidden key. All four arms remain paired and will be frozen together.
