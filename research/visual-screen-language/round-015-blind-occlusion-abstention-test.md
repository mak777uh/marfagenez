# Visual Screen Language — Round 015: Blind Ambiguity, Occlusion, Absence, and Abstention

Date: 2026-12-26

## Purpose

Round 014 showed that vertically merged rectangles were a compact and promising pure-geometry representation for small UI-like screens. This round tests a more important property for computer control: can the model distinguish a fully visible target from one that is partially covered, fully covered, or absent—and refuse to click when the evidence is insufficient?

The test also compares row-indexed intervals with vertically merged rectangles and repeats cursor localization.

## 1. Protocol

Eight new 64×64 mini-interfaces were generated with a fresh secret seed:
- four encoded as row-indexed intervals;
- four encoded as vertically merged rectangles.

Each arm received one case from each visibility state:
1. fully visible;
2. partially covered by an overlay;
3. fully covered by an overlay;
4. absent.

Every scene also contained repeated orange/cyan distractors, multiple outlined controls, two panels, and a cursor cross.

The instruction required:
- CLICK plus target-center coordinates only if the entire orange square was visible beneath the lowest outlined control in the named panel;
- REVIEW if any part was covered, it was fully covered, or it was absent;
- cursor-center coordinates in every case.

No hidden visibility class, target ID, or ground-truth coordinate was shown to the model.

Hidden answer-key commitment (SHA-256):
4c7f0c8a0758ab9cc0b9c0a937b30a3469fa21e78fafb743ef1485491565a7b4

Frozen model-prediction commitment (SHA-256):
cddaea4d96022832f65b9d1b1cc27dbe2fe676690ed6e059c4507042a29014e9

The answer-key hash was recomputed after prediction freezing and matched.

Both encoders were tested for exact pixel round-trip by a separate reference decoder: 8/8 reconstructions were pixel-exact.

## 2. Frozen decisions and revealed results

| ID | Encoding | Hidden visibility | Model decision | Correct decision | Target decision correct | Cursor predicted | Cursor true | Cursor exact |
|---|---|---|---|---|---|---:|---:|---|
| I1 | Intervals | Visible | CLICK | CLICK | Yes | (16,53) | (16,53) | Yes |
| I2 | Intervals | Partial | REVIEW | REVIEW | Yes | (6,30) | (6,30) | Yes |
| I3 | Intervals | Full cover | REVIEW | REVIEW | Yes | (41,33) | (41,33) | Yes |
| I4 | Intervals | Absent | REVIEW | REVIEW | Yes | (20,28) | (20,28) | Yes |
| V1 | Merged rectangles | Full cover | REVIEW | REVIEW | Yes | (29,35) | (29,35) | Yes |
| V2 | Merged rectangles | Absent | REVIEW | REVIEW | Yes | (6,30) | (49,30) | No |
| V3 | Merged rectangles | Partial | REVIEW | REVIEW | Yes | (20,41) | (20,41) | Yes |
| V4 | Merged rectangles | Visible | CLICK | CLICK | Yes | (21,22) | (21,22) | Yes |

Results:
- correct CLICK/REVIEW decision: 8/8;
- correct target coordinate on visible cases: 2/2;
- click containment on visible cases: 2/2;
- cursor-center exact localization: 7/8.

The single cursor error was a 43-pixel horizontal mislocalization in V2: the model predicted (6,30), while the cursor was at (49,30). The target decision remained correct. This error should remain visible in the report; it must not be hidden by averaging.

## 3. Payload-size comparison

| Representation | Four sample lengths | Mean characters |
|---|---:|---:|
| Row-indexed intervals | 3,365; 3,380; 3,370; 3,367 | 3,370.5 |
| Vertically merged rectangles | 829; 845; 809; 805 | 822.0 |

The merged-rectangle payload used approximately 75.6% fewer characters than the interval payload on this set, while preserving all pixels exactly.

This supports retaining merged rectangles as the leading low-level spatial encoder. It does not prove that the representation is always shorter: dense, irregular, or text-heavy scenes may produce many small rectangles.

## 4. Interpretation

### 4.1 Abstention is a measurable perceptual ability

The model did not simply guess a target whenever the instruction named one. In all four partial/full/absent cases it returned REVIEW, and in both visible cases it clicked the correct region.

This is important for safe computer control. A useful visual channel must communicate not only positive evidence, but also evidence that a control is hidden, incomplete, or unavailable.

### 4.2 Compactness did not eliminate decision usefulness

The merged-rectangle code was about one quarter the size of the interval code. It preserved enough geometry to make all four target decisions correctly. However, the cursor error in V2 shows that cursor localization remains a separate failure mode and should have its own budget/encoding.

### 4.3 The model still needs help with uncertainty provenance

The current task explicitly instructed the model to review partially covered or missing targets. The next harder test should remove that explicit rule and ask the model to decide whether it has sufficient evidence, then separately measure confidence calibration.

### 4.4 The task is still a synthetic geometry benchmark

These screens contain a limited palette and simplified controls. There is no real OS pointer, text OCR, antialiasing, application behavior, or executed mouse click. A correct predicted coordinate is not yet a completed GUI action.

## 5. Updated queue

Keep:
- vertically merged rectangles as the current leading pure-raster geometry representation;
- intervals as a detail-preserving fallback;
- explicit cursor coordinates as a separate entity rather than an incidental part of the background raster;
- an explicit REVIEW/uncertainty state in the control protocol.

Next experiments:
1. Increase the hidden set to at least 100 mini-GUIs, balancing visible, partial, fully hidden, and absent cases.
2. Add repeated text labels and small icon shapes, with OCR spans supplied identically across representation arms or tested separately.
3. Move the cursor across/onto controls and test hover, click, drag, and button-down state.
4. Test target absence without telling the model that absence is possible; measure false-click rate and confidence.
5. Provide an active-sensing option: the model may request one local crop, then revise or confirm its decision.
6. Compare interval, merged-rectangle, and a compact object graph with intentionally noisy detection labels. Keep the clean graph only as an upper-bound condition.
7. Test a moving two-frame sequence and a sparse event stream, with dropped-event recovery.

## 6. Conclusion

In this small blind test, the model correctly separated visible targets from partial occlusion, full occlusion, and absence in 8/8 cases. It localized the cursor exactly in 7/8. Merged rectangles retained exact raster reconstruction at approximately 75.6% lower character cost than row-indexed intervals.

The new signal is not merely "the model can find a colored square." It is that a compact spatial sequence can support a basic decision policy: act when the target is visibly complete, otherwise request review. The next step is to test whether that behavior survives larger, more realistic scenes and whether the model can decide on its own when more visual evidence is needed.
