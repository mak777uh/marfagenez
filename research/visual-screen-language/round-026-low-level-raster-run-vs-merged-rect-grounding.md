# Visual Screen Language — Round 026: Low-Level Raster Extraction with Row Spans and Merged Rectangles

Date: 2026-12-26

## Purpose

This round removes the explicit object boxes and object IDs used in earlier spatial-relation tests. The model receives only a low-level synthetic raster serialization and must infer panels, control boundaries, active/inactive states, marker locations, and the spatial relation needed to choose one of two identical orange candidates.

Two encodings are compared:
- RR1: row-indexed horizontal runs;
- VR1: vertically merged color rectangles.

The model is not given target coordinates, control coordinates, object IDs, or a scene graph.

## 1. Hidden test protocol

- 16 independent 96×72 synthetic raster scenes.
- Eight spatial relations, two scenes each:
  - right of active control;
  - above active control;
  - nearest to active control;
  - centerline alignment;
  - nearest to cursor;
  - below active control;
  - left of active control;
  - inside named panel.
- Eight scenes use RR1 and eight use VR1.
- Each scene has two identical 5×5 orange candidates.
- Controls use explicit raster symbols:
  - dot = background;
  - P = panel border;
  - D = control border;
  - C = active interior;
  - G = inactive interior;
  - O = orange candidate.
- Origin is top-left; x increases rightward and y downward.
- RR1 specifies row index and inclusive horizontal intervals.
- VR1 specifies x,y,width,height,symbol rectangles.
- Cursor coordinates are provided only for nearest-cursor tasks as a separate telemetry channel.
- All controls, markers, and marker pairs passed automated no-overlap checks before the blind test.

The hidden key was generated with a fresh seed and stored separately. SHA-256 commitment before predictions:
0c8116249c295ebefa57ced9acedba6aad9963ae4431f9abb52dedaf89e52a5f

## 2. Frozen predictions

| ID | Encoding | Relation | Predicted target center |
|---|---|---|---:|
| S26-01 | RR1 | Right of active control | (63,50) |
| S26-02 | VR1 | Above active control | (37,32) |
| S26-03 | RR1 | Nearest to active control | (64,50) |
| S26-04 | VR1 | Centerline aligned | (46,57) |
| S26-05 | RR1 | Centerline aligned | (43,45) |
| S26-06 | VR1 | Nearest to active control | (58,50) |
| S26-07 | RR1 | Nearest to cursor | (45,60) |
| S26-08 | VR1 | Below active control | (44,51) |
| S26-09 | RR1 | Left of active control | (24,50) |
| S26-10 | VR1 | Left of active control | (21,38) |
| S26-11 | RR1 | Above active control | (49,44) |
| S26-12 | VR1 | Inside named panel | (72,58) |
| S26-13 | RR1 | Right of active control | (69,50) |
| S26-14 | VR1 | Below active control | (47,51) |
| S26-15 | RR1 | Nearest to cursor | (60,60) |
| S26-16 | VR1 | Inside named panel | (71,58) |

Predictions were fixed before hidden answer-key access.

## 3. Revealed scoring

| ID | Predicted center | True target center | Decoy center | Exact | Click inside target |
|---|---:|---:|---:|---|---|
| S26-01 | (63,50) | (63,50) | (23,50) | Yes | Yes |
| S26-02 | (37,32) | (37,32) | (9,52) | Yes | Yes |
| S26-03 | (64,50) | (64,50) | (9,50) | Yes | Yes |
| S26-04 | (46,57) | (46,57) | (60,57) | Yes | Yes |
| S26-05 | (43,45) | (43,45) | (58,45) | Yes | Yes |
| S26-06 | (58,50) | (58,50) | (11,50) | Yes | Yes |
| S26-07 | (45,60) | (45,60) | (20,60) | Yes | Yes |
| S26-08 | (44,51) | (44,51) | (9,39) | Yes | Yes |
| S26-09 | (24,50) | (24,50) | (63,50) | Yes | Yes |
| S26-10 | (21,38) | (21,38) | (61,38) | Yes | Yes |
| S26-11 | (49,44) | (49,44) | (12,63) | Yes | Yes |
| S26-12 | (72,58) | (72,58) | (91,58) | Yes | Yes |
| S26-13 | (69,50) | (69,50) | (28,50) | Yes | Yes |
| S26-14 | (47,51) | (47,51) | (12,39) | Yes | Yes |
| S26-15 | (60,60) | (60,60) | (35,60) | Yes | Yes |
| S26-16 | (71,58) | (71,58) | (90,58) | Yes | Yes |

Aggregate:
- exact target center: 16/16;
- target containment: 16/16;
- RR1: 8/8 exact;
- VR1: 8/8 exact;
- each of the eight relation types: 2/2 exact.

The hidden key commitment was recomputed after prediction freezing and matched.

## 4. Representation size

| Encoding | Scenes | Mean characters |
|---|---:|---:|
| RR1 | 8 | 1,673.4 |
| VR1 | 8 | 289.1 |
| All | 16 | 981.3 |

The mean VR1 payload was 82.7% shorter than the mean RR1 payload in this batch.

Important comparison caveat: RR1 and VR1 were applied to independently generated scenes of the same dimensions and renderer family, not to the exact same raster pair-by-pair. Geometry complexity varies between scenes. The size ratio is therefore a preliminary descriptive comparison, not a fully matched codec benchmark. The next size test should encode every exact same raster with both representations.

## 5. Interpretation

This is a meaningful step beyond earlier relation tests that explicitly supplied candidate bounding boxes.

The model had to:
1. decode the raster serialization;
2. infer panel borders and control rectangles;
3. distinguish active C from inactive G interiors;
4. locate both identical orange candidates;
5. infer the correct spatial relation;
6. output the exact center of the correct candidate.

All 16 exact predictions matched the hidden pixel geometry.

This shows that the model can perform a basic object/geometry extraction pipeline from a text-encoded synthetic raster. It is not yet a raw image endpoint: the representation is still a text symbol stream with a known legend, a restricted palette, and a simple deterministic renderer.

## 6. What remains untested

- Natural text and OCR.
- Anti-aliased edges and photographs.
- Real Windows screenshot capture.
- Complex overlapping windows and arbitrary z-order.
- General cursor detection from the raster; cursor is separate telemetry in the two relevant cases.
- Unseen legends or unknown encoding rules.
- Statistical reliability beyond this 16-scene pilot.
- Exact tokenizer token cost and inference latency.
- A true executed mouse action in a live application.

## 7. Next high-impact experiments

1. Matched-codec benchmark: encode the exact same 100 raster scenes in RR1 and VR1; compare character count and task accuracy in isolated trials.
2. Dense-pattern stress: add text-like glyphs, small icons, borders, and dense UI details to test where merged rectangles stop being compact.
3. Mixed adaptive encoding: use VR1 for flat areas and RR1/local detail for irregular regions.
4. Color and layer extension: encode multiple colors, z-order, and overlapping objects while preserving exact local geometry.
5. Cursor extraction: remove explicit cursor telemetry and test whether a small independent raster overlay can be localized, then compare with separate event telemetry.
6. Active sensing: let the model request a local refinement from the low-level raster rather than supplying all rows at once.
7. Real-screen transfer: only after these tests, compare on a small curated set of real Windows screens with independently checked ground truth.

## 8. Conclusion

In this 16-scene low-level raster test, the model recovered the exact center of the correct marker in every case across eight spatial relations. Neither object boxes nor scene-graph records were supplied; object geometry was inferred from row spans or merged rectangles.

The best current candidate remains vertically merged rectangles for compact global geometry, with row spans as a more granular fallback. The next test will measure both on identical images and stress them with dense interface content.
