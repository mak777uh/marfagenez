# Visual Screen Language — Round 011: Broad Search Map, Blind-Test Portfolio, and Impact-First Queue

Date: 2026-12-26

## Purpose

This round maps the broadest credible space of experiments for discovering a visual signal that a text-only LLM can interpret, then orders those possibilities by expected information gained per unit of effort.

The goal is not to select a familiar image format. It is to map the behavioral capabilities and limits of the receiving model, then construct the most efficient signal compatible with those capabilities.

Working name: **Model-Aligned Visual Interface (MAVI)**.

The "new sense organ" metaphor is operationalized as a sensor/encoder that converts the world into a sequence, an LLM that receives and interprets the sequence, an action that changes the world, and new observations that close the loop.

We do not assume there is a literal visual module or a common circuit across all LLMs. We first identify behavioral capabilities through controlled black-box experiments. Only open-weight models with accessible activations can later support mechanistic localization.

## 1. First-principles formulation

Let X be the pixel/video stream, Q the task, H the previous observation/action history, E_phi a candidate encoder, Z=E_phi(X,Q,H) its sequence, F_theta the LLM receiver, and A the action it emits.

We want an encoder that maximizes task success under token, byte, latency, and reliability budgets:

    maximize_phi  E[ U(F_theta(Q,H,E_phi(X,Q,H)), A*) ]

subject to:

    tokenizer_tokens(Z) <= B
    encoder_latency + model_latency <= L
    synchronization_failure_rate <= epsilon

The relevant distortion is not pixel error alone. It is decision distortion:
- wrong control selected;
- coordinate error;
- small target omitted;
- occlusion misunderstood;
- cursor or drag state missed;
- UI transition missed;
- confidence too high when the signal is ambiguous.

A useful conceptual objective is to preserve action-relevant information:

    maximize I(Z ; A* | Q,H)

We do not claim to estimate this mutual information directly. It identifies what the benchmark should reward: information that changes the correct decision.

## 2. Wide map of independent representation families

The following families are sufficiently different that we should test them independently before combining them.

### F1 — Pixel-native and byte-native signals

- raw RGB/RGBA bytes;
- planar channels (R then G then B);
- luminance/chroma separation;
- palette indices;
- 1-bit / 2-bit / 4-bit quantized rasters;
- bitplanes (most-significant first, least-significant first);
- raw byte sequence;
- Base64, Base32, Base85, hexadecimal, binary, and other textual alphabets.

Question: can the model decode small pieces of low-level raster data at all? Which channel ordering, packing width, and alphabet are easiest?

### F2 — Spatial scan order and space-filling curves

- row-major;
- column-major;
- serpentine rows/columns;
- diagonal and zigzag;
- Morton/Z-order;
- Hilbert;
- spiral and center-out;
- tile-major and block-major;
- adaptive traversal that follows connected regions or target ROIs.

Question: which order best exposes local neighborhoods, boundaries, and global arrangement to the receiver?

A key distinction: scan order may leave payload length unchanged while radically changing how much spatial locality is visible to a sequence model.

### F3 — Sparse geometry and run-based coding

- horizontal/vertical run-length encoding;
- vertical merging of identical runs;
- rectangles and region merging;
- connected-component labels;
- boundary/contour chains;
- Freeman chain codes;
- polygon and line primitives;
- point lists;
- coordinate deltas and relative coordinates;
- shape moments and simple descriptors.

Question: does the model more reliably reason over boundaries and geometry than over individual pixels?

### F4 — Hierarchical and multiscale partitioning

- fixed tiles;
- adaptive rectangular tiling;
- quadtree;
- binary space partitioning;
- image pyramids;
- coarse-to-fine grids;
- foveated regions;
- variable-size patches;
- entropy-based patch boundaries.

Question: can the model use a coarse global map and selectively refine only complex or uncertain parts?

### F5 — Transform and spectral representations

- bitplane order;
- Haar wavelet;
- wavelet pyramids and progressive coefficients;
- DCT blocks;
- Fourier magnitude/phase;
- gradients and edge maps;
- Laplacian pyramids;
- transform-domain residuals.

Question: can the model directly reason over transform coefficients, or does the inverse transform become too algorithmically expensive? Test at tiny sizes first.

### F6 — Vector and renderable-program representations

- SVG primitives;
- compact graphics DSL;
- rectangles, lines, circles, paths, glyphs;
- draw-command sequences;
- local coordinate frames and transforms;
- scene construction programs.

Question: can the model understand the rendered result from a rendering program, not merely understand the syntax?

SVG should not be assumed to be optimal. A compact primitive language with explicit visual attributes may be better than verbose arbitrary SVG.

### F7 — Object/relationship and scene-graph representations

- objects with exact bounds;
- text spans and glyph boxes;
- containment and adjacency;
- alignment and overlap;
- z-order and occlusion;
- control role/state;
- affordances;
- region adjacency graphs;
- object-centric tokens.

Question: how much can be represented as explicit relations without collapsing into a vague semantic summary or leaking information not actually visible?

### F8 — Temporal and event-based representations

- changed pixels/blocks;
- changed rectangles;
- optical-flow-like displacement vectors;
- sparse asynchronous events (x,y,t,polarity/type);
- tracked objects and their trajectories;
- state-transition events;
- cursor path as an independent layer;
- mouse button, click, drag, scroll, and hover events;
- transient notification and animation events.

Question: can the receiver understand dynamic scenes more efficiently from events than from repeated full frames?

### F9 — Predictive and residual coding

- frame-to-frame XOR;
- signed difference;
- previous-state prediction plus residual;
- region versioning;
- object-state deltas;
- predicted cursor path plus correction;
- sparse residual patches;
- keyframe + event recovery.

Question: can the model maintain a persistent visual state and update it from a small residual stream without losing synchronization?

### F10 — Progressive and active sensing

- global summary first;
- important region first;
- local refinements on demand;
- uncertainty-triggered patch request;
- task-conditioned bitrate allocation;
- observation requests when the model cannot safely decide;
- adaptive frame rate for changing regions.

Question: can the model request the next observation it needs, making the visual interface interactive rather than a one-way stream?

### F11 — Learned and model-aligned codes

- vector-quantized image codes;
- neural image/video codec latents;
- learned discrete visual vocabulary;
- learned codebook with a textual legend;
- model-specific token sequences;
- sequence encoders optimized against the receiver's action success;
- answer-conditioned rate-distortion during training, with an answer-free encoder at deployment.

Question: can a small external encoder learn a code that the frozen text-only receiver finds unusually easy to interpret?

This family has the highest upside but is not the first experiment: it can be expensive, and learned codes may simply fail outside the model used to train them.

## 3. What the literature tells us

### 3.1 Byte-level LMs can process visual data when built for it

MEGABYTE models very long byte sequences using local byte patches and a global sequence model. This makes multiscale boundaries a credible architectural idea for long visual streams.

- https://arxiv.org/abs/2305.07185

Byte Latent Transformer dynamically segments byte streams into patches based on byte entropy, allocating finer computation to more unpredictable regions.

- https://aclanthology.org/2025.acl-long.453/

The Multiscale Byte Language Model (MBLM) reports visual QA experiments using raw RGB bytes, discretized color data, and compressed JPEG file bytes concatenated with text questions. It is particularly relevant because it tests visual content without a dedicated image encoder. Crucial limitation: MBLM is deliberately trained as a byte-level model; it does not prove that a standard chat LLM with a subword tokenizer can interpret the same bytes.

- https://arxiv.org/abs/2502.14553
- https://github.com/ai4sd/multiscale-byte-lm

### 3.2 Symbolic graphics are a real text-only test domain

Qiu et al. construct visual content with symbolic graphics programs and test whether ordinary LLMs can answer questions about the rendered output without a vision encoder. This offers a useful benchmark pattern: generate the image procedurally, derive questions from the actual rendered result, and compare the program-only model answer to ground truth.

- https://arxiv.org/abs/2408.08313
- https://proceedings.iclr.cc/paper_files/paper/2025/hash/41bd71e7bf7f9fe68f1c936940fd06bd-Abstract-Conference.html

VDLM introduces an intermediate symbolic description for vector graphics, motivated by the gap between low-level geometry and high-level reasoning. Its reported analysis notes that raw SVG is not necessarily easy for a model to reason over.

- https://openreview.net/forum?id=J7e0zKQK9l
- https://mikewangwzhl.github.io/VDLM/

### 3.3 Visual token compression gives us an objective, not a directly transferable format

VisCo uses a VLM itself as an intrinsic visual-token compressor. VIVA frames compression as answer-aware, task-conditioned rate-distortion. Both are adjacent evidence that receiver-aware compression can outperform generic compression, but both operate on models with visual input pathways and therefore do not establish text-only decoding.

- https://arxiv.org/abs/2607.12756
- https://arxiv.org/abs/2612.32775

PVC progressively encodes frames and uses temporal redundancy to preserve details across image/video sequences. This inspires a progressive stream where later messages add details not already conveyed by earlier frames.

- https://openaccess.thecvf.com/content/CVPR2025/papers/Yang_PVC_Progressive_Visual_Token_Compression_for_Unified_Image_and_Video_CVPR_2025_paper.pdf

### 3.4 Event vision and active perception are important for mouse/video

Event cameras represent changes asynchronously with timestamps, coordinates, and polarity instead of transmitting fixed-rate full frames. Event representations include voxel grids and 3D point sets in x/y/time.

- https://rpg.ifi.uzh.ch/docs/EventVisionSurvey.pdf

The 2026 review on Active Visual Perception formalizes a loop: determine which evidence is missing, choose an observation action, estimate task benefit and acquisition cost, execute, and update state. This is directly relevant to a model that can request local detail or another frame before clicking.

- https://www.mdpi.com/1424-8220/26/20/6544

### 3.5 Progressive transforms are useful inspiration, not necessarily LLM-readable

JPEG 2000 supports scalable resolution/quality and ROI access. SPIHT emits an embedded progressive bitstream in which early bits have greater reconstruction significance. These formats can make an efficient transport layer, but their coded bytes should not be assumed readable to a text-only LLM.

- https://jpeg.org/jpeg2000/
- https://spiht.com/spiht1.html

## 4. Initial blind pilot: spatial-order invariance

A first fresh-seed pilot used a hidden 8×8 monochrome raster containing one 2×2 target block and isolated distractor pixels. The same image was serialized by five different traversals:

- row-major;
- column-major;
- serpentine;
- Morton/Z-order;
- Hilbert.

The model was given the traversal definitions and asked for the target quadrant and exact bounding box. A SHA-256 commitment to the hidden answer key was recorded before predictions.

### Pilot 1

Commitment:
5430f65743080aba7ceac8441bdf2b51059711be6712cbbdd6a0d17728144337

| Traversal | Predicted quadrant | Revealed quadrant | Result |
|---|---|---|---|
| Row-major | SW | SW | Correct |
| Column-major | SW | SW | Correct |
| Serpentine | SW | SW | Correct |
| Morton | SW | SW | Correct |
| Hilbert | SW | SW | Correct |

### Paired replication: two additional hidden rasters

Commitment:
381e4596aafd42607a34925a997e63522c036aa995057062aad060768370628f

| Scene | Traversal | Predicted top-left | Revealed top-left | Result |
|---|---|---:|---:|---|
| S1 | Row-major | (1,0) | (1,0) | Correct |
| S1 | Column-major | (1,0) | (1,0) | Correct |
| S1 | Serpentine | (1,0) | (1,0) | Correct |
| S1 | Morton | (1,0) | (1,0) | Correct |
| S1 | Hilbert | (1,0) | (1,0) | Correct |
| S2 | Row-major | (1,2) | (1,2) | Correct |
| S2 | Column-major | (1,2) | (1,2) | Correct |
| S2 | Serpentine | (1,2) | (1,2) | Correct |
| S2 | Morton | (1,2) | (1,2) | Correct |
| S2 | Hilbert | (1,2) | (1,2) | Correct |

Overall: 15/15 correct predictions over three hidden rasters and five traversal encodings.

### Interpretation and strict limitations

- The model could decode these very small raw bit-packed rasters under all five traversal definitions.
- This does not show that one traversal is superior; all arms had the same payload size and the task was deliberately tiny.
- The paired encodings of the same image were presented in one reasoning context. A previous encoding could help interpret the next one. This is not 15 statistically independent trials.
- The model knew the decoder rules. This tests algorithm execution under a known specification, not spontaneous discovery of a visual grammar.
- The shape vocabulary was constrained, and the task asked for one 2×2 block.
- Next comparison must isolate each traversal arm from all other versions of the same image, use hidden runtime seeds, and scale to more complex multi-object patterns.

The result is a **keep signal** for all five scan-order families, not a winner.

## 5. Impact-first experiment queue

The queue is ordered by expected information gained per unit of experiment effort. The first stage tests receiver capabilities without requiring real UI perception infrastructure.

### P0 — Run now: small, high-discrimination black-box experiments

#### 011-A. Serialization and traversal psychophysics

Compare on paired hidden rasters:
- row/column/serpentine;
- diagonal/zigzag;
- Morton;
- Hilbert;
- spiral;
- tile-major;
- sparse coordinate sequence.

Tasks: quadrant, exact bounding box, object count, adjacency, which of two objects changed.

Vary: 8×8 → 16×16 → 32×32; 1 object → several objects; clean → noise/occlusion.

Why first: low implementation cost, isolates the effect of spatial order, and can rapidly remove traversal variants that consistently lose on coordinate accuracy or token budget.

#### 011-B. Alphabet and packing

For identical pixels, compare:
- binary text;
- hexadecimal;
- Base64;
- Base32;
- fixed-width base-36 digits;
- row-aligned Base64;
- ASCII/Unicode blocks;
- a small custom alphabet with separators.

Vary bytes/bitplanes, row alignment, byte order, channel order, and block size.

Why second: it isolates whether the bottleneck is the underlying signal or the representation's tokenization and boundaries. Character count is only a proxy until the exact tokenizer for the target model is available.

#### 011-C. Raster versus geometry versus relations

Compare:
- raw raster;
- row RLE;
- vertically merged rectangles;
- contours/chain code;
- sparse points;
- object records with bounds;
- scene graph with overlap/z-order.

Tasks: locate target, distinguish repeated labels, identify the control under cursor, detect occlusion.

Why third: high likelihood of finding a much better representation for screen control than a generic pixel stream.

#### 011-D. Adaptive hierarchy

Compare:
- fixed grid;
- quadtree;
- variable rectangles;
- coarse-to-fine pyramid;
- mixed large regions + local exact patches;
- entropy/change-triggered patch allocation.

Tasks: same as 011-C, at equal character and later equal-token budgets.

Why fourth: likely to be the most useful bridge between compactness and fine detail.

#### 011-E. Temporal and cursor channel

Compare:
- two full frames;
- XOR/difference frame;
- changed rectangles;
- sparse timestamped pixel events;
- tracked object state transitions;
- separate cursor trajectory and mouse-button events;
- hybrid keyframe + events + local patch.

Tasks: cursor location, hover, click, drag, scrolling, popup appearance, changed target state, dropped-event recovery.

Why fifth: this is essential for actual computer use and likely offers large savings on mostly static screens.

### P1 — Run after the P0 map establishes useful capabilities

#### 011-F. Transform-domain codes

Test Haar and tiny wavelet coefficients first, then DCT/zigzag and bitplane progression. Measure whether the model can answer spatial questions from coefficients or only reproduce numeric operations.

Kill criterion: if exact coordinates and basic shape relations remain substantially worse than simple raster/geometry at the same token budget, do not invest in high-resolution spectral codecs for the LLM-facing channel.

#### 011-G. Vector programs and contours

Compare raw SVG, simplified SVG, a minimal drawing DSL, and contour/chain-code programs. Test layout, shape, distances, and overlap.

Kill criterion: raw code syntax is not sufficient if rendered geometry is not correctly inferred. Keep only the best intermediate representation.

#### 011-H. Predictive state and delta streams

Compare absolute object states versus coordinate deltas, predicted positions plus residuals, and run-merged changed regions. Test recovery after missing messages and stale frame versions.

### P2 — Expensive, potentially high-upside work

#### 011-I. Model-conditioned learned encoder

Only after a robust benchmark exists:
- train or optimize a small encoder against the frozen LLM's spatial/action outputs;
- train on multiple tasks, not one target label;
- evaluate on unseen applications and task types;
- compare with hand-designed codes at equal tokens and latency.

#### 011-J. Cross-model transfer

Repeat best representations on text-only models from distinct families/tokenizers. A representation that works in one model may be idiosyncratic. Call it a shared behavioral regularity only after independent replication.

#### 011-K. Mechanistic localization

For open-weight candidates, inspect activations and causal effects only after the behavioral map identifies a specific capability. Probe or ablate circuits that appear necessary for decoding or spatial relation tasks. Do not equate a linear probe with a causal mechanism.

## 6. How to score and kill experiment families

Every experiment must have:
- one exact ground-truth generator;
- a hidden answer key;
- a fresh runtime seed;
- a hash commitment before prediction;
- predictions frozen before answer-key reveal;
- a negative-control stream;
- an appropriate baseline;
- separate metrics for accuracy, coverage, abstention, and cost.

For GUI stages, score:
1. target identity accuracy;
2. absolute coordinate error;
3. bounding-box IoU;
4. repeated-label disambiguation;
5. small-target recall;
6. occlusion detection;
7. cursor position and trajectory error;
8. action success after executing the predicted click/drag;
9. state-change detection;
10. recovery after a dropped delta.

A family is not retained merely because the model can decode one tiny example. It must beat chance and relevant baselines on held-out instances and preserve performance as complexity rises.

Recommended kill rule:
- if a family loses to a simpler baseline in two independent batches at equal token budget, demote it;
- if it cannot support exact localization by the 32×32 or mini-GUI stage, do not promote it to full-screen trials;
- if it only wins on pixel reconstruction but not on action success, keep it as a transport codec, not the LLM-facing codec.

## 7. Blind-test harness: required architecture

The benchmark generator and answer-key scorer must be isolated from the model-visible payload.

Recommended execution sequence:

1. Generate a fresh random seed at runtime.
2. Generate pixels, answer key, task, and encoding variants.
3. Serialize the answer key canonically and compute SHA-256.
4. Store the key separately; emit only the encoding, decoder instructions, and task.
5. Record a frozen model prediction in a separate output file.
6. Only after freezing predictions, reveal the answer key.
7. Verify the SHA-256 commitment.
8. Score and write the result.

For scan-order comparison, do not show every representation of the same hidden image in the same prompt/session. Use either independent model sessions or different hidden images assigned to each traversal arm. This prevents cross-arm information leakage.

Include controls:
- wrong dimensions;
- wrong bit order;
- shuffled positions;
- incorrect scan order;
- corrupted payload;
- target absent;
- two equally plausible candidates.

## 8. Initial priority decision

Based on literature, prior rounds, and the new pilot:

Keep at the front:
- spatial traversal;
- bitplane/alphabet packing with explicit row/block boundaries;
- sparse geometry and contours;
- hierarchical adaptive patches;
- temporal events and an independent cursor channel;
- scene relations with exact coordinates and z-order.

Defer:
- raw PNG/WebP/AVIF Base64 as a primary LLM-facing signal. Keep those as conventional storage/transport choices; direct recognition was not demonstrated in previous pilots.
- sophisticated DCT/wavelet coefficient streams until simpler low-level codes are mapped.
- learned visual latents until a task-grounded benchmark and target model interface exist.
- raw SVG as an assumed winner; simplified visual primitives may be easier.

Current leading architecture hypothesis:

    persistent global layout
    + timestamped event stream
    + separate cursor/mouse state
    + exact ROI refinement on demand
    + versioned residual/keyframe recovery

This is a hypothesis to test, not a conclusion.

## 9. Definition of the "new sense organ" success

The project should call the sensor interface useful only after all of these are true:

1. The model reads a compact representation with no image input endpoint.
2. It localizes small UI targets and resolves repeated labels.
3. It tracks cursor and state changes over time.
4. It can ask for more detail when uncertainty matters.
5. It completes closed-loop computer tasks.
6. It requires fewer tokens and/or less latency than a reasonable text-only baseline.
7. The effect replicates on a second text-only model or is explicitly scoped to one model.

The result is a functional perceptual channel, regardless of whether a shared internal "visual brain region" exists.

## 10. Immediate next action

Run 011-A and 011-B as paired, independent hidden tests at 8×8, 16×16, and 32×32. Use different hidden instances per encoding arm, freeze predictions before scoring, and compare exact coordinates and token/character cost. Retain the best two scan orders and best two alphabets, then move them to 011-C mini-GUI grounding.

This produces a fast coarse map without spending time building a full computer-control stack around an encoding that the receiver cannot reliably interpret.
