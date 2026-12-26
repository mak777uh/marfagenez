# Visual Screen Language — Round 009: Vertical Run Merging and Model-Oriented 2D Raster Codes

Date: 2026-12-26

## Purpose

Rounds 007–008 found a recurring trade-off:

- Standard codecs store UI-like images compactly, but their Base64 payloads were not directly interpretable in the self-test.
- Text-visible rasters (HEX, RLE, ASCII) were interpretable, but their character cost was high.
- A simple Base64 bitmap was readable at 8×8 and 12×12, but whole-stream decoding was not demonstrated at 16×16.
- Preserving spatial boundaries made Base64 easier to reason about.

This round tests a better 2D text representation: merge identical horizontal pixel runs across adjacent rows into rectangles. A second version uses fixed-width base-36 coordinates to reduce punctuation and decimal digits.

The experiment uses 100 synthetic 64×40 multi-color UI-like screens and measures exact reconstruction, encoded length, and the difference between model-readable geometry and standard image compression.

## 1. Dataset

The renderer created 100 deterministic synthetic 64×40 screens, 25 per family:

1. flat_ui: window frame, title strip, panels, labels, buttons, and occasional cursor/notification.
2. repeated_cards: repeated card panels, separators, small labels, and repeated controls.
3. text_dense: compact text-like rows with separators.
4. icons_overlay: small geometric icons, overlays, and cursor.

The palette has four discrete levels: background, dark, mid-tone, and accent. For codec comparison, these levels were mapped to luminance values 0, 85, 170, and 255 so the image codecs received a normal full-range signal rather than four nearly-black values.

The generator uses synthetic UI shapes and a small set of bitmap-font labels. It is not a real Windows screenshot dataset.

## 2. Compared textual encoders

### A. Row-span RLE (RR1)

For each row, list each non-background horizontal run as:

    y:x+length=value

Runs of different colors are separate. The decoder paints each run at the specified row and x-coordinate.

### B. Vertical-merged rectangles (VR1)

First extract the same horizontal runs. If an identical (x_start, x_end, color) run occurs on consecutive rows, extend it vertically into one rectangle. The output record is:

    x,y,width,height,color

Rectangles are disjoint, and the decoder paints them to reconstruct the exact raster.

### C. Fixed-width base-36 rectangles (R36)

Use the same rectangles, but encode coordinates in fixed-width base-36 fields:
- x: 2 characters
- y: 2 characters
- width: 2 characters
- height: 2 characters
- palette value: 1 character

Each record is nine characters plus one record separator. The schema and field widths are stated once in the header.

This is a deliberately small, explicit code. It does not rely on a learned dictionary or semantic object detector.

## 3. Exact reconstruction and textual size

Both row-span RLE and vertical-merged rectangles reconstructed all 100 images pixel-for-pixel.

| Family | Median RR1 chars | Median VR1 chars | VR1 reduction |
|---|---:|---:|---:|
| Flat UI | 2,208 | 1,561 | 29.3% |
| Repeated cards | 2,795 | 1,572 | 43.8% |
| Text dense | 3,163 | 2,729 | 13.7% |
| Icons and overlays | 1,040 | 657 | 36.8% |
| All 100 | 2,443.5 | 1,564 | 36.0% |

Additional results:
- VR1 was shorter than RR1 in 100/100 screens.
- Mean RR1 length: 2,291.6 characters.
- Mean VR1 length: 1,624.6 characters.
- Median VR1 rectangle count: 134; mean: 138.
- No pixel loss was introduced by either representation.

The strongest benefit is on repeated panels and large flat regions. Text-dense screens benefit less because small glyph runs vary from row to row.

## 4. Fixed-width base-36 result

The R36 decoder reconstructed all 100 images exactly.

| Measure | VR1 decimal rectangles | R36 base-36 rectangles |
|---|---:|---:|
| Median characters | 1,564 | 1,353 |
| Mean characters | 1,624.6 | 1,392.8 |
| Round-trip exact | 100/100 | 100/100 |
| Shorter in paired screens | baseline | 100/100 |

Mean character reduction from fixed-width base-36 fields was 14.3%. Family medians:

| Family | VR1 median | R36 median |
|---|---:|---:|
| Flat UI | 1,561 | 1,343 |
| Repeated cards | 1,572 | 1,353 |
| Text dense | 2,729 | 2,333 |
| Icons and overlays | 657 | 563 |

This is a consistent improvement, but it does not close the gap to conventional file compression. The representation remains intentionally explicit and parseable.

## 5. Standard codec/storage comparison on the same screens

The same 100 screens were encoded as lossless PNG and lossless WebP. AVIF was tested at quality settings 75, 55, and 35.

| Representation | Median bytes | Notes |
|---|---:|---|
| WebP lossless | 246 | Exact pixel reconstruction |
| PNG optimized | 321.5 | Exact pixel reconstruction |
| AVIF Q75 | 473.5 | Exact pixel reconstruction in this palette test |
| AVIF Q55 | 473 | Exact pixel reconstruction in this palette test |
| AVIF Q35 | 472 | Exact pixel reconstruction in this palette test |

The AVIF encoder preserved the four-level pixel values exactly in this specific test even at the tested quality settings. This should not be generalized to arbitrary screen images or AVIF configurations. For these tiny 64×40 frames, AVIF had a larger file than both lossless WebP and PNG.

For reference:
- A fixed 2-bit-per-pixel packed raster required 640 bytes, about 856 Base64 characters.
- The median VR1 representation required 1,564 characters.
- The median R36 representation required 1,353 characters.
- The median lossless WebP file was 246 bytes (roughly 328 Base64 characters if serialized).

Thus, conventional codecs still win decisively for storage/transport. The textual rectangle code is a more expensive but directly interpretable representation.

A preliminary AVIF run used palette values 0–3 directly and was invalid as a normal luminance test; those results are discarded. The corrected comparison uses 0/85/170/255.

## 6. Interpretation

### 6.1 Vertical merging is a useful exact transform

It captures repeated scanline structure in UI surfaces and card layouts. It is especially effective when large rectangles recur over many adjacent rows. It is less effective for dense text, where each glyph creates many small intervals.

### 6.2 A simple text code can reduce the cost without hiding the spatial structure

Fixed-width base-36 fields reduce punctuation and coordinate length while keeping a predictable record boundary. That is more useful for an LLM-facing protocol than an opaque compressed byte stream, but actual token cost and decoding behavior still need direct testing.

### 6.3 The best solution likely needs two representations

A standard codec such as WebP lossless is still the best storage/transport baseline in this particular dataset. A model-facing stream should be a separate representation optimized for spatial reasoning:
- merged rectangles for flat regions;
- row spans for irregular local detail;
- OCR text and exact text bounds where available;
- explicit layering/occlusion and confidence;
- a small ROI patch when geometry alone is ambiguous.

A dual-channel architecture avoids asking the LLM to infer pixels from a generic compressed file, while avoiding the need to send every pixel as a verbose text record.

## 7. Limitations

- Synthetic 64×40 scenes are not real desktop captures.
- The renderer uses a fixed four-level palette and simple bitmap text.
- The row-run and rectangle encoders were tested for exact reconstruction, not for LLM action success.
- Character counts are not tokenizer counts.
- No model API, latency benchmark, or external decoding model was used.
- The R36 schema is known to the model; a separate blind task benchmark is still needed.
- The codec sizes are specific to these images and settings, not universal rankings.

## 8. Next experiment

1. Run a hidden-seed self-decoding benchmark with at least 100 items and a separate answer-key reveal, reducing deterministic-seed leakage.
2. Test the R36/VR1 representation on mini-interfaces with repeated button labels, small targets, cursor, tooltips, and occlusion. Score target selection and coordinate error.
3. Add a mixed encoder that uses merged rectangles for large flat structures and local row spans only for irregular regions.
4. Test region-level OCR and geometry extraction separately from raster compression.
5. Optimize the final pipeline by exact action success per token and per latency, not by pixel reconstruction size alone.
