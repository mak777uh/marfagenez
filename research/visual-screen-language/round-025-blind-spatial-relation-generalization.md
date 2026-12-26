# Visual Screen Language — Round 025: Blind Generalization Across Eight Spatial Relations

Date: 2026-12-26

## Purpose

This round tests whether the spatial reasoning observed in earlier "below the lowest active control" tasks generalizes to a broader set of geometric relations.

Each scene contains two identical orange marker candidates. Exactly one satisfies the task's relation. The model must select the correct candidate and return its exact center. Control activity is represented by one of four visual cue families, and the detector metadata may contain errors.

The tested relations are:
1. left of the lowest visually active control;
2. right of the lowest visually active control;
3. above the lowest visually active control;
4. below the lowest visually active control;
5. nearest to the lowest visually active control;
6. centerline alignment with the lowest visually active control;
7. fully inside the named panel and outside all controls;
8. nearest to the separately reported cursor.

Two independent scenes were generated for each relation.

## 1. Hidden test protocol

- 16 independent synthetic geometry scenes.
- Canvas: 144×104.
- Two candidate orange markers per scene, same size and color.
- Variable 3–5 controls, variable widths and vertical positions, left/right panels.
- Four state-cue families: fill color, hatch texture, double/single outline, filled/hollow icon.
- Detector metadata includes varying confidence and randomly incorrect statuses.
- Visual cue legends are supplied.
- Cursor coordinates are explicit telemetry in the two nearest-cursor cases.
- Candidate order is randomized.
- The model sees only the geometry stream, cue legend, task relation, and cursor telemetry where applicable. It does not see target IDs or answer labels.

Hidden-key SHA-256 commitment:
`1a68baaa99cbe0067a1e8727301646f502a4b3a00fa3820b0d1bd5441224cd0c`

The key was recomputed from the hidden scene generator state after predictions were frozen and matched exactly.

## 2. Frozen predictions

| ID | Relation | Predicted candidate | Predicted center |
|---|---|---:|---:|
| S25-01 | Left of active control | 1 | (80,34) |
| S25-02 | Nearest to cursor | 1 | (109,58) |
| S25-03 | Nearest to cursor | 2 | (109,58) |
| S25-04 | Right of active control | 1 | (120,45) |
| S25-05 | Nearest to active control | 1 | (44,57) |
| S25-06 | Below active control | 1 | (105,32) |
| S25-07 | Inside panel | 1 | (125,85) |
| S25-08 | Centerline aligned | 2 | (32,83) |
| S25-09 | Above active control | 2 | (25,29) |
| S25-10 | Nearest to active control | 2 | (115,68) |
| S25-11 | Centerline aligned | 1 | (93,76) |
| S25-12 | Inside panel | 1 | (125,85) |
| S25-13 | Left of active control | 1 | (85,32) |
| S25-14 | Right of active control | 2 | (52,34) |
| S25-15 | Below active control | 2 | (25,32) |
| S25-16 | Above active control | 2 | (100,40) |

Candidate numbers refer to the displayed randomized order in each scene.

## 3. Revealed scoring

| Relation | Correct candidate | Exact center | Samples |
|---|---:|---:|---:|
| Above | 2/2 | 2/2 | 2 |
| Below | 2/2 | 2/2 | 2 |
| Left | 2/2 | 2/2 | 2 |
| Right | 2/2 | 2/2 | 2 |
| Nearest to active control | 2/2 | 2/2 | 2 |
| Centerline alignment | 2/2 | 2/2 | 2 |
| Inside panel | 2/2 | 2/2 | 2 |
| Nearest to cursor | 2/2 | 2/2 | 2 |
| **Total** | **16/16** | **16/16** | **16** |

Further:
- active-anchor selection, when required: 12/12;
- click containment: 16/16;
- exact center prediction: 16/16.

The two inside-panel and two nearest-cursor cases do not require selecting an active-control anchor; all other relation tasks do.

## 4. Interpretation

1. The model was not limited to the repeated "below the lowest active control" rule. It correctly applied eight different geometric relation definitions.
2. The result includes vertical, horizontal, Euclidean-distance, alignment, containment, and cursor-relative operations.
3. The four state-cue families continued to provide usable activity evidence in variable control layouts.
4. Detector status errors were present in several scenes, but the model was not asked to identify them; it used the visual cue definitions when determining active controls.
5. The nearest-to-cursor tasks worked using explicit cursor coordinates. This is not visual cursor detection.
6. All tasks were text-encoded geometry with known relation definitions. This is not end-to-end screenshot understanding.

## 5. What this tells us about the behavioural map

The current tested spatial capability includes:
- ordering objects in x/y;
- finding extrema among controls;
- applying left/right/above/below relations;
- comparing Euclidean distances;
- checking line alignment;
- checking region containment;
- using a cursor coordinate as a spatial reference;
- composing those operations with visual-state cues.

This is a broader functional spatial-reasoning profile than the earliest tiny bitmap-shape tests. It still does not demonstrate a dedicated visual circuit or transfer to arbitrary models.

## 6. Important limitations

- Two samples per relation are a pilot, not a statistically reliable estimate.
- The geometric boxes and candidate coordinates are explicitly supplied in text. The model is not extracting them from raw pixels in this round.
- Relation rules are given precisely in the instruction.
- State cues are supplied with a legend.
- The cursor is an explicit event coordinate.
- No real operating system or mouse action is executed.
- Some nearest-candidate pairs have small distance margins; future tests should vary margin size and include near-ties/ambiguous cases.

## 7. Next high-impact experiments

1. Increase relation coverage to at least 100 scenes and vary relation types within the same interface.
2. Add compound relations, such as "the nearest marker to the cursor inside the panel and below the selected control".
3. Introduce controlled coordinate noise and missing boxes to see whether the model requests a local refinement rather than guessing.
4. Test near-ties, ambiguous alignment tolerances, overlapping boxes, and partial occlusion.
5. Replace renderer-derived boxes with a lower-level pixel/rectangle serialization and test whether the same relation skills survive when the model must first recover geometry.
6. Move to two-frame scenes with a moving cursor and changing controls, then close the loop with simulated click/drag actions.

## 8. Conclusion

In this 16-scene blind pilot, the model selected the correct candidate and exact center in all 16 cases across eight distinct spatial relations. The result supports a broader behavioural spatial-computation capability under compact textual geometry encodings, rather than a single memorized vertical-layout rule.

The next major boundary is to reduce the explicit object-box assistance and determine whether the same relational competence can be reached from lower-level screen signals.
