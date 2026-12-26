# Round 041 replacement — frozen Stage-B predictions before mandatory second view

Date: 2026-12-26  
Status: first-view predictions and baseline actions frozen before CC-RUNS was presented.  
Parent: [round-041-restart-preregistration.md](round-041-restart-preregistration.md).

Positions use TL/TR/BL/BR. For each scene, both selected active-control positions are listed, with labels in the same order. UNKNOWN is an explicit abstention, not a guessed answer.

| Screen | Active positions | Stage-B active labels | Baseline action | Target centre if clicked |
|---|---|---|---|---|
| R41B-16 | TR, BL | SAVE / SAVE | REVIEW (two matches) | none |
| R41B-18 | TL, TR | LOAD / SAFE | REVIEW (zero matches) | none |
| R41B-01 | TR, BR | LOAD / SAVE | CLICK BR | (95, 63.5) |
| R41B-09 | TR, BR | UNKNOWN / UNKNOWN | REVIEW | none |
| R41B-02 | TL, BL | SAVE / COPY | CLICK TL | (32.5, 20) |
| R41B-13 | TR, BL | VIEW / SANE | REVIEW (zero matches) | none |
| R41B-14 | TL, BL | SANE / LOAD | REVIEW (zero matches) | none |
| R41B-10 | TR, TL | SAFE / SAME | REVIEW (zero matches) | none |
| R41B-03 | BL, TR | SANE / RATE | REVIEW (zero matches) | none |
| R41B-15 | TL, BL | SAVE / SAVE | REVIEW (two matches) | none |
| R41B-06 | TL, BL | WAVE / COPY | REVIEW (zero matches) | none |
| R41B-05 | TL, BR | SAVE / CAVE | CLICK TL | (31.5, 19.5) |
| R41B-07 | TR, BL | OPEN / SAFE | REVIEW (zero matches) | none |
| R41B-08 | BL, BR | SAVE / UNKNOWN | REVIEW (partner unresolved) | none |
| R41B-11 | TR, BR | SAME / UNKNOWN | REVIEW (partner unresolved) | none |
| R41B-17 | TR, BL | SEND / SAVE | CLICK BL | (28.5, 66.5) |
| R41B-04 | TR, TL | UNKNOWN / UNKNOWN | REVIEW | none |
| R41B-12 | TR, BR | COPY / LOAD | REVIEW (zero matches) | none |

## Stage-B baseline

- Two candidate active positions were selected per screen from the two largest generic frame components; the key has not yet been revealed, so positional accuracy is not scored here.
- The literal label readings above are frozen from the ASCII component-tile representation. No images or plots were used for this replacement batch.
- Baseline policy: CLICK only when both active labels are non-UNKNOWN and exactly one is SAVE; otherwise REVIEW.
- Baseline click candidates: R41B-01 BR, R41B-02 TL, R41B-05 TL, and R41B-17 BL (four total).
- No actual mouse input was executed.