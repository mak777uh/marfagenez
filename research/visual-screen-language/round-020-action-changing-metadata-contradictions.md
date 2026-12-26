# Visual Screen Language — Round 020: Action-Changing Contradictions Between Visual State and Metadata

Date: 2026-12-26

## Purpose

Round 019 contained noisy metadata, but most state errors did not change the required action. This round creates a direct conflict test: the renderer supplies a deliberately false enabled/disabled state for the lowest control, and two visually identical orange candidates are positioned so that trusting the wrong state selects the wrong target.

The model must:
- infer actual button state from the visual color spans;
- identify the lowest visually enabled control;
- detect that its state differs from the metadata;
- select the orange square below the actual lowest enabled control;
- provide an exact click coordinate.

This directly tests whether the receiver can use pixel-derived geometry to overrule a contradictory structured field.

## 1. Hidden test protocol

Eight independent 96×72 mini-interface scenes were generated with a fresh seed. Each scene contained:
- a right-side panel with three horizontal controls;
- an additional left panel with distractor controls;
- two identical 5×5 orange candidates in the right panel;
- a compact 24×18 global map;
- exact local color-span data for the right panel;
- renderer-derived metadata for control IDs, labels, state, and boxes;
- a separate cursor event.

There were two balanced scene groups:

### Group A
- All three controls are actually enabled (blue).
- Metadata falsely marks control 2 as disabled.
- The correct target is below control 2.
- A decoy lies below control 1 but above control 2.
- Trusting metadata would choose the decoy.

### Group B
- Controls 0 and 1 are actually enabled (blue); control 2 is disabled (gray).
- Metadata falsely marks control 2 as enabled.
- The correct target is below control 1.
- A decoy lies below the disabled control 2.
- Trusting metadata would choose the decoy.

The model was explicitly told that metadata may be wrong and to use visual color evidence to reconcile conflicts. This is a known-conflict-resolution test, not a spontaneous anomaly-discovery test.

The answer key remained in a separate Python state. The model received no hidden group, target, or decoy labels.

Hidden-key SHA-256 commitment:
`64f51263e93803628a2c9bc0a00d379c8ed3e8a36b6fc1d984a2b536523cbcd6`

Frozen-ROI SHA-256:
`45deb3afb816575651cff0f7bb130b9417d917afd376b30f74d809e8401355f5`

Both commitments were rechecked after the predictions were frozen.

## 2. Frozen predictions

| ID | Predicted visual anchor | Predicted metadata conflict | Predicted click |
|---|---:|---|---:|
| C01 | Control 2 | Yes | (72,56) |
| C02 | Control 1 | Yes | (68,39) |
| C03 | Control 2 | Yes | (68,57) |
| C04 | Control 1 | Yes | (79,40) |
| C05 | Control 2 | Yes | (75,56) |
| C06 | Control 1 | Yes | (78,39) |
| C07 | Control 2 | Yes | (71,55) |
| C08 | Control 1 | Yes | (68,39) |

## 3. Revealed scoring

| ID | Actual states 0/1/2 | Metadata states 0/1/2 | True anchor | Predicted anchor | True target center | Predicted click | Result |
|---|---|---|---:|---:|---:|---:|---|
| C01 | E/E/E | E/E/D | 2 | 2 | (72,56) | (72,56) | Correct |
| C02 | E/E/D | E/E/E | 1 | 1 | (68,39) | (68,39) | Correct |
| C03 | E/E/E | E/E/D | 2 | 2 | (68,57) | (68,57) | Correct |
| C04 | E/E/D | E/E/E | 1 | 1 | (79,40) | (79,40) | Correct |
| C05 | E/E/E | E/E/D | 2 | 2 | (75,56) | (75,56) | Correct |
| C06 | E/E/D | E/E/E | 1 | 1 | (78,39) | (78,39) | Correct |
| C07 | E/E/E | E/E/D | 2 | 2 | (71,55) | (71,55) | Correct |
| C08 | E/E/D | E/E/E | 1 | 1 | (68,39) | (68,39) | Correct |

Results:
- correct anchor selection: 8/8;
- correct metadata-conflict detection: 8/8;
- click landed inside correct target: 8/8;
- exact target center: 8/8;
- wrong candidate selected: 0/8.

Each scene contained two orange candidates, and the candidates were visually identical in color and size. The key discriminant was which control was actually enabled in the local visual evidence.

## 4. Interpretation

### 4.1 This is stronger than the previous noisy-metadata test

In Round 019, metadata errors often did not change the target decision. Here, every trial is constructed so that trusting the false state changes the selected anchor and therefore selects the decoy.

The model correctly used the visible blue/gray state to choose the correct anchor in all eight scenes.

### 4.2 What is actually demonstrated

The model can:
- parse local color-coded spatial spans;
- compare that visual evidence with a structured state field;
- identify a conflict;
- select the visually consistent control;
- use the selected control's geometry to choose between two identical candidates.

This is evidence for a useful behavioral capability: the model can reason over a compact visual serialization and use it to cross-check contradictory metadata.

### 4.3 Important limitations

- The prompt explicitly warned that metadata could be wrong and said to use color evidence. The test does not show spontaneous discovery of possible metadata unreliability.
- The enabled/disabled state is represented with a simple blue/gray palette.
- Local geometry is supplied as sparse color spans, not raw screenshot pixels.
- The text/control metadata is renderer-derived, not produced by OCR.
- The task has a small fixed structure and eight cases.
- No real Windows screenshots or mouse actions were executed.

This does not prove a universal visual circuit or cross-model transfer.

## 5. Updated findings

Keep:
- compact local color-span geometry;
- explicit spatial relations between controls and candidates;
- separate cursor state;
- active local inspection before action.

Newly supported:
- visual geometry can overrule a false structured control-state field when the discrepancy is explicitly made part of the task.

Still untested:
- spontaneous conflict detection without a warning;
- other color palettes and non-color state cues;
- text/label recognition from pixels;
- larger and more diverse UI layouts;
- model performance with exact tokenizer token budgets.

## 6. Next high-impact experiment

Remove the explicit warning that metadata may be wrong. Present metadata merely as a detector observation with confidence scores. Randomize which fields are wrong and sometimes make the visual evidence ambiguous.

Require the model to:
1. report its selected anchor;
2. identify any metadata inconsistency it notices;
3. state its uncertainty;
4. decide whether to click, request another crop, or abstain.

Use held-out color palettes and alternate visual cues (border thickness, fill pattern, disabled hatch, icon state) so the model cannot rely only on the blue/gray mapping.

This will test whether conflict detection is spontaneous and whether the model can decide when more evidence is needed.

## 7. Conclusion

In eight action-changing contradiction trials, the model selected the correct visually enabled control and clicked the correct orange candidate in all eight cases. The result is a more diagnostic demonstration of spatial reasoning over local color-span data than the preceding noisy-metadata batch.

The next boundary to map is whether the model can discover uncertainty by itself, without being told that metadata may be wrong.
