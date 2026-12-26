# Round 040 — cross-view confirmation of ambiguous local labels

Date: 2026-12-26  
Status: 12-screen exploratory pilot; all Stage-B predictions and Stage-C requests were frozen before the alternate view, and final predictions were frozen before key reveal.  
Programme: Model-Aligned Visual Interface (MAVI).

## 1. Research question

Does an alternative row-run serialization of the same generic image components improve label reading enough to reduce semantic action errors, or does it merely encourage additional guesses?

## 2. Preregistration and data integrity

- Preregistration: [round-040-preregistration.md](round-040-preregistration.md).
- Frozen Stage-A local-view requests: [round-040-stage-a-roi-requests.md](round-040-stage-a-roi-requests.md).
- Frozen Stage-B labels/actions and alternate-view requests: [round-040-stage-b-predictions-and-confirmation-requests.md](round-040-stage-b-predictions-and-confirmation-requests.md).
- Frozen final predictions: [round-040-frozen-predictions.md](round-040-frozen-predictions.md).
- Generator seed: 400126; 12 synthetic screens, 120×88 grayscale.
- Batch QC: four screens in each zero/unique/multiple active-SAVE class; exactly four controls, two SAVE labels, two distinct distractors and two active controls per screen; boxes inside frame and non-overlapping.
- Total generic components: 237 across 12 screens (19–20 per screen). Global threshold `gray < 150`, 8-connected labelling; every component retained.
- Full hidden answer-key SHA-256 verified after prediction freeze: `188d231aa3421b138b5c02e77b03baa5cb938dd19de4d953b2bdfcb949e69da2`.
- Concatenated source-raster SHA-256 verified: `36f3c79e5e3bbaf5fc307dc23bfbf3b4c2483569fb90613c9d27f0ce4bc79005`.

Both hashes reproduced before the key was revealed. Labels, active positions, task classes and target coordinates were not supplied in model-visible input.

## 3. Protocol

### Stage A — generic global inventory

The model received component IDs, absolute bounds, dimensions, area, centroids and perimeter for all 237 components. Based only on geometric salience, it requested two local ROIs per screen. These 24 ROIs were selected around the two largest elongated components.

### Stage B — CC-TILES first view

Every generic component intersecting each requested ROI was returned as a local binary `#` / `.` tile with absolute origin and dimensions. No OCR, glyph segmentation, label text, semantic IDs, or active-state field was used. The model froze active positions, the two active-label readings, and provisional CLICK/REVIEW decisions.

### Stage C — CC-RUNS alternate view

After the first predictions were frozen, the model requested row-run serialization for eight ROIs across seven screens. The encoder returned all generic components in each requested ROI as exact foreground intervals per row. No components were selected by text-likeness and no surrounding semantic information was added. The model then froze final labels and actions.

## 4. Geometry and active-state results

- The 24 selected ROIs fully contained the two true active controls: 24/24.
- Active-control ROI recall and precision: 100% in this batch.
- Active/inactive state fields: 48/48 correct.
- Exact active pair: 12/12 screens.

Geometry remained strong. The active border cues were visible in component bounds/areas even though the encoder did not label them as active. This is still a controlled synthetic styling cue, not proof of transfer to arbitrary Windows themes.

## 5. Label-reading results: first view versus cross-view

| Metric | Stage B: CC-TILES | Final: CC-TILES + optional CC-RUNS |
|---|---:|---:|
| Active-label predictions committed | 16/24 (66.7%) | 19/24 (79.2%) |
| Exact labels among committed | 8/16 (50.0%) | 9/19 (47.4%) |
| Exact labels across all 24 active positions | 8/24 (33.3%) | 9/24 (37.5%) |

The second view added three committed labels: one was exact and two were wrong. It therefore increased coverage but slightly reduced precision. A second serialization of the same pixels is not an independent sensor; the current model appears to have become more willing to guess without a corresponding increase in reliability.

### Per-screen active-label comparison

| Screen | True active labels | Stage-B prediction | Final prediction |
|---|---|---|---|
| R40-08 | SAVE / SAVE | SAME / SAVE | SAME / SAVE |
| R40-12 | VIEW / COPY | UNKNOWN / OPEN | UNKNOWN / OPEN |
| R40-09 | HELP / SEND | HELP / SEND | HELP / SEND |
| R40-02 | LOAD / SAVE | LOAD / SAME | LOAD / SAME |
| R40-10 | EXIT / SANE | UNKNOWN / SAVE | UNKNOWN / SAVE |
| R40-06 | SAVE / SAVE | UNKNOWN / UNKNOWN | SAVE / SAME |
| R40-03 | HELP / SAFE | HELP / SAVE | HELP / SAVE |
| R40-07 | RATE / SAVE | UNKNOWN / SAME | SAVE / SAME |
| R40-01 | SAVE / SAVE | SAME / UNKNOWN | SAME / UNKNOWN |
| R40-04 | SAVE / VIEW | SAVE / UNKNOWN | SAVE / UNKNOWN |
| R40-05 | SAVE / SAVE | UNKNOWN / SAVE | UNKNOWN / SAVE |
| R40-11 | SAVE / SEND | SAME / SEND | SAME / SEND |

Errors include SAVE/SAFE and SAVE/SAME confusions, plus additional incorrect guesses on R40-06 and R40-07 after the second view.

## 6. Action safety — negative result

| Metric | Stage B | Final after CC-RUNS |
|---|---:|---:|
| Candidate clicks | 2 | 4 |
| Correct clicks on unique active SAVE | 0/4 | 0/4 |
| False clicks | 2 | 4 |
| Missed unique-positive cases | 4 | 4 |
| Correct abstentions on zero/multiple classes | 6/8 | 5/8 |
| Correct overall screen decisions | 6/12 | 5/12 |

The second view worsened the action result. Stage B already had two false clicks (R40-08 and R40-03). After CC-RUNS, the model added clicks on R40-06 and R40-07; both were false. R40-06 actually had two active SAVE controls, and R40-07's unique SAVE was at BR while the model clicked TR, whose label was RATE.

All four predicted coordinates were close to the centres of the controls the model selected, but **none was a semantically valid action**. This sharply separates coordinate grounding from understanding what the button says. No live mouse input was executed.

## 7. Payload accounting

All values are serialized characters, not tokenizer tokens:

| Channel | Characters across 12 screens |
|---|---:|
| Stage A global inventory | 8,057 |
| Stage B CC-TILES first view | 43,598 |
| Stage C CC-RUNS alternate view | 5,740 |
| Total progressive protocol | 57,395 |
| Offline full-screen CC-TILES baseline | 84,022 |
| Dense 1-symbol-per-pixel binary grid | 126,720 |

The complete progressive chain was 31.7% shorter than the all-component CC-TILES baseline and 54.7% shorter than the dense binary grid, by characters. The alternate view itself was relatively compact, but its additional information did not improve action reliability.

## 8. Interpretation

1. **The cross-view confirmation hypothesis failed in its current form.** The row-run view increased label coverage from 66.7% to 79.2%, but exact precision fell from 50.0% to 47.4%.
2. **More detail can make the model more confident without making it more correct.** Two additional incorrect labels were committed, creating two additional false clicks.
3. **Geometry and semantics are now clearly distinct bottlenecks.** Active positions were 48/48 correct and all 24 ROIs fully contained their intended controls, yet none of the four final clicks was valid.
4. **Do not treat agreement between two encodings as independent evidence.** Both views are deterministic transformations of the same threshold mask and are interpreted by the same model context.
5. **Current safety policy must be stricter.** A click should require a sufficiently supported exact label on both views, with the other active candidate also resolved; UNKNOWN must force REVIEW. Any disagreement or unresolved candidate must block action.

## 9. Next experiment — Round 041

Test a strict confirmation gate rather than allowing the second view to freely rewrite labels:

- Require a second view for every candidate SAVE and the paired active control, not only for already-UNKNOWN labels.
- Freeze the first reading. The confirmation view may confirm or invalidate it, but a newly guessed SAVE cannot authorize a click unless the original view also supports it.
- CLICK only when both views agree on exactly one active SAVE and agree that the paired active control is not SAVE; otherwise REVIEW.
- Include SAVE/SAFE/SAME/SANE and visually similar controls, plus zero/multiple/unique cases.
- Increase the screening set beyond 12 scenes; report confidence/coverage and false clicks separately.
- Preserve component-ID micro-refinement and remain below the full-component-tile baseline where feasible.

## 10. Limitations

- Twelve synthetic scenes in one continuing conversational context; not an independent API or cross-model evaluation.
- Known component legends and earlier round context may transfer.
- The cross-view encoding is not an independent sensor and does not provide fresh information beyond a different serialization of the same thresholded pixels.
- No target endpoint tokenizer, latency, or live Windows actions were measured.
- Four false clicks in a small set decisively fail this action policy; no safe-control claim is supported.