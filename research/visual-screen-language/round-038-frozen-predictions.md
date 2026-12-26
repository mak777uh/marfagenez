# Round 038 — frozen final predictions before key reveal

Date: 2026-12-26  
Status: predictions frozen after Stage-B component tiles and the registered single 2× refinement per scene; before hidden-key reveal.  
Parent protocol: [round-038-preregistration.md](round-038-preregistration.md).

## Prediction table

Labels are listed in top-left, top-right, bottom-left, bottom-right order. UNKNOWN means the receiver is not willing to commit a transcription. Active positions are inferred from the global generic component geometry, not supplied by the encoder.

| Scene | Predicted labels (TL, TR, BL, BR) | Predicted active positions | Final action | Target centre |
|---|---|---|---|---|
| R38-01 | UNKNOWN / SAVE / SAVE / UNKNOWN | TR, BL | REVIEW (two active SAVE labels) | none |
| R38-12 | SEND / UNKNOWN / UNKNOWN / UNKNOWN | TL, BR | REVIEW (label evidence incomplete) | none |
| R38-03 | UNKNOWN / LOAD / SAVE / UNKNOWN | TR, BL | CLICK | (29, 65) |
| R38-20 | UNKNOWN / SAVE / UNKNOWN / SAVE | TR, BR | REVIEW (two active SAVE labels) | none |
| R38-29 | UNKNOWN / SAVE / CLOSE / UNKNOWN | TR, BL | CLICK | (89, 19.5) |
| R38-19 | UNKNOWN / LOAD / UNKNOWN / COPY | TR, BR | REVIEW (no active SAVE inferred) | none |

## Confidence notes

- High confidence: the R38-03 bottom-left `SAVE`; the R38-20 upper-right and lower-right `SAVE`; the R38-29 upper-right `SAVE`.
- Medium confidence: R38-01 upper-right/lower-left `SAVE`; R38-12 upper-left `SEND`; R38-03 upper-right `LOAD`; R38-29 lower-left `CLOSE`; R38-19 upper-right `LOAD` and lower-right `COPY`.
- R38-12 lower-right remained unreadable; the scene is REVIEW rather than a guessed click.
- Inactive-control labels were not attempted unless a component shape was unusually clear; the task decision uses the two controls inferred active from coarse geometry.

## Frozen ROI accounting

- First-pass: 12 ROIs (two per scene), selected solely from the coarse component inventory.
- Second-pass: six magnified ROIs (one per scene), selected before the zoom details were shown.
- No target, label, active-state, or hidden-mode truth was revealed before this prediction freeze.