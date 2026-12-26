# Round 041 — frozen Stage-B predictions before mandatory second view

Date: 2026-12-26  
Status: first-view predictions and baseline actions frozen before CC-RUNS data were exposed.  
Parent: [round-041-preregistration.md](round-041-preregistration.md).

Positions use TL/TR/BL/BR. For each screen, the two selected active-control regions are given in left-to-right / top-to-bottom position terms. Any label uncertainty is UNKNOWN; no hidden key fields have been revealed.

| Screen | Active positions inferred | Stage-B active labels | Baseline action | Target centre if clicked |
|---|---|---|---|---|
| R41-16 | TL, BR | SAVE / SAVE | REVIEW (two matches) | none |
| R41-05 | TL, BR | SAVE / SAVE | REVIEW (two matches) | none |
| R41-03 | TR, BR | SANE / SAVE | CLICK BR | (94, 64) |
| R41-12 | TR, BR | SAVE / UNKNOWN | REVIEW (partner unresolved) | none |
| R41-11 | TL, BL | HELP / SAVE | CLICK BL | (28, 64) |
| R41-07 | TL, BR | SAVE / SAVE | REVIEW (two matches) | none |
| R41-10 | TR, BR | SAVE / SAVE | REVIEW (two matches) | none |
| R41-04 | TL, TR | VIEW / SAME | REVIEW (zero matches) | none |
| R41-06 | TR, BL | SAVE / HELP | CLICK TR | (94.5, 18.5) |
| R41-13 | TL, BR | VIEW / HELP | REVIEW (zero matches) | none |
| R41-14 | TL, BR | SANE / SAVE | CLICK BR | (92, 67) |
| R41-09 | TR, BR | SAVE / SAVE | REVIEW (two matches) | none |
| R41-18 | BL, BR | HELP / RATE | REVIEW (zero matches) | none |
| R41-15 | BL, BR | LOAD / COPY | REVIEW (zero matches) | none |
| R41-08 | BL, BR | HELP / SAVE | CLICK BR | (91.5, 65.5) |
| R41-01 | BL, BR | SAVE / SAVE | REVIEW (two matches) | none |
| R41-17 | BL, TR | SAFE / SEND | REVIEW (zero matches) | none |
| R41-02 | BL, BR | VIEW / CAVE | REVIEW (zero matches) | none |

## Stage-B baseline

- Two active-control positions identified per screen: 36/36 as a visual hypothesis, not yet scored against key.
- Literal active-label readings are frozen above. R41-12 BR is UNKNOWN because the ROI representation exposed only a partial glyph pattern.
- Baseline policy: CLICK only when both active labels are non-UNKNOWN and exactly one is SAVE; otherwise REVIEW.
- Baseline click candidates: R41-03 BR, R41-11 BL, R41-06 TR, R41-14 BR, R41-08 BR (five candidates total).
- These are predictions, not actual mouse actions.