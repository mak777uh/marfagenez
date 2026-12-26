# Visual Screen Language — Round 013: Resolution Boundary and Raster-versus-Geometry Blind Tests

Date: 2026-12-26

## Purpose

This round probes where the current model's simple raster-decoding ability begins to fail as resolution grows, and tests whether a geometry-oriented representation can bypass that bottleneck.

Three separate hidden batches were generated:
1. row-aligned Base64 at 16×16 and 32×32;
2. row-aligned hexadecimal at 16×16 and 32×32;
3. row-indexed horizontal runs at 32×32.

All batches used fresh secret entropy. Each batch had a separate hidden answer key and SHA-256 commitment. Predictions were recorded before scoring. The scorer verified every commitment before reporting the results.

Task: identify the unique filled square amid isolated pixel noise and short line distractors; predict top-left coordinates, side length, and quadrant. One means occupied; raster bytes are MSB-first; each row is independently encoded.

This is still a small synthetic benchmark, not a GUI task.

## 1. Row-aligned Base64 raster test

Six independent screens: three at 16×16 and three at 32×32.

Commitment:
a053ba3dcc7609672e8144db7ac266d23722eba22c0aebb1c317075a6792a881

| ID | Size | Predicted top-left | True top-left | Predicted side | True side | Predicted quadrant | True quadrant | Exact result |
|---|---:|---:|---:|---:|---:|---|---|---|
| V01 | 16×16 | (9,9) | (9,9) | 4 | 4 | SE | SE | Correct |
| V02 | 16×16 | (2,8) | (2,8) | 4 | 4 | SW | SW | Correct |
| V03 | 32×32 | (1,20) | (2,20) | 5 | 5 | SW | SW | Incorrect |
| V04 | 32×32 | (0,6) | (4,6) | 4 | 4 | NW | NW | Incorrect |
| V05 | 32×32 | (23,10) | (23,10) | 5 | 5 | NE | NE | Correct |
| V06 | 16×16 | (9,2) | (3,2) | 4 | 4 | NE | NW | Incorrect |

Results:
- exact bounding-box/top-left-and-size: 3/6;
- quadrant: 5/6;
- at 16×16: exact 2/3;
- at 32×32: exact 1/3, quadrant 3/3.

The misses show the model retained coarse region information more reliably than exact horizontal coordinates. These failures may reflect manual Base64 arithmetic and byte-to-pixel indexing rather than a hard intrinsic model limit.

## 2. Row-aligned hexadecimal raster test

Four independent screens: two at 16×16 and two at 32×32.

Commitment:
33a231f19c2ff11775fa74fc81f3990a6b052353de297d2f6e19f22b372857f7

| ID | Size | Predicted top-left | True top-left | Predicted side | True side | Predicted quadrant | True quadrant | Exact result |
|---|---:|---:|---:|---:|---:|---|---|---|
| H01 | 16×16 | (8,1) | (8,1) | 4 | 4 | NE | NE | Correct |
| H02 | 16×16 | (2,8) | (2,8) | 4 | 4 | SW | SW | Correct |
| H03 | 32×32 | (6,12) | (6,12) | 5 | 5 | NW | NW | Correct |
| H04 | 32×32 | (12,3) | (8,3) | 4 | 4 | NE | NW | Incorrect |

Results:
- exact: 3/4;
- quadrant: 3/4;
- at 16×16: exact 2/2;
- at 32×32: exact 1/2.

Combining the two pixel encodings:
- 16×16: 4/5 exact (80%);
- 32×32: 2/5 exact (40%);
- overall: 6/10 exact (60%).
This sample is too small to estimate a stable scaling curve, but it suggests exact localization becomes harder as raster size increases.

## 3. Geometry control: row-indexed horizontal intervals

Four new independent 32×32 screens were encoded as horizontal occupied intervals. The stream lists a row index and the inclusive start/end coordinates of each non-background run. No target IDs or labels were encoded.

Commitment:
5f3796aa972ba580f00a335337f9ea8b5e38ba71c4dc4c9ee1781e32ad726956

| ID | Predicted top-left | True top-left | Predicted side | True side | Predicted quadrant | True quadrant | Result |
|---|---:|---:|---:|---:|---|---|---|
| R01 | (5,8) | (5,8) | 4 | 4 | NW | NW | Correct |
| R02 | (25,8) | (25,8) | 4 | 4 | NE | NE | Correct |
| R03 | (17,1) | (17,1) | 5 | 5 | NE | NE | Correct |
| R04 | (2,23) | (2,23) | 4 | 4 | SW | SW | Correct |

Results: exact 4/4 on 32×32.

Character cost:
- row-aligned Base64, 32×32: 287 characters each;
- row-aligned HEX, 32×32: 287 characters each;
- interval geometry: 175–204 characters (mean 190.75).

In this sparse synthetic set, row-indexed interval geometry was between approximately 29% and 39% shorter than the full row-aligned raster serialization, and it yielded exact coordinates on all four samples.

Important caveat: this encoding exposes horizontal runs directly. It is not a generic compressed raster and it may become less efficient on dense or text-heavy screens. It preserves the exact spatial evidence in these tests but does not yet include color, z-order, cursor state, or arbitrary partial occlusion.

## 4. Combined results and interpretation

| Representation | Resolution | Exact localization | Character cost | Current reading |
|---|---:|---:|---:|---|
| Row-aligned Base64 | 16×16 | 2/3 | 79 | Works on some tiny rasters |
| Row-aligned Base64 | 32×32 | 1/3 | 287 | Coarse region survives; exact x/y degrades |
| Row-aligned HEX | 16×16 | 2/2 | 79 | Best small-raster result in this batch |
| Row-aligned HEX | 32×32 | 1/2 | 287 | Exact localization still fragile |
| Row-indexed intervals | 32×32 | 4/4 | 175–204 | Strongest result here |

Interpretation:

1. The observed difficulty is not simply "the model cannot see a 32×32 image". At 32×32, the model still found the correct quadrant in most pixel-coded trials.
2. Exact coordinate recovery is more fragile than coarse localization when the model manually reconstructs Base64/HEX bytes.
3. An explicit spatial representation can remove the need for low-level bit unpacking and produce exact coordinates at the same resolution.
4. The geometry result is promising but should not yet be treated as evidence that geometry is universally superior. The benchmark was deliberately sparse and contained one unique square target.
5. The next comparison must include dense glyph-like regions, multiple competing shapes, overlapping objects, colors, and repeated UI controls.

## 5. What this tells us about the latent-capability hypothesis

A useful way to map the receiver is to distinguish levels of spatial competence:

- Level A: coarse region/quadrant inference;
- Level B: object/boundary localization;
- Level C: exact coordinate recovery;
- Level D: multiple-object relations and occlusion;
- Level E: temporal continuity and control-state inference.

This round suggests that the model can sometimes reach Level C on low-level raster signals at 16×16, and consistently reached Level C on a small 32×32 geometry representation. It does not show a dedicated visual circuit or a general visual faculty. It gives a behavioral profile: some transformations are easier to execute than others.

A likely bottleneck is the number of intermediate transformations required from the model:
- Base64 symbols → bytes;
- bytes → bit positions;
- bit positions → row/column coordinates;
- coordinates → object boundary;
- boundary → answer.

Row-indexed intervals skip the first three steps and expose spatial primitives directly. That may be the reason they work better.

## 6. Next high-impact experiments

P0:
1. Compare row-indexed intervals, vertical-merged rectangles, and sparse points at 32×32 on multi-object images.
2. Add dense text-like and icon-like patterns to test whether interval geometry still compresses well.
3. Introduce overlapping layers and partial occlusion; require explicit z-order and visible/hidden classification.
4. Compare equal character budgets first, then exact tokenizer tokens where a target model tokenizer is available.
5. Run isolated model sessions per item to avoid cross-item priming.

P1:
1. Add 64×64 and 128×128 only for the leading encodings.
2. Introduce 2-bit color planes and small palettes.
3. Track a cursor as a separate entity with x/y, timestamp, trajectory, and button state.
4. Move from square recognition to a simulated click task where the target is specified by visual context rather than a target ID.

Do not yet spend time on high-resolution DCT/wavelet or neural latent codecs. The immediate bottleneck is exact, robust spatial grounding. The next step is to see whether geometry and relations can preserve that grounding when the scene becomes a real miniature interface.

## 7. Conclusion

The most useful result of this round is not the 3/6 Base64 or 3/4 HEX score by itself. It is the contrast between raster-byte decoding and row-indexed geometry:

- Raster bytes: compact but exact coordinates begin to fail at 32×32 in this pilot.
- Spatial intervals: slightly longer than the raw binary stream in some cases, but here shorter than Base64/HEX and exactly localizable.

The current leader for the next GUI experiments is a hybrid spatial representation: large flat areas as rectangles, irregular details as row intervals, and explicit metadata for layers and temporal events.
