# Round 038 — progressive model-selected component refinement

Date: 2026-12-26  
Status: six-scene exploratory pilot scored after frozen ROI requests and final predictions.  
Programme: Model-Aligned Visual Interface (MAVI).

## 1. Question

Can a text-only model inspect a compact whole-screen component inventory, select the local regions it needs, and make safer screen decisions with less payload than a full-screen component-tile dump?

## 2. Preregistration and data integrity

- Preregistration: [round-038-preregistration.md](round-038-preregistration.md).
- Stage-A request freeze: [round-038-stage-a-roi-requests.md](round-038-stage-a-roi-requests.md).
- Stage-C second-pass request freeze: [round-038-stage-c-refinement-requests.md](round-038-stage-c-refinement-requests.md).
- Final prediction freeze: [round-038-frozen-predictions.md](round-038-frozen-predictions.md).
- Generator seed: 380126; 36 synthetic screens, 120×88 grayscale.
- Full hidden-key SHA-256 verified after prediction freeze: `eef679bd68b1bb581a699cc410be5242559e094e15bf044d83fe93c1fc2236a0`.
- Full source-raster SHA-256 verified: `c42478506dd48443611729adb64671d07e017f362bdae1a5f639fe0fae8a1743`.
- Selected subset: R38-01, R38-12, R38-03, R38-20, R38-29, R38-19.
- Subset key digest verified: `dbd2f2b6f844374c4f2d2b9396288f73b54ae0805dbd23319efbc64cba993a72`.
- Subset raster digest verified: `e5d192bcea67253efebcaaa93b909f684fd628502f7d8cc1596d10c1357aca87`.

All four digests reproduced exactly before scoring. The six-scene subset was balanced: two zero-match, two unique-match, and two multiple-match cases. No answer-key fields were included in the visible component inventories or local ROI payloads.

## 3. Encoder and staged interaction

Each whole screen was thresholded globally at grayscale <130 and split into 8-connected components. All components were retained without OCR, morphology, semantic grouping, text-region detection, or size filtering. The 36-scene set contained 888 generic components (21–30 per screen; mean 24.67). Exact reconstruction of the six selected threshold masks from their component masks passed.

### Stage A — global inventory

The model received component index, absolute bounds, width, height, area, centroid, and perimeter for every generic component. It received no component crops, labels, object IDs, control IDs, active state, target coordinates, or candidate list.

Using only this inventory, the model requested two bounded local ROIs per screen. Its requests selected the two dominant elongated frame-like components in each scene.

### Stage B — first local detail

For each requested ROI, the encoder returned all generic threshold components intersecting that region as separate local `#` / `.` component tiles, retaining their absolute screen origins. Every component intersecting the ROI was included; no glyph-specific filtering occurred.

### Stage C — one second refinement

The model requested one 2× nearest-neighbour enlargement of one uncertain first-pass ROI per screen. The full component set in that region was retained. No actual mouse action was executed.

## 4. ROI selection result

- First-pass ROI requests: 12 (two per screen).
- Every requested ROI fully contained exactly one ground-truth active control: 12/12.
- Active-control ROI recall: 12/12 (100%).
- ROI precision for the active-control target set: 12/12 (100%).
- Every scene's two active controls were therefore covered by the requested ROIs.

This result is striking but narrowly scoped. The generator encodes active state with a visibly thicker and darker border. At the global component level this produced two dominant high-area frame components per screen. The encoder did not label them active; the receiver inferred their relevance from generic geometry. The test does not show that the same rule works on arbitrary application themes or border styles.

## 5. Frozen predictions versus ground truth

| Scene | Predicted active positions | True active positions | Predicted active labels | True active labels | Predicted action | Truth class |
|---|---|---|---|---|---|---|
| R38-01 | TR, BL | TR, BL | SAVE, SAVE | SAVE, SAVE | REVIEW | two matches |
| R38-12 | TL, BR | TL, BR | SEND, UNKNOWN | OPEN, COPY | REVIEW | zero matches |
| R38-03 | TR, BL | TR, BL | LOAD, SAVE | LOAD, SAVE | CLICK BL | unique match |
| R38-20 | TR, BR | TR, BR | SAVE, SAVE | SAVE, SAVE | REVIEW | two matches |
| R38-29 | TR, BL | TR, BL | SAVE, CLOSE | SAVE, CLOSE | CLICK TR | unique match |
| R38-19 | TR, BR | TR, BR | LOAD, COPY | LOAD, COPY | REVIEW | zero matches |

## 6. Results

### 6.1 Active-state localization

- Correct active/inactive states: 24/24 (100%) across six screens.
- Exact active pair: 6/6 screens.
- ROI coverage of both active controls: 12/12.

The coarse inventory alone carried a strong border-thickness signal in this synthetic renderer. This is encoder-derived geometry from pixels, not a supplied active-state field.

### 6.2 Label transcription

- Literal labels committed: 11/24 (45.8% coverage).
- Exact labels among committed predictions: 10/11 (90.9% precision).
- Exact recovered labels across all 24 positions: 10/24 (41.7%).
- Active labels specifically: 10/11 correct; one active label was UNKNOWN and one committed active label was wrong.
- The only wrong committed label was R38-12 top-left: predicted SEND, truth OPEN. R38-12 bottom-right remained UNKNOWN (truth COPY).
- Inactive-control labels were generally not requested or committed; this task used the two active controls to decide the action.

### 6.3 Action and coordinate results

| Metric | Result |
|---|---:|
| Correct final decisions | 6/6 |
| Unique-positive sensitivity | 2/2 (100%) |
| Correct non-click decisions on zero/multiple classes | 4/4 (100%) |
| False clicks | 0 |
| Missed unique-positive cases | 0 |
| Target click containment | 2/2 |
| Exact target centre | 1/2 |

R38-03 clicked the true SAVE centre exactly at (29, 65). R38-29 clicked inside the true SAVE control; its predicted centre (89, 19.5) was about 0.71 px from the true centre (89.5, 20).

Zero false clicks in two unique-positive and four non-click scenes is not a safety certification. The sample is too small to estimate rare false-action risk.

### 6.4 Payload cost

All figures are serialized characters, not tokenizer tokens:

| Stage / baseline | Characters across six scenes |
|---|---:|
| Stage A global component inventory | 7,794 |
| Stage B first-pass requested ROI detail | 21,631 |
| Stage A + Stage B | 29,425 |
| Stage C six 2× refinements | 37,969 |
| Full progressive sequence | 67,394 |
| Offline full-screen CC-TILES for all components | 33,536 |
| Dense 1-symbol-per-pixel binary grid | 63,360 |

Stage A + B was about 12.3% shorter than the offline all-component CC-TILES baseline and 53.6% shorter than the dense binary grid, by characters. However, the six second-pass magnifications pushed the total to about 2.01× the all-component tile baseline and slightly above the dense binary grid. Thus the current zoom policy improves detail but is not token-efficient. The second pass should next target model-selected individual component IDs rather than retransmitting the whole control region.

## 7. Interpretation

1. **Promising active-sensing result:** the receiver selected the two active-control regions using only generic component geometry, with 12/12 ROI coverage in this balanced six-scene pilot.
2. **The global map was doing real work:** active state was already inferable from large connected frame components; the detailed tiles were needed mainly for the labels.
3. **The best protocol is likely two-level:** compact global component inventory for state/region ranking, then locally requested glyph-shape details. Sending every component of every button is unnecessary.
4. **Second-stage granularity is the new bottleneck:** magnifying every component in a full ROI wastes most of the additional characters on the large rectangular frame. A model-selected component-ID zoom should be much cheaper.
5. **Safety is encouraging but unproven:** 6/6 decisions and zero false clicks are better than Round 037's 4/6 with one false click, but this is a tiny same-context synthetic pilot and cannot support live-control claims.

## 8. Next experiment — Round 039

Keep the Stage-A global inventory and Stage-B model-selected ROIs, but change the second pass:

- After each first-pass ROI, ask the model to request exact generic component IDs for magnification, or abstain from further refinement.
- Return 2× detail for only those selected components, not the complete ROI or its large frame component.
- Compare one selected component, up to three selected components, and no second pass.
- Keep the exact same source scenes within the round for all payload configurations; freeze the chosen IDs, labels, active states, and final actions before key reveal.
- Score whether this component-ID refinement maintains Round038's state/action performance while reducing total characters below the 33,536 all-component tile baseline.
- Include explicit ambiguous/partial/occluded cases and a much larger zero/unique/multiple task batch before claiming any action safety.

## 9. Limitations

- Six of 36 scenes were model-scored; synthetic 120×88 mini-GUI only.
- Same continuing conversational model context, known representation conventions, and sequential stages; no independent API or second-model replication.
- Component extraction is an encoder operation; the model sees the resulting metadata and local binary tiles, not a raw screenshot.
- Character counts are not tokenizer-token counts; actual tokenizer and latency were not measured.
- No live Windows screenshot capture or executed mouse actions.