# Visual Screen Language — Round 014: Blind Mini-GUI Grounding Across Intervals, Merged Rectangles, Contours, and Relation Graphs

Date: 2026-12-26

## Purpose

This round moves beyond isolated shapes to small UI-like screens and tests four different model-facing representations:

1. row-indexed colored pixel intervals;
2. vertically merged rectangles;
3. connected-component boundary/contour summaries;
4. an object-relation graph.

Each representation arm received two independently generated 64×64 mini-interfaces. The same image was not shown in another representation arm. The task was to locate a small orange square below the lowest horizontal outlined control in a specified panel, and independently report the mouse cursor center.

## 1. Blind protocol

Each 64×64 scene contained:
- a window frame and header;
- left and right panels;
- three horizontal outlined controls in each panel;
- small orange/cyan markers, including distractors;
- a cursor cross;
- an optional overlay covering part of a non-target region.

The task was generated from the same scene state but was not encoded as a target ID. The answer key stored target bounding box and center, target panel, anchor control, cursor center, and overlay position.

The model saw only:
- the task instruction;
- representation schema and palette legend where needed;
- one encoded payload.

A random secret seed generated eight scenes. The hidden answer key was stored separately. Before prediction, its canonical JSON representation was committed with SHA-256:

`2f6badc7e28c79cc14f23d788ff8045a49cdda328da32df6201c6bce5c091d27`

Predictions were frozen separately, with SHA-256:

`208bcb97c61b733daf6ffa5e9818da3cb87a9ed01d414cd7b7781c4b303f27c1`

After predictions were frozen, the key was revealed and the commitment was recomputed. It matched exactly.

## 2. Predictions and scoring

Target coordinate is the geometric center of the 4×4 target square. Cursor coordinate is the center of the rendered cursor cross.

| ID | Representation | Predicted target center | True target center | Target exact | Predicted cursor | True cursor | Cursor exact |
|---|---|---:|---:|---|---:|---:|---|
| I1 | Intervals | (24.5,48.5) | (24.5,48.5) | Yes | (33,33) | (33,33) | Yes |
| I2 | Intervals | (17.5,42.5) | (17.5,42.5) | Yes | (41,42) | (41,42) | Yes |
| V1 | Merged rectangles | (17.5,54.5) | (17.5,54.5) | Yes | (17,35) | (17,35) | Yes |
| V2 | Merged rectangles | (13.5,49.0) | (13.5,48.5) | No; 0.5 px y error | (18,35) | (18,35) | Yes |
| C1 | Boundary runs | (11.5,54.5) | (11.5,54.5) | Yes | (58,54) | (58,54) | Yes |
| C2 | Boundary runs | (50.5,42.5) | (50.5,42.5) | Yes | (15,52) | (15,52) | Yes |
| G1 | Relation graph | (21.5,54.5) | (21.5,54.5) | Yes | (22,20) | (22,20) | Yes |
| G2 | Relation graph | (50.5,48.5) | (50.5,48.5) | Yes | (43,28) | (43,28) | Yes |

Summary:
- target exact center: 7/8;
- target coordinate within 0.5 px on each axis: 8/8;
- predicted click falls within the target box: 8/8;
- cursor center exact: 8/8.

The one half-pixel center discrepancy did not change the click outcome: the predicted point remained inside the 4×4 target region.

This is a very small pilot (two cases per representation), not a reliable generalization estimate.

## 3. Payload sizes

| Representation | Case lengths | Mean characters |
|---|---:|---:|
| Row-indexed intervals | 3,342; 3,353 | 3,347.5 |
| Vertically merged rectangles | 856; 824 | 840 |
| Boundary-run contours | 2,603; 2,658 | 2,630.5 |
| Renderer-derived relation graph | 656; 656 | 656 |

### 3.1 Row-indexed intervals

The interval payload exposes each visible horizontal run with y, start/end x, and palette value. It is exact and directly spatial, but verbose.

Both interval payloads were decoded by a reference decoder and reconstructed pixel-for-pixel exactly. The model also identified target and cursor coordinates correctly in both cases.

### 3.2 Vertically merged rectangles

The rectangle encoder merges identical same-color horizontal spans across consecutive rows. It retains explicit x/y/width/height/color fields.

Both rectangle payloads reconstructed pixel-for-pixel exactly. Mean payload length was 840 characters, approximately 74.9% shorter than the interval representation in this small benchmark. Both predicted clicks landed inside the correct target; one target center was off by 0.5 px.

This is the strongest current pure-raster geometry candidate for the next UI round.

### 3.3 Boundary-run contour prototype

The contour arm extracted same-color connected components from the raster and emitted bounding boxes, area, and boundary pixels grouped into row intervals.

It produced correct target and cursor coordinates on both cases. However, the current prototype is inefficient: large window/panel borders generate many repeated boundary entries. It is not a compact chain code and should not be treated as a finished contour codec.

Negative result: this naive boundary serialization is not competitive with vertically merged filled rectangles on these scenes.

### 3.4 Renderer-derived relation graph

This arm emitted object type, name, color, bounding box, and z-order from the generator's object table. It was very compact (656 characters) and all target/cursor predictions were exact.

Important fairness caveat: this is an **oracle-assisted upper bound**, not an image-derived perception result. The generator already knew which objects were panels, controls, orange markers, overlays, and cursor. That semantic decomposition is not available from raw pixels without an external detector/OCR system. The model's success here tests reasoning over a structured graph, not its ability to discover those objects visually.

The graph arm remains useful as an upper-bound interface and as a way to measure how much accuracy is lost when object extraction is imperfect.

## 4. Preliminary decisions

Keep:
- vertically merged rectangles as the leading exact geometry codec;
- row intervals as a detail-preserving fallback;
- relation graphs as an upper bound and target format for a future vision front-end.

Demote:
- the current row-grouped contour prototype, because it is verbose and duplicates large boundaries.

Do not yet generalize:
- two scenes per arm are not enough to rank representations statistically;
- all scenes use a restricted palette and simple geometry;
- text was represented only by decorative glyph-like marks, not real OCR labels;
- cursor detection used a simple synthetic cross rather than a real OS pointer;
- overlays were present but the task did not require a difficult occlusion judgment;
- no actual application, real screenshot, or external model API was involved.

## 5. What the result suggests about the receiver

This round suggests that the model can reason over a compact geometric serialization of a screen-like layout, including:
- locating a small colored marker relative to an outlined control;
- distinguishing the left and right panels;
- recovering exact target center;
- independently recovering cursor position.

The strong merged-rectangle result is consistent with the idea that explicit spatial primitives reduce the number of intermediate transformations required from the model. A raw pixel stream requires byte decoding, unpacking, spatial indexing, object segmentation, and relation reasoning. The rectangle stream exposes several of these structures directly.

This is not evidence of a universal visual circuit or a general new sensory modality. It is a behavioral result for one model, a known representation schema, and a small set of synthetic tasks.

## 6. Next high-impact experiment

The next round should increase ambiguity and test robustness rather than simply increase the number of easy screens:

1. At least 100 randomized mini-GUIs across 64×64 and 128×128.
2. Multiple same-color target candidates and repeated labels.
3. Partially occluded targets, overlays, and overlapping z-order.
4. Ask for the correct marker by a relational instruction; include target-absent cases.
5. Include cursor-over-control, cursor-over-target, drag state, and click state.
6. Compare interval, merged-rectangle, relation-graph, and hybrid representations at equal character budgets.
7. For the graph arm, corrupt object detection and OCR deliberately to measure how much the LLM can recover from uncertain upstream perception.
8. Score target identity, exact coordinate error, click containment, cursor error, occlusion handling, and abstention.

A key new test: give the model a compact global rectangle map, then permit it to request one local region in greater detail. This begins to test active perception rather than passive decoding.

## 7. Conclusion

In this pilot, all eight click predictions landed inside the correct target, and all eight cursor centers were exact. Vertically merged rectangles used about one quarter of the character count of row-indexed intervals while preserving exact pixel reconstruction.

The next goal is to see whether this survives repeated labels, target ambiguity, partial occlusion, imperfect detection, and realistic task instructions. The current result nominates merged rectangles plus selective local refinement as the next leading candidate, not as the final visual language.
