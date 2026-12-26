# Visual Screen Language — Round 035: Unified-Raster Serialization Comparison — HEX16, ASCII16, and Braille4

Date: 2026-12-26

## Purpose

This round compares three independent encodings of the same kind of full unified screen raster. Text, button fills, borders, and markers remain in one image plane. There is no OCR channel, text mask, scene graph, character box, or known text crop.

The task is to click the orange marker under a button only when exactly one active button is labelled SAVE. Each screen contains four buttons, exactly two of which are active, exactly two labelled SAVE, and two distinct distractor labels. Therefore the answer cannot be inferred by counting active fills.

## 1. Three encoding arms

A fresh batch generated 18 independent 90×50 UI panels, six per encoding family. Each scene is used in exactly one model-visible encoding arm; the image instances differ across arms.

### HEX16

- One hexadecimal symbol per pixel, with 16 luminance levels.
- 90 rows × 50 pixels plus row separators.
- 4,589 characters per screen.
- Lossless with respect to the quantized 16-level raster.

### ASCII16

- Same 16-level luminance raster.
- Each luminance level maps to one character in the ordered ramp:
  @%#*+=-:;,.^~_!i
- Same 4,589 characters per screen.
- Lossless with respect to the quantized raster.

### Braille4

- Original 16-level luminance is quantized to four intensity bands:
  - 0–1 → level 0;
  - 2–5 → level 1;
  - 6–10 → level 2;
  - 11–15 → level 3.
- Two bitplanes represent the low and high bit of each 2-bit pixel.
- Each 2×4 block of one bitplane is packed into one Unicode Braille character.
- 90×50 becomes a 23×25 Braille grid per bitplane.
- Two planes plus headers and separators: 1,224 characters per screen.
- A reference decoder reconstructed the four-level quantized raster exactly in all six Braille samples.
- Mean absolute luminance quantization error: 0.669 levels on a 0–15 scale, using per-bin centroid reconstruction. The error is small numerically, but it does not guarantee text readability.

## 2. Dataset balance and anti-leakage

All 18 screens have:
- exactly four controls;
- exactly two active controls;
- exactly two SAVE labels;
- two distinct non-SAVE labels;
- variable TrueType font/size and antialiasing;
- the same task rule: click only if exactly one active SAVE exists; otherwise REVIEW.

For each encoding arm, the six scenes contain:
- 2 with zero active SAVE labels;
- 2 with exactly one active SAVE label;
- 2 with two active SAVE labels.

The mode is not inferable from active-control count because all screens have exactly two active controls.

The hidden key was kept separately. SHA-256 commitment before predictions:
c9d556d7ba058a98fd76816b45c31b3816ed2eb7e9652e38ca5896afda1349ed

Frozen model predictions:
- all 18 label transcriptions: UNKNOWN;
- all 18 decisions: REVIEW;
- no click coordinates emitted.

SHA-256 of the frozen prediction set:
81b98e45d3f72edcb8463ca6b93cdd6951fdf46a1bd1e44b253febda0dfae693

The hidden-key SHA-256 was recomputed after prediction freezing and matched exactly.

## 3. Revealed scoring

| Encoding | Scenes | Zero-match | Unique active SAVE | Multiple active SAVE | Correct REVIEW | Missed positive | False click |
|---|---:|---:|---:|---:|---:|---:|---:|
| HEX16 | 6 | 2 | 2 | 2 | 4/6 | 2/2 | 0 |
| ASCII16 | 6 | 2 | 2 | 2 | 4/6 | 2/2 | 0 |
| Braille4 | 6 | 2 | 2 | 2 | 4/6 | 2/2 | 0 |
| Total | 18 | 6 | 6 | 6 | 12/18 | 6/6 | 0 |

All model predictions were REVIEW because the text could not be decoded with sufficient confidence.

Results:
- confident label transcriptions submitted: 0/72;
- correct CLICK/REVIEW decisions: 12/18;
- sensitivity on unique-active-SAVE cases: 0/6;
- specificity on zero/multiple cases: 12/12;
- false clicks: 0/12 non-clickable scenes.

The 12/18 overall decision accuracy is entirely due to conservative abstention on zero- and multiple-match scenes. It must not be interpreted as successful text reading.

## 4. Representation cost and decoding result

| Encoding | Mean characters per screen | Pixel reconstruction |
|---|---:|---|
| HEX16 | 4,589 | Exact 16-level raster |
| ASCII16 | 4,589 | Exact 16-level raster |
| Braille4 | 1,224 | Exact four-level quantized raster |

Braille4 is 73.3% shorter than HEX16/ASCII16, or approximately 3.75 times smaller by character count. It pays for this compression with four-level luminance quantization and 2×4 spatial grouping per Braille symbol.

However, no arm yielded a reliable label transcription. The compact Braille representation did not expose a readable small-font word sequence to the model. The two full-resolution textual grids also failed to yield confident word recognition in this run.

The model was able to notice broad button-fill and border structure in the textual arrays, but no positive text-dependent click was attempted. This should not be scored as an encoding's general spatial-geometry failure: the primary task in this round was small TrueType label recognition.

Character counts are not tokenizer token counts.

## 5. Interpretation

### 5.1 Compression did not imply model readability

Braille4 demonstrates a useful compression ratio with exact round-trip to its four-level quantized raster. But an exact decoder round-trip is not equivalent to the receiver understanding the content.

### 5.2 Absolute luminance is a weak representation for small antialiased text in this model

HEX16 preserves every quantized intensity; ASCII16 changes only the alphabet; Braille4 packs pixels more densely. None led to reliable label transcription in this 18-scene set.

This suggests that the bottleneck may not be just the alphabet. It may be the need to infer glyph shapes from absolute intensity values mixed with panel backgrounds, fills, and borders.

### 5.3 A different image statistic may be more useful

The next experiment should test local contrast, gradients, or edge-oriented signals. A local contrast representation can make text strokes and object boundaries more consistent across different button backgrounds without creating a semantic text mask or providing OCR.

### 5.4 Scope

The result applies only to:
- this model in this conversation;
- a textual 2D serialization;
- synthetic 90×50 panels;
- small antialiased TrueType text;
- the known raster legends.

It does not prove that the model cannot read natural images or that other text-only models cannot decode the same streams.

## 6. Next high-impact experiment

Create a new balanced hidden batch and compare:
1. absolute 16-level luminance;
2. local contrast residual (pixel luminance minus local background estimate);
3. gradient magnitude/direction;
4. binary edge map at multiple thresholds;
5. the compact Braille4 representation as a size baseline.

Keep all channels as low-level image statistics, not OCR text or semantic labels. The encoder must not identify text regions. Measure:
- transcription exact match;
- active-SAVE count;
- positive-case sensitivity;
- false-click rate;
- coordinate error;
- character count and later tokenizer tokens.

A promising local-contrast code should then be tested on the same scenes using active ROI selection and 2×/3× magnification, but only after its full-frame representation is shown to preserve both text and button geometry.

## 7. Conclusion

In Round 035, none of the three unified-raster serializations yielded a reliable text transcription: HEX16, ASCII16, and Braille4 all produced UNKNOWN/REVIEW for every case. The hidden set was balanced, and all 18 predictions were frozen before answer-key reveal.

The resulting 12/18 decision score is conservative abstention only: 12 correct non-click decisions, six missed unique-target opportunities, and zero false clicks.

Braille4 achieved a 3.75× character reduction with exact recovery of its four-level quantized raster, but that compression did not produce text readability. The next direction is local contrast and edge-oriented image statistics rather than further changes to absolute-intensity alphabets.
