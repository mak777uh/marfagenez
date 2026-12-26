# MAVI Round 041 — strict two-view agreement gate (exploratory diagnostic)

**Date:** 2026-12-26  
**Status:** same-context diagnostic; not an authoritative Workbench experiment run.  
**Historical research record:** the previous `research/visual-screen-language/` directory was intentionally removed from the active tree by commit [`0ef4162`](https://github.com/mak777uh/marfagenez/commit/0ef4162f788406b9fdcd26a917693fac959de574). The round's full pre-deletion record was committed in [`9da616d`](https://github.com/mak777uh/marfagenez/commit/9da616d5ca8c22631917129e53b8d8246136b776); this concise report preserves the scored outcome in the current `reports/` area without restoring the deleted directory.

## Question

Can a strict agreement rule between two textual encodings of the same low-level screen components prevent the false clicks seen when an optional second view encouraged new guesses?

## Batch integrity

The original seed-410126 attempt was voided before predictions were frozen or the hidden key was revealed: component masks had been rendered as contact sheets and inspected using the assistant's visual capability, violating the text-only receiver condition. No results from that batch are scored.

The replacement used fresh seed 410127 and only text serialization was exposed to the receiver. It contains 18 synthetic grayscale screens (128×92), each with four controls, two SAVE labels, two distinct distractors and exactly two active controls. Hidden task classes were balanced: six zero-active-SAVE, six unique-active-SAVE and six two-active-SAVE.

- Hidden-key SHA-256: `8d6e5576f2e99cdfe60a83d364bbe02647274cfa1f55e0065cbe595e6c367d6f` (verified after prediction freeze).
- Source-raster SHA-256: `82cdf4d273c2f738d5ed03542d00fe48123579ea0b48e5a572fe1a9dbdd00ab2` (verified).
- Stage-C payload SHA-256: `e283a97054ab7f5caf19fac4b144d827bd20ef024931d8e4e1377a7e26ae1334`.
- 353 generic connected components across 18 screens; 174 returned in the mandatory second view. Exact row-run mask reconstruction passed for all returned components.

## Protocol

Stage A supplied generic component bounds, dimensions, area, centroids and perimeter. The receiver selected two local regions per screen based only on geometry. Stage B returned all components in those regions as `#`/`.` local masks; the receiver froze active positions, active-label readings and baseline decisions. Stage C returned row-run encodings for both selected active regions on every screen. The deterministic action gate allowed CLICK only where both views gave the same non-UNKNOWN label for both active controls, exactly one label was SAVE, and the active positions agreed. A Stage-C-only guess could not authorize a click.

## Results

### Geometry

- Correct active-position pairs: **18/18 screens**.
- Active/inactive fields: **36/36**.
- Every selected ROI fully contained one entire true active control: **36/36 ROIs**.

### Active-label transcription

Scores are over the two active controls per screen (36 labels total):

| Metric | First view (CC-TILES) | Second view (CC-RUNS) |
|---|---:|---:|
| Committed literal labels | 30/36 (83.3%) | 32/36 (88.9%) |
| Exact among committed | 14/30 (46.7%) | 15/32 (46.9%) |
| Exact across all active labels | 14/36 (38.9%) | 15/36 (41.7%) |

The second view produced three new guesses: one exact (`WAVE`) and two wrong (`SANE`, `SAVE`). It also withdrew one wrong first-view guess (`COPY`), replacing it with UNKNOWN. Coverage rose slightly; precision remained essentially unchanged.

### Action gate

The first-view baseline and strict gate both produced the same four click candidates: R41B-01 BR, R41B-02 TL, R41B-05 TL and R41B-17 BL.

| Metric | Result |
|---|---:|
| Correct unique-positive clicks | 2/6 (33.3% sensitivity) |
| False clicks on zero/multiple-match scenes | **2** |
| Missed unique-positive cases | 4/6 |
| Correct abstentions on zero/multiple classes | 10/12 (83.3%) |
| Overall decision accuracy | 12/18 (66.7%) |

The two false clicks came from correlated reading errors. On R41B-02 the model read the second active SAVE as COPY; on R41B-05 it read the second active SAVE as CAVE. Both encodings repeated those same wrong readings, so the gate incorrectly believed there was exactly one active SAVE. It blocked Stage-C-only guesses on R41B-09/R41B-11 and a disagreement on R41B-12, but did not improve action outcome versus the Stage-B baseline.

All four predicted coordinates were inside their selected control boxes and approximately 0.71 px from the corresponding centers. Two of those four geometrically accurate clicks were nevertheless semantically invalid because the screen contained two active SAVE controls. Geometry and label identity are distinct capabilities.

### Payload

Serialized character counts (not tokenizer tokens):

| Channel | Characters |
|---|---:|
| Stage A global inventory | 12,058 |
| Stage B CC-TILES | 69,505 |
| Stage C CC-RUNS | 27,285 |
| Total | 108,848 |
| Offline full-component CC-TILES baseline | 138,740 |
| Dense 1-symbol-per-pixel binary grid | 211,968 |

The progressive sequence was 21.5% shorter than the full-component-tile baseline and 48.7% shorter than the dense binary grid by characters. Actual model tokens and latency were not measured.

## Interpretation

1. Generic geometry is a strong channel in this synthetic renderer: 18/18 active pairs were localized correctly.
2. Short-label identity remains the dominant bottleneck: fewer than half of committed active-label readings were exact.
3. Two deterministic encodings interpreted by the same model context are not independent evidence. Correlated errors survive exact agreement.
4. The strict gate prevented newly guessed second-view labels from triggering clicks, but did not detect repeated wrong labels. It therefore failed the zero-false-click criterion.
5. Do not spend further rounds on same-context encoding permutations until an independent receiver or independent evidence source is available.

## Next highest-impact work

- **First:** fresh-context / independent text-only endpoint replication of the exact frozen protocol, with model/version and tokenizer fixed. Compare same-context vs fresh-context results; keep labels and key sealed until all predictions are frozen.
- **Second:** separately run a classical OCR diagnostic upper bound on the same pixels. OCR output must remain outside the text-only model input and be tagged as an external perception channel; it answers whether the rendered labels are legible to a conventional recognizer, not whether the LLM can decode them.
- **Third:** token accounting and end-to-end latency/round-trip measurement using the actual target endpoint tokenizer. Do not continue optimizing character counts alone.

## Evidence level and limitations

This is a same-context conversational self-test, not a fresh-context API test, a cross-model replication, or a live Windows benchmark. The current conversation has prior MAVI legends and result history. The replacement dataset itself was exposed only through text serialization; the voided seed-410126 contact-sheet exposure is disclosed above. No real mouse action was executed. This report is not registered as an authoritative `mzf experiment run`: this chat has no access to the user's local Windows NTFS Workbench database/CAS, and the active repo has no MAVI work item in `GOAL-QUEUE.md`.