# FINDING-EXP-2026-4107. Детерминированный B pilot: все предрегистрированные проверки выполнены

**Дата:** 2026-11-29. **Задача:** `EXP-2026-4107` v4, task SHA256 `571565015bbacebb71dbccca5f5c875cdcc6aac2cfcc0ff3199dee1cb2510357`.
**Base commit:** `1b92597666107d720ca21d4e05a6ca16c5a17e81`.
**Вердикт анализатора:** `passed`. **Submission status:** `not_submitted`.
**Попытка:** `EXP-2026-4107-a1`, lease `LEASE-ac25fe6369e0` epoch 1,
runner_status `0`, heartbeats 1 (fail: `None`).
**Драйвер SHA256:** `3e69483f54e0fb1d6d0240d8ad29f83fc541a1ac194089d36d9d07d73a659870`. **Исходник драйвера SHA256:** `e8b782ff3740c45c728bcdcaa8ab6630c81dbe09c1b426553b869532c198208c`.
**raw.csv SHA256:** `80f27cfeebbe461a166ce37def1b06023f8cab166ceb30eb74b9de0033febc55`. **steps.csv SHA256:** `9b63d798f8cb692217302a67b7d273350711871f07d852e19e51b5bd3f4298df`.
**Повтор run1/run2:** `True`.
**Анализатор:** `b-unit-analyze-2.0.0`, schema `analysis-b-unit/v2`.

## Интерпретация исхода

Все научные предсказания и все инструментальные контроли выполнены. Два запуска побайтово идентичны, поэтому заявлена только точная воспроизводимость механики k-out-of-m в этом детерминированном unit-test.

Следующий этап — отдельный стохастический B pilot; этот finding не является его результатом.

## Предрегистрированные научные предсказания

| Предсказание | Статус |
|---|---|
| `P1_a_control_equals_b1_trajectory` | выполнено |
| `P2_a_b2_cost_equals_b2_trajectory` | выполнено |
| `P2b_b2_equals_b1_recovery` | выполнено |
| `P2c_a_b3_cost_equals_ghost_trajectory` | выполнено |
| `P3_b3_freezes_at_ko2` | выполнено |
| `P4_rescue_resumes_and_orders` | выполнено |
| `P5_d_ladder_abs_monotone` | выполнено |

## Инструментальные контроли

| Контроль | Статус |
|---|---|
| `arm_seed_row_order_exact` | да |
| `artifact_hashes_valid` | да |
| `capacity_schedule_exact` | да |
| `cost_yoking_exact` | да |
| `csv_headers_exact` | да |
| `death_censoring_explicit` | да |
| `driver_exit_codes_valid` | да |
| `finite_metrics_valid` | да |
| `ghost_control_valid` | да |
| `hash_format_fnv64` | да |
| `input_validation_valid` | да |
| `ledger_closed` | да |
| `placebo_control_valid` | да |
| `registered_arms_alive` | да |
| `repair_formula_exact` | да |
| `repeat_byte_identical` | да |
| `rescue_stock_exact` | да |
| `resource_control_schedules_exact` | да |
| `row_counts_exact` | да |
| `schedule_exact` | да |
| `state_trajectory_hashes_exact` | да |
| `summary_recomputation_exact` | да |
| `task_manifest_valid` | да |

## Числа (aurd / aurd_abs / f_final)

| Рукав | aurd | aurd_abs | f_final |
|---|---|---|---|
| `A-control` | 0.069999955 | 0.034999977 | 0.99999922 |
| `B1-sham` | 0.069999955 | 0.034999977 | 0.99999922 |
| `B2-ko1` | 0.069999955 | 0.034999977 | 0.99999922 |
| `B3-ko2` | 0.093923924 | 0.046961962 | 0.96541119 |
| `rescue` | 0.07432333 | 0.037161665 | 0.99999536 |
| `A-B2-cost` | 0.069999955 | 0.034999977 | 0.99999922 |
| `A-B3-cost` | 0.069999955 | 0.034999977 | 0.99999922 |
| `A-rescue-cost` | 0.069999955 | 0.034999977 | 0.99999922 |
| `D-half` | 0.058333296 | 0.014583324 | 0.99999936 |
| `D-third` | 0.058333296 | 0.009722216 | 0.99999936 |
| `ghost` | 0.069999955 | 0.034999977 | 0.99999922 |
| `placebo-k1` | 0.069999955 | 0.034999977 | 0.99999922 |

Запас rescue над B2: `0.0043233756`; запас B3 над rescue: `0.019600594` (порог 1e-6).
Расписание: t*=5, t**=10, t***=15; m=3, k=2, R0=0.1, r0=0.05, D0=0.5, T=40.

## Причина вердикта (анализатор)

passed: all registered scientific predictions and controls hold; repeat is byte-identical

## Границы заявления

- Это детерминированный unit-test, а не статистический научный результат.
- Вероятностные отказы и replacement-поток здесь не тестируются.
- Fixed-capacity cost-yoked A-рукава отделяют Capacity от стоимости; ghost и placebo проверяют артефакты учёта и порога.
- Исход `passed` не заменяет отдельную предрегистрацию стохастического B pilot.

## Воспроизведение

1. Собрать проверенный `exp_b_unit` из закреплённого `base_commit` и сохранить SHA256 бинарника и `driver.rs`.
2. Выполнить `bash b_run.sh /path/to/exp_b_unit /new/results-directory task.json /path/to/exp_b_unit.rs`; runner обязан выполнить два побайтово идентичных запуска.
3. Выполнить `python b_analyze.py --raw /new/results-directory/raw.csv --steps /new/results-directory/steps.csv --manifest /new/results-directory/raw-manifest.json --out /new/results-directory/analysis`.
4. Проверить `summary.json`, `raw-manifest.json`, `run1/`, `run2/`, `environment.json` и `toolchain.json`, затем выполнить `python -m unittest discover -s tests -v`.

**Слону:** механика модульной надёжности (k-out-of-m, m=3, k=2) воспроизводит заданную
логику ТОЧНО: 7/7 предрегистрированных предсказаний (sham == A-control; knockout-1 не трогает
capacity; knockout-2 замораживает восстановление; rescue возобновляет его строго между B-2 и B-3;
лестница AURD_abs монотонна по D0), closed ledger <1e-12, детерминизм байт-в-байт. Это фундамент
фазы наследования: вывод μ(q) из lit-90 (плато k_eff·λ, Гомпертц-фаза) становится проверяемым
в стохастическом пилоте деления — шаг ELEPHANT-MAP §3 после EXP-2026-4106 (раннее стирание
+25,83 [14,41; 45,17] p=0,0005, позднее — нет, L-037: линия наша).
