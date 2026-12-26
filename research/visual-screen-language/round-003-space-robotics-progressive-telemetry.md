# Visual-to-text research — Round 003: lessons from space links, robotic telepresence, and event cameras

**Date:** 2026-12-26  
**Status:** literature reconnaissance and architecture synthesis; no new runtime benchmark in this round  
**Repository target:** `master`  
**Question:** what can bandwidth-constrained imaging systems teach us about transmitting useful visual state to a text-only language model?

## Executive synthesis

The strongest transferable idea is not a particular codec. It is a **task-aware, progressive, multi-channel transmission architecture**:

1. a low-cost continuous base representation keeps global scene context current;
2. a priority mechanism selects regions or events whose detail matters to the current task;
3. selected regions receive progressively finer data, potentially as exact patches;
4. temporal prediction sends changes rather than repeatedly sending the whole scene;
5. the encoder optimizes a task-specific distortion measure, not merely pixel MSE;
6. packet/frame boundaries and recovery metadata prevent a missing update from corrupting all later state.

For our text-only LLM target, the last-mile representation must be explicit text (spatial records, readable labels, relations, coordinates, uncertainty). A conventional compressed video bitstream is useful as an internal source or transport, but is not itself interpretable by the LLM.

## 1. Mars rover imaging: progressive reconstruction and task-specific distortion

### ICER

NASA/JPL's ICER was designed for scientific images transmitted from distant spacecraft. It supports lossy and lossless modes, uses wavelet decomposition and entropy/context coding, and includes error containment to limit damage from lost packets. The Mars Exploration Rovers used it for thousands of images. Sources:

- NASA NTRS, *Compressing Image Data While Limiting the Effects of Data Losses*: https://ntrs.nasa.gov/citations/20110013070
- JPL seminar overview: https://descanso.jpl.nasa.gov/seminars/abstracts/sem042804_ab.html
- MER camera engineering paper: https://www-robotics.jpl.nasa.gov/media/documents/maki-jgr-2003je002077.pdf

The important architectural property is **progressivity**: a truncated or partially received stream still yields a lower-fidelity reconstruction; more received data improves it. The MER paper describes operation from very low bit rates (below 0.25 bits/pixel in selected use cases) through lossless transmission. It also distinguishes cases where geometric/radiometric fidelity is essential from navigation and general science use.

### A particularly important insight: optimize the downstream measurement

A JPL study modified ICER's bit-plane prioritization to improve stereo-ranging accuracy. Instead of choosing bit-plane order only by a generic image distortion measure, it used an image-quality metric related to the actual stereo-ranging pipeline. The modification improved ranging quality at a given bit rate without increasing compressor complexity.

Source: https://ntrs.nasa.gov/citations/20090020483  
Related paper: https://ipnpr.jpl.nasa.gov/progress_report/42-168/168D.pdf

**Transfer to our project:** pixel similarity is the wrong final objective. The relevant distortion is whether the text-only model can correctly identify a target, distinguish two controls, estimate a coordinate, read a label, and choose a safe action. A representation that looks less like the original screenshot may be better if it preserves action-critical facts.

## 2. Space standards: low-complexity, progressive, and multidimensional coding

The Consultative Committee for Space Data Systems (CCSDS) maintains standards for spacecraft data compression:

- CCSDS 122.0-B-2: image-data compression, including rate control and packetized transport. https://ccsds.org/publications/allpubs/entry/3218/
- CCSDS 123: low-complexity lossless / near-lossless multispectral and hyperspectral compression, exploiting correlations across dimensions. https://ccsds.org/about/iso_tc20-sc13_contents/
- CCSDS 121: general lossless data compression. https://ccsds.org/view/bluebooks/

ESA describes the CWICOM implementation of CCSDS 122.0 as a hardware wavelet compressor capable of up to 60 Mpixels/s, illustrating the importance of bounded memory and predictable throughput in flight systems: https://www.esa.int/Enabling_Support/Space_Engineering_Technology/Onboard_Data_Processing/CCSDS_Image_Data_Compression_ASIC

**Transfer:** distinguish the representation from its packet/transport envelope. Give each update an independent identity, base-frame/version, dimensions, and integrity check. For our temporal text protocol, a delta must name the exact base state it applies to. If the base is missing, request a keyframe or local resynchronization rather than silently applying a delta to the wrong frame.

The multispectral lesson is also interesting: when channels are correlated, transform/predict across channels before entropy coding. For screens, analogous correlated channels may be geometry, palette index, object identity, text content, and temporal state. This is a hypothesis to test, not a direct equivalence to spectral imagery.

## 3. Real-time surveillance encoders: dynamic ROI and variable shape

Axis Zipstream is an encoder-side optimization that works with conventional codecs such as H.264/H.265 and AV1. Its dynamic ROI can expand, shrink, split, merge, disappear, and reappear; important objects such as faces and license plates receive more detail while less important regions are compressed more aggressively.

Sources:
- https://whitepapers.axis.com/en-us/axis-zipstream-technology
- https://whitepapers.axis.com/en-us/av1-codec-in-video-surveillance

This is more than a static crop. It is a **time-varying allocation map** over the scene.

**Transfer:** ROI should be allowed to change topology over time. A button can become important when the agent is about to click it; a tooltip may appear and deserve a temporary high-priority region; two regions may merge into one relevant panel; a previously relevant region can be demoted. Do not hard-code one fixed ROI rectangle.

## 4. Robotic telepresence: gaze- and task-conditioned compression

A University of Bonn / Lamarr Institute paper on foveated compression for robotic telepresence uses eye tracking and robot kinematics to project the operator's gaze into the camera image, then modulates HEVC quantization so the periphery is compressed more strongly than the focus region.

Source: https://www.ais.uni-bonn.de/papers/Telepresence_2025_Schwarz.pdf

A separate foveated stereo telepresence thesis combines motion estimation, foveated SPIHT, stereo disparity compensation, and robot camera motion feedback: https://uwspace.uwaterloo.ca/items/f1186440-f897-4173-8e8a-b962665c42e0

A 2026 preprint, TAMS, allocates bitrate among robot camera views according to manipulation phase, preserving a baseline for secondary views while prioritizing the view most relevant to the current operation. Its reported testbed results are promising but should be independently reproduced before being treated as established: https://arxiv.org/abs/2608.09731

**Transfer:** the agent's current task and next intended action can act as a substitute for gaze. Before clicking, allocate detail to the target control and nearby disambiguating context. During drag, prioritize cursor, dragged object, and destination. After an action, prioritize changed regions and confirmation cues. Keep a cheap global context so local refinement does not destroy orientation.

## 5. Event cameras: transmit changes, not repeated frames

Event cameras emit asynchronous events containing pixel coordinates, timestamp, and polarity rather than a full raster frame. Event rates vary sharply with scene dynamics. A study of adaptive transmission for event-based algorithms notes that fixed-size or fixed-rate event packets can cause unnecessary delay at low rates and overload/loss of responsiveness at high rates.

Source: https://link.springer.com/article/10.1007/s10514-022-10051-y

A 2024 paper proposes flow-based event-stream compression: estimate optical flow, predict events that need not be transmitted, and send residual events. It reports an average compression ratio of 2.81 with median temporal error of 0.48 ms in its evaluation; adding LZMA for non-real-time use yields higher compression. These are paper-specific results, not a general guarantee.

Source: https://arxiv.org/abs/2403.08086

**Transfer:** maintain a predicted screen state and transmit only residual changes. But unlike raw event cameras, our screen source is frame-based and the LLM consumes discrete text. We can borrow the idea of prediction plus residuals: predict motion/scroll/window movement, then send correction records only where the prediction fails. Cursor movement and blinking caret can be represented as compact events rather than repeated full-region descriptions.

## 6. Task-oriented semantic communication

A 2024 paper studies knowledge-base-driven task-oriented image semantic communication for UAV imagery under limited bandwidth. It motivates transmitting semantic information relevant to the task rather than treating all pixels equally.

Source: https://www.mdpi.com/2072-4292/16/21/4044

A 2026 pilot study proposes a hybrid visual telemetry scheme for bandwidth-constrained robotics: a continuous low-bitrate HEVC base video plus event-driven high-detail JPEG ROI stills, evaluated under matched communication budgets for object-level classification refinement.

Source: https://arxiv.org/abs/2605.01826

**Important distinction:** these systems commonly assume a vision model or semantic decoder at the receiving end. We cannot simply send their object embeddings to an ordinary text-only LLM and expect it to decode them. What we can borrow is the channel architecture and the task-conditioned allocation policy. The final ROI payload should be converted into explicit textual evidence (OCR result with confidence, geometric primitives, color/texture descriptors, exact coordinate patch records, or another validated representation).

## 7. Candidate architecture: Task-Aware Progressive Visual Telemetry (TAPVT)

This is a working synthesis, not a claim of novelty or a finished design.

### Channels

| Channel | Purpose | Candidate representation |
|---|---|---|
| C0 — global heartbeat | Maintain scene orientation and detect large changes | coarse spatial map, window bounds, major regions, cursor |
| C1 — event/delta | Keep state current cheaply | timestamped changed-region records, motion/cursor events |
| C2 — task ROI | Preserve details needed for the next action | exact local patch plus OCR/geometry evidence |
| C3 — recovery | Restore consistency after missed updates | keyframe, region refresh, version/checksum |
| C4 — confidence | Prevent false certainty | per-field confidence, unknown/occluded/ambiguous flags |

### Priority function

A first testable priority score for region (r):

\[
P(r)=w_t T(r)+w_a A(r)+w_u U(r)+w_c C(r)+w_m M(r)
\]

where:
- (T): relevance to current task/next action;
- (A): actionability (could an action target this region?);
- (U): uncertainty or ambiguity;
- (C): consequence of getting it wrong;
- (M): novelty/change since last update.

The weights must be learned or calibrated on action outcomes, not guessed from visual aesthetics. A more rigorous formulation is a constrained allocation problem: choose the set and fidelity of updates that maximizes expected task success under a token/latency budget.

### Progressive levels

- L0: global scene summary and coordinate frame.
- L1: window/panel/control geometry and major relations.
- L2: selected ROI with exact bounds, text, and local structure.
- L3: exact pixel/patch residual or alternate encoding for unresolved ambiguity.
- L4: post-action delta and explicit verification evidence.

This is analogous to progressive image transmission, but the refinements are semantic/spatial evidence that the LLM can directly read, not wavelet coefficients.

## 8. What we should test next

1. **Task distortion vs pixel distortion:** compare representations by target localization, text reading, control disambiguation, and action success—not PSNR alone.
2. **Two-channel vs one-channel:** global coarse map + exact ROI versus one uniformly detailed representation, under the same token budget.
3. **Dynamic ROI policies:** task target, uncertainty, consequence, motion novelty, and combinations.
4. **Progressive ordering:** which information should arrive first to maximize useful decisions if the stream is truncated?
5. **Predictive delta:** compare exact changed-pixel rectangles, predicted motion + residual, and periodic keyframes.
6. **Recovery:** intentionally drop updates and measure resynchronization correctness.
7. **Event batching:** adapt packet size/flush interval to change rate and latency budget.
8. **Text-only decoder test:** run blind tasks with an ordinary text-only LLM; the encoder must not rely on hidden image access.
9. **Real Windows scenes:** menus, tooltips, small text, overlapping windows, cursor, scroll, animation, and transient notifications.
10. **Token accounting:** measure with the actual target tokenizer; never substitute characters/4.

## Evidence boundary

This round is a literature scan and design synthesis. It contains no new code benchmark and no direct API evaluation of a text-only LLM. Published numerical results are attributed to their papers and must not be interpreted as results of our system. Some linked 2026 works are preprints/pilot studies and require independent reproduction.

## Current decision

**Promote to high-priority experiments:**
- task-specific distortion objective (NASA stereo-ranging lesson);
- progressive base + refinement channel (ICER and robotic visual telemetry);
- dynamic, task-conditioned ROI (Zipstream, foveated telepresence, TAMS);
- predictive residual/event updates (event-camera compression);
- explicit packet/version/error recovery.

**Do not copy directly:** wavelet coefficients, event-camera binary streams, latent semantic embeddings, or HEVC bitstreams as the LLM-facing format. These require decoders the text-only LLM does not possess.

**Updated hypothesis:** build an encoder that behaves like a bandwidth-constrained robot/spacecraft, but emits a human/LLM-readable spatial protocol. Its objective is expected action success per token and per unit latency, with exact local evidence and recoverable state.
