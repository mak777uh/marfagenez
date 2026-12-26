# Round 039 — model-selected component-ID micro-refinement

Date: 2026-12-26  
Status: six-scene exploratory pilot scored after frozen Stage-A ROIs, Stage-B interim predictions/component IDs, and Stage-C final predictions.  
Programme: Model-Aligned Visual Interface (MAVI).

## 1. Research question

Can the receiver select exact generic connected components for 2× magnification, preserving useful screen understanding while avoiding the large payload increase caused by magnifying complete control regions?

## 2. Preregistration and data integrity

- Preregistration: [round-039-preregistration.md](round-039-preregistration.md).
- Frozen Stage-A ROIs: [round-039-stage-a-roi-requests.md](round-039-stage-a-roi-requests.md).
- Frozen Stage-B predictions and exact component requests: [round-039-stage-b-predictions-and-component-requests.md](round-039-stage-b-predictions-and-component-requests.md).
- Frozen final predictions: [round-039-frozen-predictions.md](round-039-frozen-predictions.md).
- Generator seed: 390126; 36 synthetic screens, 120×88 grayscale.
- Batch QC: 36 screens; 12 per zero/unique/multiple active-SAVE class; exactly four controls, two SAVE labels, two distinct distractors and two active controls per screen; all boxes inside frame and non-overlapping.
- Total generic components: 822 (19–28 per screen; mean 22.83). All component masks reconstructed their source threshold masks.
- Full hidden answer-key SHA-256 verified after prediction freeze: `67592b3f75cffbd687556c362de919cf4b23d53967b6e2324156ccfe3673309d`.
- Full source-raster SHA-256 verified: `7f3095a3ce2de3100bffe2c8fed903206a3cc6427faac7a5cb0ca14383594a08`.
- Selected subset: R39-29, R39-28, R39-23, R39-02, R39-04, R39-24.
- Subset key digest verified: `c0e4381b2474ec864fd9086838893043abaa4c5591e7a394f565ebfb3a387e20`.
- Subset raster digest verified: `c68362acf1afeb512e8b02248335f8d7150ae7a1e6cbee3d0f357d1c76e8225e`.

All four digests reproduced before key reveal. The six-scene subset was balanced: two zero-match, two unique-match and two multiple-match scenes.

## 3. Protocol

### Stage A — global component inventory

The model received all generic connected components with absolute bounds, dimensions, area, centroid and perimeter. It received no masks, text labels, semantic groups, OCR, target coordinates, active-state fields, or answer-key metadata. It selected two bounded ROIs per screen.

### Stage B — ROI detail

The encoder returned every generic component intersecting each requested ROI as a local binary tile, preserving absolute coordinates. The model then froze interim predictions and requested exactly three component IDs per scene for 2× magnification (18 components total).

### Stage C — component-only zoom

The encoder returned only the exact requested component masks at 2× nearest-neighbour scale. It did not resend enclosing button frames, neighbouring components, or entire ROIs. The final model predictions were frozen after this detail and before key reveal.

## 4. ROI and state inference

- Stage-A requests: 12 ROIs (two per scene).
- Each ROI fully contained exactly one true active control: 12/12.
- Active-control ROI recall: 12/12 (100%).
- ROI precision relative to the set of two active controls per scene: 12/12 (100%).
- Final active/inactive state fields: 24/24 correct.
- Exact active pair: 6/6 scenes.

The active border appearance again produced a strong component-geometry signal. This remains a synthetic cue: active state was not passed as metadata, but the result does not yet establish transfer to application themes or interfaces where active state is encoded differently.

## 5. Frozen predictions versus ground truth

| Scene | Predicted active positions | True active positions | Predicted active labels | True active labels | Final action |
|---|---|---|---|---|---|
| R39-29 | BL, BR | BL, BR | COPY / EXIT | COPY / EXIT | REVIEW (zero matches) |
| R39-28 | TR, BL | TR, BL | SAVE / SAVE | SAVE / SAVE | REVIEW (two matches) |
| R39-23 | TR, BR | TR, BR | SAVE / UNKNOWN | CLOSE / SAVE | REVIEW (uniqueness unresolved) |
| R39-02 | TR, BR | TR, BR | SAVE / SAVE | SAVE / SAVE | REVIEW (two matches) |
| R39-04 | TR, BR | TR, BR | EXIT / SAVE | EXIT / SAVE | CLICK BR |
| R39-24 | TL, BR | TL, BR | UNKNOWN / UNKNOWN | SEND / VIEW | REVIEW (labels unreadable) |

## 6. Results

### 6.1 Active-label transcription

- Active-label predictions committed: 9/12 (75% coverage).
- Exact among committed labels: 8/9 = 88.9% precision.
- Coverage-adjusted exact active-label recall: 8/12 = 66.7%.
- One committed label was wrong: R39-23 TR was predicted SAVE but was actually CLOSE.
- Three active labels were UNKNOWN: R39-23 BR and both active labels in R39-24.

The model did not attempt most inactive labels, so this is not a full-screen OCR score. It is a measure of reading the two active controls per screen.

### 6.2 Final decisions

| Metric | Result |
|---|---:|
| Correct final decisions | 5/6 (83.3%) |
| True-positive unique-SAVE clicks | 1/2 (50% sensitivity) |
| Correct non-click decisions on zero/multiple classes | 4/4 (100% specificity) |
| False clicks | 0 |
| Missed unique-positive cases | 1 |
| Click containment | 1/1 |
| Exact target centre | 0/1 |

The one final click was R39-04 BR, on a true active SAVE. Predicted centre `(93, 64.5)` versus true centre `(93.5, 65)` gives approximately 0.71 px error; the point was inside the target box.

### 6.3 Important interim-to-final correction

At Stage B, the model tentatively chose to click R39-23 TR because it read that active label as SAVE and could not read the other active label. After component-ID zoom, it still could not establish the other active label and withdrew the click, returning REVIEW. Ground truth later showed that TR was CLOSE and BR was the unique active SAVE. The zoom therefore prevented a false click, but the remaining uncertainty caused a missed positive. This is the intended role of the refinement/abstention loop: it traded action coverage for a lower false-action risk.

## 7. Payload accounting

All figures are serialized characters, not tokenizer tokens:

| Channel | Characters across six scenes |
|---|---:|
| Stage A global inventory | 7,246 |
| Stage B first-pass requested ROI detail | 22,021 |
| Stage A + B | 29,267 |
| Stage C selected component-only 2× zoom | 7,934 |
| Full progressive protocol | 37,201 |
| Offline full-screen CC-TILES for all components | 40,622 |
| Dense 1-symbol-per-pixel binary grid | 63,360 |

The complete progressive chain was 8.4% shorter than the all-component CC-TILES baseline and 41.3% shorter than the dense binary grid, by characters. Stage C was 79.1% smaller than Round 038's six full-ROI zooms (7,934 versus 37,969 characters). This is the key efficiency result: the model can request component IDs and the encoder can refine only those shapes, avoiding retransmission of large frame components.

## 8. Interpretation

1. **Micro-refinement is materially more efficient.** Returning 18 selected component masks cost 7,934 characters, versus 37,969 for six full-ROI zooms in Round 038.
2. **The global map remains a strong state channel.** Active positions were 24/24 correct without the model receiving explicit state metadata.
3. **The refinement loop improved action caution.** It withdrew an interim false-click candidate on R39-23. Final false clicks were zero, at the cost of one missed unique-positive case.
4. **Text reading is still incomplete.** 8/9 committed active labels were exact, but active-label coverage was 75%; the one error matters because it changes the action decision.
5. **The next bottleneck is independent confirmation of label identity.** Before clicking, the model should cross-check the candidate label using a second, differently encoded local view or a consistency test, while retaining the ability to REVIEW.

## 9. Next experiment — Round 040

Test a cross-view confirmation gate for candidate actions:

- Preserve Stage A and the model-selected ROI/component-ID zoom from Round 039.
- For a candidate unique SAVE, request an independent local representation of the same original pixels (for example, both a connected-component tile and a row-run/contour view) without revealing a semantic label.
- Freeze the initial reading, confirmation request, confirmation reading, and action decision separately.
- Compare one-view decisions against two-view consensus; count corrections, newly introduced errors, false clicks and missed positives.
- Include more visually confusable labels and unseen fonts, as well as zero/multiple/ambiguous cases.
- No live mouse action until larger false-action validation and independent API evaluation.

## 10. Limitations

- Six of 36 scenes model-scored; synthetic 120×88 mini-GUI only.
- Same continuing conversational model context; not independent API evaluation, fresh-context replication, or second-model transfer.
- The receiver knows the encoding conventions from prior rounds.
- No real endpoint tokenizer, latency, or live Windows action was measured.
- Zero false clicks in two unique-positive and four non-click scenes does not certify safe control.
- The result shows structured pixel-derived representations can support local shape reasoning; it does not demonstrate raw screenshot perception or OCR-free operation on arbitrary screens.