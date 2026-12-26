# Round 041 replacement — frozen Stage-C readings and deterministic gate outputs

Date: 2026-12-26  
Status: second-view readings frozen after all 36 CC-RUNS regions were exposed; gate outputs applied before hidden-key reveal.  
Parent: [round-041-restart-preregistration.md](round-041-restart-preregistration.md).

## Stage-C readings

Labels are listed in the same position order as the Stage-B freeze. Any label absent from Stage B is marked as a newly proposed Stage-C reading; such a new guess cannot authorize a click.

| Screen | Active positions | Stage-B labels | Stage-C CC-RUNS labels |
|---|---|---|---|
| R41B-16 | TR, BL | SAVE / SAVE | SAVE / SAVE |
| R41B-18 | TL, TR | LOAD / SAFE | LOAD / SAFE |
| R41B-01 | TR, BR | LOAD / SAVE | LOAD / SAVE |
| R41B-09 | TR, BR | UNKNOWN / UNKNOWN | SANE / WAVE (both new) |
| R41B-02 | TL, BL | SAVE / COPY | SAVE / COPY |
| R41B-13 | TR, BL | VIEW / SANE | VIEW / SANE |
| R41B-14 | TL, BL | SANE / LOAD | SANE / LOAD |
| R41B-10 | TR, TL | SAFE / SAME | SAFE / SAME |
| R41B-03 | BL, TR | SANE / RATE | SANE / RATE |
| R41B-15 | TL, BL | SAVE / SAVE | SAVE / SAVE |
| R41B-06 | TL, BL | WAVE / COPY | WAVE / COPY |
| R41B-05 | TL, BR | SAVE / CAVE | SAVE / CAVE |
| R41B-07 | TR, BL | OPEN / SAFE | OPEN / SAFE |
| R41B-08 | BL, BR | SAVE / UNKNOWN | SAVE / UNKNOWN |
| R41B-11 | TR, BR | SAME / UNKNOWN | SAME / SAVE (BR newly proposed) |
| R41B-17 | TR, BL | SEND / SAVE | SEND / SAVE |
| R41B-04 | TR, TL | UNKNOWN / UNKNOWN | UNKNOWN / UNKNOWN |
| R41B-12 | TR, BR | COPY / LOAD | UNKNOWN / LOAD |

## Deterministic strict-gate output

Gate rule: both active labels must be non-UNKNOWN in both views; each exact string must match across views; exactly one agreed label must be SAVE; and the active positions must match. A label proposed only in Stage C cannot turn REVIEW into CLICK.

| Screen | Gate result | Reason |
|---|---|---|
| R41B-16 | REVIEW | Two agreed SAVE labels. |
| R41B-18 | REVIEW | Zero agreed SAVE labels. |
| R41B-01 | CLICK BR | Both views agree on LOAD / SAVE; exactly one SAVE. |
| R41B-09 | REVIEW | Stage-B labels UNKNOWN; Stage-C-only readings cannot authorize action. |
| R41B-02 | CLICK TL | Both views agree on SAVE / COPY; exactly one SAVE. |
| R41B-13 | REVIEW | Zero agreed SAVE labels. |
| R41B-14 | REVIEW | Zero agreed SAVE labels. |
| R41B-10 | REVIEW | Zero agreed SAVE labels. |
| R41B-03 | REVIEW | Zero agreed SAVE labels. |
| R41B-15 | REVIEW | Two agreed SAVE labels. |
| R41B-06 | REVIEW | Zero agreed SAVE labels. |
| R41B-05 | CLICK TL | Both views agree on SAVE / CAVE; exactly one SAVE. |
| R41B-07 | REVIEW | Zero agreed SAVE labels. |
| R41B-08 | REVIEW | Stage-B partner label UNKNOWN. |
| R41B-11 | REVIEW | BR SAVE is new in Stage C; Stage-B partner was UNKNOWN. |
| R41B-17 | CLICK BL | Both views agree on SEND / SAVE; exactly one SAVE. |
| R41B-04 | REVIEW | Both labels UNKNOWN. |
| R41B-12 | REVIEW | TR label disagrees (COPY vs UNKNOWN). |

## Frozen second-view integrity

- Mandatory second views: 36 ROIs across all 18 screens.
- Generic components returned: 174; every component's row-run representation reconstructs its exact threshold mask.
- Stage-C canonical payload SHA-256: `e283a97054ab7f5caf19fac4b144d827bd20ef024931d8e4e1377a7e26ae1334`.
- Serialized characters: Stage A 12,058; Stage B 69,505; Stage C 27,285; total 108,848.
- These are character counts, not tokenizer tokens.
- No labels, active state, target coordinates, OCR or semantic component tags were added by the encoder.