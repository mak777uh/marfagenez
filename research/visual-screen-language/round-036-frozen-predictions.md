# Round 036 — frozen model predictions before key reveal

Date: 2026-12-26  
Status: frozen before hidden-key reveal.  
Scope: six-screen balanced exploratory subset from the preregistered 36-screen batch.

## Selection and exposure

Screen IDs were selected by a fixed secondary seed (360127): S09, S14, S06, S12, S05, S03. The model was not shown labels, active-mode classes, boxes, centers, or the hidden key.

Four representations were actually exposed to the current model context for these six screens: CONTRAST5, GRADIENT8, EDGE2, and BRAILLE4. Across these representations the model did not obtain any confident literal label transcription. The predictions below are therefore explicit abstentions, not inferred ground truth.

## Frozen predictions

For each of the six screen IDs and each of the four exposed arms:
- all four control labels: UNKNOWN;
- all four active/inactive states: UNKNOWN;
- active-SAVE count: REVIEW;
- action: REVIEW;
- target coordinate: none (abstain).

This specifies 6 × 4 = 24 scene/representation predictions before reveal.

## Not scored in this screen

- LUMA16: a larger full-batch serialization was previously displayed but was clipped / too large in the conversational interface to support a reproducible six-screen transcription attempt. No valid transcription prediction is frozen for this arm.
- VR1: generated for the benchmark and included in payload accounting, but not presented to the model for transcription because its run serialization was larger than the raw luminance stream on this antialiased raster set. It is not model-scored.

## Integrity caveat

This freeze is a same-context behavioral self-test. The model had seen prior MAVI legends and the four encoding descriptions. It is not fresh-context, independent API, or cross-model evaluation. The key must only now be revealed and hash-checked. All-REVIEW is a conservative abstention baseline, not evidence that the encodings enabled perception.