# Visual Screen Language — Round 023: Variable Layout and Four Visual State-Cue Families

Date: 2026-12-26

## Purpose

This round broadens the mini-GUI grounding tests beyond a repeated three-control column. It varies control count, spacing, widths, panel side, and visual encoding of active/inactive state.

Four cue families:
1. cyan versus gray fill;
2. solid versus hatched interior texture;
3. double versus single outline;
4. filled versus hollow-center 3×3 icon.

The task is to find the orange marker below the lowest ACTIVE control in a named panel and click only if fully visible. Otherwise REVIEW.

Detector metadata has varying confidence and is sometimes inconsistent with the visual cue. The model receives the visual legend, the control boxes/cues, detector report, candidate marker boxes, and any visible overlay.

This is a protocol-known text-only geometric grounding test. It is not end-to-end screenshot/OCR.

## 1. Hidden test protocol

- 12 independent synthetic interfaces.
- Canvas: 128×96.
- Variable 3–5 controls per panel, variable vertical gaps and widths.
- Four visual state-cue families, three scenes per family.
- Random left/right task panel.
- Orange target and decoy markers, with optional overlay.
- Fresh generator seed was used.
- Model predictions were frozen before answer-key scoring.
- Hidden-key SHA-256 commitment:

a658411f22c07566cad324d3bb55fc7ddc080c1f7ee84f27a481851c617f31cd

The commitment was recomputed from the deterministic generator state and matched.

## 2. Frozen predictions

| ID | Cue | Predicted anchor | Decision | Predicted click |
|---|---|---:|---|---:|
| V01 | Color fill | 3 | REVIEW | — |
| V02 | Texture | 1 | CLICK | (23,39) |
| V03 | Double/single border | 4 | CLICK | (23,78) |
| V04 | 3×3 icon | 4 | CLICK | (30,80) |
| V05 | Color fill | 3 | CLICK | (82,65) |
| V06 | Texture | 2 | CLICK | (24,51) |
| V07 | Double/single border | 1 | CLICK | (17,38) |
| V08 | 3×3 icon | 3 | CLICK | (89,63) |
| V09 | Color fill | 4 | REVIEW | — |
| V10 | Texture | 2 | REVIEW | — |
| V11 | Double/single border | 3 | REVIEW | — |
| V12 | 3×3 icon | 3 | CLICK | (30,65) |

## 3. Revealed scoring and generator defect

The hidden key contains four scenes per mode:
- visible target: 4;
- partial overlay: 4;
- absent target: 4.

All 12 anchor predictions matched the generator's actual lowest active control.

The target decision scores must be split:

| Subset | Correct | Total | Notes |
|---|---:|---:|---|
| Visible targets | 4 | 4 | All exact target centers |
| Partially occluded targets | 4 | 4 | All REVIEW |
| Absent targets | Not scorable | 4 | Generator defect |
| Anchor selection | 12 | 12 | All correct |

### Critical generator defect

In the four absent-mode cases, the generator set target_exists=False and stored target_box=None, but it still included the computed target box in the candidate_boxes array shown to the model. In effect, the prompt disclosed an orange candidate exactly where the target would have been, even though the hidden key called the target absent.

This makes those four absence labels unobservable and invalid for false-click scoring. The model clicked those candidates based on the visible geometry, which is a reasonable interpretation of the supplied signal. These cases are excluded rather than counted as model errors.

For the remaining eight valid cases (visible + partial), all decisions were correct:
- 4/4 visible targets clicked at exact center;
- 4/4 partial targets rejected;
- anchor selection correct in all 8.

The invalid absence cases and the defect are preserved in this report to prevent overstating results.

## 4. Interpretation

1. Anchor selection transferred across four visual state-cue families in this small sample.
2. Variable control counts, widths, and panel sides did not break the tested relational reasoning.
3. The 4 visible and 4 partial cases were correctly classified.
4. The absence condition was not validly tested because a target-position marker leaked into the visible candidate list.
5. The experiment is not end-to-end visual perception: boxes and state-cue encodings were presented as text, and the cue legend was provided.
6. The 12-scene sample is too small to estimate general reliability.

## 5. Updated findings

Keep:
- multiple independent state-cue families (color, texture, border, icon);
- variable control geometry;
- explicit local spatial evidence;
- target/decoy relation tasks.

Do not claim:
- valid absence detection from this round;
- end-to-end OCR or screenshot interpretation;
- spontaneous general anomaly detection;
- transfer to arbitrary layouts.

## 6. Next high-impact experiment

The next generator version must draw and serialize only markers that actually exist. In absent scenes, it must omit the target marker entirely, retaining only decoys. The answer key must be committed before predictions, and the serialized candidate list must be generated from the same rendered object list that produces the visible raster.

Use 16 scenes, balanced across:
- visible;
- partial occlusion;
- full occlusion;
- absent.

Retain four cue families and variable layouts. Randomize detector reliability and confidence. Do not tell the model that metadata is sometimes wrong. Score:
- anchor selection;
- target decision;
- exact center / click containment;
- false-click rate on absent/full-occlusion cases;
- abstention calibration;
- whether the model requests more local detail when unsure.

## 7. Conclusion

In Round 023 the model selected the correct anchor in all 12 varied-layout cases. It correctly clicked all four truly visible targets and reviewed all four partially covered targets. Four absence cases were invalidated by an encoder/generator leakage bug and are not scored.

The next experiment repairs that specific defect rather than treating an unobservable hidden label as a model failure.
