# Round 041 — invalidation and restart record

Date: 2026-12-26  
Status: first batch voided before predictions or key reveal; replacement batch preregistered separately.

## Reason for invalidation

The first 18-screen batch used seed 410126 and was preregistered in [round-041-preregistration.md](round-041-preregistration.md). While examining the CC-TILES component masks, the assistant rendered the masks as contact-sheet images and inspected those images with its own visual capability. This is incompatible with the experiment's central condition: the receiver is supposed to operate only on text representations, simulating a conventional text-only model with no image-input path.

The exposure happened before a Stage-B prediction table was frozen and before the hidden answer key was revealed. Therefore:

- No Stage-B/Stage-C prediction or accuracy score from seed 410126 is retained.
- All 18 scenes from that batch are excluded from the text-only benchmark; they are not reused.
- The original preregistration and Stage-A request file are preserved but explicitly marked as invalidated.
- The protocol and strict deterministic gate remain unchanged.
- A new batch is generated from a fresh seed with new images, a new hidden key, new hashes and new ROI requests.

## Methodological lesson

Do not render, display, or otherwise expose image objects to the receiver during text-only evaluations. The permitted model-visible channel is the serialized text payload only. Any visual QC must happen before the hidden set is locked or be conducted by a separate process/agent that is not the scored receiver. Future self-tests should include a hard rule: no `display`, plot, image attachment, or image-generation inspection after preregistration.

## Replacement

See [round-041-restart-preregistration.md](round-041-restart-preregistration.md) and [round-041-restart-stage-a-roi-requests.md](round-041-restart-stage-a-roi-requests.md). The replacement uses seed 410127 and will be scored only from literal text serialization.