# prior-work-search EXP-2026-4117 (DQ7V)

## Поставлено задачей
- EXP-2026-4117 v2: измеренная таблица floor(Pe,N) для коллокации DQ7; prior_results: EXP-2026-4115 (DQ7X failed), P-101, FINDING-EXP-2026-4115.

## Найдено и использовано
- lab/workcells/experiments/results/DQ7X/cheb_dq7x.py — Chebyshev-Lobatto коллокация того же уравнения (D*phi''+mu*phi'+lam*phi=0, Дирихле [ln0.4,ln6]); переиспользована cheb()-геометрия, добавлены manufactured BVP и Neumann-ветвь.
- Дефект: унаследованная cheb() имеет dX=X-X.T (знак D1 обратный); в dq7v.py исправлено на X.T-X до freeze. На eigen-результаты знак mu не влияет (спектр симметричен), manufactured-ветвь требовала исправления — disclosed в limitations.
- docs/designs/EXP-DQ7X-F1.json — шаблон структуры experiment-spec/v2.
- recon_2166.json (DQ7P): var_eff(0.4)=0.00010495770464165333 -> D=5.247885232082666e-05.
- lambda_1 exact = (D/L^2)(pi^2+Pe^2) — Medium.bm_principality/bm_spectrum (supported).

## Не найдено
- Готового измерения floor(Pe,N) в репо нет — это и есть предмет задачи.
