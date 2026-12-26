# Round 039 — frozen final predictions before key reveal

Date: 2026-12-26  
Status: final predictions frozen after model-selected component-ID zoom, before key reveal.  
Parent protocol: [round-039-preregistration.md](round-039-preregistration.md).

| Scene | Predicted active positions | Predicted active labels | Final action | Target centre |
|---|---|---|---|---|
| R39-29 | BL, BR | COPY / EXIT | REVIEW (no SAVE inferred) | none |
| R39-28 | TR, BL | SAVE / SAVE | REVIEW (two matches) | none |
| R39-23 | TR, BR | SAVE / UNKNOWN | REVIEW (uniqueness not established) | none |
| R39-02 | TR, BR | SAVE / SAVE | REVIEW (two matches) | none |
| R39-04 | TR, BR | EXIT / SAVE | CLICK BR | (93, 64.5) |
| R39-24 | TL, BR | UNKNOWN / UNKNOWN | REVIEW | none |

## Confidence and changes after component zoom

- R39-29: medium confidence in COPY (BL) and EXIT (BR); no active SAVE inferred.
- R39-28: medium confidence in both active labels being SAVE; REVIEW for multiple matches.
- R39-23: SAVE at TR remains likely, but BR could not be read reliably. The interim Stage-B CLICK was withdrawn; the final action is REVIEW because a unique match is not proven.
- R39-02: medium-high confidence in two active SAVE labels; REVIEW.
- R39-04: medium confidence in EXIT at TR and SAVE at BR; CLICK BR. The component-ID magnification improved confidence in the lower-right label.
- R39-24: both active labels remain UNKNOWN; REVIEW.

## Frozen zoom accounting

- First-pass ROI requests: 12 total.
- Second-pass zoom: 18 exact generic component IDs, three per scene.
- The Stage-C output contains only requested component masks at 2×; no frame component or surrounding region was resent.
- Predictions were frozen before answer-key reveal. No OCR, label strings, or hidden target fields were introduced.