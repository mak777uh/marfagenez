# Round 038 — frozen second-pass refinement requests

Date: 2026-12-26  
Status: second-pass requests frozen after first-pass ROI tiles, before any magnified details or key reveal.  
Parent protocol: [round-038-preregistration.md](round-038-preregistration.md).

## Selection basis

Each selected scene has already received two first-pass ROIs chosen from the coarse component inventory. After examining only those generic component tiles, the receiver requests one 2× nearest-neighbour refinement of the least legible first-pass ROI. Every component in the requested region remains included; no glyph, word, or text-component selection occurs.

| Scene | Second-pass ROI `[x0,x1) × [y0,y1)` | Reason |
|---|---|---|
| R38-01 | [6,56) × [50,82) | First-pass letter clusters are not confidently separable; magnify the complete lower-left component region. |
| R38-12 | [7,54) × [3,33) | Top-left label remains ambiguous; magnify the complete component region. |
| R38-03 | [65,116) × [6,36) | Top-right glyph clusters remain ambiguous; bottom-left pattern is comparatively legible. |
| R38-20 | [66,118) × [51,82) | Verify the lower-right label before any unique-match click decision. |
| R38-29 | [6,56) × [51,80) | Lower-left glyph cluster remains ambiguous; magnify the full ROI. |
| R38-19 | [67,114) × [51,84) | Lower-right connected shape cluster is ambiguous; verify before final decision. |

## Frozen second-pass budget

- Six additional ROI details total, one per scene.
- Each is the already requested region, magnified 2× by nearest-neighbour replication of the binary component masks.
- All generic components in the region remain present; no per-letter crop or semantic grouping.
- No ground truth, labels, active positions, task classes, or target centers have been revealed.