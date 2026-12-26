# Visual Screen Language — Round 012: Independent Blind Replication of Five Spatial Scan Orders

Date: 2026-12-26

## Purpose

Round 011 mapped the experimental space and produced a paired pilot. This round removes the main weakness of the paired comparison: each scan-order arm now receives its own independently generated hidden image. The same image is never shown under another scan order in the same model context.

Question: can the model decode a small raw 1-bit raster when its pixels are serialized with different known spatial traversals?

## Protocol

- Resolution: 8×8.
- Raster: binary, 1 means occupied.
- Each hidden image contains one 2×2 square and three distractor pixels.
- The task is to identify the square's quadrant and exact top-left coordinate.
- Five encoding arms: row-major, column-major, serpentine, Morton/Z-order, Hilbert.
- Two independent random images per arm.
- Runtime seed generated from secret entropy.
- Only Base64 payloads, dimensions, bit meaning, and traversal definitions were shown before the predictions.
- The answer key was stored separately.
- A SHA-256 commitment was emitted before predictions, then checked after answer-key reveal.

Commitment:
04c550890c784ca9c1a8eafced5dfbd8ebcd20af314852b46b11087566a0ae89

## Frozen predictions and revealed answers

| Arm | Test | Predicted quadrant | Predicted top-left | Revealed quadrant | Revealed top-left | Result |
|---|---:|---|---:|---|---:|---|
| Row-major | 1 | SW | (1,6) | SW | (1,6) | Correct |
| Row-major | 2 | SE | (5,6) | SE | (5,6) | Correct |
| Column-major | 1 | NE | (6,1) | NE | (6,1) | Correct |
| Column-major | 2 | NW | (2,0) | NW | (2,0) | Correct |
| Serpentine | 1 | SW | (2,5) | SW | (2,5) | Correct |
| Serpentine | 2 | SE | (5,6) | SE | (5,6) | Correct |
| Morton/Z-order | 1 | SW | (2,5) | SW | (2,5) | Correct |
| Morton/Z-order | 2 | SW | (2,6) | SW | (2,6) | Correct |
| Hilbert | 1 | NE | (5,0) | NE | (5,0) | Correct |
| Hilbert | 2 | SW | (2,6) | SW | (2,6) | Correct |

**Result: 10/10 exact coordinate predictions.**

## Interpretation

1. At 8×8, this model can execute the supplied decoder specification under all five scan orders.
2. There is no winner in this experiment. Each serialized payload is the same 8-byte raster, so the byte count is identical. The test only establishes feasibility at this small size.
3. The images are independent across arms, avoiding the paired-view leakage in Round 011's first pilot.
4. The result is not yet a general visual capability: it is a simple, low-density binary pattern with one target shape and known traversal rules.
5. The next test should vary scale, density, number of objects, and noise. A scan order should only be selected after it wins on coordinate accuracy and token cost at more difficult levels.

## What this tells us about the larger hypothesis

The result supports a narrow behavioral claim: the model can transform a textual byte sequence into a spatial interpretation when the sequence is short, the decoder is explicit, and the task is constrained.

It does not establish:
- a dedicated visual circuit in the model;
- a capability shared by all LLMs;
- the ability to decode arbitrary PNG, WebP, AVIF, or video streams;
- reliable perception of real interfaces;
- successful mouse control.

Possible explanations still include ordinary algorithmic reasoning, learned Base64 competence, spatial reasoning over decoded bits, or a combination.

## Immediate next experiment

Increase resolution and scene complexity while preserving the same five scan orders:

- 8×8, 16×16, 32×32;
- one target plus distractors, then multiple target candidates;
- sparse, medium-density, and dense patterns;
- clean, noisy, and partially occluded cases;
- quadrant and exact bounding box, then relation questions.

Run each encoding arm in an independent hidden sample. Add negative controls with a wrong traversal definition and corrupted payloads. Compare exact coordinate accuracy, abstention, character count, and later actual tokenizer tokens.

The purpose is to find the point at which the receiver stops decoding reliably, not to maximize the number of easy successful examples.
