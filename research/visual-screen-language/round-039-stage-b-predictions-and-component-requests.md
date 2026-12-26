# Round 039 — frozen Stage-B predictions and component-ID zoom requests

Date: 2026-12-26  
Status: interim predictions and exact component requests frozen after first-pass ROI tiles, before any Stage-C zoom or key reveal.  
Parent protocol: [round-039-preregistration.md](round-039-preregistration.md).

## Interim Stage-B predictions

| Scene | Predicted active positions | Interim active-label reading | Interim action |
|---|---|---|---|
| R39-29 | BL, BR | UNKNOWN / UNKNOWN | REVIEW |
| R39-28 | TR, BL | UNKNOWN / UNKNOWN | REVIEW |
| R39-23 | TR, BR | SAVE / UNKNOWN | CLICK TR |
| R39-02 | TR, BR | SAVE / SAVE | REVIEW (two matches) |
| R39-04 | TR, BR | UNKNOWN / SAVE | REVIEW (other label unresolved) |
| R39-24 | TL, BR | UNKNOWN / UNKNOWN | REVIEW |

These are provisional, not final scores. UNKNOWN is an explicit abstention. No key fields have been revealed.

## Exact component IDs requested for 2× refinement

The model requests up to three generic component IDs per scene, based on local component-shape uncertainty. The encoder must return only the named components, preserving absolute origin and mask; it must not add surrounding frame components or infer which IDs represent letters.

| Scene | Requested component IDs |
|---|---|
| R39-29 | C15, C17, C19 |
| R39-28 | C07, C14, C16 |
| R39-23 | C06, C07, C17 |
| R39-02 | C07, C08, C19 |
| R39-04 | C12, C13, C25 |
| R39-24 | C04, C14, C17 |

Total: 18 selected components (three per scene). No large rectangular frame component is requested for zoom. No per-character crop or text detector is used.