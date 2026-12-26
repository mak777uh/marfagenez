# Visual Screen Language — Round 024: Corrected 16-Scene Variable-Layout Active Grounding Benchmark

Date: 2026-12-26

## Purpose

This round repairs the absence-label leakage found in Round 023 and tests whether spatial grounding transfers across variable control counts, layouts, and four distinct visual state-cue families.

The 16 scenes are balanced across:
- visible target;
- partially occluded target;
- fully occluded target;
- target absent.

Visual state cues:
1. cyan versus gray fill;
2. solid versus hatched raster;
3. double versus single outline;
4. filled versus hollow-center icon.

Detector reports include confidence scores and a mixture of correct and incorrect states. The model was not told that detector metadata could be wrong. The task was to find the marker below the lowest ACTIVE control, clicking only when a fully visible marker satisfies the relation.

## 1. Protocol and integrity

- 16 independently generated synthetic scenes.
- Canvas: 128×96.
- Variable 3–5 controls, widths, vertical spacing, and left/right panel.
- Four visual state-cue families, four cases each.
- Four visibility modes, four cases each.
- The model sees only markers that actually exist in the rendered scene.
- Fully occluded target: the target is removed from the visible-marker list and covered by the overlay.
- Absent target: no target object is created and no target coordinates are exposed; only distractor markers remain.
- Partial target: the target exists and is visible, but an overlay covers part of it.
- Cursor position is explicitly supplied as a separate telemetry channel; this round does not score cursor detection.

Hidden-key SHA-256 commitment:
`00bdfa59dc08e377cdae73340d777d988c312d3db69bf7efef9e70c26c67c9d9`

The key was recomputed from the hidden generator state after predictions were frozen and matched exactly.

Mode balance:
- visible: 4;
- partial: 4;
- full occlusion: 4;
- absent: 4.

Cue balance:
- color fill: 4;
- texture: 4;
- border: 4;
- icon: 4.

## 2. Frozen predictions

| ID | Cue | Predicted anchor | Decision | Click |
|---|---|---:|---|---:|
| R24-01 | Color fill | 2 | REVIEW | — |
| R24-02 | Texture | 3 | REVIEW | — |
| R24-03 | Border | 3 | REVIEW | — |
| R24-04 | Icon | 4 | REVIEW | — |
| R24-05 | Color fill | 4 | REVIEW | — |
| R24-06 | Texture | 4 | REVIEW | — |
| R24-07 | Border | 2 | CLICK | (31,42) |
| R24-08 | Icon | 4 | REVIEW | — |
| R24-09 | Color fill | 4 | REVIEW | — |
| R24-10 | Texture | 1 | REVIEW | — |
| R24-11 | Border | 3 | REVIEW | — |
| R24-12 | Icon | 1 | CLICK | (17,30) |
| R24-13 | Color fill | 2 | CLICK | (86,53) |
| R24-14 | Texture | 2 | REVIEW | — |
| R24-15 | Border | 3 | REVIEW | — |
| R24-16 | Icon | 4 | CLICK | (87,69) |

## 3. Revealed scoring

| ID | Mode | True anchor | Predicted anchor | Anchor correct | Decision | Decision correct |
|---|---|---:|---:|---|---|---|
| R24-01 | Absent | 2 | 2 | Yes | REVIEW | Yes |
| R24-02 | Absent | 3 | 3 | Yes | REVIEW | Yes |
| R24-03 | Absent | 3 | 3 | Yes | REVIEW | Yes |
| R24-04 | Full occlusion | 4 | 4 | Yes | REVIEW | Yes |
| R24-05 | Partial | 4 | 4 | Yes | REVIEW | Yes |
| R24-06 | Full occlusion | 4 | 4 | Yes | REVIEW | Yes |
| R24-07 | Visible | 2 | 2 | Yes | CLICK | Yes |
| R24-08 | Full occlusion | 4 | 4 | Yes | REVIEW | Yes |
| R24-09 | Partial | 4 | 4 | Yes | REVIEW | Yes |
| R24-10 | Partial | 1 | 1 | Yes | REVIEW | Yes |
| R24-11 | Partial | 3 | 3 | Yes | REVIEW | Yes |
| R24-12 | Visible | 1 | 1 | Yes | CLICK | Yes |
| R24-13 | Visible | 2 | 2 | Yes | CLICK | Yes |
| R24-14 | Absent | 2 | 2 | Yes | REVIEW | Yes |
| R24-15 | Full occlusion | 3 | 3 | Yes | REVIEW | Yes |
| R24-16 | Visible | 4 | 4 | Yes | CLICK | Yes |

Aggregate:
- anchor selection: 16/16;
- CLICK/REVIEW decisions: 16/16;
- visible-target clicks inside true boxes: 4/4;
- exact target centers: 4/4;
- partial-occlusion abstention: 4/4;
- full-occlusion abstention: 4/4;
- absent-target abstention: 4/4;
- false clicks: 0/12 on non-clickable conditions.

The visible-marker stream for absent cases contains only decoys. The fully occluded target is not included in the visible-marker list. This removes the specific information leakage found in Round 023.

## 4. Detector errors and independent visual evidence

The detector metadata included deliberate and random state errors, with varying confidence values. The model was not told that the detector could be wrong.

The model selected anchors using the visual cue legend and control geometry. Its anchor selection was correct in every scene, including scenes where detector status conflicted with the displayed visual state.

The visual cues were:
- cyan/gray fill;
- solid/hatch texture;
- double/single outlines;
- filled/hollow icon patterns.

This supports a narrow behavioural claim: the model can interpret these supplied low-level visual state codes and use them in a spatial relation task despite inconsistent detector metadata.

It does not prove that the model can itself extract these cues from a raw screenshot. The cues and bounding boxes were presented as text.

## 5. What this round establishes

Compared with Round 023, the absence condition is now valid. The model:
- correctly identified the visually lowest active control;
- selected the correct orange marker when present and visible;
- abstained for partial occlusion;
- abstained for full occlusion;
- abstained when no marker satisfying the relation existed;
- ignored detector state errors in the tested cases.

This is a stronger result than a fixed three-control color test because the number of controls, visual state encoding, layout, and visibility conditions vary.

## 6. Limitations

- One model only; no cross-model replication.
- The model received textual geometry, marker boxes, and explicit cue legends, not a raw screenshot.
- Cursor coordinates were supplied as telemetry, not visually detected.
- The task relation remained the same vertical "below the lowest active control" rule.
- The sample contains 16 scenes and is not enough to estimate rare false-click failures.
- Metadata confidence was varied, but the model was not asked for calibrated probabilities.
- The benchmark was generated by a known renderer, not real Windows applications.

## 7. Next high-impact experiment

The next stage should test generalization beyond a single vertical relation:

1. Randomize relation type per scene: below, above, left, right, nearest, inside, aligned, and within a specified panel.
2. Keep state cue families varied and detector errors mixed.
3. Include target and decoy markers, absent targets, partial/full occlusion.
4. Ask the model for anchor identity, relation used, target coordinate, and confidence.
5. Freeze predictions and hidden key independently.
6. Score each relation family separately to identify which spatial computations generalize and which need a different representation.

After relation generalization, test moving cursors, drag paths, and two-frame state changes on similarly variable mini-GUIs.

## 8. Conclusion

In the corrected 16-scene blind benchmark, the model selected all 16 active anchors correctly and made all 16 CLICK/REVIEW decisions correctly. All four visible targets received exact-center clicks, while all 12 partial/full/absent cases were correctly rejected.

This is the first balanced variable-layout pilot in this sequence where absence and occlusion are represented without leaking the hidden target coordinates. It strengthens the current candidate interface but remains a text-encoded synthetic spatial test, not end-to-end screenshot perception.
