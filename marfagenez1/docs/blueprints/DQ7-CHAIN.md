# Blueprint: Medium.Dq7ChainSpectral, Medium.Dq7Chain

Сгенерировано tools/lean_blueprint.py --write. Руками не редактировать.

Карта объявлений, а не граф зависимостей теорем: шаги (have/let/obtain) перечислены
в порядке появления внутри доказательства.

## Импорты

```mermaid
graph LR
  Dq7Chain
  Dq7ChainSpectral
  Medium.BmSpectral[[Medium.BmSpectral]]
  Medium.BmSpectrum[[Medium.BmSpectrum]]
  Medium.CapScale[[Medium.CapScale]]
  Medium.DriftAtlas[[Medium.DriftAtlas]]
  Medium.DriftInvariant[[Medium.DriftInvariant]]
  Medium.DriftKernel[[Medium.DriftKernel]]
  Medium.DriftRace[[Medium.DriftRace]]
  Medium.EdgeWidth[[Medium.EdgeWidth]]
  Medium.MonitorGap[[Medium.MonitorGap]]
  Medium.ShockShape[[Medium.ShockShape]]
  Medium.TailLaw[[Medium.TailLaw]]
  Medium.DriftKernel -.-> Dq7ChainSpectral
  Medium.DriftInvariant -.-> Dq7ChainSpectral
  Medium.BmSpectrum -.-> Dq7ChainSpectral
  Medium.BmSpectral -.-> Dq7ChainSpectral
  Medium.DriftRace -.-> Dq7Chain
  Medium.EdgeWidth -.-> Dq7Chain
  Medium.DriftAtlas -.-> Dq7Chain
  Medium.DriftKernel -.-> Dq7Chain
  Medium.MonitorGap -.-> Dq7Chain
  Medium.TailLaw -.-> Dq7Chain
  Medium.CapScale -.-> Dq7Chain
  Medium.ShockShape -.-> Dq7Chain
```

## Объявления

### Dq7ChainSpectral

laws/Medium/Dq7ChainSpectral.lean — theorem: 20

| строка | вид | имя | шагов |
|---|---|---|---|
| 64 | theorem | dq7CEig_pos | 3 |
| 88 | theorem | dq7_chain | 3 |
| 117 | theorem | dq7_principality_from_characterization | 9 |
| 145 | theorem | dq7_principality_from_bm_principality | 0 |
| 157 | theorem | dq7_gap_at_fundamental | 0 |
| 165 | theorem | dq7_gap_strict_pos | 5 |
| 188 | theorem | dq7_drift_term_bridge | 2 |
| 198 | theorem | dq7_wall_term_bridge | 2 |
| 214 | theorem | dq7_cEig_decomposition | 0 |
| 228 | theorem | dq7_epsRes_abs_le | 3 |
| 253 | theorem | dq7_epsRes_mono_of_quadratic | 5 |
| 287 | theorem | dq7_res_gb02 | 0 |
| 292 | theorem | dq7_res_gb04 | 0 |
| 296 | theorem | dq7_res_gb08 | 0 |
| 303 | theorem | dq7_worst_residual_real | 4 |
| 326 | theorem | dq7_grid02_first_refinement_improves | 0 |
| 335 | theorem | dq7_grid02_third_grid_worse | 0 |
| 349 | theorem | dq7_decomp_gb02 | 0 |
| 353 | theorem | dq7_decomp_gb04 | 0 |
| 357 | theorem | dq7_decomp_gb08 | 0 |

### Dq7Chain

laws/Medium/Dq7Chain.lean — theorem: 16

| строка | вид | имя | шагов |
|---|---|---|---|
| 110 | theorem | quadSurv_width | 2 |
| 127 | theorem | kappa_width_scale | 2 |
| 142 | theorem | cb2_width_invariant | 2 |
| 156 | theorem | superexp_width | 6 |
| 189 | theorem | width_invariant_on_iso | 1 |
| 199 | theorem | kinkWidth_below_affine | 0 |
| 210 | theorem | sigmaStep_sq | 2 |
| 223 | theorem | width_sigma_ratio | 1 |
| 233 | theorem | tailQuad_in_stepVar | 0 |
| 242 | theorem | tail_stiffness_half | 0 |
| 251 | theorem | baseB_log_bound | 3 |
| 265 | theorem | perstep_worst_in_horizon | 0 |
| 275 | theorem | checks_horizon | 0 |
| 294 | theorem | checks_quadratic | 0 |
| 307 | theorem | checks_mono | 3 |
| 326 | theorem | atlas_kernel_bridge_04 | 2 |
