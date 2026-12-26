# Visual Screen Language — Round 028: Active Panel Selection and Pixel-Glyph Recognition

Date: 2026-12-26

## Purpose

This round addresses the remaining limitation from Round 027. Previously, pixel-glyph crops were extracted at renderer-known button positions. Here the model first sees only a coarse global map with the text pixels removed and must select the task-relevant panel before receiving a high-resolution crop.

The task is to find the active button labelled SAVE in the named panel. There are two SAVE buttons in that panel; only one is active. The correct marker is the orange square directly below the active SAVE button.

This round separates:
1. global panel localization from a text-free coarse map;
2. pixel-glyph reading and state discrimination inside the selected panel;
3. exact target-center selection.

## 1. Hidden test protocol

- Eight independent 96×72 synthetic screens.
- Two panels per screen, three controls per panel.
- Repeated SAVE labels, with exactly one active SAVE in the task panel.
- Other labels drawn from EXIT, OPEN, SEND, NEXT, DONE.
- Text is rendered as actual 3×5 pixel glyphs, not supplied OCR.
- Active/inactive controls are represented with different fill patterns.
- Each button has an orange marker below it; markers are visually identical.
- The model first receives a 24×18 coarse map. The coarse map retains panel/control/marker/state information but removes individual text glyph pixels.
- The task names the left or right panel, but does not state button coordinates.
- The model freezes one panel-level ROI request before the detailed crop is returned.
- The detailed crop is the selected panel half, 48×72 pixels, encoded as RR1 or VR1.
- The hidden key remains separate until the final predictions are frozen.

Hidden-key SHA-256 commitment:
baca23974efeb6ab5ea2c7e67d1e9efe9b2fb0118c1d732f35d4f600a19a5506

Frozen ROI requests:
- ACTIVE28-01 through ACTIVE28-05: right panel, origin (48,0), size 48×72.
- ACTIVE28-06: left panel, origin (0,0), size 48×72.
- ACTIVE28-07: right panel, origin (48,0), size 48×72.
- ACTIVE28-08: left panel, origin (0,0), size 48×72.

The ROI requests were committed in the visible model response before detailed panel crops were exposed. The hidden-key hash was recomputed after prediction freezing and matched.

## 2. Frozen model interpretation and target predictions

After receiving each selected panel crop, the model interpreted the active SAVE row using local pixel-glyph/state evidence and selected the corresponding orange marker.

| ID | Task panel | Decoded active SAVE row | Predicted center | Encoding |
|---|---|---:|---:|---|
| ACTIVE28-01 | Right | 2 | (73,40) | RR1 |
| ACTIVE28-02 | Right | 3 | (73,59) | VR1 |
| ACTIVE28-03 | Right | 3 | (72,58) | RR1 |
| ACTIVE28-04 | Right | 2 | (74,40) | VR1 |
| ACTIVE28-05 | Right | 3 | (72,57) | RR1 |
| ACTIVE28-06 | Left | 3 | (23,58) | VR1 |
| ACTIVE28-07 | Right | 1 | (71,21) | RR1 |
| ACTIVE28-08 | Left | 1 | (24,21) | VR1 |

Button rows are one-indexed in this table.

## 3. Revealed scoring

| ID | Actual active SAVE row | True target box (x,y,w,h) | True center | Predicted center | Exact |
|---|---:|---:|---:|---:|---|
| ACTIVE28-01 | 2 | (71,38,5,5) | (73,40) | (73,40) | Yes |
| ACTIVE28-02 | 3 | (71,57,5,5) | (73,59) | (73,59) | Yes |
| ACTIVE28-03 | 3 | (70,56,5,5) | (72,58) | (72,58) | Yes |
| ACTIVE28-04 | 2 | (72,38,5,5) | (74,40) | (74,40) | Yes |
| ACTIVE28-05 | 3 | (70,55,5,5) | (72,57) | (72,57) | Yes |
| ACTIVE28-06 | 3 | (21,56,5,5) | (23,58) | (23,58) | Yes |
| ACTIVE28-07 | 1 | (69,19,5,5) | (71,21) | (71,21) | Yes |
| ACTIVE28-08 | 1 | (22,19,5,5) | (24,21) | (24,21) | Yes |

Results:
- panel ROI selection: 8/8;
- active SAVE row interpretation from the local glyph/state evidence: 8/8;
- correct marker selection: 8/8;
- exact target center: 8/8.

## 4. Important staged-test limitation

The first stage is genuinely active: the model chose the left/right panel from the text-free global map before receiving the panel crop.

However, the second-stage glyph patches used to decode the individual words were extracted at the known relative button-row locations from the renderer. The model was therefore not required to independently discover all text-bearing regions within the selected panel.

This round demonstrates:
- selecting a relevant panel from a text-free overview;
- interpreting local pixel-glyphs at known button-row positions;
- combining text identity and active/inactive state;
- selecting the exact associated target marker.

It does **not** yet demonstrate fully autonomous OCR localization over an unrestricted screenshot.

## 5. Serialized sizes

The coarse map has 24×18 = 432 raster symbols before protocol header/legend.

Detailed crop payload lengths:
- ACTIVE28-01: 2,951 chars;
- ACTIVE28-02: 1,713 chars;
- ACTIVE28-03: 3,084 chars;
- ACTIVE28-04: 1,816 chars;
- ACTIVE28-05: 3,015 chars;
- ACTIVE28-06: 1,779 chars;
- ACTIVE28-07: 2,951 chars;
- ACTIVE28-08: 1,770 chars.

Mean detailed crop length: 2,384.9 characters.
Mean coarse map plus crop: approximately 2,816.9 characters, excluding additional request/response protocol overhead.

These are character counts, not tokenizer token counts. The current panel ROI is a relatively large half-screen crop, so this round does not yet show that the full active text-reading pipeline is more compact than a full-screen serialization.

## 6. Interpretation

1. The model selected the task-relevant panel from a coarse global map without seeing the glyphs: 8/8.
2. It interpreted the local pixel text and active-state pattern at the known button rows: 8/8.
3. It distinguished repeated SAVE labels by their active state and selected the correct associated marker: 8/8.
4. The hidden key and predictions were separated; the key commitment verified after freezing.
5. The main remaining localization issue is finding the text-bearing button rows inside the requested panel without renderer-supplied crop positions.

## 7. Next high-impact experiment

The next step should remove the fixed button-row localization:

1. Give the model the selected panel crop only, without any control-row boxes.
2. Ask it to infer all button boundaries from the low-level raster.
3. Let it request one or more narrow text ROIs by coordinates.
4. Reveal only the requested glyph patches.
5. Randomize button spacing, width, vertical positions, font size, and text.
6. Include similar labels, repeated labels, clipping, and distractors.
7. Compare direct full-panel RR1/VR1 decoding against model-selected local text patches.
8. Add an OCR baseline as a separate channel, but do not reveal OCR output in the pixel-only arm.

This will test whether the model can autonomously find text in a screen representation, rather than only read text once the correct patch has been handed to it.

## 8. Conclusion

In this staged eight-scene test, the model selected the task panel from a text-free coarse map and then read local pixel-glyph/state evidence at the known control rows, correctly selecting the active SAVE marker with exact coordinates in all eight scenes.

The result extends the active visual channel toward text-bearing controls, but the fixed row-position glyph extraction remains an oracle aid. The next experiment removes that aid and tests autonomous text-region localization within the panel.
