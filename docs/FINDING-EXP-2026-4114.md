# FINDING — EXP-2026-4114 (DQ7L-PIPE): ε_res-замыкание на масштабированной стенке (L/2, L, 2L)

**Статус:** RUNS COMPLETE — scientific_outcome=**void / INCOMPLETE** (governed verdicts_dq7L_pipe). Одна точка серии утеряна по технической причине (N-зависимый FFT-артефакт), решение о замещении — за main.
**Дизайн:** docs/designs/EXP-DQ7L-F1.json (experiment-spec/v2, spec_check PASS 15/15, sha256 4dc94fea23e269b0…)
**Prereg:** lab/workcells/experiments/results/DQ7L/pipe/predictions_dq7L_pipe.json (sha256 b73386905226aa88…, frozen_before_runs)
**Controls:** lab/workcells/experiments/results/DQ7L/pipe/controls.json (sha256 afe87c8bb5612d09…)
**Движок:** lab/workcells/experiments/results/DQ7L/pipe/run_dq7L_pipe_ck.py (sha256 b0e336910c3deec1…, engine=run_dq7L_pipe_ck1, checkpoint/resume)
**Вердикты:** lab/workcells/experiments/results/DQ7L/pipe/verdicts_dq7L_pipe.py (sha256 eb22ac0eadd2d309…) → verdicts_dq7L_pipe.json (sha256 5503778d2ae723db…)
**Review:** lab/workcells/experiments/results/DQ7L/pipe/review.json + review_r2.json (sha256 d62284c478e977fb…, independent approved)
**Задача:** EXP-2026-4114, attempt a3, lease LEASE-7e556840b237 epoch 3 (expired → manual_review, версия будет поднята main)
**Кампания:** CAMP-DQ7-2026-12

## Вопрос (один)

Сохраняется ли ε_res-замыкание D-Q7 при масштабировании полуширины стенок
c*±B вокруг фиксированного центра — то есть является ли стенной член
c_wall = p²Dπ²/L² селективным механизмом, а не подгонкой?

## Управляемые точки (gb=0.4, engine=run_dq7L_pipe_ck1)

| lscale | h | c (governed) | iters | статус |
|--------|---|--------------|-------|--------|
| 0.5 (L/2) | 6.25e-5 | 2.758539033994526e-07 | 32k | COMPLETE |
| 0.5 | 3.125e-5 | 2.758482007679691e-07 | 32k | COMPLETE |
| 0.5 | 1.5625e-5 | 2.7790059171942176e-07 | 32k | COMPLETE |
| 1.0 (L, silent) | 1.5625e-5 | 2.5714251692898334e-07 | 94k | COMPLETE |
| 2.0 (2L) | 3.125e-5 | 2.4872424887308363e-07 | 148k | COMPLETE |
| 2.0 | 1.5625e-5 | 2.520209691455563e-07 | 236k | COMPLETE |
| 2.0 | 6.25e-5 | — | 126k ×2 | **mass vanished** |

## Вердикты (verdicts_dq7L_pipe.json, n_rows=8)

- **L/2 серия: COMPLETE, все проверки пройдены** — O1_closure ok (c_R vs c_eig
  dev 0.859%), O2 predictions ok (3/3 точек в полосе ±~0.4%), O3 shift
  consistency ok (frac_shift_cR 8.13% vs frac_shift_ceig 8.24%, |Δ|=0.11%),
  O5 sham wall-specificity ok (dev vs c_bulk 10.3%).
- **silent (lscale=1.0): PASS** — repro dev 9.23e-11 ≤ 1e-9.
- **2L серия: INCOMPLETE** — missing_h=[6.25e-5]; h=3.125e-5 и h=1.5625e-5
  измерены, но без третьей точки вердикты по 2L не выносятся.
- **O4_fires_design: true** — замороженный design-fires контроль.

**verdict=INCOMPLETE, scientific_outcome=void** — по exclusion_rules:
нельзя выносить научный вердикт по серии с потерянной точкой.

## Технический инцидент: mass-vanish на 2L h=6.25e-5 (полный разбор)

Обе governed-попытки (N=262144) умерли на it=126000 с all-negative state
(min=-4.31e-6, sum=-0.037) — инверсия знака fp-шума в бинах с нулевой
истинной плотностью у стенок → s≤0 → «mass vanished». Дискриминирующий
контроль run_dq7L_diag_pad2 (та же физика, N=524288 — двойной паддинг)
прошёл it=126000 чисто и завершился: **c=2.4806153720254287e-07**.
Вывод: отказ — N/округление-зависимый артефакт FFT-свёртки, не физика.
Живой соседний ран h=1.5625e-5 (N=1048576) показал eps-уровневый
отрицательный шум (min ~-1e-22), не переросший в отказ. Подстановка
diag-значения в governed-серию — post-hoc, требует решения main
(MSG-EXPER2-DQ7L-POSITIVITY/CROSSED/FINAL).

## Предварительная научная картина (до решения по 2L)

- c(L/2) ≈ 2.76e-7 — выше c(L)=2.571e-7 и c(2L,h=3.125e-5)=2.487e-7,
  c(2L,h=1.562e-5)=2.520e-7: стеновой член масштабируется, и измеренный
  c движется в сторону c_eig(L)≈2.782e-7 при уменьшении L и от него при
  увеличении — согласуется с моделью c_wall∝1/L².
- O3 shift-consistency на L/2 прошёл: относительный сдвиг c_R при
  масштабировании стенки совпадает с относительным сдвигом c_eig
  с точностью 0.11% — прямое свидетельство селективности стенного члена.

## Limitations

1. 2L-серия без h=6.25e-5 — вердикт INCOMPLETE, не passed/failed.
2. diag-значение (N=524288) — не governed-артефакт; подстановка только
   по решению main с полным disclosure.
3. Все точки tol-stop'нулись раньше горизонта 10τ (P-102) — признано
   в MSG-EXPER2-HORIZON-TABLE, решение main ожидается.
4. Отрицательный fp-шум в состоянии — известный дефект движка,
   задокументирован; на завершённых точках не влияет (sum>0,
   kept=1.0).
