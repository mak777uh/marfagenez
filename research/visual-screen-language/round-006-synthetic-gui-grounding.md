# Visual Screen Language — Round 006: Synthetic GUI Grounding and Equal-Budget ROI Policies

Date: 2026-12-26

## Purpose

This round builds a larger structured GUI testbed to compare how different screen-region selection policies spend a constrained textual representation budget.

The experiment is designed to separate two questions:

1. **Selection:** does the encoder include the region containing the requested target?
2. **Perception/action:** can a real text-only LLM correctly interpret the representation and perform the action?

Only the first question is measured here. No actual screenshot pixels were rendered or passed through OCR, and no LLM was called. This is a structured synthetic GUI benchmark, not a Windows screenshot benchmark.

## 1. Synthetic benchmark

### Generation

- 5,000 deterministic-seed scenarios.
- Nominal canvas: 1280×720.
- 3–6 panels per scenario.
- 5–12 controls per panel.
- Controls include small targets (roughly 18–45 px wide and 10–22 px high) and larger controls.
- Labels drawn from a small repeated vocabulary (Save, Apply, Cancel, Search, Open, Delete, Share, Next), intentionally creating same-label decoys.
- Controls have color categories, z-order, and possible overlap/occlusion.
- One target is selected per scenario.
- Instructions are split into explicit (40%), relational (40%), and implicit (20%) styles.
- The task-relevance signal is imperfect: it is influenced by available task hints, noise, and occasional gross misdirection.
- The uncertainty estimate is noisy and influenced by small size and estimated occlusion.

The random seed is 20261226. The canvas and geometry are generated as structured data; the experiment does not claim that synthetic rectangles reproduce the visual complexity of real desktop screenshots.

### Serialization and budget

A compact textual record for an element contains its ID, visible label, and bounding box:

`element_id:label@x,y,width,height;`

A global header records canvas dimensions, panel count, element count, and a nominal cursor coordinate. The budget is an upper bound on emitted **characters**, not actual tokens from a language-model tokenizer.

Primary budget: 1,100 characters per scenario. The average emitted length differs slightly by policy because records have different lengths and unused budget is not padded.

## 2. Policies compared

1. **Uniform:** spatial scan order, selecting records until the budget is exhausted.
2. **Multiscale:** emit panel bounding boxes first, then scan elements spatially.
3. **Task-only:** rank elements by noisy task-relevance score.
4. **Task + uncertainty:** rank by task relevance with an uncertainty multiplier.
5. **Explore:** reserve 20% of the remaining budget for a spatial sweep, then prioritize by task relevance and uncertainty.
6. **Oracle:** use the hidden target label to rank the true target first. This is an upper bound only; it is not deployable.

The measured outcome is **target-record recall**: whether the exact record for the target element was included in the output. It is not target-identification accuracy by an LLM and not action success.

## 3. Primary results at 1,100-character budget

| Policy | Target-record recall | Small-target recall | Implicit-instruction recall | Mean emitted characters |
|---|---:|---:|---:|---:|
| Uniform | 94.58% | 92.00% | 93.81% | 918.7 |
| Multiscale | 90.98% | 87.80% | 90.81% | 959.9 |
| Task-only | 99.64% | 99.80% | 98.40% | 918.8 |
| Task + uncertainty | 99.72% | 99.90% | 98.80% | 918.8 |
| Explore (20% reserve) | 99.72% | 99.90% | 98.80% | 918.8 |
| Oracle | 100.00% | 100.00% | 100.00% | 918.9 |

### Interpretation

In this generator, task-conditioned ranking has a large advantage because the noisy relevance signal is still strongly correlated with the target. Uncertainty adds a small increment. Reserving 20% for exploration does not improve the aggregate score at this budget and under this particular relevance distribution.

The multiscale policy performs worse than a plain spatial sweep because the panel summaries consume budget without guaranteeing that the target's element record is included. This is a useful negative result: a hierarchy is not automatically efficient merely because it looks more structured.

## 4. Budget sensitivity

Target-record recall at several strict character ceilings:

| Budget (characters) | Uniform | Multiscale | Task-only | Task + uncertainty | Explore | Oracle |
|---:|---:|---:|---:|---:|---:|---:|
| 300 | 28.5% | 19.1% | 89.1% | 90.1% | 90.1% | 100% |
| 450 | 45.1% | 35.9% | 94.6% | 94.8% | 94.8% | 100% |
| 600 | 61.4% | 52.7% | 96.6% | 97.1% | 97.1% | 100% |
| 750 | 75.5% | 68.3% | 98.1% | 98.2% | 98.2% | 100% |
| 900 | 85.8% | 79.7% | 99.0% | 99.0% | 99.0% | 100% |
| 1,100 | 94.6% | 91.0% | 99.6% | 99.7% | 99.7% | 100% |

This is the strongest result of the round: under the constructed task-signal assumptions, task-aware selection is especially valuable at tight budgets. The gap narrows as the budget grows and the task-blind scan eventually includes most records.

## 5. Instruction-style slices

Target-record recall at 1,100 characters:

| Policy | Explicit | Relational | Implicit |
|---|---:|---:|---:|
| Uniform | 94.7% | 94.8% | 93.8% |
| Multiscale | 91.2% | 90.9% | 90.8% |
| Task-only | 99.9% | 100.0% | 98.4% |
| Task + uncertainty | 99.9% | 100.0% | 98.8% |
| Explore | 99.9% | 100.0% | 98.8% |
| Oracle | 100.0% | 100.0% | 100.0% |

Implicit instructions are the hardest slice for task-conditioned selection because the generated task hints are less informative or absent more often. This is expected from the data-generation process and should not be generalized to natural-language understanding.

A separate diagnostic found that the median rank of the target under task-only relevance was:
- explicit: rank 1;
- relational: rank 2;
- implicit: rank 5.

The 90th percentile rank for implicit instructions was 25. This highlights a failure mode hidden by the high overall recall at the generous 1,100-character budget: the target can be ranked far down even when the average case is easy.

## 6. What this experiment does and does not prove

### Supported

- Under the synthetic generator's relevance-signal assumptions, task-conditioned selection increases the probability that the target record fits into a tight text budget.
- A simple spatial sweep is a meaningful baseline and performs well at larger budgets.
- Adding panel summaries before element details can waste budget if those summaries do not improve target inclusion.
- Implicit instructions create a harder target-ranking problem in this dataset.
- Small controls are not automatically lost when their exact geometry records are prioritized.

### Not supported

- It does not show that the system can locate controls from actual pixels.
- It does not measure OCR accuracy, color perception, z-order reconstruction, or occlusion reasoning by a model.
- It does not measure actual tokenizer tokens; the budget is characters.
- It does not show that a text-only LLM can interpret the records or click correctly.
- It does not show that task-aware selection will beat uniform/multiscale strategies on real desktop interfaces.
- The oracle is not a realistic policy; it is a ceiling for this target-inclusion metric.

## 7. Design implications

The current evidence does not justify a complex universal priority formula. A practical next design should:

1. Always send a compact global frame and coordinate-system declaration.
2. Use task relevance to rank candidate regions, but keep the ranking inspectable.
3. Avoid spending too much of the budget on panel summaries that do not support the immediate task.
4. Preserve a small exploration path for implicit instructions and low-confidence target selection; its optimal fraction remains unmeasured.
5. Include same-label decoys, neighboring context, z-order, and occlusion in the actual textual representation.
6. Allow the LLM to request a different ROI or global refresh if the evidence does not resolve ambiguity.
7. Evaluate target inclusion separately from correct interpretation and successful action.

## 8. Next experiments

1. Render these structured scenes into actual 1280×720 PNG screenshots and test external OCR/vision parsing only as encoder-side components.
2. Compare text encodings: element tables, spatial trees, relational graphs, compact coordinate grids, and hybrid global-plus-ROI records.
3. Measure exact token counts with a declared target tokenizer rather than character counts.
4. Add a true target-disambiguation metric: same-label decoys, relative-location instructions, panel identity, overlap, and occlusion.
5. Include a human or model-independent oracle for the correct target, then compare encoder selection with the oracle.
6. Test actual Windows screenshots with menus, tooltips, scrollbars, tiny icons, text selection, and overlapping windows.
7. Only then run a blind text-only LLM API evaluation, ensuring the LLM receives no hidden image or DOM information.

## Conclusion

Round 006 demonstrates a useful but limited result: with a reasonably informative task-relevance signal, task-aware ROI selection can preserve the target record under much tighter character budgets than a task-blind spatial scan. The result is strongest at 300–600 characters. It also exposes a harder implicit-instruction tail and shows that a naive multiscale header can consume budget without improving target inclusion.

This is not yet a visual encoding solution. The next critical bridge is to render the synthetic GUI into pixels, build and compare encoder outputs, measure real tokenizer costs, and test whether a text-only model can correctly interpret and act on the resulting textual evidence.
