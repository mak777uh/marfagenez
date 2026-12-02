# Experimenter metrics

Generated: 2026-12-02T18:52:49Z at `619b3d568f0232d8a6efa82b2a6d1d64ab3d7138` by `tools/experiment_metrics.py`.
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
- messages: 272

## Unreviewed series

- `DQ7`: 9 runs, no stop record

## Gates

- PASS `M1_prereg`: 9/9 bundles have a preregistration
- PASS `M2_finding`: 9/9 bundles have a finding
- FAIL `M3_raw`: 6/9 bundles have raw data
- FAIL `M4_controls`: 0/9 bundles have a controls file
- PASS `M5_no_self_review`: 0 review artifacts where reviewer == author
- FAIL `M6_series_stop`: series longer than 3 runs need a stop record: ['DQ7']

Overall: FAIL
