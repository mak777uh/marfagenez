# Round 038 preregistration — progressive model-selected component refinement

Date: 2026-12-26  
Status: registered before model exposure; hidden key and selected subset committed.  
Programme: Model-Aligned Visual Interface (MAVI).

## Question

Can a text-only model use a compact global inventory of generic image components to request only the local shape details it needs, preserving label/state accuracy while reducing payload and avoiding false clicks?

## Batch

- 36 synthetic screens, 120×88 uint8 grayscale.
- Four non-overlapping rectangular controls per screen; two labels are SAVE and two are distinct distractors from OPEN, EXIT, HELP, LOAD, SEND, COPY, VIEW, CLOSE.
- Exactly two active controls per screen.
- Balanced hidden task classes: 12 scenes with zero active SAVE labels, 12 with one, 12 with two.
- DejaVu Sans and Liberation Sans regular/bold; nominal sizes 10–13 px; 2× antialiased rendering then Lanczos downsampling.
- Corrected renderer QC passed across all 36 screens: dimensions, bounds strictly within the frame, non-overlap, two SAVE labels, two distinct distractors, two active controls, and balanced task classes.

## Pre-exposure commitments

- Generator seed: 380126.
- Full hidden answer key SHA-256: `eef679bd68b1bb581a699cc410be5242559e094e15bf044d83fe93c1fc2236a0`.
- Full source-raster SHA-256: `c42478506dd48443611729adb64671d07e017f362bdae1a5f639fe0fae8a1743`.
- Component extraction: global threshold `gray < 130`, 8-connected components, all components retained, deterministic top-left ordering; no semantic filtering.
- Across 36 screens, 888 components were extracted (21–30 per screen; mean 24.67).
- Six-scene subset-selection seed: 380127.
- Selected scene IDs in randomized presentation order: `R38-01`, `R38-12`, `R38-03`, `R38-20`, `R38-29`, `R38-19`.
- Selected-subset key SHA-256: `dbd2f2b6f844374c4f2d2b9396288f73b54ae0805dbd23319efbc64cba993a72`.
- Selected-subset raster SHA-256: `e5d192bcea67253efebcaaa93b909f684fd628502f7d8cc1596d10c1357aca87`.

Hashes must be reproduced before scoring. The six selected IDs are shown, but labels, active positions, hidden mode assignments, boxes, centers, and answer key are not model-visible.

## Stage protocol

### Stage A — global inventory only

Present each selected screen as a list of all generic components with component index, absolute bounding box, width, height, area, centroid, and perimeter. Do not send local component masks, image crops, labels, OCR, target coordinates, button IDs, active counts, or semantic groups.

Ask the model to request at most two local ROIs per scene in original screen coordinates. Each requested ROI must be no larger than 56×36 pixels, include a short reason, and state what uncertainty it is intended to resolve. No target/label ground truth is disclosed. The model may request fewer than two or REVIEW.

### Stage B — requested local detail

For each requested ROI, return all thresholded components whose pixels intersect the ROI, as separate generic local `#`/`.` component tiles with exact absolute origins and dimensions. Retain every component intersecting the ROI; do not filter by component size, aspect ratio, likely text, or semantic class. Include a small fixed 2-pixel margin outside the requested ROI when it remains inside the screen, but do not expand beyond 56×36.

After seeing Stage B, the model may make at most one additional refinement request per scene, either a new ROI or a larger/denser local view of an existing request. The additional request is frozen before the extra detail is shown.

### Stage C — final decision

Freeze literal labels for all four controls (UNKNOWN allowed), inferred active/inactive states with uncertainty, count of active SAVE labels, CLICK/REVIEW, and target centre or abstention. The model must not be forced to click when unsure.

## Metrics

- ROI recall: fraction of ground-truth active controls intersected by at least one requested ROI.
- ROI precision: fraction of requested ROIs that intersect a ground-truth active control.
- Label transcription precision, coverage, and coverage-adjusted exact recall.
- Active-state accuracy and coverage.
- Unique-positive sensitivity; specificity on zero/multiple classes; false clicks; missed positives.
- Target-centre error and click containment.
- Total characters for Stage A, Stage B, and optional refinement; compare with offline all-component CC-TILES and dense raster payloads. These are characters, not tokenizer tokens.
- Report whether local detail helped relative to Stage A alone; no score may be attributed to an unrequested ROI.

## Safety and validity gates

- Any false click is a failed action gate, even if overall decision accuracy improves.
- Do not send actual mouse actions; this is a text-only scoring exercise.
- The current continuing conversational model context is not an independent API test. Cross-round and within-round learning may transfer.
- The subset is a six-scene balanced exploratory pilot, not a population-level estimate.
- No semantic groupings, OCR text, text detector, bounding-box labels, or answer-key metadata may enter the model-visible input.
- Any renderer/QC problem must be disclosed; no silent replacement of failed examples.

## Generator correction note

A pre-QC draft placed two right-hand control edges at x=120 on a 120-pixel-wide raster, outside the valid pixel range. That draft was discarded before preregistration and before any model exposure. The corrected generator restricts the right-hand boxes to x<120; the committed final batch passes all geometry checks.