# Experimenter metrics

Generated: 2026-12-06T00:57:25Z at `f9049e509d413bbc966806661a7b137185a0d61b` by `tools/experiment_metrics.py`.
This file is generated; do not hand-edit numbers. A dash means not measured, never zero.

## Coverage

| metric | value | of |
|---|---|---|
| result bundles | 21 | - |
| complete bundles (prereg+finding+deviations+controls+raw+analysis+driver, controls PASS, review present) | 0 | 21 |
| with a design passport (`docs/designs/EXP-<ID>-F1.json`) | 11 | 21 |
| driver verified by sha256 through the passport | 17 | 21 |
| with a literature anchor in the design | 9 | 21 |
| with a Lean formalization (`lean_context.theorem_refs` non-empty) | 7 | 21 |
| claim legs (M-131): formalization / witness / independent run / literature anchor | 7 / 21 / 3 / 8 | 21 |
| claims with all four legs (the `M-131` number) | 3 | 21 |
| with preregistration | 10 | 21 |
| with findings | 11 | 21 |
| with deviations log | 9 | 21 |
| with controls file | 11 | 21 |
| controls all pass | 2 | 21 |
| with raw data | 6 | 21 |
| with analysis artifact | 7 | 21 |
| with review artifact | 10 | 21 |
| with known outcome | 0 | 21 |
| referenced in KG | 21 | 21 |

## Rates

- prereg-before-run coverage: 0.4762
- review coverage: 0.4762
- raw-data coverage: 0.2857
- KG integration coverage: 1.0

## Control plane

- validations by trust level: {"manual": 41}
- review artifacts: 12 (reviewer == author: 0)
- accepted decisions: 20
- messages: 455

## Unreviewed series

- none

## Gates

- FAIL `M1_prereg`: 10/21 bundles have a preregistration
- FAIL `M2_finding`: 11/21 bundles have a finding
- FAIL `M3_raw`: 6/21 bundles have raw data
- FAIL `M4_controls`: 11/21 bundles have a controls file
- PASS `M5_no_self_review`: 0 review artifacts where reviewer == author
- PASS `M6_series_stop`: series longer than 3 runs need a stop record: []

Overall: FAIL
