# Experimenter metrics

Generated: 2026-12-05T04:57:37Z at `dd200c3045699bfa4fe57f4971931aca07f1e31b` by `tools/experiment_metrics.py`.
This file is generated; do not hand-edit numbers. A dash means not measured, never zero.

## Coverage

| metric | value | of |
|---|---|---|
| result bundles | 20 | - |
| complete bundles (prereg+finding+deviations+controls+raw+analysis+driver, controls PASS, review present) | 0 | 20 |
| with a design passport (`docs/designs/EXP-<ID>-F1.json`) | 11 | 20 |
| driver verified by sha256 through the passport | 16 | 20 |
| with a literature anchor in the design | 9 | 20 |
| with a Lean formalization (`lean_context.theorem_refs` non-empty) | 7 | 20 |
| claim legs (M-131): formalization / witness / independent run / literature anchor | 7 / 18 / 0 / 9 | 20 |
| claims with all four legs (the `M-131` number) | 0 | 20 |
| with preregistration | 9 | 20 |
| with findings | 10 | 20 |
| with deviations log | 9 | 20 |
| with controls file | 11 | 20 |
| controls all pass | 2 | 20 |
| with raw data | 6 | 20 |
| with analysis artifact | 6 | 20 |
| with review artifact | 10 | 20 |
| with known outcome | 0 | 20 |
| referenced in KG | 0 | 20 |

## Rates

- prereg-before-run coverage: 0.45
- review coverage: 0.5
- raw-data coverage: 0.3
- KG integration coverage: 0.0

## Control plane

- validations by trust level: {"manual": 40}
- review artifacts: 12 (reviewer == author: 0)
- accepted decisions: 20
- messages: 455

## Unreviewed series

- none

## Gates

- FAIL `M1_prereg`: 9/20 bundles have a preregistration
- FAIL `M2_finding`: 10/20 bundles have a finding
- FAIL `M3_raw`: 6/20 bundles have raw data
- FAIL `M4_controls`: 11/20 bundles have a controls file
- PASS `M5_no_self_review`: 0 review artifacts where reviewer == author
- PASS `M6_series_stop`: series longer than 3 runs need a stop record: []

Overall: FAIL
