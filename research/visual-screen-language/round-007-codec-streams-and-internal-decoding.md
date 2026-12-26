# Visual Screen Language — Round 007: Standard Image/Video Codecs and the Internal Decoder Hypothesis

Date: 2026-12-26

## Purpose

This round adds two user-requested questions to the visual-screen-language programme:

1. Can ordinary image/video compression make screen capture dramatically smaller while preserving details needed for computer control?
2. Could a text-only language model use algorithmic mechanisms encoded in its weights to interpret a compressed image stream directly, as though it internally ran the decoder?

The round includes a rendered-PNG benchmark, still-image codec comparisons, a short video codec pilot, and a literature review of transformer circuits and learned algorithms. It deliberately separates codec fidelity from actual model comprehension.

## Executive findings

- For these synthetic UI screens, **WebP lossless** was a strong conservative still-image baseline: median size 8.0 KB versus 22.2 KB for optimized PNG, with pixel-exact reconstruction.
- **AVIF quality 55** was the smallest still-image candidate tested: median 6.4 KB, 71.0% smaller than PNG, with median PSNR 42.91 dB. It is lossy and therefore needs task-specific validation before being trusted for tiny text and control boundaries.
- JPEG performed poorly on this particular screen-content distribution: both tested JPEG settings produced larger files than optimized PNG.
- In one 3-second screen-video pilot, AV1 gave the best observed size/fidelity trade-off, but the settings were not fully rate-matched. The result is a candidate for a larger controlled test, not a universal codec ranking.
- Mechanistic-interpretability research supports the idea that transformers can implement algorithmic procedures in their parameters and activations. It does **not** show that arbitrary pretrained text-only LLMs can already decode PNG/JPEG/AV1 bitstreams from Base64.
- No real text-only LLM inference test was run in this round. The available execution environment had no connected target-model API; no paid remote compute job was launched.

## 1. Literature: what does it mean for a model to contain an algorithm?

### 1.1 Transformer circuits are real, but not a general-purpose decoder guarantee

The mechanistic-interpretability literature studies computational mechanisms distributed across model components and activations. In small attention-only transformers, Elhage et al. identified compositional circuits, including induction heads that copy and complete token patterns. Their results describe sequence-processing mechanisms, not image decompression.

References:
- Elhage et al., *A Mathematical Framework for Transformer Circuits* (2021): https://transformer-circuits.pub/2021/framework/
- Olsson et al., *In-context Learning and Induction Heads* (2022): https://arxiv.org/abs/2209.11895

This supports a limited but important premise: a transformer can carry internal procedures that operate over token sequences. It does not imply that a pretrained model has a JPEG inverse-DCT pipeline, a PNG/DEFLATE decoder, or an AV1 entropy decoder ready to apply to arbitrary Base64 input.

### 1.2 Some transformers can be trained to implement explicit programs

Friedman, Wettig, and Chen's *Learning Transformer Programs* constructs modified transformers that can be trained and then converted into discrete, human-readable programs. The tasks include sorting and Dyck-language recognition. This is strong evidence that transformer computations can implement algorithmic procedures, but the models are deliberately structured and trained for interpretability.

Reference: https://arxiv.org/abs/2306.01128

Related work, *Thinking Like Transformers*, develops RASP as a programming language for transformer computation and gives programs for histograms, sorting, and Dyck languages:
https://proceedings.mlr.press/v139/weiss21a.html

The distinction for this project is:

- **Algorithmic capacity:** a transformer may be capable of carrying out a decompression-like procedure over a token sequence.
- **Learned decoder prior:** a particular pretrained model may or may not have learned the required file-format syntax and decoding algorithm.
- **Practical budget:** even if the algorithm is representable, decoding a large compressed frame may exceed the context, inference-time, or reliability budget.

These are separate hypotheses and must be measured separately.

### 1.3 Closest visual-to-text result: LiMBeR

*Linearly Mapping from Image to Text Space* (LiMBeR) showed that a frozen text-only language model can use visual information when image representations from a separate visual encoder are mapped into the LM's embedding space by a trained linear projection.

Reference: https://arxiv.org/abs/2209.15162

This is highly relevant but does not demonstrate direct interpretation of a PNG/JPEG byte stream. The image encoder supplies a representation already shaped for visual concepts; the projection aligns it with the language model. It is not equivalent to sending Base64 to an ordinary text endpoint.

### 1.4 Standard codecs have screen-content modes

AV1 includes tools for screen content such as slides and UI, which often contain static text, repeated shapes, and limited palettes. The available WebCodecs explainer documents how to enable AV1 screen-content tools:
https://github.com/fippo/webrtc-explainers/blob/gh-pages/av1-screencontent/index.md

This supports including screen-aware video encoding in the codec search. It does not make the AV1 bitstream semantically readable to a text-only model.

## 2. Synthetic screen renderer

A deterministic PIL renderer generated 120 screenshots at 1280×720. The scenes contain:

- 2–4 application panels with headings;
- buttons and controls with repeated labels and varying colors;
- regular text controls and tiny icon controls;
- target sizes including 8, 10, 12, 16, 20, and 24 pixels for small controls;
- a moving pointer in the video sequence;
- deliberately obscured targets in some cases.

Dataset summary:

| Property | Count |
|---|---:|
| Screens | 120 |
| Small/icon targets | 40 (33.3%) |
| Non-occluded small targets | 33 |
| Screens with target occlusion | 19 (15.8%) |

The occlusion cases are intentionally severe: the overlay covers most of the target. They test whether a downstream system can avoid confidently treating an invisible target as fully observed.

This is a synthetic renderer, not a collection of real Windows screenshots. It uses a limited palette, a small set of fonts and labels, and known ground-truth boxes. Conclusions should not be generalized to arbitrary applications without a real-screen test.

## 3. Still-image codec experiment

Each of the 120 rendered screenshots was encoded and decoded independently. Median file size is reported across scenes. PNG and WebP lossless are pixel-exact; lossy codecs are assessed with PSNR and downstream synthetic-target probes.

Settings:
- PNG: optimized lossless.
- WebP: lossless method 6; lossy quality 80 and 50.
- JPEG: quality 90 and 70, optimized.
- AVIF: quality 55, speed 6.

### 3.1 Results

| Codec | Median bytes | Approx. Base64 chars | Size change vs PNG | Median PSNR |
|---|---:|---:|---:|---:|
| AVIF Q55 | 6,444 | 8,592 | −71.0% | 42.91 dB |
| WebP lossless | 8,032 | 10,710 | −63.8% | Pixel-exact |
| WebP Q50 | 9,968 | 13,291 | −55.1% | 40.33 dB |
| WebP Q80 | 12,760 | 17,014 | −42.5% | 42.25 dB |
| Optimized PNG | 22,192 | 29,589 | baseline | Pixel-exact |
| JPEG Q70 | 32,900 | 43,866 | +48.3% | 39.81 dB |
| JPEG Q90 | 46,259 | 61,679 | +108.5% | 42.79 dB |

Base64 character counts are estimates derived from the median compressed byte count (approximately 4/3 of the bytes). They are **not tokenizer counts**. A real model's tokenizer must be measured before estimating the actual prompt cost. Hexadecimal serialization would use approximately twice as many characters as bytes.

### 3.2 Interpretation

1. **WebP lossless is the safest current still-image baseline.** It reduced median size by 63.8% versus optimized PNG while preserving every pixel after decoding.
2. **AVIF Q55 is the strongest compression candidate in this limited test.** Its median PSNR was close to JPEG Q90, but its median file was about 86% smaller than JPEG Q90. It is lossy, so PSNR alone is not enough to approve it for precision control.
3. **JPEG is a poor default for this screen distribution.** Sharp text, edges, and flat-color UI regions are not a favorable workload for the tested JPEG settings; both outputs were larger than optimized PNG.
4. The result is specific to these synthetic screens and these encoder settings. It is not a general ranking of image codecs.

### 3.3 Small-target and text probes

A simple color-component detector was applied to decoded images. It used HSV saturation/value thresholds and connected components; the target box was counted as localized when a detected component had IoU ≥ 0.25 with the ground-truth target box.

- For the 33 non-occluded small targets, the detector localized 33/33 under every tested codec.
- This is a deliberately easy synthetic palette-based detector, not a general-purpose visual grounding model. It establishes that the tested compression settings did not erase these particular colored targets; it does not establish that an LLM can find them.

A separate Tesseract probe used a known target crop (the ground-truth ROI was supplied to the OCR stage) for 16 text-button cases:

| Codec | Exact target-label reads |
|---|---:|
| PNG lossless | 14/16 |
| WebP lossless | 14/16 |
| WebP Q50 | 14/16 |
| AVIF Q55 | 14/16 |
| JPEG Q70 | 12/16 |

This is a small, oracle-ROI OCR check, not full-screen OCR and not an LLM test. It only asks whether the target text remains recoverable once the correct button crop is already known. It does not test whether an agent can discover the crop or resolve duplicates elsewhere on the screen.

## 4. Video codec pilot

A 3-second sequence was generated at 1280×720 and 10 fps (30 frames). It contains a moving cursor, a target button changing color for several frames, and a temporary toast notification.

### 4.1 Constant-quality exploratory run

| Encoder setting | File bytes | Average kb/s | Mean frame PSNR |
|---|---:|---:|---:|
| H.264 CRF 26 | 20,966 | 55.9 | 41.50 dB |
| VP9 CRF 32 | 24,873 | 66.3 | 42.46 dB |
| AV1 CRF 32 | 13,595 | 36.3 | 43.05 dB |

These are codec-specific CRF settings, not equivalent quality or bitrate settings. The table is an exploratory observation, not a strict head-to-head rate-distortion result.

### 4.2 Bitrate-cap run

A second run used a 64 kb/s target/cap for the encoders. H.264 was configured for CBR; VP9 was tested in ordinary and screen-content-tuned modes; AV1 was given a 64 kb/s maximum rate.

| Encoder | File bytes | Actual average kb/s | Mean frame PSNR | Target-ROI PSNR |
|---|---:|---:|---:|---:|
| H.264 | 24,049 | 64.1 | 38.22 dB | 25.32 dB |
| VP9 | 25,750 | 68.7 | 33.64 dB | 22.13 dB |
| VP9 screen-content tune | 24,299 | 64.8 | 33.03 dB | 21.52 dB |
| AV1 | 8,870 | 23.7 | 41.41 dB | 26.59 dB |

Important caveat: the AV1 run used a maximum rate but did not achieve a matching 64 kb/s average; it encoded this clip at 23.7 kb/s. The AV1 result is promising under a bitrate ceiling, but this is not an equal-realized-bitrate comparison. A separate attempt to force AV1 minimum and maximum rates to 64 kb/s failed in the local encoder, so that comparison remains open.

The VP9 screen-content tuning flag did not improve this clip's measured PSNR. One clip is not sufficient to conclude that screen-content tools are ineffective; the result merely says that this parameter choice did not help here.

A direct OCR spot-check on some moving frames was unstable: the original, uncompressed source itself failed on the highlighted button in two sampled frames. Those OCR outputs are therefore not used to rank video codecs.

## 5. The critical distinction: compressed bytes are not a readable visual representation

A normal image/video codec optimizes the bitstream for storage and reconstruction by a decoder. It does not optimize the sequence of symbols for a text-only language model.

For a text-only endpoint, a binary stream would normally need to be serialized as Base64 or hexadecimal. The LLM then receives a text token sequence. Several things would have to be true for direct visual understanding:

1. The tokenizer must preserve a usable sequence of byte symbols.
2. The model must know the relevant container, entropy coding, transforms, filters, and color conversion.
3. Its learned computation must reliably execute those decoding steps over a sufficiently long sequence.
4. The model must then reason spatially over the reconstructed raster and produce precise target coordinates.
5. The full process must remain cheaper and more reliable than an external decoder plus compact textual telemetry.

The fact that a transformer contains algorithmic circuits makes this a legitimate experimental question. It does not make the five steps above automatic. Compressed entropy-coded data is intentionally designed to be compact, not locally human-readable.

## 6. Direct text-only model experiment: preregistered design

This is the next critical experiment. It must use a real text-only model endpoint and must not send image attachments, image tokens, or hidden visual embeddings.

### 6.1 Representation arms

For the same blinded screenshots, compare:

A. PNG bytes serialized as Base64, without decoder instructions.

B. WebP-lossless bytes serialized as Base64, without decoder instructions.

C. AVIF bytes serialized as Base64, without decoder instructions.

D. The same byte streams with a concise file-format/decoder specification supplied in the prompt.

E. A deliberately simple textual image codec: palette + run-length / rectangle primitives.

F. A visual-symbol representation known to be text, such as a compact grid, Braille/Unicode blocks, or an SVG-like primitive list.

G. OCR + detected geometry + state + uncertainty, with no image bytes.

H. An oracle scene graph, used only as an upper bound and never presented as a realistic encoder.

The central comparison is not just whether the model can repeat file-format facts. It is whether it can correctly answer blinded spatial questions from the actual encoded screen.

### 6.2 Decoder-capability ladder

To isolate whether internal algorithmic computation helps, run a progressive challenge:

- **Level 0:** Base64 only.
- **Level 1:** Base64 plus the format name.
- **Level 2:** Base64 plus the decoding algorithm/specification.
- **Level 3:** a small, explicitly documented RLE/palette stream.
- **Level 4:** an unseen but structurally similar synthetic codec, to test algorithmic generalization rather than memorized examples.

A model that succeeds only after an explicit specification is not evidence that it already contains a useful decoder prior. A model that generalizes to a new simple codec without being shown its decoded pixels would provide stronger evidence for internal algorithm simulation.

### 6.3 Task and evaluation

Use at least 100 held-out screens and a separate temporal set. Randomize labels, locations, colors, and layouts. Keep file names, metadata, prompt order, and target identifiers from leaking the answer.

Ask the model to return a click coordinate and confidence, plus an optional short explanation. Score:

- whether the click lands inside the correct target;
- coordinate error in pixels;
- correct disambiguation of repeated labels;
- performance on 8–24 px targets;
- ability to identify occluded versus visible controls;
- detection of a changed button or notification across frames;
- actual tokenizer tokens, latency, and bytes transferred.

The primary metric remains **successful action per token and per unit of latency**, not visual PSNR or OCR recall.

Use one fixed text-only model and tokenizer in the first test. Then repeat on a second model to test whether a result is model-specific. Do not mix image-capable endpoints into this comparison.

## 7. Current engineering recommendation

For the next screen-language implementation, keep codec transport separate from the LLM-facing representation:

- **Static keyframe:** WebP lossless as the safe default candidate; AVIF as a more aggressive option requiring additional task validation.
- **Moving screen:** AV1 as a candidate video transport codec, pending a properly rate-matched comparison and tests on real UI recordings.
- **LLM-facing channel:** do not expose raw Base64 as the primary representation yet. First test it as a deliberately separate research arm. The default should remain readable geometry/text/state telemetry plus selective local detail.
- **Recovery:** preserve frame IDs, base-frame IDs, timestamps, checksums, and keyframe recovery from prior rounds. A compressed stream that cannot be synchronized or verified is not useful for control.

A practical hybrid may be strongest: a standard codec stores/transports the pixels efficiently; a local decoder and lightweight perception stage derive OCR, geometry, color, occlusion, and temporal changes; the text-only LLM receives the compact structured representation. This remains compatible with an API that accepts text only.

## 8. Limits and unresolved questions

- No real text-only LLM was asked to decode Base64 or codec streams in this round.
- No paid Hugging Face compute job was launched.
- The rendered screens are synthetic and the palette-based geometry detector uses strong prior knowledge.
- OCR used known target crops in the direct probe; end-to-end localization and OCR are still untested on real screenshots.
- The still-image test covers PNG, WebP, JPEG, and AVIF, not every learned neural codec.
- The video test uses one synthetic 30-frame clip. Rate-distortion, temporal flicker, tiny-target preservation, cursor fidelity, and OCR need a larger suite.
- A model-specific inference endpoint and tokenizer are necessary for the direct decoding hypothesis to become an empirical result.

## 9. Next work

1. Build the actual text-only model harness and run the blinded Base64/hex/codec-specification experiment.
2. Add SVG/Braille/ANSI and compact RLE/palette encoders as readable-symbol baselines.
3. Expand video tests to multiple UI sequences and equal-realized-bitrate settings.
4. Test real Windows screenshots with sub-24-pixel targets, repeated controls, text scaling, anti-aliasing, overlays, and cursor movement.
5. Optimize the final representation by action success, token count, and latency together.

