# FINDING-EXP-2026-4106. Стирание износа: фактический исход `passed`

**Дата:** 2026-11-29. **Задача:** `EXP-2026-4106` v7, task SHA256 `d703910de178681875103c3def856d91f4f096a0909416b4e08a3860a15dbb8c`.
**Base commit:** `1b92597666107d720ca21d4e05a6ca16c5a17e81`. **Task payload SHA256:** `c7c49febf82125b58b789d2e13be7910defcadaa4b87414d3ca53bcf56a09323`.
**Вердикт анализатора:** `passed`. **Submission status:** `not_submitted`.
**Попытка:** `EXP-2026-4106-a2`, lease `LEASE-5b30885987e2` epoch 2,
runner_status `0`, heartbeats 1 (fail: `None`).
**Драйвер SHA256:** `2e7b8f9c70317bc7427fb1a76faeffbab6cd5009e7560926f38d25f6b2e4bba1`. **Driver source SHA256:** `fe42bab1639e5e01046a12dac21ef44566c3c2d881608960d913ba4efd2c4edc`.
**raw SHA256:** primary `3e5ea9049d6139c3cd9257f061949705d8ccabb988527c2dc739cd03982cc70d`, deferred `f09fe3a45e69cafb6f634c8acc5bb6d501edb71ca9144b97232d8aabb2ec5add`.
**Анализатор:** `we-analyze-1.0.0`, schema `analysis-wear-erase/v1`, SHA256 `00ec8c1cb2467f3a0bdb5a7e4254408796c303f0cc4881e6845cadf60986e674`.

## Итог по фактическим данным

Первичный и подтверждающий решения выполнены; evidence поддерживает зарегистрированные направления.

**Причина анализатора:** all instrument controls hold and the sole primary contrast P3 is confirmed; deferred directions confirmed without tuning

**Primary decision, зафиксированный до deferred:** `passed`.
**Scope:** `primary_plus_deferred_confirmation`. Deferred directions: P2_erase600_shift=да, P3_erase221_primary=да, P5_base_replication=да.

## Сетка и оценка

KM T90 — первое время пересечения выживаемости 0.10; смерти перед цензурой при одинаковом времени.
Горизонт 5000; primary 12 сидов с 5501,
deferred 8 сидов с 5513; 400 пар на (ячейка, сид).
Seed-cluster bootstrap 2000 draws, primary seed `20261128`,
deferred seed `20261129`. Сиды и пары ресэмплируются с заменой; одинаковые
`(seed,pair)` multiplicities используются во всех ячейках и обеих руках. Неидентифицированный T90
не заменяется горизонтом и даёт `void`.

| ячейка | mean ΔT90 primary | CI95 |
|---|---:|---|
| base | -40.5 | [-67.0854, -28.4125] |
| erase600 | -43.5 | [-62.0854, -23.5] |
| erase221 | -14.6667 | [-32.75, -5.99792] |
| sham600 | -40.5 | [-67.0854, -28.4125] |
| erand | -41.0833 | [-67.2562, -28.1646] |
| silent | 0 | [0, 0] |

## Научные решения primary

| решение | estimate | CI95 | directional p | Holm p | выполнено |
|---|---:|---:|---:|---:|---|
| P2_erase600_shift | -3 | [-4.08333, 15.8396] | 0.145927 | 0.145927 | нет |
| P3_erase221_primary | 25.8333 | [14.4146, 45.1687] | 0.00049975 | n/a | да |
| P5_base_replication | -40.5 | [-67.0854, -28.4125] | 0.00049975 | 0.0009995 | да |

Holm family: P2 (erase600 − base) и P5 (base < 0), alpha 0.05. P3 требует erase221 − base > 0
и нижней границы направленного 95% CI > 0. P4 — instrument gate, а не secondary hypothesis.

## Instrument/provenance gates

| control | выполнен |
|---|---|
| P1_conditional_collapse_erase600 | да |
| P4_sham_base_canonical_projection | да |
| P6_exact_collapse_among_erand_applied | да |
| T90_identifiable | да |
| event_qde_equal | да |
| full_ledger | да |
| schema_and_grid | да |
| silent_paired_life_identity | да |
| state_hash | да |
| task_payload | да |

## Deferred: confirmation only

| ячейка | mean ΔT90 deferred |
|---|---:|
| base | -60.875 |
| erase600 | -54.625 |
| erase221 | -37 |
| sham600 | -60.875 |
| erand | -60.625 |
| silent | 0 |

Deferred не смешивается с primary estimates/bootstrap. Его bootstrap/Holm значения описательны;
финальное подтверждение использует зафиксированные направления после проверки instrument gates.

## P6: descriptive landmark

`collapse_given_applied` считается отдельно по бинам `t_erase` и `survival_to_erase`.
Независимость безусловной доли не требуется и не тестируется. Точный collapse среди `erand/applied=1`
и условный collapse `erase600/lifeA>=600` — instrument gates.

| cohort | стратификация | bin | scheduled n | applied n | collapsed/applied n | collapse given applied | unconditional applied |
|---|---|---|---:|---:|---:|---:|---:|
| primary | t_erase_bin | [600,700) | 1198 | 141 | 141 | 1 | 0.117696 |
| primary | t_erase_bin | [700,800) | 1199 | 94 | 94 | 1 | 0.0783987 |
| primary | t_erase_bin | [800,900) | 1204 | 71 | 71 | 1 | 0.0589701 |
| primary | t_erase_bin | [900,1000) | 1199 | 54 | 54 | 1 | 0.0450375 |
| primary | survival_to_erase | 0 | 4440 | 0 | 0 | n/a | 0 |
| primary | survival_to_erase | 1 | 360 | 360 | 360 | 1 | 1 |
| deferred | t_erase_bin | [600,700) | 809 | 98 | 98 | 1 | 0.121137 |
| deferred | t_erase_bin | [700,800) | 801 | 67 | 67 | 1 | 0.0836454 |
| deferred | t_erase_bin | [800,900) | 779 | 54 | 54 | 1 | 0.0693196 |
| deferred | t_erase_bin | [900,1000) | 811 | 35 | 35 | 1 | 0.0431566 |
| deferred | survival_to_erase | 0 | 2946 | 0 | 0 | n/a | 0 |
| deferred | survival_to_erase | 1 | 254 | 254 | 254 | 1 | 1 |

## Полное survival distribution summary

Quantiles — средние per-seed KM quantiles; tail — mean per-seed KM survival.
`difference A−B < 0` означает более низкую выживаемость A.

| cohort | cell | metric | level/time | A | B | A−B |
|---|---|---|---:|---:|---:|---:|
| primary | base | quantile | 0.75 | 88.9167 | 94.75 | -5.83333 |
| primary | base | quantile | 0.5 | 204.833 | 221.417 | -16.5833 |
| primary | base | quantile | 0.25 | 404.417 | 433.25 | -28.8333 |
| primary | base | quantile | 0.1 | 678.833 | 719.333 | -40.5 |
| primary | base | quantile | 0.05 | 891.917 | 970.5 | -78.5833 |
| primary | base | survival | 221 | 0.474583 | 0.501667 | -0.0270833 |
| primary | base | survival | 400 | 0.254167 | 0.28125 | -0.0270833 |
| primary | base | survival | 600 | 0.132917 | 0.153125 | -0.0202083 |
| primary | base | survival | 800 | 0.0672917 | 0.08 | -0.0127083 |
| primary | base | survival | 1000 | 0.0375 | 0.046875 | -0.009375 |
| primary | base | survival | 5000 | 0 | 0 | 0 |
| primary | erase600 | quantile | 0.75 | 88.9167 | 94.75 | -5.83333 |
| primary | erase600 | quantile | 0.5 | 204.833 | 221.417 | -16.5833 |
| primary | erase600 | quantile | 0.25 | 404.417 | 433.25 | -28.8333 |
| primary | erase600 | quantile | 0.1 | 684.5 | 728 | -43.5 |
| primary | erase600 | quantile | 0.05 | 919.667 | 978.5 | -58.8333 |
| primary | erase600 | survival | 221 | 0.474583 | 0.501667 | -0.0270833 |
| primary | erase600 | survival | 400 | 0.254167 | 0.28125 | -0.0270833 |
| primary | erase600 | survival | 600 | 0.132917 | 0.153125 | -0.0202083 |
| primary | erase600 | survival | 800 | 0.0710417 | 0.0814583 | -0.0104167 |
| primary | erase600 | survival | 1000 | 0.041875 | 0.0483333 | -0.00645833 |
| primary | erase600 | survival | 5000 | 0 | 0 | 0 |
| primary | erase221 | quantile | 0.75 | 88.9167 | 94.75 | -5.83333 |
| primary | erase221 | quantile | 0.5 | 204.833 | 221.417 | -16.5833 |
| primary | erase221 | quantile | 0.25 | 420 | 435.75 | -15.75 |
| primary | erase221 | quantile | 0.1 | 711 | 725.667 | -14.6667 |
| primary | erase221 | quantile | 0.05 | 952.417 | 979.333 | -26.9167 |
| primary | erase221 | survival | 221 | 0.474792 | 0.501667 | -0.026875 |
| primary | erase221 | survival | 400 | 0.267708 | 0.282917 | -0.0152083 |
| primary | erase221 | survival | 600 | 0.1475 | 0.155417 | -0.00791667 |
| primary | erase221 | survival | 800 | 0.0775 | 0.0825 | -0.005 |
| primary | erase221 | survival | 1000 | 0.0458333 | 0.04875 | -0.00291667 |
| primary | erase221 | survival | 5000 | 0 | 0 | 0 |
| primary | sham600 | quantile | 0.75 | 88.9167 | 94.75 | -5.83333 |
| primary | sham600 | quantile | 0.5 | 204.833 | 221.417 | -16.5833 |
| primary | sham600 | quantile | 0.25 | 404.417 | 433.25 | -28.8333 |
| primary | sham600 | quantile | 0.1 | 678.833 | 719.333 | -40.5 |
| primary | sham600 | quantile | 0.05 | 891.917 | 970.5 | -78.5833 |
| primary | sham600 | survival | 221 | 0.474583 | 0.501667 | -0.0270833 |
| primary | sham600 | survival | 400 | 0.254167 | 0.28125 | -0.0270833 |
| primary | sham600 | survival | 600 | 0.132917 | 0.153125 | -0.0202083 |
| primary | sham600 | survival | 800 | 0.0672917 | 0.08 | -0.0127083 |
| primary | sham600 | survival | 1000 | 0.0375 | 0.046875 | -0.009375 |
| primary | sham600 | survival | 5000 | 0 | 0 | 0 |
| primary | erand | quantile | 0.75 | 88.9167 | 94.75 | -5.83333 |
| primary | erand | quantile | 0.5 | 204.833 | 221.417 | -16.5833 |
| primary | erand | quantile | 0.25 | 404.417 | 433.25 | -28.8333 |
| primary | erand | quantile | 0.1 | 678.833 | 719.917 | -41.0833 |
| primary | erand | quantile | 0.05 | 909.083 | 978.417 | -69.3333 |
| primary | erand | survival | 221 | 0.474583 | 0.501667 | -0.0270833 |
| primary | erand | survival | 400 | 0.254167 | 0.28125 | -0.0270833 |
| primary | erand | survival | 600 | 0.132917 | 0.153125 | -0.0202083 |
| primary | erand | survival | 800 | 0.0685417 | 0.0808333 | -0.0122917 |
| primary | erand | survival | 1000 | 0.0402083 | 0.0479167 | -0.00770833 |
| primary | erand | survival | 5000 | 0 | 0 | 0 |
| primary | silent | quantile | 0.75 | 94.75 | 94.75 | 0 |
| primary | silent | quantile | 0.5 | 223 | 223 | 0 |
| primary | silent | quantile | 0.25 | 438.25 | 438.25 | 0 |
| primary | silent | quantile | 0.1 | 734.25 | 734.25 | 0 |
| primary | silent | quantile | 0.05 | 998.917 | 998.917 | 0 |
| primary | silent | survival | 221 | 0.504375 | 0.504375 | 0 |
| primary | silent | survival | 400 | 0.284792 | 0.284792 | 0 |
| primary | silent | survival | 600 | 0.156458 | 0.156458 | 0 |
| primary | silent | survival | 800 | 0.0845833 | 0.0845833 | 0 |
| primary | silent | survival | 1000 | 0.0508333 | 0.0508333 | 0 |
| primary | silent | survival | 5000 | 0 | 0 | 0 |
| deferred | base | quantile | 0.75 | 88.5 | 93.125 | -4.625 |
| deferred | base | quantile | 0.5 | 206.75 | 219.875 | -13.125 |
| deferred | base | quantile | 0.25 | 408.5 | 437.75 | -29.25 |
| deferred | base | quantile | 0.1 | 684.125 | 745 | -60.875 |
| deferred | base | quantile | 0.05 | 912.125 | 982.375 | -70.25 |
| deferred | base | survival | 221 | 0.472813 | 0.496875 | -0.0240625 |
| deferred | base | survival | 400 | 0.25625 | 0.28 | -0.02375 |
| deferred | base | survival | 600 | 0.134063 | 0.152188 | -0.018125 |
| deferred | base | survival | 800 | 0.07125 | 0.088125 | -0.016875 |
| deferred | base | survival | 1000 | 0.0415625 | 0.051875 | -0.0103125 |
| deferred | base | survival | 5000 | 0 | 0 | 0 |
| deferred | erase600 | quantile | 0.75 | 88.5 | 93.125 | -4.625 |
| deferred | erase600 | quantile | 0.5 | 206.75 | 219.875 | -13.125 |
| deferred | erase600 | quantile | 0.25 | 408.5 | 437.75 | -29.25 |
| deferred | erase600 | quantile | 0.1 | 699.25 | 753.875 | -54.625 |
| deferred | erase600 | quantile | 0.05 | 954.625 | 986.25 | -31.625 |
| deferred | erase600 | survival | 221 | 0.472813 | 0.496875 | -0.0240625 |
| deferred | erase600 | survival | 400 | 0.25625 | 0.28 | -0.02375 |
| deferred | erase600 | survival | 600 | 0.134063 | 0.152188 | -0.018125 |
| deferred | erase600 | survival | 800 | 0.0771875 | 0.089375 | -0.0121875 |
| deferred | erase600 | survival | 1000 | 0.0459375 | 0.0528125 | -0.006875 |
| deferred | erase600 | survival | 5000 | 0 | 0 | 0 |
| deferred | erase221 | quantile | 0.75 | 88.5 | 93.125 | -4.625 |
| deferred | erase221 | quantile | 0.5 | 206.75 | 219.875 | -13.125 |
| deferred | erase221 | quantile | 0.25 | 420.5 | 440.75 | -20.25 |
| deferred | erase221 | quantile | 0.1 | 732.625 | 769.625 | -37 |
| deferred | erase221 | quantile | 0.05 | 980.25 | 997.5 | -17.25 |
| deferred | erase221 | survival | 221 | 0.472813 | 0.496875 | -0.0240625 |
| deferred | erase221 | survival | 400 | 0.268125 | 0.283438 | -0.0153125 |
| deferred | erase221 | survival | 600 | 0.146875 | 0.156563 | -0.0096875 |
| deferred | erase221 | survival | 800 | 0.085625 | 0.0925 | -0.006875 |
| deferred | erase221 | survival | 1000 | 0.0496875 | 0.05375 | -0.0040625 |
| deferred | erase221 | survival | 5000 | 0 | 0 | 0 |
| deferred | sham600 | quantile | 0.75 | 88.5 | 93.125 | -4.625 |
| deferred | sham600 | quantile | 0.5 | 206.75 | 219.875 | -13.125 |
| deferred | sham600 | quantile | 0.25 | 408.5 | 437.75 | -29.25 |
| deferred | sham600 | quantile | 0.1 | 684.125 | 745 | -60.875 |
| deferred | sham600 | quantile | 0.05 | 912.125 | 982.375 | -70.25 |
| deferred | sham600 | survival | 221 | 0.472813 | 0.496875 | -0.0240625 |
| deferred | sham600 | survival | 400 | 0.25625 | 0.28 | -0.02375 |
| deferred | sham600 | survival | 600 | 0.134063 | 0.152188 | -0.018125 |
| deferred | sham600 | survival | 800 | 0.07125 | 0.088125 | -0.016875 |
| deferred | sham600 | survival | 1000 | 0.0415625 | 0.051875 | -0.0103125 |
| deferred | sham600 | survival | 5000 | 0 | 0 | 0 |
| deferred | erand | quantile | 0.75 | 88.5 | 93.125 | -4.625 |
| deferred | erand | quantile | 0.5 | 206.75 | 219.875 | -13.125 |
| deferred | erand | quantile | 0.25 | 408.5 | 437.75 | -29.25 |
| deferred | erand | quantile | 0.1 | 684.375 | 745 | -60.625 |
| deferred | erand | quantile | 0.05 | 930.125 | 985.5 | -55.375 |
| deferred | erand | survival | 221 | 0.472813 | 0.496875 | -0.0240625 |
| deferred | erand | survival | 400 | 0.25625 | 0.28 | -0.02375 |
| deferred | erand | survival | 600 | 0.134063 | 0.152188 | -0.018125 |
| deferred | erand | survival | 800 | 0.0721875 | 0.088125 | -0.0159375 |
| deferred | erand | survival | 1000 | 0.0434375 | 0.0528125 | -0.009375 |
| deferred | erand | survival | 5000 | 0 | 0 | 0 |
| deferred | silent | quantile | 0.75 | 93.125 | 93.125 | 0 |
| deferred | silent | quantile | 0.5 | 221.125 | 221.125 | 0 |
| deferred | silent | quantile | 0.25 | 444.125 | 444.125 | 0 |
| deferred | silent | quantile | 0.1 | 771.75 | 771.75 | 0 |
| deferred | silent | quantile | 0.05 | 1014.12 | 1014.12 | 0 |
| deferred | silent | survival | 221 | 0.499375 | 0.499375 | 0 |
| deferred | silent | survival | 400 | 0.28625 | 0.28625 | 0 |
| deferred | silent | survival | 600 | 0.16 | 0.16 | 0 |
| deferred | silent | survival | 800 | 0.094375 | 0.094375 | 0 |
| deferred | silent | survival | 1000 | 0.055625 | 0.055625 | 0 |
| deferred | silent | survival | 5000 | 0 | 0 | 0 |

## Ограничения

- Standalone wear-erase/R model; это не live-core результат и не closure.
- Вывод ограничен проверенной моделью, сидами, парами и зафиксированными драйвером/анализатором artifacts.
- ΔT90 — разность KM quantiles, не поточечная разность жизней и не подмена горизонта.
- P6 описывает collapse при применении; selection по выживаемости не объявляется независимостью.
- Deferred используется только для подтверждения после фиксации primary analyzer/decision.
- Нет выхода на другие дозы, параметры, экологию или эволюцию.

## Воспроизведение

```bash
bash we_run.sh /path/to/exp_wear_erase /new/results-directory \
  --task-payload task.json --driver-source driver.rs
# Явный запуск (только с действительным lease):
bash we_run.sh /path/to/exp_wear_erase /new/results-directory \
  --task-payload task.json --driver-source driver.rs --execute
python we_run_leased.py --driver /path/to/exp_wear_erase --out /new/results-directory \
  --runner we_run.sh --task-payload task.json --driver-source driver.rs \
  --claim claim.json --db /path/to/lab/state/control.db \
  --cli /path/to/lab/cli/main.py --agent exper --execute
python we_analyze.py --primary-raw /new/results-directory/primary/raw.csv \
  --primary-manifest /new/results-directory/primary/raw-manifest.json \
  --deferred-raw /new/results-directory/deferred/raw.csv \
  --deferred-manifest /new/results-directory/deferred/raw-manifest.json \
  --task-payload task.json --out /new/results-directory/analysis
python we_make_finding.py --results-dir /new/results-directory \
  --lease-run /new/results-directory/lease-run.json --task-payload task.json \
  --out FINDING-EXP-2026-4106.md --submission-status not_submitted
```

Все SHA выше вычислены из сохранённых artifacts; никакие SHA/base не выдуманы генератором.

**Слону:** в данной wear-erase/R-модели раннее стирание износа (t=221) даёт контраст T90 относительно base
+25.8333 такта [14.4146, 45.1687] (направленный p=0.00049975); это не общий вывод о продлении жизни.
Поздний контраст (t=600) не подтверждён: P2 = −3 такта [−4.08333, 15.8396], Holm p=0.145927;
эквивалентность не установлена. Износ в этой модели связан с контрастом около −40.5 такта T90;
sham600 == base — различие связано со стиранием, а не с процедурой; silent-руки неотличимы.
Это опора линии «повреждение + цена границы» (ELEPHANT-MAP §3; L-037: пересечение бюджетов пусто — линия наша)
и мост к фазе наследования: μ(q) из k-out-of-m (lit-90) выводит плато k_eff·λ и Гомпертц-фазу вместо постулата (Q-021).
