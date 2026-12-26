# Visual-to-text research — Round 002: adaptive spatial codes

**Date:** 2026-12-26  
**Status:** exploratory benchmark; synthetic images only  
**Repository target:** default branch `master`  
**Scope:** encode screen-like raster data as explicit text that a text-only LLM could inspect. This round measures representation size and exact reconstruction, not LLM task accuracy.

## Executive result

The most promising direction remains a **hybrid spatial program**, not a single universal codec:

1. palette-indexed geometric regions for flat UI;
2. exact local raster/patch residuals where geometry fragments;
3. ROI requests for details that a global summary cannot preserve;
4. temporal deltas for changes between frames.

This round adds an important refinement: **geometry should be costed in the final textual grammar**, not selected by visual simplicity alone. Palette-indexed rectangles with compact base-36 coordinates reduced serialized character count by about 31–35% on three structured synthetic scenes, but became worse than plain RGB-hex rectangles on noise. A naive quadtree and an 8×8 tile dictionary were also poor in this textual form.

No claim is made that these are token savings or that a real LLM can already operate from these encodings.

## Questions tested

- Does a shared palette plus rectangle references beat repeating RGB in every rectangle?
- Do compact base-36 coordinates materially help?
- Does a fixed 8×8 tile dictionary help repeated UI structure?
- Does a naive quadtree provide a useful adaptive alternative?
- Where do these methods fail?

## Test corpus

Four deterministic 128×96 RGB scenes were generated:

- **UI:** flat background, framed panel, header, three colored controls and divider.
- **Text-like:** synthetic black strokes and horizontal rules on white; not a real font or OCR benchmark.
- **Noise:** seeded independent random RGB pixels.
- **Repeated:** nine repeated card-like elements.

These are deliberately small diagnostic scenes. They do not represent the diversity of real Windows screenshots.

## Methods and measured results

All lengths below are **serialized characters**, not model tokens.

| Scene | RGB-hex rectangle records | Palette + base-36 rectangles | Naive quadtree | 8×8 palette tile dictionary |
|---|---:|---:|---:|---:|
| UI | 942 | **650** | 28,275 | 3,065 |
| Text-like | 4,430 | **2,873** | 46,829 | 7,210 |
| Noise | **209,343** | 248,643 | 123,007 | not applicable* |
| Repeated cards | 2,310 | **1,543** | 48,835 | 3,181 |

\* The palette-tile text grammar used one character per palette index and was limited to 62 symbols; the noise image exceeded that palette capacity. This is a format limitation, not evidence that all tile codecs fail.

### Palette-indexed rectangles

The encoding sends one palette once, then each rectangle as `x,y,width,height,palette_id`. Compared with repeating RGB hex in each rectangle, character counts changed:

- UI: **−31.0%**
- Text-like: **−35.2%**
- Repeated cards: **−33.2%**
- Noise: **+18.8%** (worse)

This is a meaningful structured-scene gain, but not a universal win. Palette overhead and references are beneficial only when colors recur enough to amortize the palette.

### Base-36 coordinates

Changing decimal coordinates to base-36 reduced character counts by a further **8.2–11.4%** across the four scenes. This is a character-level result only. It may not reduce tokens proportionally: tokenizer merges can favor decimal punctuation or split unfamiliar base-36 strings unpredictably. The next benchmark must measure actual tokenizer counts.

### Quadtree and tile dictionary

The tested quadtree recursively split until uniform regions or 2×2 leaves, serializing raw leaf data as hex. It was dramatically worse on structured scenes because node/coordinate syntax overwhelmed the savings. Noise was smaller than rectangle serialization, but still not competitive with a binary codec—and its text representation remains expensive.

The fixed 8×8 palette-tile dictionary also lost to rectangles on the structured scenes. Dictionary definitions plus the tile-index grid cost more than the simple geometry. This rejects **this naive textual tile grammar**, not dictionary coding in general. Larger/reused templates, variable-size tiles, and grammar-level references remain open.

## Correctness checks and implementation note

- Palette-rectangle decoding was checked against every source pixel for all four scenes: exact reconstruction passed.
- The prototype initially contained a vertical-extent bookkeeping error in rectangle merging. The implementation was corrected to extend an active rectangle through each consecutive row; all reported palette-rectangle exactness checks were run after that correction.
- The quadtree and tile results are size probes, not complete codec comparisons with optimized binary formats.

## Interpretation

The useful unit is not necessarily a pixel, tile, or semantic object. It is a **textually economical spatial fact** that can be referred to unambiguously:

- “region R occupies this rectangle and has palette entry P” is cheap and directly interpretable;
- repeated RGB values should be factored out;
- a region that fragments into hundreds of tiny rectangles should switch representation;
- high-entropy areas should not be forced into geometric syntax.

This suggests a **mixture-of-representations encoder** with a per-region cost model:

\[
C(r,m)=C_{syntax}(r,m)+C_{payload}(r,m)+C_{reference}(r,m)
\]

For each candidate region, choose the representation with the lowest estimated *final serialized cost*, subject to exactness or an explicitly declared distortion budget. Candidate modes should include at least: flat fill, rectangle set, contour/path, palette raster patch, and raw local residual. A mode switch must include its own header cost.

A key new idea for the next round: **do not partition first and encode second**. Jointly choose region boundaries and representation mode by minimizing total grammar cost. A visually neat segmentation can be textually expensive.

## What this round does NOT establish

- No real Windows screenshots were tested.
- No real text rendering, OCR, icon, cursor, transparency, or overlapping-window benchmark was run.
- No actual LLM API call or blind action task was run.
- No tokenizer was available in the local test environment; character counts must not be presented as token counts.
- No latency or end-to-end control success was measured.

## Next round: cost-based hybrid segmentation

1. Compare rectangle, contour/path, and palette-raster patch encodings on the *same* exact regions.
2. Build a greedy or dynamic-programming region splitter that includes mode-header and palette costs.
3. Test mixed modes: geometry for flat areas, raster residuals for text/icon/detail areas.
4. Add ROI refinement: global low-cost map, then exact patch requests for selected coordinates.
5. Test cursor and small-target retention at 1920×1080.
6. Obtain actual tokenizer counts for at least one target model; do not estimate tokens as characters divided by a constant.
7. Acquire representative Windows screenshots with permission and create a fixed benchmark set. Keep synthetic cases as controlled unit tests.

## Decision

**Keep:** palette-indexed geometry, exact local residuals, ROI refinement, temporal delta.

**Do not use as a universal representation:** naive quadtree, fixed 8×8 textual tile dictionary, raw pixel streams.

**Current hypothesis:** the winning architecture is a cost-based hybrid textual scene representation, progressively refined on demand. This remains a hypothesis pending real screenshots and direct LLM action tests.
