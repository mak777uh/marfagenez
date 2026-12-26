# MAVI continuation plan: impact-first experiments after Round 040

Date: 2026-12-26  
Status: Round 040 showed that a second serialization can increase label coverage while reducing precision and increasing false clicks; next experiment is Round 041 strict two-view agreement gating.  
Programme: Model-Aligned Visual Interface (MAVI) / Visual Screen Language.

## 0. North-star objective

Build a low-cost visual input interface for an ordinary text-only language model that cannot accept image inputs through its API. The encoder may inspect pixels and perform deterministic image processing, but the model must receive a representation it can actually reason over as text. The core research question is not whether the representation resembles an image to a human. It is whether it preserves enough evidence for the model to identify, localize, distinguish, and safely act on screen content.

Optimize:

maximize expected task success

subject to:
- actual tokenizer-token budget;
- end-to-end latency and update rate;
- memory and encoder cost;
- coordinate accuracy;
- uncertainty and abstention quality;
- safe recovery after lost or stale updates.

Pixel PSNR, file size, and character count are diagnostic metrics, not the final objective.

## 1. Current evidence-based position

### Strongest current building blocks

1. **Compact spatial geometry.** Merged rectangles and row spans can expose simple synthetic screen geometry to the model. Round 026 reached 16/16 exact target centres across eight spatial relations from low-level raster records, without object IDs or supplied bounding boxes.
2. **Progressive inspection.** A coarse map followed by model-selected local detail can reduce payload while preserving decisions in controlled tasks. Rounds 016–018 support this direction.
3. **Separate pointer telemetry.** Cursor coordinates and button state are more reliable as a dedicated event/track channel than as tiny glyphs embedded in a downsampled global map. Round 017 decoded the supplied pointer stream 8/8.
4. **Temporal deltas.** A base state plus sparse changes and pointer events is promising for screen updates. Round 017 reconstructed its eight controlled transitions exactly and reduced the second-frame delta payload by about 83.9% versus a full frame description.
5. **Explicit uncertainty and absence.** Corrected tests show that the interface must preserve partial, occluded, absent, ambiguous, and unknown states instead of forcing a click.

### Current bottleneck

Small antialiased natural-font text inside a unified raster is not reliably readable by the current model in the tested textual encodings. Rounds 034 and 035 had zero confident label transcriptions and zero positive sensitivity, despite successful coarse geometry/state localization. Round 036 then screened local contrast, gradients, edges, and Braille4 on six matched scenes: all four arms yielded UNKNOWN labels and REVIEW decisions (0/8 unique-positive sensitivity; 0 false clicks). This was a small same-context pilot, not the preregistered full 36-screen comparison; LUMA16 and VR1 were not model-scored. Braille4 reduced character count but did not improve reading.

Therefore, the highest-value next question is:

**Can a strict two-view agreement gate prevent false actions, given that an optional second encoding can make the same model more confident without making it more accurate?**

### Current leading architecture hypothesis

MAVI should probably be a progressive multi-channel protocol rather than one monolithic image dump:

- **Global scene channel:** compact geometry and coarse regions, likely VR1/region records or a hierarchical variant.
- **Pointer channel:** exact cursor position, movement, button state, and optionally hover/drag/scroll events.
- **Temporal channel:** sparse state changes relative to a versioned base frame.
- **Active-detail channel:** local information requested by the model, with the original screen coordinates and scale retained.
- **Local visual-statistics channel:** the best validated contrast/gradient/contour/raster representation, still to be discovered.
- **Recovery channel:** frame IDs, base-version IDs, integrity checks, keyframes, and local resynchronization.
- **Uncertainty channel:** visible / partial / occluded / absent / ambiguous / stale / unknown, with confidence attached to the relevant field.

This is a working hypothesis. Do not freeze the final protocol before the next ablations.

## 2. Priority queue

### P0 — Make the next results genuinely comparable

Before interpreting the next feature experiment, enforce the following benchmark rules:

- Encode the **same exact source scenes** in every arm. Never compare two codecs on separately generated scenes.
- Use fresh scene seeds and a balanced hidden answer key.
- Commit a SHA-256 digest of the hidden key before any model prediction; freeze the complete prediction set before revealing it.
- Keep the target and decoy geometry, fonts, antialiasing, labels, and task rule identical across encoding arms.
- Do not leak target coordinates, object IDs, text-row positions, semantic masks, OCR output, label strings, or hidden mode through auxiliary records.
- Ask for literal transcription of every control label before asking for the action. Score reading separately from safe action selection.
- Keep the number of active controls constant across classes so the model cannot infer the answer from a count shortcut.
- Randomize scene order and encoding-arm order.
- Use one fresh isolated model context per encoding arm where possible. If only one continuing conversational context is available, mark the result as a self-test with cross-arm contamination risk; do not call it independent replication.
- Record model name/version/configuration and exact prompt. When the target endpoint is available, record the endpoint tokenizer, actual token count, latency, and cost. Until then, report characters only and label them as such.
- Keep all generator QC checks and hidden keys outside the model-visible payload.

These are not optional reporting niceties. The earlier leakage and renderer defects show that a visually impressive score can be invalidated by a single side channel.

### P1 — Round 036: matched local-contrast / gradient / edge ablation

**Question:** Which low-level image statistic best exposes antialiased text and fine boundaries to a text-only receiver?

Generate one hidden batch of 36 synthetic mini-screens. Reuse each exact raster in every encoding arm. Balance the answer key:
- 12 scenes with zero active SAVE labels;
- 12 scenes with exactly one active SAVE label;
- 12 scenes with multiple active SAVE labels.

Every screen must contain the same fixed number of controls and exactly two active controls. Use two SAVE labels and two distinct distractor labels per screen, with labels and active states independently randomized. Vary layout, font family, size, spacing, antialiasing, and background/control contrast. Avoid any feature that lets the decision mode be inferred without reading the labels.

Compare six whole-image arms:

1. **Absolute luminance baseline:** 16-level grayscale row map / HEX16.
2. **Local contrast residual:** luminance minus a local background estimate, quantized as a signed low-level field. Apply it to every pixel; do not detect or isolate text.
3. **Gradient representation:** low-level gradient magnitude plus quantized direction (for example, a small fixed number of orientation bins). Apply uniformly to the entire image.
4. **Multi-threshold edge representation:** two or more fixed global thresholds or bitplanes that preserve edge topology. Do not construct semantic text regions.
5. **Braille4:** retain the Round 035 compact baseline to check whether packing itself changes interpretability.
6. **VR1 / merged-region geometry baseline:** retain the best-known compact geometry family as a control, while recognizing that it may discard small glyph detail.

The symbol legend may be explicit, but it must describe only the encoding, not identify text pixels, words, controls, or target regions. No OCR, character boxes, text mask, scene graph, semantic segmentation, or supplied ROI crops.

For every scene, freeze:
- exact transcription of all control labels, including UNKNOWN when unreadable;
- inferred active/inactive state for each control;
- count of active SAVE labels;
- CLICK or REVIEW;
- target coordinate and uncertainty, or a reason for abstention.

Score separately:
- exact whole-label transcription and per-character edit accuracy;
- active-state accuracy;
- positive sensitivity on the unique-match class;
- specificity on zero/multiple classes;
- false-click count and rate;
- exact target centre and click containment;
- representation characters and, when available, tokenizer tokens;
- latency, encoder compute, and prompt overhead.

**Paired comparison rule:** all six arms must use the exact same 36 rendered screens. Each arm's model predictions should be isolated from the other arms if technically possible. A decoder's ability to reconstruct the quantized raster is not a model-reading score.

**Decision gate:** retain an encoding family only if it improves literal label reading and positive-case sensitivity over the absolute-luminance baseline without increasing false clicks. A small pilot is a screening test, not safety certification. Any candidate that advances to action testing must undergo a larger confirmation set with many more non-clickable cases. Do not claim safe automation from zero false clicks in a small batch.

**Expected information gain:** this experiment directly attacks the only major capability gap that remains after the geometry and temporal pilots. It should tell us whether the failure is caused by absolute intensity coding, the character alphabet, loss of local contrast, or the absence of a topology-friendly edge representation.

## 1A. Round 036 outcome (screening pilot, 2026-12-26)

- Report: [round-036-local-contrast-gradient-edge-screening-pilot.md](round-036-local-contrast-gradient-edge-screening-pilot.md).
- Preregistration: [round-036-preregistration.md](round-036-preregistration.md).
- Frozen predictions: [round-036-frozen-predictions.md](round-036-frozen-predictions.md).
- Six of 36 scenes were model-scored, across four of six arms (CONTRAST5, GRADIENT8, EDGE2, BRAILLE4). No arm produced a confident literal transcription: 0/96 label predictions, zero active-state coverage, 0/8 unique-positive sensitivity, and 16/16 correct abstentions only because the model always returned REVIEW. No false clicks occurred.
- The complete preregistered 36-scene comparison remains incomplete. LUMA16 and VR1 were not model-scored. The pilot cannot rank all six encodings or establish that the edge family universally fails.
- QC found four clipped right-edge boxes in unscored S20 and S35; all six scored scenes passed the geometry checks. Preserve the defect in the record and correct the generator before future batches.
- Interpretation: move to contour/topology representation rather than further raw pixel-grid alphabet variants. Keep OCR, if used, as a separately tagged external diagnostic after model predictions are frozen.

### P2 — Round 037: topology and contour coding (screened; partial success, no arm-level winner)

Round 036 did not produce confident label readings in any of the four exposed pixel-grid arms. Do not spend more rounds permuting intensity alphabets. Test generic, non-semantic shape topology over the entire image. Keep the 36-screen Round 036 batch and two untested arms labelled as reserved / incomplete; do not silently count them as a negative result.

Test how best to serialize low-level connected shapes:

- row runs of edge pixels;
- vertically merged edge rectangles;
- connected-component boundaries;
- chain codes / Freeman-style contour directions;
- polygonal approximations with exact source-coordinate bounds;
- multiscale contour records;
- a hybrid where large flat regions use compact rectangles and irregular boundaries use local runs or contours.

Do not turn components into semantic objects or attach text labels. The purpose is to make strokes, icon outlines, and small control boundaries explicit without doing OCR.

Run matched comparisons on the same scenes. Measure both glyph transcription and geometric localization. A contour format that helps words but destroys button geometry is not a system-level win.

If Round 036 shows no improvement over absolute luminance, do not spend many rounds merely permuting character alphabets. Move directly to topology/shape-based representations and a clearly separated classical-OCR diagnostic baseline.

### Round 037 outcome (component-shape screening pilot, 2026-12-26)

- Report: [round-037-connected-components-and-local-shape-tiles.md](round-037-connected-components-and-local-shape-tiles.md).
- Preregistration: [round-037-preregistration.md](round-037-preregistration.md).
- Frozen predictions: [round-037-frozen-predictions.md](round-037-frozen-predictions.md).
- Generic 8-connected components from a whole-screen threshold mask produced 137 components across six scenes. CC-RUNS/CC-TILES exact mask reconstruction and CC-CHAIN8 contour reconstruction passed.
- Composite same-context result after sequential exposure to four arms: 10/14 committed labels exact (14/24 coverage), active-state 22/24, 4/6 decisions correct, one false click, one missed positive. One true-positive click was contained in its target with ~0.71 px centre error.
- Because no per-arm predictions were frozen, this result cannot be attributed specifically to CC-TILES or used to rank CC-BASIC / CC-RUNS / CC-CHAIN8 / CC-TILES.
- Decision: keep component tiles as the leading local-detail candidate, but do not use full-screen CC-TILES as the protocol; next test model-selected progressive refinement, equal character budget, and stronger false-action controls.

### Round 038 outcome (progressive component refinement, 2026-12-26)

- Report: [round-038-progressive-component-refinement.md](round-038-progressive-component-refinement.md).
- Preregistration: [round-038-preregistration.md](round-038-preregistration.md).
- Frozen Stage-A ROIs: [round-038-stage-a-roi-requests.md](round-038-stage-a-roi-requests.md).
- Frozen second-pass ROIs: [round-038-stage-c-refinement-requests.md](round-038-stage-c-refinement-requests.md).
- Frozen decisions: [round-038-frozen-predictions.md](round-038-frozen-predictions.md).
- Six-scene pilot: 12/12 requested ROIs fully covered one active control; active-state fields 24/24; 10/11 committed active labels exact; 6/6 decisions; 2/2 positive clicks contained, one exact centre, zero false clicks.
- Stage-A inventory + first-pass ROIs: 29,425 characters versus 33,536 for offline full CC-TILES. Adding one 2× refinement per screen increased the total to 67,394 characters (2.01× the all-tile baseline).
- Interpretation: sparse ROI selection is promising; the second pass must select individual generic component IDs, not magnify whole control regions.

### P3 — Round 039: model-selected component-ID micro-refinement (completed)

Use the Round 038 global component inventory and first-pass model-selected ROIs, but ask the model to request exact generic component IDs for magnification. This should preserve the useful active-border and glyph cues without resending large frame components. Round 037's false click makes abstention and independent confirmation central acceptance metrics.

For each hidden screen:
1. Present a compact global geometry map and separate pointer state.
2. Let the model select an ROI and a scale; do not supply the ROI coordinates.
3. Reveal the requested local patch in the selected representation.
4. Permit one additional request when evidence is insufficient.
5. Freeze the final label transcription, action decision, coordinate, and uncertainty.

Compare no second pass, one requested component, and up to three requested components per scene. Magnify only the exact component masks the model names; preserve their absolute coordinates and generic IDs. Do not let the encoder rank/filter text-like components. Keep total payload under the 33,536-character full-component baseline on the matched six-scene set, if the task result permits. Include negative and ambiguous cases. A crop that makes text readable but omits nearby context may cause the wrong action; measure both.

The Round 034 result shows that blindly enlarging every crop is expensive and did not recover text. The next zoom test must use the best local statistic from Round 036/037 and a model-selected ROI.

### Round 039 outcome (component-ID micro-refinement, 2026-12-26)

- Report: [round-039-progressive-component-id-micro-refinement.md](round-039-progressive-component-id-micro-refinement.md).
- Preregistration: [round-039-preregistration.md](round-039-preregistration.md).
- Frozen Stage-A ROIs: [round-039-stage-a-roi-requests.md](round-039-stage-a-roi-requests.md).
- Frozen Stage-B predictions and zoom IDs: [round-039-stage-b-predictions-and-component-requests.md](round-039-stage-b-predictions-and-component-requests.md).
- Frozen final predictions: [round-039-frozen-predictions.md](round-039-frozen-predictions.md).
- Six-scene result: 12/12 ROIs covered one active control; active-state fields 24/24; active-label predictions 8/9 exact (75% coverage); final decisions 5/6, with zero false clicks and one missed unique positive. The model withdrew a Stage-B click after zoom failed to establish uniqueness.
- Component-ID zoom: 7,934 characters versus 37,969 for Round 038 full-ROI zoom (79.1% lower); total Stage A+B+C = 37,201, 8.4% below all-component CC-TILES at 40,622 characters.
- Interpretation: component-ID micro-refinement solves the retransmission-cost problem in this pilot; label ambiguity and conservative abstention remain the next bottleneck.

### Round 040 outcome (cross-view label confirmation, 2026-12-26)

- Report: [round-040-cross-view-label-confirmation.md](round-040-cross-view-label-confirmation.md).
- Preregistration: [round-040-preregistration.md](round-040-preregistration.md).
- Frozen Stage-A ROIs: [round-040-stage-a-roi-requests.md](round-040-stage-a-roi-requests.md).
- Frozen Stage-B labels and confirmation requests: [round-040-stage-b-predictions-and-confirmation-requests.md](round-040-stage-b-predictions-and-confirmation-requests.md).
- Frozen final predictions: [round-040-frozen-predictions.md](round-040-frozen-predictions.md).
- Twelve-scene pilot: state 48/48 and ROI containment 24/24. CC-TILES first view: 8/16 exact committed active labels, 50.0% precision, 66.7% coverage; 2 false clicks, 0 correct clicks. Optional CC-RUNS increased coverage to 79.2% but precision fell to 47.4%; final actions had 4 false clicks and 0 correct clicks.
- The alternate view added three predictions: one exact and two wrong. It therefore increased guesses rather than reliable recognition. Do not treat agreement of two deterministic encodings interpreted by the same model as independent evidence.
- Decision: require both views to agree on exactly one active SAVE, and require the paired active label to be read and not be SAVE. New guesses present only in the second view must not authorize action.

### P4 — Round 041: strict two-view agreement gate (next)

After a candidate label is inferred from CC-TILES, return a second, differently encoded view of the same pixels (for example row-run intervals or a contour chain). Compare single-view and two-view predictions on identical scenes. Freeze the first reading before the confirmation view and the final decision before key reveal. The goal is to catch mistakes like R39-23 (SAVE predicted for CLOSE) without turning every uncertain case into an automatic click.

- component-ID progressive channel only;
- component-ID plus an independent row-run confirmation view;
- component-ID plus a contour confirmation view;
- confirmation only on low-confidence labels;
- confirmation on every candidate click;
- abstention-only baseline.

Keep the overall payload budget equal. Measure whether the second view corrects or worsens the first reading, and whether it changes false clicks or missed positives. The endpoint tokenizer is still unavailable, so use characters and clearly label the limitation. The goal is expected task success per token/latency unit, not the smallest possible message.

The model must be allowed to request more information or abstain. A system that uses fewer tokens but confidently clicks a wrong or occluded control is worse than a larger, cautious one.

### P5 — Round 042: hybrid MAVI system comparison

Extend the successful base-plus-delta pilot beyond a single deterministic colour transition.

Add:
- scroll and window movement;
- hover highlights and tooltips;
- blinking caret and text edits;
- menus and popups that appear after a delay;
- animation and transient notifications;
- drag trajectories and held buttons;
- dropped, reordered, duplicated, and stale updates;
- a deliberately incorrect base-frame ID;
- a missed delta followed by a keyframe request.

Measure whether the model detects synchronization uncertainty and requests recovery rather than applying a delta to the wrong state. Compare pixel deltas, region deltas, and object-state records as separate candidate channels. Object-state records must be labelled as encoder-extracted metadata, not visual perception by the language model.

### P6 — Round 043: temporal realism and protocol recovery

Repeat only the strongest surviving representations on:
- fresh independent contexts;
- a second text-only model family, if available;
- a fixed model snapshot/version and configuration.

Do not mix results across different model versions. Record per-model differences. A method that works only after the current conversation has taught the model its legend is not a general visual language.

Where an actual text-only API is unavailable, keep the current conversational self-tests as exploratory evidence and explicitly mark the cross-model question unresolved.

### P7 — Round 044: independent model and context transfer

Repeat only the strongest configuration in fresh contexts and with a second text-only model or endpoint, if available. Keep model version and endpoint tokenizer fixed and report per-model variation.

Only after a synthetic representation passes the previous gates, move to a small controlled Windows benchmark:

- capture real screens locally at known dimensions;
- include multiple application frameworks, browser pages, file dialogs, settings panels, overlapping windows, menus, tooltips, small text, scaling changes, and dark/light themes;
- preserve an independently generated ground truth for UI element bounds and task outcomes;
- compare the encoder's output with the original screenshot, not only its own internal records;
- use user-permission-only capture and explicit action authorization;
- start in read-only/replay mode, then use a disposable test application for actual mouse actions;
- verify every action by observing the resulting screen state.

The first live test should be a controlled benchmark, not unattended computer control.

## 3. Research lanes and what not to over-invest in

### Lane A — direct low-level screen-to-text encoding

This is the core MAVI research lane. Continue with contrast, gradients, edges, runs, contours, hierarchical spatial coding, active ROI, and temporal deltas.

### Lane B — conventional image/video compression before MAVI

Keep PNG/WebP/AVIF/AV1 as capture/storage/transport options. Decode them with a normal decoder and then convert the reconstructed pixels into a validated MAVI representation. Compare codecs by downstream task success after decoding, not by whether the language model can read the compressed bytes.

Do not run another broad codec leaderboard without a concrete task-fidelity question. Round 007 already showed that file-size rankings do not imply text-model comprehension.

### Lane C — learned visual embeddings or neural codecs

A learned latent can be compact but is not automatically meaningful to a text-only LLM. Without a trained projection, decoder, or shared token/embedding interface, an arbitrary latent sequence may be even less interpretable than a raster. Keep this as a separate bridge research lane; do not mix it with claims about ordinary text-only decoding.

### Lane D — OCR as a diagnostic comparator, not a hidden input

A classical OCR engine can provide a useful upper-bound or fallback comparator, but any OCR text must be tagged as externally extracted metadata. The core no-vision/no-OCR MAVI result must be scored separately. Never silently insert OCR labels into the model-visible representation and then call it text-only visual perception.

### Lane E — algorithmic self-decoding of bitstreams

Round 008 showed narrow manual decoding of tiny raw arrays, not general image-codec decompression. Revisit this lane only with a precise decoder hypothesis, bounded input sizes, and tests that distinguish actual algorithmic decoding from copying a known lookup pattern. It is lower priority than the local-contrast/edge experiment.

## 4. Benchmark protocol and safety gates

Every new round should state explicitly:

1. **Receiver identity:** model family, exact version/snapshot if available, configuration, and whether the context is fresh.
2. **Input channel:** what the model sees, and what was already computed by the encoder or another subsystem.
3. **Ground truth:** how it is created, where it is stored, and the pre-prediction commitment.
4. **Leak audit:** all candidate coordinates, object labels, active counts, OCR data, crop locations, file names, and prompt wording checked for answer leakage.
5. **Renderer QC:** pixel dimensions, coordinate convention, inclusive/exclusive endpoints, palette quantization range, no-overlap checks, and exact decode round-trip.
6. **Separate metrics:** perception, transcription, state inference, target selection, coordinate error, false action, abstention, and cost.
7. **Budget:** full prompt, payload, protocol headers, tokenizer tokens, latency, and encoder compute where available.
8. **Failure reporting:** all discarded batches and bugs recorded, with explicit reasons. Never silently replace a failed batch with a better one.
9. **Replication status:** distinguish same-context self-test, fresh-context repeat, independent API run, and cross-model replication.
10. **Deployment gate:** no unattended real-world clicks based only on a small synthetic benchmark. Require a larger false-action evaluation, explicit owner authorization, action verification, and fail-closed recovery.

### Minimum acceptance principles

- A reading improvement must appear in literal transcriptions, not only in a final action score.
- A click improvement must not come from active-count or answer-mode leakage.
- A smaller representation must preserve the information needed for the task; reconstruction fidelity alone is insufficient.
- A local ROI must include enough surrounding context to disambiguate target and action.
- A stale or corrupted delta must trigger recovery, not silent state drift.
- Unknown, partial, occluded, and ambiguous states must remain expressible.
- Character counts must never be reported as token counts.

## 5. Prioritization by expected impact

| Priority | Work | Expected impact | Why now |
|---|---|---|---|
| P0 | Benchmark isolation, paired scenes, leak audit, tokenizer accounting | Very high | Prevents false conclusions and makes all later experiments comparable |
| P1 | Round 036 contrast / gradient / edge ablation | Medium | Screening pilot found no transcription gain; full 36-scene comparison remains incomplete |
| P2 | Round 037 connected-component shape coding | Very high | First partial natural-font reading signal; still one false click and no arm isolation |
| P3 | Round 039 component-ID micro-refinement | Very high | Reduced Stage-C cost by 79.1%; preserved zero false clicks but one positive was missed |
| P4 | Round 041 strict two-view action gate | Very high | Round 040 shows optional cross-view guesses can raise false clicks; agreement gate tests a safer policy |
| P5 | Round 042 hybrid MAVI system comparison | Very high | Measure task success per payload across geometry, detail, cursor, delta and recovery channels |
| P6 | Round 043 temporal realism and recovery | High | Turn the early delta pilot into a robust versioned protocol |
| P7 | Round 044 independent model/context transfer | High | Establish transfer beyond one conversational context/model |
| P8 | Round 045 controlled real Windows benchmark | Very high | Verify the selected interface on real application screenshots before any live action |

## 6. Immediate next action

Start Round 041 with visually confusable labels and balanced zero/unique/multiple tasks. Request the second view for every candidate SAVE and the paired active control, not only UNKNOWN labels. Freeze Stage-B labels and actions first; after CC-RUNS, freeze again. A CLICK is permitted only when both views independently yield exactly one SAVE among the two active controls, both active labels are non-UNKNOWN, and both readings agree exactly. If either view is UNKNOWN, disagrees, or identifies more than one SAVE, REVIEW. Do not let a label guessed only in Stage C authorize a click. Score Stage-B baseline and gated decisions separately.

### P8 — Round 045: controlled real Windows benchmark

Only after the synthetic representation passes larger confirmation and transfer gates, evaluate real Windows screenshots with independently sourced UI ground truth. Begin read-only/replay, then a disposable test app with explicit user authorization and post-action verification. Do not equate synthetic UI success with real control safety.

## 8. Relationship to the retrospective

The complete retrospective and round-by-round evidence limitations are in:

- [RETROSPECTIVE-ROUNDS-002-035.md](RETROSPECTIVE-ROUNDS-002-035.md)
- [Round 036 screening-pilot report](round-036-local-contrast-gradient-edge-screening-pilot.md)
- [Round 037 component-shape pilot](round-037-connected-components-and-local-shape-tiles.md)
- [Round 038 progressive component-refinement pilot](round-038-progressive-component-refinement.md)
- [Round 039 component-ID micro-refinement pilot](round-039-progressive-component-id-micro-refinement.md)
- [Round 040 cross-view label-confirmation pilot](round-040-cross-view-label-confirmation.md)

The original 40 numbered-round reports remain the primary experimental records; Round 007 has two separate reports. This queue is the current programme-level plan and should be updated when a round changes the evidence boundary.
