# Round 041 — frozen Stage-A ROI requests

Date: 2026-12-26  
Status: requests frozen from generic component geometry, before local tiles or label inspection.  
Parent: [round-041-preregistration.md](round-041-preregistration.md).

Coordinates are half-open `[x0,x1) × [y0,y1)` in the 128×92 screen. The receiver selects two largest elongated components from each generic inventory and expands their bounding boxes by a fixed three-pixel margin. IDs are serialization order only.

| Screen | Generic components | ROI 1 | ROI 2 |
|---|---|---|---|
| R41-16 | C10, C01 | [65,121) × [48,84) | [0,54) × [5,42) |
| R41-05 | C01, C10 | [3,58) × [3,41) | [64,118) × [46,81) |
| R41-03 | C10, C00 | [65,124) × [47,82) | [68,125) × [3,39) |
| R41-12 | C10, C00 | [64,118) × [49,83) | [65,121) × [2,38) |
| R41-11 | C00, C10 | [2,61) × [3,38) | [0,57) × [48,81) |
| R41-07 | C11, C00 | [66,120) × [49,87) | [2,58) × [2,38) |
| R41-10 | C10, C00 | [64,119) × [49,84) | [67,124) × [1,34) |
| R41-04 | C01, C00 | [64,123) × [4,39) | [3,60) × [4,38) |
| R41-06 | C10, C01 | [2,61) × [47,85) | [66,124) × [1,37) |
| R41-13 | C11, C00 | [67,122) × [49,84) | [4,61) × [2,35) |
| R41-14 | C00, C11 | [2,56) × [1,37) | [65,120) × [50,85) |
| R41-09 | C01, C10 | [65,124) × [4,39) | [64,123) × [46,79) |
| R41-18 | C11, C10 | [0,56) × [49,86) | [68,125) × [48,82) |
| R41-15 | C10, C09 | [67,126) × [48,81) | [0,54) × [47,81) |
| R41-08 | C10, C11 | [0,57) × [48,81) | [65,119) × [49,83) |
| R41-01 | C10, C09 | [66,123) × [49,85) | [4,63) × [48,81) |
| R41-17 | C10, C01 | [0,59) × [46,84) | [65,121) × [3,41) |
| R41-02 | C10, C09 | [66,122) × [48,84) | [3,59) × [46,81) |

## Frozen first-stage request budget

- Two local regions per screen; 36 total.
- No local masks, labels, active positions, hidden classes or target coordinates have been viewed.
- After the first view, freeze both active labels and baseline action. The mandatory second view will cover both active-control regions on every screen.

> **VOID — not part of scored evidence.** These requests refer to the seed-410126 dataset invalidated before scoring because contact-sheet images were viewed by the visual-capable assistant. Use only `round-041-restart-stage-a-roi-requests.md` for the replacement text-only batch.
