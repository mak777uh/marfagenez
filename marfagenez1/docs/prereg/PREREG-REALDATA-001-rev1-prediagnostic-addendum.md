# PREREG-REALDATA-001 rev1 — pre-diagnostic operational addendum

power-contract: exempt operational clarification of the already frozen rev1; it adds no confirmatory cell, threshold, or post-hoc prediction

- Frozen in cycle 1428 on top of HEAD `c1a714af15690c1692fc7d1e6dfd8ffc81006497`, BEFORE any `MARFA_S2F_RUN=1` herd run. At writing, `results/realdata/` contains only the pinned CPU CSV, its provenance metadata, and the recorder; no diagnostic or confirmatory S2F log exists.
- Scope: this addendum defines only the previously unspecified measurement of generation time `g` required by rev1 §0/§4. It does not change `T=300`, `TRAIN=210`, `W=50`, readout features, ridge/null formulas, Fixed-Share constants, DM/MDE/sham thresholds, cells, or seed blocks `+13000 K=3` / `+13100 K=5`.

## Operational definition (fixed before data)

For the `reality` cell and each diagnostic seed `k ∈ {0,1,2}` (base `SEED=20261217`, block `+13000`):

1. Use all 300 post-`h.step()` DATA records, exactly `t=0..299`.
2. `O_k = Σ_t alive_k(t)` — observed organism-steps.
3. `B_k =` final cumulative `Herd.births` from the END record. Source inspection in cycle 1428 confirmed that `Herd.births` starts at 0 and increments only at reproduction; the six founders are not counted in `B_k`.
4. Per-seed `g_k = O_k / B_k` when `B_k>0`; report `O_k`, `B_k`, and `g_k` separately.
5. The value sent to readout-lock is the pooled ratio of sums: `g = (O_0+O_1+O_2)/(B_0+B_1+B_2)`, not the mean of the three ratios. Then `φ* = exp(-1/g)` exactly as in frozen rev1/K-5.

This is an operational proxy for mean population divided by mean post-founding birth rate. It is NOT a cohort-exact mean generation time: aggregate S2F logs do not resolve individual lifetimes, founder exposure, or right censoring. No alternative estimator may be selected after seeing diagnostic outcomes; any change requires a new prereg/addendum and a fresh seed block.

## Fail-closed measurement command

`python3 tools/s2f_grain.py g <diagnostic.log> --cell reality --seeds 0,1,2`

The command prints JSON plus `S2F_G_OK` only when every requested group is present and valid. It returns rc=1 with `S2F_G_REFUSE` and no numeric `g` on: missing cell/seed or END; record count other than 300; `t` values not exactly `0..299`; invalid or nonmonotonic cumulative births; END/final-DATA mismatch; any `alive<=0`; or zero pooled births. In every such case the numeric `g` is NOT frozen and confirmatory `+13100` remains unlawful pending review.

After a lawful diagnostic measurement, the numeric `g`, its JSON output, fitted weights, and code hashes are committed in the separate readout-lock addendum `docs/prereg/PREREG-REALDATA-001-rev1-addendum.json` BEFORE any confirmatory run. This pre-diagnostic addendum contains no measured value and makes no scientific claim.
