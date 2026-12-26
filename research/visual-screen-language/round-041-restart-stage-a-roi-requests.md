# Round 041 replacement — frozen Stage-A ROI requests

Date: 2026-12-26  
Status: requests frozen from the replacement batch's geometry-only inventory, before any local component tiles or label inspection.  
Parent: [round-041-restart-preregistration.md](round-041-restart-preregistration.md).

Coordinates are half-open `[x0,x1) × [y0,y1)` in the 128×92 source raster. For each scene, the receiver selected the two highest-area generic components, then expanded each bounding box by a fixed three-pixel margin. Component IDs are deterministic serialization indices only; the encoder supplies no active/button/text class.

| Screen | Selected generic components | First ROI | Second ROI |
|---|---|---|---|
| R41B-16 | C00, C10 | [64,122) × [4,41) | [3,58) × [46,83) |
| R41B-18 | C00, C01 | [1,58) × [1,39) | [65,119) × [3,40) |
| R41B-01 | C00, C10 | [67,123) × [1,39) | [68,123) × [46,82) |
| R41B-09 | C10, C00 | [64,123) × [47,80) | [67,125) × [1,34) |
| R41B-02 | C00, C10 | [4,62) × [2,39) | [2,59) × [49,86) |
| R41B-13 | C01, C09 | [68,122) × [5,38) | [3,58) × [46,81) |
| R41B-14 | C00, C10 | [1,59) × [3,39) | [3,58) × [48,83) |
| R41B-10 | C00, C01 | [64,118) × [2,38) | [2,57) × [5,40) |
| R41B-03 | C09, C01 | [0,55) × [47,84) | [66,121) × [1,34) |
| R41B-15 | C00, C11 | [1,60) × [2,39) | [2,57) × [48,81) |
| R41B-06 | C10, C00 | [0,55) × [49,85) | [0,57) × [4,37) |
| R41B-05 | C11, C00 | [68,125) × [49,84) | [3,61) × [3,37) |
| R41B-07 | C10, C00 | [1,57) × [47,82) | [64,119) × [1,34) |
| R41B-08 | C11, C10 | [66,120) × [49,84) | [2,56) × [46,79) |
| R41B-11 | C00, C11 | [65,121) × [2,37) | [64,121) × [49,83) |
| R41B-17 | C00, C11 | [65,123) × [2,36) | [2,56) × [50,84) |
| R41B-04 | C00, C01 | [67,123) × [4,42) | [2,61) × [5,39) |
| R41B-12 | C11, C00 | [64,122) × [50,88) | [68,124) × [4,37) |

## Frozen request budget

- Two regions per screen; 36 total.
- The only selection rule was largest generic component area and a fixed geometric margin. No label, active-state, task-class, target-coordinate, or hidden-key data was accessed for the request.
- After Stage-B tiles, the model must freeze active positions, two labels, and its baseline action. Stage C then returns CC-RUNS for both selected regions on every screen.