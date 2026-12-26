# Visual Screen Language — Round 033: Audit of Unified-Raster Text Tests and Anti-Aliasing Preservation

Date: 2026-12-26

## Purpose

This report corrects two methodological issues discovered while auditing the unified-raster text experiments. No new model accuracy result is claimed here. The purpose is to preserve the failure analysis before moving to a better-controlled representation.

## 1. Correction to Round 032: decision-label leakage

Round 032 reported 7/8 correct CLICK/REVIEW decisions, zero false clicks, and one missed positive case. The generator audit found that these decision results were confounded by an unintended deterministic relationship between active-control count and the hidden label mode.

The generator assigned:
- none: both SAVE controls inactive and the distractor inactive;
- unique: one SAVE control active and the distractor inactive;
- multiple: both SAVE controls active and the distractor inactive.

Therefore:
- 0 active controls implied none;
- 1 active control implied unique;
- 2 active controls implied multiple.

The model could solve the CLICK/REVIEW task by counting active fill regions without reading a single letter. The one positive unique case was the only case where a click was required; the model abstained there. The other seven reviews were correct by the active-count shortcut.

### Corrected interpretation

The 7/8 decision score in Round 032 is **not evidence of successful text recognition** and must not be used as an OCR or semantic-visual performance result.

The defensible observation from Round 032 is narrower:
- the unified raster conveyed control geometry and active/inactive fills;
- the model did not produce a reliable transcription of the small antialiased labels;
- it abstained rather than risk a wrong click;
- the generator design made the action metric trivially inferable from fill count, so no meaningful sensitivity to the SAVE label was measured.

This correction supersedes the earlier interpretation that 7/8 demonstrated safe target decisions based on the unified raster.

## 2. Correction to the next balanced active-zoom pilot: palette quantization erased glyph evidence

A follow-up balanced generator was prepared with:
- 12 scenes;
- four none, four unique, four multiple SAVE-match modes;
- exactly two active controls in every scene, eliminating the active-count shortcut;
- two active-control ROI requests per scene, frozen before crop reveal.

However, its 9-color nearest-palette quantizer mapped some antialiased TrueType edge pixels to the same palette values as the button fill. Inspection of the resulting glyph masks showed that some labels lost large portions of their edge structure. In several cases only fragments remained.

This means the encoder itself had destroyed information required to read the labels. The batch was stopped before answer-key reveal and before final action predictions. Its results are **not scored** and must not be compared to later text-recognition results.

The issue was not just the model's ability. It was an encoder-design defect: nearest-palette quantization did not account for local background color when preserving antialiased foreground edges.

## 3. Revised encoding requirement

The next unified-raster test will use a 16-level luminance representation rather than the 9-color nearest-palette mapping.

Goals:
- retain text edge intensity instead of mapping it back into active/inactive fill;
- preserve one unified spatial raster;
- avoid a separate text mask or OCR channel;
- preserve relative position of text, borders, fill, and marker;
- retain 2× local enlargement as an active-sensing operation.

The quantizer must pass a glyph-preservation QC before any model test:
1. every rendered word must retain a connected foreground core;
2. edge-intensity levels must not collapse completely into the button fill;
3. a round-trip grayscale reconstruction must meet a measured error threshold;
4. active/inactive backgrounds and orange markers remain distinguishable;
5. the same exact panel is serialized in both native and magnified forms.

## 4. Corrected balanced-label task design

The next dataset must also eliminate the active-count shortcut:

- four controls per screen;
- exactly two SAVE labels and two distinct distractor labels;
- exactly two active controls in every scene;
- none: both active controls are distractors;
- unique: one active SAVE plus one active distractor;
- multiple: both SAVE controls active.

Thus, every screen contains two active controls. The answer cannot be inferred by counting active fills; the model must identify which active controls are labelled SAVE.

This ensures the experiment measures the interaction of pixel-text recognition and active-state geometry.

## 5. Experimental status

| Attempt | Status | Reason |
|---|---|---|
| Round 032 unified 9-color raster | Interpretable only as a limited geometry/abstention observation | Hidden mode leaked through active-control count |
| Balanced active-zoom 9-color pilot | Discarded before scoring | Palette quantization erased some antialiased glyph edges |
| 16-level luminance unified raster | Next valid candidate | Awaiting glyph-preservation QC and blind predictions |

No hidden key from the discarded active-zoom pilot was opened. No accuracy score is claimed for it.

## 6. Next step

Run the balanced four-control dataset using the 16-level luminance raster. Freeze ROI requests before magnification, freeze label transcriptions and click decisions before key reveal, then score:
- exact label recognition;
- active-SAVE count;
- CLICK/REVIEW decision;
- exact target center and click containment;
- error rate separately on none/unique/multiple cases.

The result will distinguish whether the previous failure came from a model limitation, an overcompressed palette, or both.
