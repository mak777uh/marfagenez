# Round 040 — frozen Stage-A local-view requests

Date: 2026-12-26  
Status: requests frozen from the global generic component inventory, before any local mask or label view.  
Parent protocol: [round-040-preregistration.md](round-040-preregistration.md).

Coordinates are half-open `[x0,x1) × [y0,y1)` in the original 120×88 raster. Requests were selected by geometric salience only: two largest elongated components per screen, with a small fixed margin. Component IDs are serialization indices, not semantic names.

| Screen | Selected generic components | First ROI | Second ROI |
|---|---|---|---|
| R40-08 | C10, C01 | [3,58) × [45,79) | [5,59) × [4,37) |
| R40-12 | C01, C10 | [2,56) × [5,41) | [4,54) × [46,79) |
| R40-09 | C00, C01 | [2,56) × [4,36) | [62,114) × [4,37) |
| R40-02 | C00, C11 | [65,116) × [3,38) | [64,117) × [48,80) |
| R40-10 | C01, C11 | [2,55) × [5,40) | [61,115) × [45,77) |
| R40-06 | C10, C00 | [2,56) × [46,79) | [5,57) × [3,37) |
| R40-03 | C00, C10 | [2,56) × [6,42) | [3,58) × [44,78) |
| R40-07 | C10, C00 | [64,119) × [47,80) | [64,116) × [3,37) |
| R40-01 | C01, C00 | [61,112) × [6,42) | [2,54) × [4,38) |
| R40-04 | C10, C11 | [5,59) × [45,81) | [65,118) × [45,78) |
| R40-05 | C01, C00 | [61,113) × [5,41) | [3,56) × [2,35) |
| R40-11 | C01, C10 | [65,120) × [3,39) | [5,59) × [45,78) |

## Frozen request budget

- Two ROIs per screen; 24 total.
- No semantic labels, active counts, task classes, target coordinates, or control metadata have been viewed.
- After CC-TILES first view, freeze active-label readings and provisional action. The receiver may then request an alternate CC-RUNS view for up to two ROIs per screen.