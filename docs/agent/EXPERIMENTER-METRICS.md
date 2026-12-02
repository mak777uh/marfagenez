# Experimenter metrics

Generated: 2026-12-02T19:54:11Z at `66cd0ad58f20d8ce37e8adde1b6b229c4c1c5e15` by `tools/experiment_metrics.py`.
This file is generated; do not hand-edit numbers. A dash means not measured, never zero.

## Coverage

| metric | value | of |
|---|---|---|
| result bundles | 9 | - |
| complete bundles (prereg+finding+deviations+controls+raw+analysis+driver) | 0 | 9 |
| with preregistration | 9 | 9 |
| with findings | 9 | 9 |
| with deviations log | 9 | 9 |
| with controls file | 0 | 9 |
| controls all pass | 0 | 9 |
| with raw data | 6 | 9 |
| with analysis artifact | 6 | 9 |
| with review artifact | 0 | 9 |
| with known outcome | 0 | 9 |
| referenced in KG | 0 | 9 |

## Rates

- prereg-before-run coverage: 1.0
- review coverage: 0.0
- raw-data coverage: 0.6667
- KG integration coverage: 0.0

## Control plane

- validations by trust level: {"manual": 13}
- review artifacts: 0 (reviewer == author: 0)
- accepted decisions: 8
- messages: 275

## Unreviewed series

- none

## Gates

- PASS `M1_prereg`: 9/9 bundles have a preregistration
- PASS `M2_finding`: 9/9 bundles have a finding
- FAIL `M3_raw`: 6/9 bundles have raw data
- FAIL `M4_controls`: 0/9 bundles have a controls file
- PASS `M5_no_self_review`: 0 review artifacts where reviewer == author
- PASS `M6_series_stop`: series longer than 3 runs need a stop record: []

Overall: FAIL
