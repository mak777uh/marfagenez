# Visual Screen Language — Round 008: Blind Self-Decoding and Model-Readable Raster Codes

Date: 2026-12-26

## Purpose

This round uses a label-hidden self-test to distinguish three capabilities:

1. Recognizing an explicitly textual visual representation (ASCII raster, row runs, hexadecimal rows).
2. Internally decoding a small, simple binary raster serialized as Base64.
3. Interpreting standard compressed image files (PNG/WebP) or compressed raster streams (zlib) directly from their Base64 serialization.

The key question is not whether the bytes can be losslessly reconstructed by a conventional decoder. It is whether a text-only language model can infer visual structure from the token sequence without calling an external image decoder.

## Protocol and limits of blinding

A deterministic generator created small synthetic monochrome images containing simple shapes. It stored labels, target boxes, and image pixels in a separate Python-side answer key. Only encoded payloads were emitted to the model before predictions were recorded. Predictions were written before the answer key was revealed.

The model had access to the generator/encoder code and therefore knew the candidate shape vocabulary and encoding rules. It did **not** receive per-item labels, coordinates, pixel arrays, or the hidden answer key before prediction. This is a label-blind, protocol-known test, not a fully isolated black-box evaluation. Fixed seeds were used in the pilot; future runs should use secret runtime entropy and a separate scoring process.

No external image decoder was used by the model to make the predictions. The Python generator encoded the images; the model interpreted the text payloads.

All sizes below are characters, not actual tokenizer tokens. No tokenizer-specific token counts or latency were available. Shape recognition is a proxy task, not GUI action success.

## Experiment A — 10 distinct 24×24 images, one encoding each

Each image contained one target shape selected from a closed vocabulary, with some cases containing a small distractor. The ten encoding arms included PBM-like row bits, ASCII, quadtree, PNG Base64, zlib-compressed bit-packed pixels in Base64, row-span RLE, hexadecimal bit-packed pixels, Morton order, WebP lossless Base64, and raw bit-packed pixels in Base64.

### Prediction results

| ID | Encoding | Prediction | Hidden label | Result |
|---|---|---|---|---|
| Q01 | PBM-like row bits | U-shape | U-shape | Correct |
| Q02 | ASCII grid | Circle | Circle | Correct |
| Q03 | Quadtree | T-shape | Double bar | Incorrect |
| Q04 | PNG Base64 | Abstain | Cross | No prediction |
| Q05 | zlib + Base64 | Abstain | T-shape | No prediction |
| Q06 | Row-span RLE | L-shape | L-shape | Correct |
| Q07 | Bit-packed HEX | Filled square | Filled square | Correct |
| Q08 | Morton bit order | Abstain | Diagonal | No prediction |
| Q09 | WebP lossless Base64 | Abstain | Ring | No prediction |
| Q10 | Raw bit-packed Base64 | Up arrow | Up arrow | Correct |

Totals: 6 predictions, 5 correct, 1 incorrect; 4 abstentions. Accuracy among attempted answers was 5/6 (83.3%); coverage was 6/10 (60%). The one quadtree example is not a valid assessment of the representation: the first encoder implementation mishandled odd-sized recursive regions and could omit border pixels. It is retained as an implementation failure, not evidence that a correctly specified quadtree is inherently unreadable.

The first Base64 raw-bitmap success (Q10) is only a single sample and is not sufficient to establish reliable decoding at this size.

## Experiment B — 28-image balanced test at 16×16

Four independent images were generated for each of seven encoding arms:

- ASCII grid
- Row-span RLE
- Raw 1-bit bitmap as hexadecimal
- Raw 1-bit bitmap as Base64
- zlib-compressed raw bitmap as Base64
- PNG as Base64
- WebP lossless as Base64

### Results

| Encoding | Samples | Predictions | Correct | Coverage |
|---|---:|---:|---:|---:|
| ASCII grid | 4 | 4 | 4 | 100% |
| Row-span RLE | 4 | 4 | 4 | 100% |
| Bit-packed HEX | 4 | 4 | 4 | 100% |
| Raw bit-packed Base64 | 4 | 0 | — | 0% |
| zlib + Base64 | 4 | 0 | — | 0% |
| PNG Base64 | 4 | 0 | — | 0% |
| WebP lossless Base64 | 4 | 0 | — | 0% |
| **Total** | **28** | **12** | **12** | **42.9%** |

The model abstained on all 16 payloads from the four opaque/binary arms. Those are not scored as incorrect labels; they show zero demonstrated recognition coverage in this run.

Among the three interpretable encodings, the model correctly identified all 12 held-out shapes. This is a small closed-set result and should not be read as a general visual-understanding score.

### Character cost

- ASCII grid: 271 characters per 16×16 image.
- Raw bit-packed HEX: 64 characters.
- Whole-stream raw bit-packed Base64: 44 characters.
- Row-span RLE: 53–81 characters in these four samples (mean 68.25).
- zlib + Base64: 20–40 characters in these four samples.
- PNG Base64: 120–128 characters.
- WebP lossless Base64: 72–92 characters.

The most compressed representation was not necessarily the most interpretable one. In particular, the 44-character Base64 raster was shorter than HEX but did not yield a prediction in any of four 16×16 trials.

## Experiment C — Can the model internally decode a tiny raw bitmap?

This experiment isolated Base64 arithmetic from PNG/WebP container parsing and DEFLATE decoding. The decoder specification was available through the encoder code:

- Pixels are row-major.
- A set bit represents a black pixel.
- Bits are most-significant-bit first.
- The dimensions and row packing are known.

### 8×8

Each image required only 8 raw bytes, serialized as 12 Base64 characters. Five hidden shapes were tested.

| ID | Prediction | Hidden label | Result |
|---|---|---|---|
| S01 | Cross | Cross | Correct |
| S02 | Ring | Ring | Correct |
| S03 | L-shape | L-shape | Correct |
| S04 | Diagonal | Diagonal | Correct |
| S05 | Filled square | Filled square | Correct |

Result: 5/5.

### 12×12

Each image used 24 bytes: two bytes per row, with the last four bits of each row reserved as padding. The Base64 payload was 32 characters.

| ID | Prediction | Hidden label | Result |
|---|---|---|---|
| T01 | Cross | Cross | Correct |
| T02 | Ring | Ring | Correct |
| T03 | L-shape | L-shape | Correct |
| T04 | Diagonal | Diagonal | Correct |

Result: 4/4.

Together, the explicit simple-raster tests produced 9/9 correct classifications at 8×8 and 12×12. This is direct evidence that this model can internally perform some Base64-to-byte-to-pixel reasoning when the representation and algorithm are sufficiently simple and small. It is not evidence that it can decode arbitrary binary image formats.

## Experiment D — Standard PNG and WebP at only 8×8

To test whether reducing the image size makes normal image files readable, four 8×8 files were sent as Base64:

| ID | Format | Characters | Hidden label | Model response |
|---|---|---:|---|---|
| C01 | PNG | 100 | Diagonal | Abstain |
| C02 | WebP lossless | 56 | Filled square | Abstain |
| C03 | PNG | 116 | L-shape | Abstain |
| C04 | WebP lossless | 64 | L-shape | Abstain |

Result: zero demonstrated recognition coverage on all four standard-codec payloads, despite the images being only 8×8. This reinforces the distinction between a tiny known bit layout and a codec/container stream with filters and entropy coding.

## Experiment E — Row-aligned Base64 at 16×16

A new candidate representation encoded each 16-bit image row independently as a two-byte Base64 block. The image was represented as 16 rows, each 4 Base64 characters, separated by newlines. Every row boundary was explicit.

| ID | Prediction | Hidden label | Result |
|---|---|---|---|
| L01 | Diagonal | Diagonal | Correct |
| L02 | Ring | Ring | Correct |
| L03 | Ring | Ring | Correct |
| L04 | Up arrow | Up arrow | Correct |

Result: 4/4.

Each payload was 79 characters including row separators. This is longer than whole-stream Base64 (44 characters) and HEX (64 characters), but it was directly interpretable. The alignment removes the need to mentally reassemble three-byte Base64 groups across two-byte image-row boundaries.

## Consolidated result

| Representation | Resolution | Correct | Attempted | Character cost | Observation |
|---|---:|---:|---:|---:|---|
| Raw bitmap Base64, one stream | 8×8 | 5 | 5 | 12 | Works at tiny scale |
| Raw bitmap Base64, one stream | 12×12 | 4 | 4 | 32 | Works at moderate-small scale |
| Raw bitmap Base64, one stream | 16×16 | 0 | 0 | 44 | No prediction coverage in balanced test |
| Raw bitmap HEX | 16×16 | 4 | 4 | 64 | Fully interpretable in this test |
| Row-aligned Base64 | 16×16 | 4 | 4 | 79 | Fully interpretable with row boundaries |
| RLE spans | 16×16 | 4 | 4 | 53–81 | Fully interpretable |
| ASCII raster | 16×16 | 4 | 4 | 271 | Fully interpretable but expensive |
| PNG/WebP Base64 | 8×8 | 0 | 0 | 56–116 | No demonstrated recognition |
| PNG/WebP Base64 | 16×16 | 0 | 0 | 72–128 | No demonstrated recognition |

## Interpretation

### 1. There is a real, but narrow, internal-decoding capability

The 8×8 and 12×12 results show that this language model can execute a simple decoder-like procedure over a short Base64 stream: recover bytes, map bit positions to pixels, and recognize the resulting shape. It is not necessary to assume that all visual decoding must happen in an external vision model.

### 2. Structural alignment matters more than raw compression ratio

At 16×16:
- Whole-stream Base64 was shortest at 44 characters, but the model did not demonstrate recognition.
- HEX used 64 characters and was interpretable.
- Row-aligned Base64 used 79 characters and was interpretable.
- RLE spans averaged 68.25 characters and were interpretable.

The model benefits from explicit boundaries that align with spatial units. Encoding a 2D image as one undifferentiated compressed byte stream removes those boundaries.

### 3. Conventional codec bytes remain a different problem

PNG and WebP contain container and coding structures that the model did not reconstruct from Base64 in these tests. The experiment gives no evidence that the current text-only model internally runs a general PNG, WebP, or video decoder.

### 4. A promising middle ground is a model-oriented raster codec

The best candidate is not necessarily a conventional image format. It may be a representation designed around how a language model reads and reasons:
- explicit row or region boundaries;
- short coordinate/run spans;
- hierarchical grouping that preserves spatial order;
- exact local detail only where needed;
- predictable symbols and minimal decoder state.

The final choice must still be judged by action success, not shape classification alone.

## Limitations

- This was a label-blind, protocol-known pilot, not a fully isolated black-box test. The model knew the generator/encoder rules and candidate class vocabulary.
- Fixed seeds were used in the pilot.
- The shapes were simple, monochrome, and generated from a closed vocabulary.
- No true text-only model API endpoint was called; this was a self-test by the current assistant.
- No exact tokenizer token counts or inference latency were measured.
- No real Windows screenshots, natural text, anti-aliasing, or multi-window layouts were included.
- Abstention is reported separately from incorrect classification. Coverage is not the same as accuracy.
- The small sample sizes do not support generalization to arbitrary models or interfaces.
- One early quadtree implementation mishandled odd-sized regions and must be fixed before a fair comparison.

## Next experiments

1. Build a model-aligned 2D run codec with vertical merging of identical row spans and short coordinate codes; compare it against HEX, RLE, and row-aligned Base64 at equal character budgets.
2. Move from isolated glyphs to mini-interfaces with multiple controls, repeated labels, a cursor, overlays, and one hidden target. Score exact target selection and coordinate error.
3. Add a hidden-runtime-seed scoring harness to reduce answer leakage and increase the blind set to 100+ instances.
4. Test progressive screen updates: base map, changed rows/regions, and local refinement.
5. Keep PNG/WebP/AV1 as transport/storage candidates, but do not expose their Base64 streams as the default LLM-facing representation without a successful direct-decoding result.
