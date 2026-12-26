# Round 039 — frozen Stage-A ROI requests

Date: 2026-12-26  
Status: requests frozen from the global component inventory, before any local ROI tiles or key reveal.  
Parent protocol: [round-039-preregistration.md](round-039-preregistration.md).

Coordinates are half-open `[x0,x1) × [y0,y1)` in the original 120×88 screen. The receiver requests the two dominant elongated frame-like components by area and geometric extent. No semantic labels or active-state values were supplied.

| Scene | ROI 1 | ROI 2 |
|---|---|---|
| R39-29 | [5,57) × [51,83) | [65,112) × [51,83) |
| R39-28 | [69,117) × [9,41) | [4,53) × [48,77) |
| R39-23 | [66,115) × [8,39) | [66,116) × [50,82) |
| R39-02 | [63,112) × [8,41) | [63,112) × [48,78) |
| R39-04 | [68,118) × [6,38) | [68,118) × [49,80) |
| R39-24 | [4,51) × [7,39) | [63,112) × [51,84) |

## Frozen first-stage request budget

- Two ROIs per screen; 12 total.
- No local masks, glyph shapes, labels, or answer-key metadata have been viewed at this stage.
- After receiving the local tiles, the model must freeze its interim labels/states/actions and choose up to three exact generic component IDs per scene for optional 2× refinement.
- Component-ID requests may be empty; zoom is not mandatory.