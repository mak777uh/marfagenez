# Round 038 — frozen Stage-A ROI requests

Date: 2026-12-26  
Status: requests frozen from global component inventories, before local ROI detail or answer-key reveal.  
Parent protocol: [round-038-preregistration.md](round-038-preregistration.md).

## Selection rule used by the receiver

Inspect only the generic global component records. Request local detail around the two most prominent elongated, high-area frame-like components in each screen. Use bounded windows with original screen coordinates and include the whole component region plus a small margin. This is a geometry-driven uncertainty-reduction policy; it does not use labels, active-position ground truth, hidden task class, or object/semantic tags.

ROI coordinates below are half-open: [x0,x1) × [y0,y1). Maximum dimensions are 56×36 pixels.

| Scene | First ROI `[x0,x1) × [y0,y1)` | Second ROI `[x0,x1) × [y0,y1)` | Generic geometric reason |
|---|---|---|---|
| R38-01 | [65,115) × [4,37) | [6,56) × [50,82) | Two dominant elongated component bounds, one upper-right and one lower-left. |
| R38-12 | [7,54) × [3,33) | [66,114) × [49,83) | Two dominant elongated component bounds, one upper-left and one lower-right. |
| R38-03 | [65,116) × [6,36) | [4,56) × [50,81) | Two dominant elongated component bounds, one upper-right and one lower-left. |
| R38-20 | [66,117) × [8,40) | [66,118) × [51,82) | Two dominant elongated component bounds on the right side, upper and lower. |
| R38-29 | [65,114) × [4,36) | [6,56) × [51,80) | Two dominant elongated component bounds, one upper-right and one lower-left. |
| R38-19 | [67,114) × [5,37) | [67,114) × [51,84) | Two dominant elongated component bounds on the right side, upper and lower. |

## Frozen request budget

- First-pass ROI requests: 12 total (two per screen).
- No Stage-B detail has been viewed at the time of this freeze.
- At most one additional refinement request per scene remains available after inspecting the first-pass details.
- No label transcription, active-state prediction, click decision, or target coordinate is committed yet; those must be frozen after ROI detail and before key reveal.

## Integrity note

The coordinates were selected from the global component inventory only. The receiver has not seen the local binary tiles, labels, active positions, hidden mode assignments, boxes, centers, or answer-key metadata. This remains a same-context self-test, not an independent API run.