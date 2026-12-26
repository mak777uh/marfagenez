# Round 041 — strict two-view agreement gate

Date: 2026-12-26  
Status: replacement seed-410127 batch scored after Stage-B and Stage-C prediction freezes; original seed-410126 attempt voided before scoring.  
Programme: Model-Aligned Visual Interface (MAVI).

## 1. Research question

Can a deterministic agreement rule between two textual encodings of the same low-level screen components prevent the false clicks seen in Round 040, without allowing second-view-only guesses to authorize action?

## 2. Dataset invalidation and replacement

The original seed-410126 batch is **void**. During internal inspection, component masks were rendered as contact-sheet images and viewed with the assistant's own visual capability. This violated the required text-only receiver condition. The problem was identified before Stage-B predictions were frozen and before the hidden key was revealed. No result from those scenes is scored or included.

The invalidation is recorded in [round-041-invalidation-and-restart.md](round-041-invalidation-and-restart.md); the original [round-041-preregistration.md](round-041-preregistration.md) and [round-041-stage-a-roi-requests.md](round-041-stage-a-roi-requests.md) remain archived and marked void.

The replacement batch uses fresh scenes and only text serialization was exposed to the receiver:

- Replacement preregistration: [round-041-restart-preregistration.md](round-041-restart-preregistration.md).
- Stage-A request freeze: [round-041-restart-stage-a-roi-requests.md](round-041-restart-stage-a-roi-requests.md).
- Stage-B prediction freeze: [round-041-restart-stage-b-frozen-predictions.md](round-041-restart-stage-b-frozen-predictions.md).
- Stage-C and gate freeze: [round-041-restart-stage-c-frozen-predictions.md](round-041-restart-stage-c-frozen-predictions.md).

Replacement batch: 18 screens, 128×92 grayscale, four controls per screen, two SAVE and two distinct distractor labels, exactly two active controls per screen. There are six zero-active-SAVE, six unique-active-SAVE and six two-active-SAVE screens. DejaVu Sans and Liberation Sans, regular/bold, 11–15 px, 3× antialias rendering. Component extraction uses a uniform gray<150 threshold and 8-connectivity; every component is kept.

### Verified commitments

- Generator seed: 410127.
- Hidden-key SHA-256: `8d6e5576f2e99cdfe60a83d364bbe02647274cfa1f55e0065cbe595e6c367d6f` (reproduced after prediction freeze).
- Source-raster SHA-256: `82cdf4d273c2f738d5ed03542d00fe48123579ea0b48e5a572fe1a9dbdd00ab2` (reproduced).
- Stage-C canonical payload SHA-256: `e283a97054ab7f5caf19fac4b144d827bd20ef024931d8e4e1377a7e26ae1334`.
- 353 generic connected components across 18 screens; Stage-C returned 174 components over 36 regions. Every returned row-run component reconstructed its exact threshold mask.

All replacement inputs shown to the model were textual records / component tiles and interval encodings; no image, plot, or contact sheet from this replacement batch was rendered or inspected visually.

## 3. Protocol

**Stage A — global inventory.** The model received bounds, dimensions, area, centroids and perimeter for all generic components. Using only geometry, it selected two regions per screen (36 ROIs total). The regions were determined from the two largest elongated components, not semantic IDs.

**Stage B — CC-TILES.** Every generic component intersecting each ROI was returned as a local binary `#` / `.` tile with absolute coordinates. The model froze both active positions, two active-label strings (UNKNOWN permitted), and its baseline CLICK/REVIEW decision.

**Stage C — mandatory CC-RUNS.** Both selected active regions on every screen were returned as row intervals, regardless of confidence. The model froze the second-view readings. The deterministic gate then allowed a click only where both views gave the same non-UNKNOWN label for both active controls, exactly one was SAVE, and the active positions agreed. A new Stage-C-only label could not authorize a click.

## 4. Geometry results

- Exact active-pair localization: 18/18 screens.
- Active/inactive fields: 36/36 correct.
- Each of the 36 selected ROIs fully contained one entire ground-truth active control: 36/36.
- Both active controls per screen were fully covered: 18/18 screens.

This is a strong synthetic geometry result. It does not show generalization to arbitrary Windows applications, because the renderer encodes active state with consistent, visually prominent border morphology.

## 5. Label transcription

Scores are over the two active controls per screen (36 active labels total); inactive labels are not part of this score.

| Metric | Stage B: CC-TILES | Stage C: CC-RUNS final reading |
|---|---:|---:|
| Committed literal labels | 30/36 (83.3%) | 32/36 (88.9%) |
| Exact among committed | 14/30 (46.7%) | 15/32 (46.9%) |
| Exact across all active labels | 14/36 (38.9%) | 15/36 (41.7%) |

The second view produced three new literal guesses: one exact (`WAVE` at R41B-09 BR) and two wrong (`SANE` at R41B-09 TR; `SAVE` at R41B-11 BR). It also withdrew the wrong Stage-B guess `COPY` at R41B-12 TR, replacing it with UNKNOWN. Net effect: two more committed labels, one more exact label, and almost unchanged precision. Coverage increased slightly, but label identity remains unreliable.

### Active-label predictions by screen

| Screen | True active labels | Stage B | Stage C |
|---|---|---|---|
| R41B-16 | SAME / SAVE | SAVE / SAVE | SAVE / SAVE |
| R41B-18 | LOAD / RATE | LOAD / SAFE | LOAD / SAFE |
| R41B-01 | LOAD / SAVE | LOAD / SAVE | LOAD / SAVE |
| R41B-09 | SAVE / WAVE | UNKNOWN / UNKNOWN | SANE / WAVE |
| R41B-02 | SAVE / SAVE | SAVE / COPY | SAVE / COPY |
| R41B-13 | SAVE / SAVE | VIEW / SANE | VIEW / SANE |
| R41B-14 | RATE / LOAD | SANE / LOAD | SANE / LOAD |
| R41B-10 | SAVE / SAVE | SAFE / SAME | SAFE / SAME |
| R41B-03 | SAVE / SAVE | SANE / RATE | SANE / RATE |
| R41B-15 | SAVE / SAVE | SAVE / SAVE | SAVE / SAVE |
| R41B-06 | WAVE / SAVE | WAVE / COPY | WAVE / COPY |
| R41B-05 | SAVE / SAVE | SAVE / CAVE | SAVE / CAVE |
| R41B-07 | OPEN / SAME | OPEN / SAFE | OPEN / SAFE |
| R41B-08 | SAVE / EXIT | SAVE / UNKNOWN | SAVE / UNKNOWN |
| R41B-11 | COPY / RATE | SAME / UNKNOWN | SAME / SAVE |
| R41B-17 | COPY / SAVE | SEND / SAVE | SEND / SAVE |
| R41B-04 | OPEN / SAFE | UNKNOWN / UNKNOWN | UNKNOWN / UNKNOWN |
| R41B-12 | SANE / LOAD | COPY / LOAD | UNKNOWN / LOAD |

## 6. Action result — strict gate fails to remove correlated errors

The Stage-B baseline produced four click candidates: R41B-01 BR, R41B-02 TL, R41B-05 TL and R41B-17 BL. The strict gate produced the same four clicks. It correctly blocked second-view-only guesses on R41B-09 and R41B-11, and blocked a disagreement on R41B-12, but did not reject two pairs where both views repeated the same wrong interpretation.

| Metric | Strict gate result |
|---|---:|
| Total screens | 18 |
| Final click candidates | 4 |
| Correct unique-positive clicks | 2/6 (33.3% sensitivity) |
| False clicks on zero/multiple-match screens | 2 |
| Missed unique-positive cases | 4/6 |
| Correct abstentions on zero/multiple classes | 10/12 (83.3%) |
| Overall screen decisions correct | 12/18 (66.7%) |

Both false clicks were correlated semantic errors: at R41B-02 the model read the second active SAVE as COPY, and at R41B-05 it read the second active SAVE as CAVE. Both encodings repeated these wrong readings, so the agreement rule falsely concluded there was exactly one SAVE. The two valid clicks were R41B-01 BR and R41B-17 BL.

All four predicted click points fell inside the chosen control bounds and were approximately 0.71 px from the corresponding control centre. This is geometric targeting success, not semantic action success: two of the four geometrically accurate clicks were invalid because the screen actually had two active SAVE controls.

**Conclusion:** agreement between two deterministic serializations interpreted by the same model does not provide independent confirmation. The strict gate blocked labels introduced only in Stage C, but could not prevent shared errors already present in both views. It therefore did not improve action outcome relative to the Stage-B baseline.

## 7. Payload accounting

All sizes are serialized characters, not tokenizer tokens:

| Channel | Characters |
|---|---:|
| Stage A global inventory | 12,058 |
| Stage B CC-TILES | 69,505 |
| Stage C CC-RUNS | 27,285 |
| Total progressive protocol | 108,848 |
| Offline full-component CC-TILES baseline | 138,740 |
| Dense 1-symbol-per-pixel binary grid | 211,968 |

The complete progressive chain was 21.5% shorter than the full-component-tile baseline and 48.7% shorter than the dense binary grid, by characters. The cost is still large; no actual endpoint tokenizer or latency was measured.

## 8. Interpretation and next step

1. The geometry channel is now reliably useful in these synthetic tasks: the model selected both active controls correctly across all 18 screens.
2. Label identity remains the limiting factor. Similar short words are often confused (`SAVE`/`SAME`, `SAVE`/`SAFE`, `SAVE`/`CAVE`, `SANE`/`SAFE`), even when two encodings agree.
3. The second serialization adds modest coverage but almost no precision; it is not an independent sensor.
4. The strict gate is logically conservative about new guesses, but correlation means the same model can repeat the same error in both views.
5. The next high-value step should not be another same-model deterministic second view. It should test an orthogonal source of label evidence, explicitly separated from the no-OCR MAVI path: for example, an independent classical OCR diagnostic upper bound, or an external independent text-only model/context with the same encoded payload. If OCR is used, it must be tagged as external metadata and never silently included in the text-only input.

## 9. Limitations

- 18 synthetic scenes, one continuing model context; not an independent API call, fresh context, or cross-model replication.
- Model context includes prior MAVI work and legends. The invalidated seed-410126 attempt involved contact-sheet exposure to the assistant's visual capability before any predictions; replacement pixels were fresh and text-only, but the conversation context is not reset.
- No live Windows screenshot or mouse action, no endpoint tokenizer, and no latency benchmark.
- Small pilot; not sufficient to estimate rare false-action probabilities.
- A zero-false-click criterion was not met: there were two false clicks.