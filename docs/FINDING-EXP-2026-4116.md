# FINDING — EXP-2026-4116 (DQ7U): порядок Ричардсона для c_eig и предел на мелкой сетке

**Статус:** COMPLETE — scientific_outcome=**failed** (governed verdicts_dq7U).
**Дизайн:** docs/designs/EXP-DQ7U-F1.json (experiment-spec/v2, spec_check PASS 16/16, sha256 11bd59652dabfca1…)
**Prereg:** lab/workcells/experiments/results/DQ7U/predictions_dq7U.json (sha256 7badd0338f435973…, frozen 2026-12-04T01:15Z до появления cC)
**Controls:** lab/workcells/experiments/results/DQ7U/controls.json (sha256 9c497de489bf0083…)
**Вердикты:** lab/workcells/experiments/results/DQ7U/verdicts_dq7U.py (sha256 76eb4ee3f83c8fdc…) → verdicts_dq7U.json (sha256 ab425c21ef58f58f…)
**Review:** lab/workcells/experiments/results/DQ7U/review.json (sha256 4c360ee91ff410b9…, independent approved)
**Задача:** EXP-2026-4116 v1, attempt a2, lease LEASE-86a496fe328c epoch 2, agent exper-2
**Кампания:** CAMP-DQ7-2026-12

## Вопрос (один)

Второй ли порядок у сырой оценки c_eig по сеткам h=3.125e-5, 1.5625e-5, 7.8125e-6
при gb=0.4, и совпадает ли предел c_eig* с оценкой на самой мелкой сетке?

**Ответ: НЕТ — ряд c(h) немонотонен, модель O(h²) неприменима.** Замеренный
c на h=7.8125e-6 (2.567302557536947e-07, governed EXP-2026-4113,
engine=run_dq7T_ck1) лежит НИЖЕ предыдущей точки h=1.5625e-5
(2.5714251695270667e-07), тогда как h=3.125e-5 даёт 2.550891353418601e-07.
Отношение (cA−cB)/(cB−cC) отрицательно — уравнение Ричардсона не имеет
решения p>0. Это второе независимое подтверждение картины DQ7T: ε_res-
осцилляция имеет минимум между h=1.56e-5 и h=7.8e-6, и ни Aitken-, ни
Richardson-замыкание на четырёх точках не сходится.

## Входные точки (все governed/принятые)

| точка | h | c | источник |
|-------|---|---|----------|
| cA | 3.125e-5 | 2.550891353418601e-07 | EXP-2026-4111 dq7q_points (accepted) |
| cB | 1.5625e-5 | 2.5714251695270667e-07 | EXP-2026-4111/4112 dq7r (accepted, repro dev 9.5e-11) |
| cC | 7.8125e-6 | 2.567302557536947e-07 | EXP-2026-4113 dq7T_points (governed, SUB-…-1) |

c_eig_analytic (справочно, не эксперимент): 2.5705606105869177e-07;
c_wall: 7.0626982601486515e-09.

## Вердикты (verdicts_dq7U.json, все sha ok, cC_candidates=1, engine ok)

- **O6_plausibility PASS** — cC ∈ [0.5,1.5]·cB.
- **O1_primary FAIL** — solve_p3 не имеет решения: c(h) немонотонна
  (cA < cC < cB), p_T/p_a/p_b все null → модель c = c* + A·h^p с p>0
  не описывает данные. c_eig_star не определён.
- **O2_fires FAIL** — |cC − c4_pred| = 9.256e-10 > c4_unc_abs = 1.187e-10:
  замороженный прогрессия-прогноз (c4_pred=2.576558623554183e-07,
  полоса ±0.046%) промахнулся на ~0.36% — контроль сработал, как и
  задумано (fires = детектор несрабатывания прогноза).
- **O3_sham / O5_specific MISSING** — downstream от c_eig_star=null;
  по замороженному outcome mapping не достигаются, outcome уже failed.
- **O4_silent PASS** — dev 9.547e-11 ≤ 1e-9 (cross-experiment якорь).

**outcome = failed** по замороженному правилу: O1 FAIL → failed.

## Интерпретация и следствия

1. Спектральное ядро d²/4 НЕ даёт равномерного O(h²)-убывания ряда c(h)
   на всей сетке: на gb=0.4 ряд немонотонен (минимум c достигается не на
   пределе h→0 в измеренном окне). Прогноз «предел совпадает с мелкой
   сеткой с точностью 0.1%» не проверяем — предел не существует в рамках
   модели.
2. Совместно с EXP-2026-4113 (outcome=failed, Aitken c_R не робастен):
   ε_res-замыкание D-Q7 на 4-й сетке НЕ подтверждается ни одним из двух
   замороженных экстраполяторов. Это аргумент за то, что затухающая
   осцилляция имеет ещё минимум один узел ниже h=3.125e-5.
3. Для P-101/допусков: полагаться на k·floor(Pe,N) или Aitken/Richardson-
   поправки к c_eig в этой области h нельзя — оба экстраолятора
   фальсифицированы на governed-данных.

## Limitations

1. cC заимствован из EXP-2026-4113 (ещё не accepted на момент сдачи) —
   provenance и engine заморожены в prereg; если 4113 получит needs_work,
   cC придётся пересчитать.
2. Три точки — минимум для p; немонотонность делает вопрос moot, но
   нельзя исключить немонотонность, вызванную одной плохой точкой (cC
   прошёл plausibility-гейт и silent-контроль движка).
3. O3/O5 остались MISSING по построению (зависят от c_eig_star) —
   это предусмотрено exclusion_rules, не скрытый пропуск.
4. Вычислительной стоимости у задачи не было: все три точки — governed
   артефакты ранее принятых/поданных экспериментов; verdicts — чистый
   анализ за секунды.
