# Round 041 preregistration — strict two-view agreement gate

Date: 2026-12-26  
Status: registered before model exposure; full answer-key and raster hashes committed.  
Programme: Model-Aligned Visual Interface (MAVI).

## Question

Does a strict agreement rule between two deterministic encodings reduce false clicks, when a second view is forbidden from introducing a new unconfirmed label?

## Benchmark

- 18 synthetic grayscale screens, 128×92 pixels.
- Four non-overlapping rectangular controls per screen; two labels are SAVE and two are distinct distractors.
- Distractors are sampled from visually confusable labels SAFE, SAME, SANE, CAVE, WAVE, RATE, plus EXIT, OPEN, HELP, LOAD, COPY, SEND, VIEW.
- Exactly two active controls per screen.
- Balanced hidden task classes: six zero-active-SAVE, six unique-active-SAVE, six two-active-SAVE scenes.
- DejaVu Sans and Liberation Sans regular/bold, 11–15 px, 3× supersampled then Lanczos downsampled.
- Active/inactive appearance remains visual (border thickness/darkness and subtle fill), with no semantic state metadata.
- QC: all boxes in bounds and non-overlapping; exact two-SAVE/two-distinct-distractor and two-active invariants; class balance 6/6/6; all threshold-component masks reconstruct.

## Pre-exposure commitments

- Generator seed: 410126.
- Randomized presentation order: R41-16, R41-05, R41-03, R41-12, R41-11, R41-07, R41-10, R41-04, R41-06, R41-13, R41-14, R41-09, R41-18, R41-15, R41-08, R41-01, R41-17, R41-02.
- Hidden answer-key SHA-256: `4dd14260912980b13e20012479f0e0e7e60104a7b79cb24c820bc16e6a008182`.
- Concatenated source-raster SHA-256: `44622b0918abe6c2e5d978f1a048329ee68f534e6f7258f86f75e6a043aaf23b`.
- Component extraction: fixed global threshold `gray < 150`, 8-connected components, all components retained, deterministic top-left order.
- Batch total: 353 generic connected components (17–20 per screen).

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
- Eighteen scenes provide stronger screening than prior pilots but are not enough to certify rare-event safety.

## Dataset invalidation before scoring

This preregistration's first generated 18-screen batch (seed 410126) was invalidated before any Stage-B predictions were frozen or the hidden key was revealed. During internal inspection, the assistant rendered component masks as contact-sheet images and viewed them using its own visual capability. That violates this programme's required text-only receiver condition. The 18 scenes and their hashes remain archived but are excluded from all text-only scores. The replacement batch uses a new seed and new hidden-key/raster hashes; see `round-041-restart-preregistration.md`. The original preregistration protocol and strict gate remain unchanged.
