# Retrospective audit: Visual Screen Language / MAVI, rounds 002–035

Date: 2026-12-26  
Scope: the complete experiment history currently present in this directory, plus the programme-level conclusions and evidence limits.

## Executive conclusion

Across 35 reports, the strongest demonstrated capability is not general image understanding. It is a narrower but valuable capability: this text-only model can reason accurately about structured spatial information when the screen is exposed through a compact, explicit low-level representation. The clearest results are geometry extraction from synthetic raster streams, relation-based target localization, coarse-to-fine information requests, separate pointer telemetry, and sparse temporal updates.

The principal unresolved bottleneck is small natural-font text in a unified raster. Dedicated text-pixel channels and simple bitmap glyphs produced positive results, but unified antialiased TrueType text did not. The recent negative results are decisive enough to redirect the next experiments away from more absolute-luminance alphabets and toward local contrast, gradients, contours, and edge topology.

The leading system hypothesis remains a task-oriented, progressive interface: compact global geometry + cursor telemetry + sparse temporal changes + model-selected local refinement + a separately validated local-detail representation. This is a working architecture, not a proven final design.

## 1. Inventory and integrity of the history

The directory currently contains 35 experiment/research reports:

- Numbered range: 002 through 035.
- Round 007 has two separate reports: a conventional image/video codec bridge and a broader codec/internal-decoder study.
- There is no Round 001 report in the current directory. This audit preserves the existing numbering and does not invent a missing Round 001.
- The reports are already individual files in the repository. This document consolidates their findings; it does not replace or rewrite the original evidence.

The project is a sequence of exploratory rounds, not 35 independent replications. Some reports are literature syntheses or audits rather than new behavioral tests. Several later reports correct earlier generator or protocol defects. Results must be read with those dependencies visible.

## 2. What the experiments establish

### 2.1 Spatial and geometric representations: strongest positive evidence

The early experiments established that a text-only model can exploit explicit spatial structure without receiving an image tensor.

- Round 002 compared adaptive spatial codes for flat UI-like regions, showing that coarse geometry and palette information are useful while noise and naive downsampling can destroy small details.
- Round 008 showed that the model could manually decode tiny raw binary rasters from Base64 in a narrow setting, but that does not mean it decoded PNG, WebP, or video bitstreams.
- Round 009 tested vertically merged raster rectangles and found them substantially more compact than row-oriented representations on the tested synthetic screens.
- Round 012 found 10/10 exact coordinate results across small row, column, serpentine, Morton, and Hilbert scan-order probes. This is a small-pattern diagnostic, not proof that one traversal is universally best.
- Round 013 showed a scale boundary: sparse geometry/interval records remained more accessible than raw bitmaps at larger dimensions.
- Round 014 compared several mini-GUI representations and obtained accurate target/cursor grounding, but some candidate geometry and/or scene information was still supplied as structured text rather than inferred from a raw screenshot.
- Round 026 is the most important step in this line: on 16 synthetic 96×72 scenes, the model inferred panels, controls, active state, candidate markers, and eight spatial relations from low-level raster encodings without object IDs, boxes, or a scene graph. It returned exact target centres in 16/16 cases for both row runs and vertically merged rectangles. This is strong pilot evidence for geometry extraction from a deliberately simple text-encoded raster.
- Round 025 also reached 16/16 exact relation/candidate results, but its boxes and candidate coordinates were already supplied as text. It demonstrates geometric reasoning, not pixel-to-object extraction.

Interpretation: geometry is not the limiting research question anymore for this narrow synthetic channel. The next geometry work should stress generalization—overlap, z-order, dense small elements, multiple windows, palette variation, and real screens—rather than repeating simple left/right/above/below tests.

### 2.2 Progressive sensing, cursor state, and temporal updates: strongest system-level evidence

This is the most promising architectural line because it reduces information demand while preserving action-relevant facts.

- Rounds 003–005 synthesized and piloted progressive telemetry, ROI budgeting, sparse deltas, burst handling, and recovery. The transferable lesson is to optimize task success under a communication budget, not pixel similarity alone.
- Round 016 tested a coarse global map followed by model-selected local inspection: 4/4 decisions, 2/2 exact visible target centres, and about 49.8% fewer serialized characters than a full-resolution description in a very small pilot.
- Round 017 separated the active-sensing and temporal experiments. In the active-sensing batch, decisions were 8/8, visible-target centres 3/3, and pointer coordinates 8/8; mean active payload was about 45.8% shorter than the full-resolution geometry comparison. One scene needed a second ROI request. In the separate temporal batch, changed-control identification, hit/miss classification, and final cursor coordinates were all 8/8; sparse deltas were about 83.9% shorter than a full second-frame description, and base + delta + pointer used about 38.8% fewer characters than two full geometry maps plus pointer events.
- Round 018 expanded active ROI grounding to 12 scenes and reported 12/12 decisions, while reducing character payload by about 54.1% versus the full-resolution map. The scene and detector protocol still contained some structured side information, so this is not a raw screenshot result.
- Rounds 019–022 examined metadata noise, contradictions, palette transfer, and monochrome texture/state cues. These tests are useful for robustness hypotheses, but some prompts explicitly told the model to inspect contradictions or discrepancies. They should not be counted as fully spontaneous anomaly detection.

Interpretation: maintain a cheap global state, transmit pointer/mouse state separately, send changes rather than repeating the entire frame, and let the model request more detail. These are high-value architectural elements even if the final local image code changes.

### 2.3 Occlusion, state cues, and abstention: useful but protocol-sensitive

- Round 015 tested visible, partial, and absent target handling and supported review/abstention behavior in a small set.
- Round 020 tested action-changing contradictions between visual evidence and supplied metadata. The prompt explicitly warned that metadata could be wrong, so this is known-conflict resolution rather than spontaneous detection.
- Round 021 tested cross-palette disagreement and asked the model to note discrepancies.
- Round 022 tested solid versus hatched monochrome state cues.
- Round 023 varied layout and cue styles and reported successful anchor decisions, but its absent-target cases were invalid because target coordinates remained in the candidate list even when the target was meant to be absent.
- Round 024 corrected the absence leakage: 16 scenes balanced across visible, partial, fully occluded, and absent conditions; 16/16 correct action/review decisions; 12/12 correct abstentions; zero false clicks; and 4/4 exact visible centres. State cues still had an explicit legend, and this remained a synthetic text serialization.

Interpretation: absence and abstention must be first-class states in any screen interface. However, the benchmark must ensure that absent objects leave no coordinates, object records, or target-derived traces in the visible payload.

### 2.4 Text and glyphs: the current bottleneck

The text experiments reveal a sharp difference between a dedicated pixel-text representation and a unified raster.

- Round 027 read synthetic 3×5 bitmap labels from known local crops and clicked correctly in 8/8 cases. Crop positions were supplied by the experiment, so it was not autonomous OCR.
- Round 028 first selected the panel from a text-free coarse map and then read glyph crops at known button-row positions. It did not demonstrate autonomous text-row localization.
- Round 029 moved text pixels into a separate low-level plane. The model found text rows, read 12 words, and selected active SAVE in 4/4 scenes. This still depended on a dedicated text-colour plane and tiny synthetic glyphs.
- Round 030 tested ambiguity and abstention in the same dedicated-plane family: 8/8 decisions and zero false clicks in non-click cases, but the encoding and font family were known.
- Round 031 changed to an unseen 5×7 bitmap font and added mild pixel damage; the model still read the labels and made 8/8 decisions, with 0 false clicks in the four non-click scenes. This is a positive transfer result within a restricted synthetic bitmap-glyph family.
- Round 032 removed the dedicated text plane and put antialiased TrueType text into one unified raster. Geometry and active/inactive fills remained visible, but no label transcription was submitted. Only one unique-positive scene existed, and the model missed it.
- Round 033 audited Round 032 and established that the active-control-count leakage made most of the apparent decision score shortcut-driven. That score must not be used as evidence of reading.
- Round 034 fixed the balance: exactly two active controls per screen; balanced zero/one/multiple active-SAVE modes; a single unified 16-level grayscale raster; 12/12 active-control localization, but 0/24 confident label transcriptions and 0/4 sensitivity on the unique-positive cases. Two enlarged ROIs per screen did not recover text recognition and were expensive.
- Round 035 compared HEX16, ASCII16, and compact Braille4 on balanced unified rasters. All label transcriptions remained UNKNOWN; all decisions were REVIEW; positive sensitivity was 0/6; false clicks were zero. Braille4 used 1,224 characters versus 4,589 for HEX16/ASCII16 (about 3.75× shorter) and reconstructed its four-level quantized raster exactly, but the compression did not improve reading.

Interpretation: the model can use a separate pixel-text plane and can infer simple bitmap glyphs. It has not yet demonstrated reliable reading of small antialiased natural-font text mixed with the rest of a screen in one unified raster. Replacing the alphabet or compressing the same absolute-luminance field did not solve this.

## 3. Conventional codecs and the internal-decoder hypothesis

Round 007 explored two different questions that must not be conflated.

### 3.1 Conventional codecs as storage/transport

On the synthetic screens used in the codec benchmark:
- WebP lossless was a strong conservative still-image baseline, with median size about 8.0 KB versus 22.2 KB for optimized PNG and pixel-exact reconstruction.
- AVIF quality 55 was smaller in that particular test, with median size about 6.4 KB and median PSNR 42.91 dB, but it is lossy and needs task-specific validation.
- JPEG performed poorly on that particular screen-content distribution.
- A short screen-video pilot favoured AV1 on the tested settings, but the comparison was not fully rate-matched.

These results concern bytes, file size, and reconstructed pixels. They do not demonstrate that a text-only language model can understand the compressed bitstream.

### 3.2 Could a pretrained text model decode a compressed image itself?

The literature synthesis distinguishes algorithmic capacity from a learned decoder prior. Transformers can implement algorithms, but that does not establish that an arbitrary pretrained language model has an available PNG/DEFLATE, JPEG, or AV1 decoder. Round 008's small Base64/raw-raster result is a manual decoding probe, not a general codec decoder.

Operational conclusion: conventional image/video codecs are still useful inside the capture, storage, and transport pipeline. They should normally be decoded by a conventional decoder before the data is converted into a model-readable interface. Further effort on sending PNG/JPEG/AV1 bytes directly to an ordinary text endpoint has low expected value unless a new, sharply scoped self-decoding hypothesis is proposed.

## 4. Corrections, leakage, and known limitations

The history is useful partly because it records its own failures. These corrections must stay visible:

1. Round 017 used PIL rectangles with inclusive endpoints, so a nominal 4×4 target was actually 5×5. Scoring used the actual raster geometry, but future renderers should use explicit half-open boxes or correct the endpoint arithmetic.
2. Round 017's active-ROI batch did not have a pre-prediction hash commitment; the separate temporal batch did. The active-sensing result is therefore weaker on blind-protocol integrity than the temporal result.
3. Round 023 leaked target coordinates into the absent-target candidate list. Its absence results are invalid; Round 024 corrected this.
4. Round 026's RR1 and VR1 character-size comparison used separate generated scenes rather than paired encodings of identical rasters. The 82.7% difference is descriptive, not a controlled matched-codec estimate.
5. Round 032 had active-count leakage and an unbalanced answer key. Round 033 documents why its apparent action accuracy is not text-reading evidence.
6. A preliminary 9-colour active-zoom pilot merged antialiased glyph-edge pixels into control fills and was discarded. A preliminary 16-bit palette-distance overflow was also discarded; the corrected Round 034 path uses 32-bit arithmetic.
7. Round 034 and Round 035 report characters, not actual tokenizer tokens. Neither measures endpoint latency or host round-trip costs.
8. The rounds are behavioral self-tests of one model in the current conversational setup. The model is exposed to prior context and known legends. Hidden-key hashes reduce answer-key leakage but do not turn the sequence into independent API evaluation.
9. The scenes are synthetic. None of these rounds is an end-to-end test of arbitrary live Windows screenshots, applications, or a genuinely executed mouse action.
10. No cross-model transfer has been demonstrated. A result from one model/version/context is not a universal text-only-model capability claim.
11. In several earlier rounds, boxes, labels, state legends, cursor coordinates, or ROI locations were explicit text/telemetry. Such tests are valid for reasoning about those channels but must not be described as raw screenshot perception.

## 5. Evidence ledger: what is demonstrated, conditional, and unproven

### Demonstrated in restricted pilots

- Spatial reasoning over explicit boxes/coordinates and relational descriptions.
- Extraction of simple control/panel/marker geometry from synthetic low-level raster streams.
- Use of a compact merged-rectangle representation for flat synthetic scenes.
- Coarse-to-fine active ROI requests in controlled tasks.
- Pointer localization when a separate pointer/event channel is supplied.
- Interpretation of simple base-frame + sparse-delta + pointer updates.
- Abstention for partial/absent targets in corrected synthetic tests.
- Reading simple synthetic bitmap glyphs when text pixels are given in a dedicated spatial plane.

### Conditional or weakly established

- Generalization of the above to unseen palettes, fonts, layouts, dense content, and multiple overlapping windows.
- Spontaneous detection of misleading metadata.
- Any exact cost comparison beyond characters, because target tokenizer tokens and latency are not measured.
- Cross-model transfer and true independent blind replication.
- The relative efficiency of VR1 versus RR1 on identical images.

### Not demonstrated

- Direct interpretation of PNG, JPEG, WebP, AVIF, H.264, VP9, or AV1 bitstreams by a normal text-only endpoint.
- Reliable OCR of small antialiased TrueType labels in a unified raster.
- Robust perception of arbitrary real desktop screenshots.
- Live cursor tracking from image pixels without separate pointer telemetry.
- Safe, executed computer control in a real Windows environment.
- A shared latent visual circuit or biological-like visual subsystem inside the model.

## 6. Programme-level conclusion

Do not restart the search from scratch and do not keep expanding every codec family equally.

The highest-confidence parts of the candidate interface are:
1. global coarse spatial structure;
2. compact flat-region geometry;
3. a separate exact cursor/mouse channel;
4. sparse temporal deltas with frame identity and recovery;
5. model-selected local refinement;
6. an unresolved local-detail/text representation.

The central next research question is now precise:

**Which non-semantic, low-level image statistics make small natural-font text and fine visual distinctions readable to a text-only model, without sacrificing the geometry and spatial relations already demonstrated?**

The accompanying continuation plan orders the next experiments around that question and specifies the controls needed to produce stronger evidence.
