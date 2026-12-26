# Round 037 — frozen predictions before hidden-key reveal

Date: 2026-12-26  
Status: frozen after exposure to the four registered component representations, before hidden-key reveal.  
Scope: six-screen balanced subset T30, T10, T18, T09, T14, T29.

## Arm-level validity note

The four representations were streamed sequentially in one continuing model context. No independent prediction table was frozen after each of CC-BASIC, CC-RUNS, or CC-CHAIN8 before the next arm appeared. Therefore no arm-specific accuracy comparison will be claimed. The predictions below are the final composite response after the CC-TILES view; the other three arms remain diagnostic exposures only. This limitation was caused by the conversational self-test workflow and is not repaired by the hidden-key hash.

## Frozen scene predictions

| Scene | Labels (TL, TR, BL, BR) | Active controls predicted from component-border geometry | Decision | Target centre |
|---|---|---|---|---|
| T30 | SAVE / UNKNOWN / UNKNOWN / VIEW | TL, BR | CLICK | (25, 15) |
| T10 | UNKNOWN / UNKNOWN / UNKNOWN / UNKNOWN | TL, BR | REVIEW | none |
| T18 | SAVE / UNKNOWN / UNKNOWN / VIEW | TL, BR | CLICK | (23, 15) |
| T09 | UNKNOWN / SAVE / UNKNOWN / SAVE | TR, BR | REVIEW (two active SAVE predictions) | none |
| T14 | SAVE / SAVE / SEND / CLOSE | TL, TR | REVIEW (two active SAVE predictions) | none |
| T29 | SEND / SAVE / HELP / SAVE | TL, BL | REVIEW (zero active SAVE predictions) | none |

## Confidence and abstention

- Only explicit literal words are committed; UNKNOWN is not counted as a transcription.
- T30 and T18 clicks are medium-confidence composite judgments: the active border components are distinct, and the active-control labels appear to be SAVE and VIEW respectively.
- T09, T14, and T29 decisions are based on the predicted labels at the active controls, with REVIEW for two or zero active SAVE matches.
- T10 is REVIEW because the two active controls were inferred geometrically but their labels could not be read with adequate confidence.
- No predictions are made for the 30 unshown screens.

## Integrity

The full key and subset hashes in the preregistration must be reproduced before scoring. This is a same-context conversational test with known encoding legends and sequential-arm exposure. It is not independent API evaluation or cross-model validation.