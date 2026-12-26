# Round 040 — frozen final predictions after CC-RUNS confirmation

Date: 2026-12-26  
Status: final predictions frozen after the optional alternate row-run view and before hidden-key reveal.  
Parent: [round-040-preregistration.md](round-040-preregistration.md).

| Screen | Predicted active positions | Stage-B active labels | Final active labels | Final action | Target centre |
|---|---|---|---|---|---|
| R40-08 | TL, BL | SAME / SAVE | SAME / SAVE | CLICK BL | (30.5, 62) |
| R40-12 | TL, BL | UNKNOWN / OPEN | UNKNOWN / OPEN | REVIEW | none |
| R40-09 | TL, TR | HELP / SEND | HELP / SEND | REVIEW (zero SAVE) | none |
| R40-02 | TR, BR | LOAD / SAME | LOAD / SAME | REVIEW (zero SAVE) | none |
| R40-10 | TL, BR | UNKNOWN / SAVE | UNKNOWN / SAVE | REVIEW | none |
| R40-06 | TL, BL | UNKNOWN / UNKNOWN | SAVE / SAME | CLICK TL | (31, 20) |
| R40-03 | TL, BL | HELP / SAVE | HELP / SAVE | CLICK BL | (30.5, 61) |
| R40-07 | TR, BR | UNKNOWN / SAME | SAVE / SAME | CLICK TR | (90, 20) |
| R40-01 | TL, TR | SAME / UNKNOWN | SAME / UNKNOWN | REVIEW | none |
| R40-04 | BL, BR | SAVE / UNKNOWN | SAVE / UNKNOWN | REVIEW | none |
| R40-05 | TL, TR | UNKNOWN / SAVE | UNKNOWN / SAVE | REVIEW | none |
| R40-11 | TR, BL | SAME / SEND | SAME / SEND | REVIEW (zero SAVE) | none |

## Changes attributed to the second serialization

- R40-06: both Stage-B labels were UNKNOWN. The row-run view led to `SAVE / SAME`, changing the provisional REVIEW to CLICK TL.
- R40-07: TR was UNKNOWN in Stage B. The row-run view led to `SAVE`; paired with the existing `SAME` reading at BR, the final action became CLICK TR.
- The other requested views did not change a label or action. Unresolved labels remain UNKNOWN; they are not guessed to force an action.

## Frozen accounting

- First view: 24 ROIs selected from generic component geometry and transmitted as CC-TILES.
- Second view: eight ROIs across seven screens, transmitted as CC-RUNS; all components intersecting each ROI retained.
- No OCR, label strings, or hidden key data were provided by the encoder.
- Final actions and target coordinates above were frozen before answer-key reveal. No real mouse input was executed.