# Round 039 preregistration — model-selected component-ID micro-refinement

Date: 2026-12-26  
Status: registered before model exposure; hidden key and selected subset committed.  
Programme: Model-Aligned Visual Interface (MAVI).

## Question

Can a text-only model identify the exact generic connected components that need more detail, request 2× magnification only for those components, and preserve Round 038's decision accuracy at a much lower payload cost?

## Batch

- 36 synthetic screens, 120×88 uint8 grayscale.
- Four non-overlapping rectangular controls per screen; two labels are SAVE, two are distinct distractors from OPEN, EXIT, HELP, LOAD, SEND, COPY, VIEW, CLOSE.
- Exactly two active controls per screen.
- Balanced hidden task classes: 12 zero active SAVE labels, 12 one, 12 two.
- DejaVu Sans and Liberation Sans regular/bold; nominal sizes 9–14 px; 2× antialiased render, Lanczos downsample.
- Final geometry QC passed: all boxes inside frame, no overlap, 36 screens, two active controls, two SAVE labels, two distinct distractors per screen, and balanced task classes.

## Pre-exposure commitments

- Generator seed: 390126.
- Full hidden answer-key SHA-256: `67592b3f75cffbd687556c362de919cf4b23d53967b6e2324156ccfe3673309d`.
- Full source-raster SHA-256: `7f3095a3ce2de3100bffe2c8fed903206a3cc6427faac7a5cb0ca14383594a08`.
- Component extraction: global threshold `gray < 130`, 8-connected components, all components retained, deterministic top-left ordering.
- Six-scene subset seed: 390127.
- Selected scene IDs in randomized presentation order: `R39-29`, `R39-28`, `R39-23`, `R39-02`, `R39-04`, `R39-24`.
- Selected-subset key SHA-256: `c0e4381b2474ec864fd9086838893043abaa4c5591e7a394f565ebfb3a387e20`.
- Selected-subset raster SHA-256: `c68362acf1afeb512e8b02248335f8d7150ae7a1e6cbee3d0f357d1c76e8225e`.

All four digests must be reproduced before scoring. Hidden labels, active positions, task classes, target coordinates, boxes, and centers are not model-visible.

## Stage A — coarse global inventory

Send every whole-screen component's index, absolute bounding box, width, height, area, centroid, and perimeter. No component masks, text labels, semantic groups, OCR, target coordinates, or active-state field. The model may request up to two bounded ROIs per screen, based only on the global component geometry.

## Stage B — first local detail

Return all generic component tiles intersecting each requested ROI, with absolute origins and exact binary masks. Do not filter by component size, aspect ratio, text-likeness, or semantic role. The model must then freeze an interim label/state/action prediction and name up to three exact component IDs per scene for optional 2× refinement. It may name zero, one, two, or three IDs; no forced zoom.

## Stage C — component-ID micro-refinement

Return 2× nearest-neighbour detail only for the exact component IDs selected by the model. Each returned item contains the same component mask and absolute origin; no surrounding control frame or neighbouring components are resent. Unknown or invalid IDs are rejected and counted as a request error. The model then freezes final labels, active positions, decision, and target coordinates before the key reveal.

## Metrics

- ROI recall/precision for active controls.
- Component-request count and fraction of requests that actually intersect an active-control region or an unreadable active glyph component.
- Label precision, coverage, and coverage-adjusted exact recall at Stage B and after Stage C.
- Active-state accuracy; unique-positive sensitivity; specificity on zero/multiple classes; false clicks; missed positives.
- Target-centre error and click containment.
- Character counts for Stage A, Stage B, Stage C, total protocol, all-component CC-TILES baseline, and dense raster baseline. Character counts are not tokenizer tokens.
- Incremental value of Stage C: label/action changes that became correct only after selected component zoom.

## Validity and safety limits

- Same continuing conversational model context; not an independent API or cross-model evaluation.
- Six-scene balanced exploratory pilot only; no rare-event safety estimate.
- No semantic component filtering, OCR, or externally supplied text labels.
- No live Windows screenshot or executed mouse actions.
- One false click fails the action gate, regardless of aggregate accuracy.