# Visual Screen Language — Round 010: First-Principles Search for a Model-Aligned Visual Interface

Date: 2026-12-26

## Purpose

The research question is now broader than finding a compact screenshot format.

We want to discover whether a text-only language model has latent computational abilities that can interpret certain spatial and temporal signal structures, and then design an input representation that reliably couples those abilities to screen understanding and computer control.

The goal is a **model-aligned visual interface**: a source-to-sequence encoder whose output is readable and actionable by the model, not necessarily by a human and not necessarily optimal for a conventional image decoder.

The phrase "new sense organ" is a useful engineering metaphor. The encoder is the sensor/transducer; the LLM is the receiver/controller; the environment provides feedback. We do not need to assume that the model contains a literal visual brain region.

## 1. First-principles formulation

Let:

- \(X_{t-\Delta:t}\) be the raw screen signal over a time interval;
- \(Q_t\) be the user's current instruction or goal;
- \(H_t\) be previous screen observations and actions;
- \(E_\phi\) be a candidate visual encoder with parameters/design \(\phi\);
- \(Z_t=E_\phi(X_{t-\Delta:t},Q_t,H_t)\) be the serialized model-facing signal;
- \(F_\theta\) be the language model acting as the receiver and controller;
- \(A_t=F_\theta(Q_t,H_t,Z_t)\) be its predicted action.

The design problem is:

    maximize   expected task success
    subject to token, byte, latency, and reliability budgets.

More explicitly:

    maximize_phi  E[ U(A_t, A*_t) ]
    subject to    Tokens(Z_t) <= B
                  Latency(E_phi) + Latency(F_theta) <= L
                  RecoveryFailureRate <= epsilon

Here \(A_t^*\) is the correct action under the screen and instruction, and \(U\) penalizes wrong targets, coordinate error, unsafe actions, and failure to detect uncertainty.

This is a task-conditioned rate-distortion problem. Pixel reconstruction error is only an auxiliary measurement. The important distortion is **decision distortion**: did the representation cause the model to click the wrong target, miss a changed state, or fail to notice that the target was occluded?

A useful information-theoretic target is to preserve as much information about the correct action as possible, conditional on the instruction and history:

    maximize I(Z_t ; A*_t | Q_t, H_t)

under the same resource budgets. This is a conceptual objective; we do not claim to estimate the mutual information directly in this black-box experiment.

## 2. What exactly is the "latent visual capability" hypothesis?

We should not compress several different hypotheses into one.

### H1 — Primitive spatial computation

The model can derive some spatial facts from a sufficiently structured sequence:
- relative position;
- containment and adjacency;
- repeated-pattern detection;
- row/column and coordinate reasoning;
- local shape reconstruction;
- approximate counting or boundary following.

### H2 — Algorithmic decoding

The model can execute a simple decoder over a sequence, even if it is not a human-readable description:
- Base-N digit decoding;
- bit unpacking;
- run expansion;
- scan-order inversion;
- hierarchical block expansion;
- delta reconstruction.

### H3 — Learned visual priors

The model has priors over patterns that resemble images or interfaces. Some symbol layouts may trigger useful recognition without the full decoding algorithm being explicitly specified.

### H4 — Temporal/event reasoning

The model can infer movement and state changes from a stream of timestamped spatial events rather than repeated full frames.

### H5 — Cross-model regularity

Different large language models may share some useful computational biases because of common transformer operations and similar training data. This is an empirical transfer hypothesis, not a universal architectural fact. Models may differ in tokenizer, pretraining mixture, architecture, post-training, context handling, and learned circuits.

Each hypothesis needs its own test. A positive result for H2 on a tiny raw bitmap does not prove H3 for PNG or H4 for video.

## 3. What relevant research establishes — and what it does not

### 3.1 Byte-native models exist

bGPT was explicitly trained as a byte-level model. Its image experiments standardize images as 32×32 RGB BMP files and train on the resulting byte sequences. The paper reports 88.69% CIFAR-10 accuracy for its image-pretrained model, versus 98.13% for the ViT baseline. The authors identify sequential processing's difficulty with 2D spatial relationships as one explanation for the gap.

This is a strong precedent for studying raw binary streams, but it does not imply that an arbitrary chat-oriented, subword-tokenized LLM can interpret arbitrary binary data. bGPT was deliberately built and trained for byte-level processing.

- Paper: https://arxiv.org/abs/2402.19155
- Code: https://github.com/sanderwood/bgpt

### 3.2 Byte models benefit from multiscale structure

MEGABYTE models very long byte sequences using local byte-level computation and a global patch-level model. The Byte Latent Transformer (BLT) dynamically segments byte streams into patches based on byte entropy, spending more computation on unpredictable regions and less on predictable ones.

This suggests a useful encoder principle: screen regions should not all be transmitted at the same granularity. Large flat areas can be compressed into long units; irregular text, icons, and uncertain targets need finer units.

- MEGABYTE: https://proceedings.neurips.cc/paper_files/paper/2023/file/f8f78f8043f35890181a824e53a57134-Paper-Conference.pdf
- BLT: https://aclanthology.org/2025.acl-long.453/

### 3.3 Representation format changes algorithmic generalization

Work on transformer algorithm learning connects length generalization to whether a task has a sufficiently simple transformer-program representation. It also shows that scratchpad formats can help or hurt by changing the complexity of the computation the model must learn or execute.

This gives a theoretical reason to test many independent serializations of the same pixels. Two encodings can carry identical information while requiring very different operations from the receiver.

- https://proceedings.iclr.cc/paper_files/paper/2024/hash/45ed1a72597594c097152ef9cc187762-Abstract-Conference.html

### 3.4 Screen control requires difficult, realistic grounding

UI-E2I-Synth/UI-I2E-Bench emphasize realistic screen resolutions, small elements, diverse control types, and implicit instructions. The benchmark reports that simplistic grounding tests can overestimate performance.

This motivates evaluating actual target selection and coordinate error, not only recognizing isolated geometric symbols.

- https://www.microsoft.com/en-us/research/articles/ui-e2i-synth-realistic-and-challenging-ui-grounding-benchmark-for-computer-use-agents/

### 3.5 Event-based vision provides a useful temporal analogy

Event cameras represent visual change asynchronously as events containing time, x/y location, and the sign of a brightness change. They do not repeatedly transmit every pixel at every fixed frame interval.

We should test a similar event representation for screens: cursor motion, changed controls, focus changes, popups, pressed/released states, and local pixel changes.

- Survey: https://doi.org/10.1109/TPAMI.2020.3008413

### 3.6 Mechanistic evidence is model- and task-specific

Mechanistic interpretability has identified circuits that implement algorithms in particular transformers, and some work validates mechanisms using causal ablations or activation edits. This supports investigating latent computation, but does not establish one common visual circuit across all large language models.

- https://arxiv.org/abs/2502.15801
- https://arxiv.org/abs/2407.00886

## 4. The key methodological shift: map the receiver before designing the codec

Treat the LLM as an unknown receiver. We can perform black-box system identification without seeing its activations.

For each representation family, measure a behavioral response surface:

    capability = f(
        spatial_scale,
        symbol_alphabet,
        scan_order,
        block_size,
        hierarchy,
        noise,
        occlusion,
        temporal_rate,
        token_budget,
        instructions
    )

We should identify:
- what structures it can decode reliably;
- the maximum size before accuracy collapses;
- which orderings it can follow;
- whether local or global structure is easier;
- how much a decoder specification helps;
- whether few-shot examples help;
- whether the ability transfers to new shapes and layouts;
- how uncertainty should be represented.

This produces an empirical "compatibility map" for the model. We do not need to locate a literal region in its weights to build a useful sensor interface.

## 5. Experimental sequence: small, high-information steps

### Experiment 010-A — Spatial psychophysics

Use hundreds of randomly generated tiny patterns with a hidden answer key. Use objective forced-choice or exact-coordinate outputs, not free-form descriptions.

Test a balanced subset of:
- row-major and column-major order;
- serpentine rows;
- Morton/Z-order;
- Hilbert order;
- horizontal and vertical run lengths;
- merged rectangles;
- quadtree and variable-size blocks;
- contours/boundaries;
- bitplanes and palette indices.

Tasks:
1. Is a target present?
2. Which quadrant contains it?
3. Give its bounding box.
4. Is it left/right/above/below another object?
5. Which of two nearly identical patterns changed?

Vary one factor at a time: resolution, shape complexity, number of objects, noise, color count, and token budget.

Primary metrics:
- exact-match accuracy;
- coordinate error in pixels;
- bounding-box IoU;
- abstention and calibration;
- actual tokenizer tokens once the model tokenizer is known.

This experiment estimates the model's spatial operating envelope, not general GUI competence.

### Experiment 010-B — Decoder generalization

Keep the image pattern hidden and vary only the encoding algorithm.

Arms:
1. raw bitplane;
2. bitplane with row boundaries;
3. run-length code;
4. vertically merged run rectangles;
5. coordinate deltas;
6. Morton/Hilbert reorderings;
7. quadtree;
8. wavelet/DCT coefficient layouts;
9. a newly defined simple code whose specification is given only at test time.

Conditions:
- no decoder instructions;
- concise format specification;
- one worked example;
- several worked examples;
- novel dimensions and unseen patterns.

This distinguishes prior recognition from algorithm execution and in-context learning.

### Experiment 010-C — Interface grounding

Move from symbols to realistic miniature GUIs.

Each scene should include:
- window and panel boundaries;
- multiple controls with repeated labels;
- 8–24 px targets;
- icons and small text;
- selected, disabled, hover, and pressed states;
- overlays, menus, tooltips, and occlusion;
- a visible cursor.

Prompt the model with explicit and implicit requests. It must output target ID and absolute click coordinates. The benchmark executes the click in a simulator and checks the result.

Do not let the representation leak hidden element IDs or target labels. The encoder may emit only evidence available in the pixels.

### Experiment 010-D — Temporal sensor

Compare four representations over identical screen recordings:

A. Full keyframes.
B. Full keyframes plus image deltas.
C. Sparse events: timestamp, x, y, event kind, old/new state, confidence.
D. Hybrid: slow global state + event stream + local exact patches.

Cursor should be an independent tracked object/layer, not merged irreversibly into the screen raster. Its state should include:
- x/y;
- timestamp;
- movement vector or trajectory segment;
- button-up/button-down state;
- click, drag, hover, and scroll events;
- visibility/occlusion confidence.

Evaluate not only "where is the cursor?" but:
- which control is under it;
- whether a click occurred;
- whether a drag is in progress;
- which region changed after an action;
- whether a notification appeared and disappeared;
- whether a frame/event was lost.

### Experiment 010-E — Closed-loop control

This is the actual proof of value.

The model receives a compact observation, chooses an action, and receives the next observation. Run fixed tasks such as:
- click a specified small control;
- select the correct one among repeated labels;
- open a menu and choose a nested item;
- move a slider to a target position;
- drag one object into a region;
- detect and dismiss a transient popup.

Primary metric:

    successful task completion / tokens / latency

Secondary metrics:
- wrong-target rate;
- coordinate error;
- action count;
- recoveries after mistakes;
- failure under dropped deltas;
- ability to request more detail when uncertain.

## 6. Candidate format families to search independently

Do not assume the best representation will resemble an existing image format.

### Family 1 — Scan-order codes
Row-major, column-major, serpentine, diagonal, Morton/Z-order, Hilbert. These test which spatial traversal is easiest for the model to reason over.

### Family 2 — Sparse geometry
Run lengths, rectangles, connected components, contours, boundary chains, and coordinate deltas. These expose shape and position without forcing the model to reconstruct every pixel.

### Family 3 — Hierarchical partitions
Quadtree, variable-size rectangles, region adjacency graphs, and adaptive patches. These test whether multiscale context helps.

### Family 4 — Spectral and transform codes
Bitplanes, small-block DCT, wavelet coefficients, frequency bands, and residual pyramids. Initially test whether the model can decode the transform at all before investing in high-resolution variants.

### Family 5 — Temporal/event codes
Changed pixels, changed rectangles, cursor trajectories, control-state transitions, and asynchronous event streams.

### Family 6 — Relational/scene graph codes
Objects, bounds, containment, adjacency, overlap, alignment, z-order, text, state, and confidence. This may be easier for the model than pixels but must not be reduced to semantic summaries that discard exact geometry.

### Family 7 — Hybrid progressive codes
Coarse global map, important objects, changed events, exact ROI, and a residual patch for ambiguity. The model can ask for more detail when necessary.

A strong candidate may combine several families rather than choose one.

## 7. A key design principle: transmit invariants first, raw detail second

A screen signal contains multiple kinds of information:

1. **Static geometry:** windows, panels, controls, text bounds.
2. **Appearance:** colors, borders, icons, local texture.
3. **Relations:** containment, adjacency, alignment, overlap, z-order.
4. **Dynamic state:** hover, focus, selection, pressed state, animation, notification.
5. **Motion:** cursor, dragged objects, scrolling, moving windows.
6. **Uncertainty:** occlusion, ambiguous OCR, stale frame, lost event.

A representation should not spend equal resources on all six. Large static backgrounds are predictable; a cursor crossing a tiny target or a button changing state can be decisive.

The default hypothesis is therefore a two-timescale sensor:

- **Slow channel:** low-rate global layout and stable region geometry.
- **Fast channel:** sparse timestamped events, cursor state, and changed regions.
- **On demand:** exact local detail where the next action is uncertain.

## 8. Blinding, reproducibility, and leakage controls

The previous tiny self-tests were useful pilot evidence, but they were not fully independent blind benchmarks: the model knew the candidate shape vocabulary and encoding rules, the samples were small, and some trials used fixed seeds.

The next tests must enforce:
1. A fresh random seed generated at runtime.
2. A hidden answer key stored separately from the model-visible payload.
3. A cryptographic hash commitment of the answer key before predictions.
4. Predictions emitted and frozen before scoring.
5. No target IDs, labels, filenames, or ordering correlated with the answer.
6. Negative controls: shuffled bits, wrong dimensions, wrong scan order, and random streams.
7. A held-out shape/layout vocabulary and larger unseen resolutions.
8. Separate reporting of accuracy, coverage, abstentions, and token cost.

A result is meaningful only if it beats chance and the appropriate baselines on held-out instances.

## 9. How to investigate whether the capability transfers across models

After finding a promising code, use the same generator, prompts, and hidden tests on several models with different:
- tokenizers;
- model families;
- pretraining corpora;
- context sizes;
- byte/subword interfaces;
- instruction tuning.

Report each model independently. If a family of encodings works across models, call it a cross-model behavioral regularity. Do not infer a shared internal circuit without access to activations and causal tests.

For open-weight models, a later mechanistic phase can inspect activations, perform probing, activation patching, and causal ablations. The behavioral phase should come first, because it identifies which computation is worth investigating.

## 10. Decision gates

Do not progress by intuition alone. Each stage has a gate:

- **G1: Signal decoding.** A code must beat chance on unseen spatial tasks.
- **G2: Scale.** Performance must remain useful as resolution and scene complexity increase.
- **G3: Grounding.** The model must identify actual UI targets and coordinates.
- **G4: Dynamics.** It must track cursor and state changes without full-frame retransmission.
- **G5: Control.** It must complete closed-loop tasks better per token and latency than text-only baselines.
- **G6: Transfer.** It must work on a second model or on real Windows screens.

A code that wins at G1 but fails G3 is a useful visual primitive, not yet a screen sensor.

## 11. Immediate next action

Start with Experiment 010-A using a randomized, answer-key-separated benchmark. The first mini-batch should compare row-major, column-major, serpentine, Morton, Hilbert, row-run, vertical-run, and sparse-coordinate streams on the *same* hidden raster. Keep the visual stimulus, prompt, and token budget fixed while varying only the transform/order.

The best three families then move to mini-GUI grounding. This is a more efficient path than expanding the current codec zoo without knowing which operations the receiver can reliably perform.

## 12. References

1. Wu et al. (2024), *Beyond Language Models: Byte Models are Digital World Simulators*. https://arxiv.org/abs/2402.19155
2. Yu et al. (2023), *MEGABYTE: Predicting Million-byte Sequences with Multiscale Transformers*. https://proceedings.neurips.cc/paper_files/paper/2023/file/f8f78f8043f35890181a824e53a57134-Paper-Conference.pdf
3. Pagnoni et al. (2025), *Byte Latent Transformer: Patches Scale Better Than Tokens*. https://aclanthology.org/2025.acl-long.453/
4. Zhou et al. (2024), *What Algorithms can Transformers Learn? A Study in Length Generalization*. https://proceedings.iclr.cc/paper_files/paper/2024/hash/45ed1a72597594c097152ef9cc187762-Abstract-Conference.html
5. Gallego et al. (2022), *Event-Based Vision: A Survey*. https://doi.org/10.1109/TPAMI.2020.3008413
6. Microsoft Research (2025), *UI-E2I-Synth: Realistic and challenging UI grounding benchmark for computer-use agents*. https://www.microsoft.com/en-us/research/articles/ui-e2i-synth-realistic-and-challenging-ui-grounding-benchmark-for-computer-use-agents/
7. Tang, Lake, Jazayeri (2025), *An explainable transformer circuit for compositional generalization*. https://arxiv.org/abs/2502.15801
8. Hsu et al. (2024), *Efficient Automated Circuit Discovery in Transformers using Contextual Decomposition*. https://arxiv.org/abs/2407.00886
