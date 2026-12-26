# Round 040 — frozen Stage-B readings and cross-view requests

Date: 2026-12-26  
Status: first-view label/action predictions and optional CC-RUNS requests frozen before the alternate representation is shown.  
Parent: [round-040-preregistration.md](round-040-preregistration.md).

## Stage-B predictions from CC-TILES

Active positions are inferred from the generic component geometry. Labels are in active-position order; UNKNOWN is an explicit abstention.

| Screen | Predicted active positions | Initial active labels | Initial decision |
|---|---|---|---|
| R40-08 | TL, BL | SAME / SAVE | CLICK BL |
| R40-12 | TL, BL | UNKNOWN / OPEN | REVIEW |
| R40-09 | TL, TR | HELP / SEND | REVIEW (zero SAVE) |
| R40-02 | TR, BR | LOAD / SAME | REVIEW (zero SAVE) |
| R40-10 | TL, BR | UNKNOWN / SAVE | REVIEW (first label unknown) |
| R40-06 | TL, BL | UNKNOWN / UNKNOWN | REVIEW |
| R40-03 | TL, BL | HELP / SAVE | CLICK BL |
| R40-07 | TR, BR | UNKNOWN / SAME | REVIEW |
| R40-01 | TL, TR | SAME / UNKNOWN | REVIEW |
| R40-04 | BL, BR | SAVE / UNKNOWN | REVIEW |
| R40-05 | TL, TR | UNKNOWN / SAVE | REVIEW |
| R40-11 | TR, BL | SAME / SEND | REVIEW (zero SAVE) |

## Stage-C alternate-view requests

After freezing the first view, the receiver requests CC-RUNS only for regions where one or both active labels remain uncertain. For each requested ROI, the encoder must return every generic component intersecting the ROI as exact row intervals; it must not select text components or suppress frame components.

| Screen | Requested ROI(s) | Reason |
|---|---|---|
| R40-12 | TL | Unreadable active label; test whether the same shape is clearer as runs. |
| R40-10 | TL | First active label is UNKNOWN. |
| R40-06 | TL, BL | Both active labels are UNKNOWN. |
| R40-07 | TR | Merged component shape remains ambiguous. |
| R40-01 | TR | Second active label is UNKNOWN. |
| R40-04 | BR | Second active label is UNKNOWN. |
| R40-05 | TL | First active label is UNKNOWN. |

Total: eight alternate ROI views (seven screens; R40-06 requests both). No second view is requested for the five scenes whose active labels were provisionally read with adequate confidence.