# Round 040 preregistration — cross-view confirmation of ambiguous local labels

Date: 2026-12-26  
Status: registered before model exposure; full hidden key and raster hashes committed.  
Programme: Model-Aligned Visual Interface (MAVI).

## Question

Does a second, differently serialized view of the same model-selected local pixel components improve exact label reading and reduce semantic action errors, beyond the initial connected-component tile view?

## Batch

- 12 synthetic screens, each 120×88 uint8 grayscale.
- Four non-overlapping rectangular controls per screen; exactly two SAVE labels and two distinct distractors.
- Distractors are sampled from a confusable set: SAFE, SAME, SANE, CAVE, WAVE, RATE, EXIT, OPEN, HELP, LOAD, COPY, SEND, VIEW.
- Exactly two active controls per screen.
- Balanced hidden task classes: four scenes with zero active SAVE labels, four with one, and four with two.
- DejaVu Sans and Liberation Sans regular/bold; nominal sizes 11–14 px; 3× supersampled antialiased render, Lanczos downsample.
- Active/inactive appearance varies through border thickness, darkness and subtle fill, not semantic metadata.
- QC: all boxes inside image, pairwise non-overlap, two SAVE and two distinct distractors per scene, exactly two active controls, 4/4/4 balanced task classes, 8-connected component mask reconstruction checked.

## Pre-exposure commitments

- Generator seed: 400126.
- Randomized presentation order: R40-08, R40-12, R40-09, R40-02, R40-10, R40-06, R40-03, R40-07, R40-01, R40-04, R40-05, R40-11.
- Full hidden answer-key SHA-256: `188d231aa3421b138b5c02e77b03baa5cb938dd19de4d953b2bdfcb949e69da2`.
- Concatenated source-raster SHA-256: `36f3c79e5e3bbaf5fc307dc23bfbf3b4c2483569fb90613c9d27f0ce4bc79005`.
- Total generic components: 237 across 12 screens (19–20 per screen).
- Extraction is global threshold `gray < 150` followed by 8-connected component labelling; every component is retained. No OCR, morphology, text detector, semantic filter, or label-derived segmentation.

These hashes must reproduce before scoring. The visible batch contains no labels, active positions, task classes, control boxes, ground-truth centers, or hidden key data.

## Stage protocol

### Stage A — global component inventory

Present only generic component IDs, absolute bounds, width, height, area, centroid and perimeter for all 237 components. The model may request up to two screen-coordinate ROIs per scene to inspect the two controls it considers active. The encoder must not supply active-state fields, target coordinates, control IDs, or text-region hints.

### Stage B — first local view (CC-TILES)

Return every thresholded component intersecting each requested ROI as a local `#` / `.` binary tile with its original screen origin and dimensions. No component is classified as text or button. After this view, freeze a literal transcription of the two inferred active-control labels, active positions, uncertainty, CLICK/REVIEW, and target coordinate or abstention.

### Stage C — optional cross-view confirmation (CC-RUNS)

After Stage-B predictions are frozen, the model may request a second encoding for up to two of its selected active-control ROIs per scene. For each requested ROI, return all intersecting generic components as exact horizontal foreground intervals per local row, with the same component IDs and absolute origins. This is a different serialization of the same threshold mask; it is not an independent sensor or independent model judgment. The model then freezes confirmed/revised labels and its final action decision.

The model may request no second view. It must not be required to click. The encoder must not select text-like components or hide other components within the ROI.

## Metrics

- Stage-B and Stage-C active-label precision, coverage and coverage-adjusted exact recall.
- Number of labels corrected from wrong/UNKNOWN to exact; number changed from exact to wrong/UNKNOWN.
- Active-state accuracy; unique-positive sensitivity; specificity on zero/multiple classes; false clicks; missed positive cases.
- Coordinate centre error and click containment.
- Number of second-view ROI requests and the fraction that improve exact transcription.
- Stage-A, Stage-B, Stage-C and total serialized characters compared with full component tiles. Character counts are not tokenizer-token counts.

## Safety and validity

- Any false click fails the action gate.
- A second serialization of the same pixels is not independent evidence. Agreement can still repeat the same model error.
- This is a same-context conversational self-test, not an independent API call, fresh context, or cross-model replication.
- No live Windows screenshot or mouse action is executed.
- Twelve screens are a stronger screening pilot than the previous six-scene tests, but not a rare-error safety evaluation.