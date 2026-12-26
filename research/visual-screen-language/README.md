# Visual Screen Language / MAVI — experiment index

This directory contains the experimental history and current plan for a task-oriented visual-to-text interface for ordinary text-only language models.

## Current programme documents

- [Retrospective audit of Rounds 002–035](RETROSPECTIVE-ROUNDS-002-035.md)
- [Impact-first continuation plan after Round 040](NEXT-EXPERIMENT-PLAN.md)
- [Round 036 preregistration](round-036-preregistration.md)
- [Round 036 frozen predictions](round-036-frozen-predictions.md)
- [Round 036 screening-pilot report](round-036-local-contrast-gradient-edge-screening-pilot.md)
- [Round 037 preregistration](round-037-preregistration.md)
- [Round 037 frozen predictions](round-037-frozen-predictions.md)
- [Round 037 component-shape pilot](round-037-connected-components-and-local-shape-tiles.md)
- [Round 038 preregistration](round-038-preregistration.md)
- [Round 038 frozen Stage-A ROI requests](round-038-stage-a-roi-requests.md)
- [Round 038 frozen second-pass refinement requests](round-038-stage-c-refinement-requests.md)
- [Round 038 frozen predictions](round-038-frozen-predictions.md)
- [Round 038 progressive-refinement report](round-038-progressive-component-refinement.md)
- [Round 039 preregistration](round-039-preregistration.md)
- [Round 039 Stage-A ROI requests](round-039-stage-a-roi-requests.md)
- [Round 039 Stage-B predictions and component zoom requests](round-039-stage-b-predictions-and-component-requests.md)
- [Round 039 frozen final predictions](round-039-frozen-predictions.md)
- [Round 039 component-ID micro-refinement report](round-039-progressive-component-id-micro-refinement.md)
- [Round 040 preregistration](round-040-preregistration.md)
- [Round 040 Stage-A ROI requests](round-040-stage-a-roi-requests.md)
- [Round 040 frozen Stage-B predictions and CC-RUNS requests](round-040-stage-b-predictions-and-confirmation-requests.md)
- [Round 040 frozen final predictions](round-040-frozen-predictions.md)
- [Round 040 cross-view confirmation report](round-040-cross-view-label-confirmation.md)

The original reports below remain the primary records. The retrospective covers Rounds 002–035. Round 036 is a limited screening pilot: six of 36 scenes and four of six arms were model-scored; the full preregistered comparison remains incomplete. Round 037 is a six-scene component-shape pilot with partial label reading, one false click, and no arm-specific comparison because arms were shown sequentially. Round 038 is a six-scene progressive-refinement pilot: 12/12 active-control ROIs, 24/24 active states, 6/6 decisions, zero false clicks; full-ROI zoom doubled payload. Round 039 used model-selected component-ID zoom: 8/9 committed active labels exact, active states 24/24, 5/6 decisions, zero false clicks and one missed unique positive. Total 37,201 characters, 8.4% below all component tiles. Round 040 tested optional row-run confirmation on 12 screens: state 48/48, but label precision fell from 50.0% to 47.4%, false clicks increased from two to four, and zero correct clicks were made. A strict two-view agreement gate is the next test. The retrospective consolidates Rounds 002–035; the continuation plan defines the current queue.

## History

| Round/report | Focus | Main result or status |
|---|---|---|
| [002 — Adaptive spatial codes](round-002-adaptive-spatial-codes.md) | Coarse spatial maps, palette, sparse geometry | Flat spatial structure is useful; noise and naive downsampling can destroy small details. |
| [003 — Space/robotics progressive telemetry](round-003-space-robotics-progressive-telemetry.md) | Literature synthesis: progressive transmission, task-aware distortion, ROI, events | Proposed the TAPVT architecture: global base + dynamic ROI + deltas + recovery. Literature synthesis, not a model benchmark. |
| [004 — ROI budgeting and delta recovery](round-004-roi-budgeting-delta-recovery.md) | ROI priority, delta loss, recovery | Early pilot for relevance/uncertainty-based refinement and recovery. |
| [005 — ROI robustness and burst recovery](round-005-roi-signal-robustness-burst-recovery.md) | Noise, bursts, recovery | Extended the small ROI/delta protocol; pilot evidence only. |
| [006 — Synthetic GUI grounding](round-006-synthetic-gui-grounding.md) | GUI target grounding | Early task grounding used structured metadata/records; not raw screenshot perception. |
| [007a — Conventional codecs and text-only bridge](round-007-conventional-codecs-and-text-only-bridge.md) | PNG/WebP/AVIF/JPEG and video codec size/fidelity | WebP lossless and AVIF were strong byte-size baselines on the synthetic set; codec bytes were not shown to be readable by the LLM. |
| [007b — Codec streams and internal decoding](round-007-codec-streams-and-internal-decoding.md) | Algorithmic self-decoding hypothesis and literature | Transformer algorithmic capacity does not imply a pretrained PNG/JPEG/AV1 decoder. |
| [008 — Blind self-decoding](round-008-blind-self-decoding.md) | Base64, HEX, RLE, ASCII and tiny raster decoding | Narrow manual decoding worked on tiny raw arrays; no general compressed-image decoder demonstrated. |
| [009 — Vertical-run merged raster codec](round-009-vertical-run-merged-raster-codec.md) | Row runs vs vertically merged rectangles | Merged rectangles were compact on tested synthetic flat regions. |
| [010 — First-principles MAVI](round-010-first-principles-model-aligned-visual-interface.md) | Research hypotheses and programme framing | Established MAVI and the separation between spatial, algorithmic, learned-prior, temporal, and cross-model hypotheses. |
| [011 — Search map and impact-first queue](round-011-search-map-and-impact-first-experiment-queue.md) | Candidate representation families | Mapped 11 broad code families and prioritized discriminating tests. |
| [012 — Independent spatial scan replication](round-012-independent-spatial-scan-blind-replication.md) | Row, column, serpentine, Morton, Hilbert orders | 10/10 exact coordinate tests on small patterns; narrow diagnostic. |
| [013 — Resolution boundary](round-013-resolution-boundary-raster-vs-geometry.md) | Raw raster versus geometric intervals at larger sizes | Sparse geometry remained more accessible than larger raw bitmaps in the tested setup. |
| [014 — Blind mini-GUI representations](round-014-blind-mini-gui-representations.md) | Geometry, intervals, contours, relation graph | Strong grounding, but some representations/fields were supplied as structured text rather than inferred from raw pixels. |
| [015 — Occlusion and abstention](round-015-blind-occlusion-abstention-test.md) | Visible, partial, absent, review | Tested abstention under occlusion; small synthetic pilot. |
| [016 — Active sensing coarse-to-fine ROI](round-016-blind-active-sensing-coarse-to-fine-roi.md) | Global map + model-selected local crop | 4/4 decisions, 2/2 exact visible centres, about 49.8% fewer characters in a four-scene pilot. |
| [017 — Active sensing, cursor, temporal deltas](round-017-active-sensing-cursor-and-temporal-deltas.md) | ROI, pointer telemetry, base + sparse delta | Active batch 8/8 decisions and 8/8 cursor; temporal batch 8/8 and exact reconstruction, with large delta savings. Active batch lacked precommitment; renderer endpoint mismatch was documented. |
| [018 — Twelve-scene active ROI](round-018-twelve-scene-active-roi-mini-gui.md) | More active local inspection | 12/12 decisions and about 54.1% fewer characters; still uses a constrained synthetic/partly structured protocol. |
| [019 — Noisy metadata and geometry-only grounding](round-019-noisy-metadata-geometry-only-grounding.md) | Metadata noise | Probed disagreement between geometry and noisy side information. |
| [020 — Action-changing metadata contradictions](round-020-action-changing-metadata-contradictions.md) | Visual/metadata conflict | 8/8 known-conflict decisions; prompt warned metadata may be wrong. |
| [021 — Cross-palette detector conflict](round-021-cross-palette-detector-conflict-test.md) | Palette variation and detector disagreement | 8/8 in the constrained task; not a fully spontaneous anomaly-discovery test. |
| [022 — Monochrome texture-state cross-check](round-022-monochrome-texture-state-cross-check.md) | Solid/hatch texture cues | 8/8 state decisions in a synthetic setting with a known cue legend. |
| [023 — Variable layout and state-cue transfer](round-023-variable-layout-state-cue-transfer.md) | Layout variation and four state cues | Anchor decisions succeeded, but absent cases were invalid because target coordinates leaked into candidate data. |
| [024 — Corrected variable-layout grounding](round-024-corrected-variable-layout-blind-grounding.md) | Fixed absence leakage | 16/16 decisions, 12/12 correct abstentions, 0 false clicks, 4/4 exact visible centres. |
| [025 — Blind spatial-relation generalization](round-025-blind-spatial-relation-generalization.md) | Eight spatial relations | 16/16 exact candidates/centres, but explicit boxes/candidate coordinates were text input; geometric reasoning, not raster extraction. |
| [026 — Low-level raster grounding](round-026-low-level-raster-run-vs-merged-rect-grounding.md) | RR1 versus VR1 raster serialization | 16/16 exact centres and 8/8 per encoding from synthetic low-level raster, without object IDs/boxes/scene graph. Size comparison was not paired on identical images. |
| [027 — Pixel glyph reading](round-027-pixel-glyph-reading-local-raster-crops.md) | 3×5 bitmap-font crop reading | 8/8 clicks; known crop positions and synthetic glyphs, not autonomous OCR. |
| [028 — Active panel text ROI](round-028-active-panel-text-roi.md) | Panel selection then glyph reading | 8/8 panel/label/centre results; button-row crop positions were supplied. |
| [029 — Autonomous pixel-text row localization](round-029-autonomous-pixel-text-row-localization.md) | Separate text-pixel plane | Found text rows and read 12 words; 4/4 active SAVE choices. Text pixels were still isolated by the encoder. |
| [030 — Pixel-text ambiguity and abstention](round-030-pixel-text-ambiguity-abstention.md) | Ambiguous/missing matches in text plane | 8/8 decisions and zero false clicks in non-click cases; restricted known glyph/encoding family. |
| [031 — Unseen 5×7 font and noise](round-031-unseen-5x7-font-noisy-pixel-text.md) | New bitmap glyph family with mild noise | Read labels and 8/8 decisions; still a dedicated text-pixel plane and synthetic font family. |
| [032 — Unified raster with TrueType text](round-032-unified-raster-natural-font-text-read.md) | Small antialiased natural-font text in one raster | Geometry/state visible; no transcription, one positive case missed, and answer modes unbalanced. |
| [033 — Unified-raster text-test audit](round-033-unified-raster-text-test-audit.md) | Leakage and quantization audit | Corrected the active-count leakage interpretation and discarded a failed quantization pilot. |
| [034 — Unified grayscale with active zoom](round-034-unified-grayscale-raster-active-zoom.md) | Single 16-level raster + 2× ROI zoom | Active controls 12/12; label transcriptions 0/24; positive sensitivity 0/4. |
| [035 — HEX16, ASCII16, Braille4 comparison](round-035-unified-raster-hex-ascii-braille-comparison.md) | Unified raster serialization/quantization | 0/72 confident labels, 0/6 positive sensitivity; Braille4 was 3.75× shorter by characters but did not improve reading. |
| [036 — Local contrast, gradients, and edges](round-036-local-contrast-gradient-edge-screening-pilot.md) | Whole-image low-level statistics: local residual, Sobel direction, edge levels, Braille4 | Screening pilot only: 0/96 exact labels; 0/8 unique-positive sensitivity; all-REVIEW, 0 false clicks; 6/36 scenes and 4/6 arms scored. Preregistered full comparison incomplete; four clipped unscored boxes documented. |
| [037 — Connected components and local shape tiles](round-037-connected-components-and-local-shape-tiles.md) | Global generic 8-connected components; bounds, exact row runs, Freeman chains, local binary component tiles | Six-scene composite pilot: 10/14 committed labels exact, 14/24 coverage; state 22/24; 4/6 decisions; one false click and one missed positive. Sequential exposure prevents arm-level attribution. |
| [038 — Progressive model-selected component refinement](round-038-progressive-component-refinement.md) | Coarse global component inventory → model-selected local ROIs → one 2× refinement | Six-scene pilot: 12/12 active-control ROIs; 24/24 active states; 10/11 committed active labels exact; 6/6 decisions, 0 false clicks. Stage A+B 29,425 chars; full with zoom 67,394, so next test targets individual component IDs. |
| [039 — Component-ID micro-refinement](round-039-progressive-component-id-micro-refinement.md) | Model-selected exact generic component IDs → component-only 2× zoom | Six-scene pilot: 12/12 active ROIs; states 24/24; active-label predictions 8/9 exact (75% coverage); decisions 5/6; 0 false clicks, 1 missed positive. Total 37,201 chars, 8.4% below all-component tiles. |
| [040 — Cross-view label confirmation](round-040-cross-view-label-confirmation.md) | CC-TILES first view → optional CC-RUNS second view | 12-scene pilot: state 48/48; label precision fell 50.0%→47.4% while coverage rose 66.7%→79.2%; false clicks 2→4; 0 valid clicks. Optional second encoding increased guesses, not reliability. |

## Important accounting notes

- There are 40 experiment reports in this directory, covering 39 distinct round numbers because Round 007 has two separate reports. Rounds 036–040 have preregistration and prediction-freeze companion documents.
- There is no Round 001 file in the current directory.
- Reports from different rounds are not all independent replications; some are literature reviews, audits, or corrections.
- Character counts are not tokenizer-token counts.
- The current model results are conversational self-tests, not an independent evaluation of a deployed text-only API.
- Synthetic raster grounding is not equivalent to end-to-end live Windows screenshot perception.
