# Experimenter metrics

Generated: 2026-12-05T06:22:09Z at `ff47c89caef337056dd9e331c66107d9e5b883f8` by `tools/experiment_metrics.py`.
This file is generated; do not hand-edit numbers. A dash means not measured, never zero.

## Coverage

| metric | value | of |
|---|---|---|
| result bundles | 19 | - |
| complete bundles (prereg+finding+deviations+controls+raw+analysis+driver, controls PASS, review present) | 0 | 19 |
| with a design passport (`docs/designs/EXP-<ID>-F1.json`) | 11 | 19 |
| driver verified by sha256 through the passport | 16 | 19 |
| with a literature anchor in the design | 9 | 19 |
| with a Lean formalization (`lean_context.theorem_refs` non-empty) | 7 | 19 |
| claim legs (M-131): formalization / witness / independent run / literature anchor | 7 / 17 / 1 / 1 | 19 |
| claims with all four legs (the `M-131` number) | 0 | 19 |
| with preregistration | 9 | 19 |
| with findings | 9 | 19 |
| with deviations log | 9 | 19 |
| with controls file | 10 | 19 |
| controls all pass | 2 | 19 |
| with raw data | 6 | 19 |
| with analysis artifact | 6 | 19 |
| with review artifact | 10 | 19 |
| with known outcome | 0 | 19 |
| referenced in KG | 0 | 19 |

## Rates

- prereg-before-run coverage: 0.4737
- review coverage: 0.5263
- raw-data coverage: 0.3158
- KG integration coverage: 0.0

## Control plane

- validations by trust level: {"manual": 40}
- review artifacts: 12 (reviewer == author: 0)
- accepted decisions: 20
- messages: 455

## Unreviewed series

- none

## Gates

- FAIL `M1_prereg`: 9/19 bundles have a preregistration
- FAIL `M2_finding`: 9/19 bundles have a finding
- FAIL `M3_raw`: 6/19 bundles have raw data
- FAIL `M4_controls`: 10/19 bundles have a controls file
- PASS `M5_no_self_review`: 0 review artifacts where reviewer == author
- PASS `M6_series_stop`: series longer than 3 runs need a stop record: []

Overall: FAIL
