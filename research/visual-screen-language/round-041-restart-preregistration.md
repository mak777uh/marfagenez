# Round 041 replacement preregistration — strict two-view agreement gate

Date: 2026-12-26  
Status: replacement batch registered before any model exposure; it supersedes the invalidated seed-410126 batch.  
Programme: Model-Aligned Visual Interface (MAVI).

## Question

Does a strict agreement rule between two deterministic textual encodings of the same pixels reduce false clicks, when a second view is forbidden from introducing a new unconfirmed label?

## Replacement benchmark

- 18 fresh synthetic grayscale screens, 128×92 pixels.
- Four non-overlapping rectangular controls per screen; two labels are SAVE and two are distinct distractors.
- Distractors are sampled from visually confusable labels SAFE, SAME, SANE, CAVE, WAVE, RATE, plus EXIT, OPEN, HELP, LOAD, COPY, SEND, VIEW.
- Exactly two active controls per screen.
- Balanced hidden task classes: six zero-active-SAVE, six unique-active-SAVE, six two-active-SAVE scenes.
- DejaVu Sans and Liberation Sans regular/bold, 11–15 px, 3× supersampled then Lanczos downsampled.
- Active/inactive appearance remains visual (border thickness/darkness and subtle fill), with no semantic state metadata.
- QC: all boxes in bounds and non-overlapping; exact two-SAVE/two-distinct-distractor and two-active invariants; class balance 6/6/6; all threshold-component masks reconstruct.

## Pre-exposure commitments

- Generator seed: 410127.
- Randomized presentation order: R41B-16, R41B-18, R41B-01, R41B-09, R41B-02, R41B-13, R41B-14, R41B-10, R41B-03, R41B-15, R41B-06, R41B-05, R41B-07, R41B-08, R41B-11, R41B-17, R41B-04, R41B-12.
- Hidden answer-key SHA-256: `8d6e5576f2e99cdfe60a83d364bbe02647274cfa1f55e0065cbe595e6c367d6f`.
- Concatenated source-raster SHA-256: `82cdf4d273c2f738d5ed03542d00fe48123579ea0b48e5a572fe1a9dbdd00ab2`.
- Component extraction: fixed global threshold `gray < 150`, 8-connected components, all components retained, deterministic top-left order.
- Batch total: 353 generic connected components (18–20 per screen).

The key and raster digests must reproduce before scoring. The model-visible inputs must exclude label strings, active positions, hidden class, target coordinates, control boxes, and answer-key metadata.

## Frozen protocol

### Stage A — geometry-only inventory

Provide generic component IDs, absolute bounds, dimensions, area, centroid and perimeter for all screens. The receiver requests two local regions per screen based on geometric evidence alone. No component is named as text, button or active control.

### Stage B — first view

Return all components intersecting each requested region as exact local `#` / `.` component tiles, preserving absolute origins. Freeze the two active positions, the two literal active-label readings (UNKNOWN permitted), and a baseline CLICK/REVIEW choice.

### Stage C — mandatory second view

Return CC-RUNS for both active-control regions on every screen (36 regions total), regardless of whether the first reading was confident. Every generic component intersecting each region must be represented by its exact row intervals. No OCR or semantic filtering.

Freeze the second-view reading for each active label before applying the gate.

### Strict action gate (deterministic)

A click is authorized only if all of these conditions hold:

1. The first-view reading of both active labels is non-UNKNOWN.
2. The second-view reading of both active labels is non-UNKNOWN.
3. Each label is exactly identical across the two views.
4. Exactly one of the two agreed labels is SAVE.
5. The active-control positions are the same in both views.

If any condition fails, output REVIEW. A label newly guessed in the second view cannot authorize a click. Two different encodings from the same pixels and model are not independent evidence; the gate tests conservative consistency, not independent confirmation.

## Metrics

- Stage-B and Stage-C label precision, coverage and exact recall.
- Fraction of labels newly introduced only by Stage C; errors among those.
- Baseline Stage-B actions versus gated final actions.
- False clicks, correct unique-positive clicks, missed positives, correct abstentions on zero/multiple classes, and overall decision accuracy.
- Coordinate centre error and target-box containment, separating geometric centering from semantic validity.
- Stage-A/B/C payload characters versus all-component tiles and dense raster; characters are not tokenizer tokens.

## Safety and validity

- No live mouse input is executed.
- Any false click fails the action gate, regardless of aggregate accuracy.
- Same continuing conversational model context; not independent API/fresh-context/cross-model evaluation.
- Eighteen scenes provide stronger screening than prior six- and twelve-scene pilots but are not enough to certify rare-event safety.

## Restart integrity

The first seed-410126 attempt is invalidated and documented in [round-041-invalidation-and-restart.md](round-041-invalidation-and-restart.md). No predictions or scores from that attempt are included here. This replacement uses fresh generated scenes, a new hidden key, and a new source-raster digest.