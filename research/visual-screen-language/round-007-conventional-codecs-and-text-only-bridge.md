# Visual Screen Language — Round 007: Conventional Image/Video Codecs as a Memory Layer

Date: 2026-12-26

## Purpose

Add a separate hypothesis to the text-only-LLM screen-perception research:

> Perhaps a conventional high-efficiency image/video codec can compress screenshots or screen recordings extremely well, after which a decoder or an intermediate representation can make the visual content usable by an ordinary language model that has no image input and no vision encoder.

This round deliberately separates three questions:

1. **Storage/transport:** how small can conventional codecs make screen imagery?
2. **Visual preservation:** do they retain tiny UI targets, text strokes, boundaries, and cursor details?
3. **LLM accessibility:** can a text-only LLM actually interpret the compressed/decompressed representation?

The first two receive small synthetic measurements here. The third is a conceptual feasibility boundary and remains an untested model/API experiment.

## Core distinction: compression is not perception

A compressed PNG/WebP/AVIF/JPEG/video bitstream is not a visual representation that a normal text-only LLM automatically understands.

- Base64, hexadecimal, or arbitrary byte-to-token conversion only changes the spelling/serialization of bytes. It does not teach the model how those bytes map to pixels, objects, text, or spatial relations.
- A standard image/video decoder can reconstruct pixels, but a text-only LLM still cannot inspect those pixels unless a further bridge converts them into information available through its text interface.
- A learned visual tokenizer/latent code can be useful only if the receiving model has learned the semantics of those codes, or if an external decoder turns them into a text-readable representation. A latent sequence trained for a VLM is not automatically meaningful to an unrelated text-only LLM.
- Therefore, conventional codecs may be an excellent **memory/transport layer**, but are not by themselves a solution to visual understanding.

The promising architecture to test is:

`screen capture -> conventional codec -> decode selected frame/ROI -> task-aware visual-to-text representation -> text-only LLM`

A second, more ambitious branch is:

`screen capture -> learned compact visual codes -> trained code-to-language bridge -> text-only LLM`

The second branch requires training or a compatible learned decoder; it cannot be assumed to work merely because the code is compact.

## Experiment A — Conventional still-image codecs

### Dataset

- 40 deterministic synthetic GUI screenshots.
- Resolution: 640 × 360 RGB.
- Each screen contained a dark title bar, 2–4 white panels, labels and separators, plus one small high-contrast target rectangle.
- Target dimensions varied approximately 14–38 px wide and 7–15 px high.
- The target position and color varied across screens.
- This is a controlled synthetic test, not a representative corpus of real Windows applications.

### Methods

Pillow 12.3.0 encoders/decoders were used for PNG, JPEG, WebP, AVIF, and QOI. Lossy variants were tested at selected quality settings. For each file the decoded image was compared against the original.

Metrics:
- encoded bytes per image;
- whole-image PSNR;
- PSNR within the small target crop;
- fraction of target-crop pixels that were exactly preserved.

These metrics do not measure OCR accuracy or whether an LLM can use the result. Exact-pixel preservation is intentionally strict and should not be confused with human visual quality.

### Results

Mean across 40 images:

| Codec/configuration | Mean bytes | Whole-image PSNR (dB) | Target-crop PSNR (dB) | Exact target pixels |
|---|---:|---:|---:|---:|
| PNG | 6,451 | lossless | lossless | 100.0% |
| PNG optimize | 5,969 | lossless | lossless | 100.0% |
| WebP lossless | 2,055 | lossless | lossless | 100.0% |
| QOI | 8,899 | lossless | lossless | 100.0% |
| JPEG q95, 4:4:4 | 19,687 | 50.71 | 40.44 | 7.0% |
| JPEG q85, 4:4:4 | 14,773 | 46.88 | 32.27 | 0.7% |
| JPEG q70, 4:4:4 | 12,711 | 43.21 | 28.10 | 0.1% |
| WebP q95 | 4,618 | 47.51 | 23.43 | 0.2% |
| WebP q80 | 3,013 | 45.55 | 23.17 | 0.1% |
| WebP q60 | 2,591 | 43.93 | 22.76 | 0.1% |
| AVIF q80 | 2,419 | 47.51 | 23.47 | 0.2% |
| AVIF q50 | 1,843 | 46.10 | 23.33 | 0.0% |

Important result: **WebP lossless averaged 2,055 bytes versus 6,451 bytes for PNG and reconstructed every tested pixel exactly** (about 68.1% smaller in this synthetic sample).

The lossy codecs reduced file size further, but the small target crops degraded substantially relative to the whole-image PSNR. JPEG was particularly inefficient on this synthetic UI corpus at the tested settings. This does not imply JPEG is generally inefficient; the corpus is dominated by flat UI regions, sharp edges, and small text-like marks.

AVIF's tested `quality=100, lossless=True` configuration did not reconstruct the input exactly in this environment (maximum absolute channel difference observed: 91). It is therefore **not counted as a verified lossless result**. Encoder settings and implementation behavior need a separate validation before making any claim about AVIF lossless mode.

### Interpretation

1. A lossless codec can provide a meaningful memory reduction without destroying small UI details. WebP lossless is a promising candidate for the capture/storage layer.
2. Lossy compression must be judged with task-weighted metrics, not only whole-frame PSNR or file size. A tiny button, cursor, or text stroke may matter more than a large low-detail background.
3. The best still-image codec is not necessarily the best LLM input. The LLM does not receive visual understanding merely because the bytes are compact.
4. A codec should be selected only after measuring the end-to-end cost: compressed bytes, decode latency, ROI extraction, text representation size, and action success.

## Experiment B — Short screen-video compression

### Dataset

- 30 frames at 640 × 360, 10 fps.
- Mostly static synthetic dashboard.
- A status label changed over time and a cursor moved across the screen.
- PNG frames totalled 155,709 bytes.

### Methods and results

FFmpeg was used with locally available encoders. Resulting container sizes:

| Video configuration | Encoded size |
|---|---:|
| H.264 CRF 23 | 6,845 bytes |
| H.264 QP 0 (lossless mode) | 10,567 bytes |
| H.265 CRF 28 | 9,488 bytes |
| VP9 lossless | 11,838 bytes |
| AV1 CRF 35 | 6,230 bytes |

These are sizes for one very short, mostly static synthetic clip. They are not a codec ranking: quality settings differ, the clip is tiny, and no comprehensive decoded-frame fidelity or temporal event-recall evaluation was performed in this pass.

The large reduction is expected for a mostly static screen: inter-frame codecs reuse unchanged areas and encode only changes efficiently. This is relevant to screen memory and transport, but does not solve semantic access by a text-only LLM.

## What does “decode into an internal representation” mean?

This phrase can refer to several fundamentally different mechanisms. They must not be conflated.

### 1. Decode to pixels outside the LLM

A normal decoder reconstructs pixels. An external computer-vision/OCR/geometry pipeline then emits text such as:

- window and panel bounds;
- element bounding boxes;
- labels and confidence;
- colors, borders, and enabled/disabled states;
- relations (inside, overlaps, adjacent, aligned);
- cursor position and movement;
- uncertainty and occlusion.

This is compatible with a text-only LLM because the final interface is text. It is the most immediately testable route.

### 2. Convert pixels into a textual code

A deterministic encoder can emit compact symbols, coordinates, run-lengths, palette references, or spatial tokens. This is usable only to the extent that the symbols have stable, explicit semantics that the LLM can understand. A compact opaque codebook is not automatically interpretable.

### 3. Feed codec bytes or latent codes as token IDs

This is not a standard capability of a text-only LLM API. Mapping bytes to token IDs does not provide a visual decoder. A model would need to have been trained or adapted to interpret that representation, or a separate learned bridge would need to decode it.

### 4. Train a compact visual-to-language bridge

A small encoder could learn to map image patches or decoded codec frames to a structured textual vocabulary or a compact code with a defined decoder. Training should optimize downstream GUI grounding/action performance, not reconstruction quality alone. This is a promising research direction, but no such bridge was trained or evaluated in this round.

## Updated architecture hypothesis

Use conventional codecs as a **storage and temporal transport layer**, not as the LLM's semantic language:

- **Capture layer:** retain a lossless or task-safe compressed keyframe; WebP lossless is a candidate for static UI screenshots.
- **Video/delta layer:** use a conventional inter-frame codec or explicit changed-region deltas for temporal storage. Preserve frame IDs, timestamps, base-frame IDs, and checksums.
- **Decode layer:** decode only the needed frame and selected ROIs when possible.
- **Perception/representation layer:** convert decoded pixels into a progressive text-readable representation with exact coordinates, local visual evidence, relations, and confidence.
- **LLM layer:** receive the text representation, request more detail for ambiguous regions, act, then verify using a new frame/delta.

For high-risk or tiny targets, preserve a lossless ROI or request a lossless refresh even if the global frame is stored with lossy compression.

## What remains unproven

- No real Windows screenshot corpus was used.
- No real OCR engine was evaluated.
- No actual text-only LLM API was given codec bytes, decoded pixels, or generated representations.
- No action-success metric was measured.
- Still-image measurements used only 40 synthetic screens; video measurements used one short synthetic clip.
- The measured byte sizes are not token counts. No target model tokenizer was selected, and no claim about exact API token cost is made.
- The codec settings are a small sample, not an exhaustive search for the smallest possible file at a specified quality threshold.

## Next experiments

1. Expand to real Windows screenshots with permission, including small text, thin borders, icons, menus, tooltips, overlays, and cursor movement.
2. Compare lossless WebP, PNG, and additional lossless candidates on a larger corpus; validate every decoder by exact pixel equality.
3. Compare AV1/VP9/H.264/H.265 at matched quality constraints, not arbitrary CRF values. Measure both global fidelity and task-region preservation.
4. Test ROI-aware encoding: lossy global frame plus lossless target/uncertain ROIs, against fully lossless frames.
5. Feed decoded frames to independent visual-to-text encoders and compare end-to-end output size and grounding metrics.
6. If a text-only model/API is available, run a controlled blind test with the same task and token budget. Compare scene summary, OCR+boxes, geometric relations, adaptive ROI text, and a learned compact code only if its decoder/training path is explicit.
7. Evaluate progressive truncation and incremental updates: what can the LLM safely infer after 100/250/500/1000 tokens, and when must it request a refresh?

## Round conclusion

Conventional image/video compression is a useful and potentially very strong **memory/transport optimization**. In this small synthetic test, WebP lossless achieved a large reduction over PNG while preserving every pixel; inter-frame video codecs compressed a mostly static screen recording dramatically.

But the central question is not whether the image can be stored in fewer bytes. It is whether the information can cross the boundary into a text-only model in a form that the model can interpret. Ordinary codec bytes do not solve that problem. The next decisive experiment is an end-to-end pipeline: codec -> decode -> visual-to-text bridge -> blind text-only LLM grounding/action test.
