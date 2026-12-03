# FINDING — EXP-2026-4111: синтез D-Q7, кросс-gb замыкание ε_res

**Статус:** COMPLETE — артефакт собран из замороженных источников, все проверки сборки зелёные.
**Задача:** EXP-2026-4111 v1, lease LEASE-53b6123a0e58, agent exper-2
**Машинный файл:** results/experiments/EXP-2026-4111/dq7_synthesis.json
**Сборщик:** results/experiments/EXP-2026-4111/build_synthesis.py
**Источники:** results/experiments/EXP-2026-4111/sources/* (снимки исходных артефактов)

## Что зафиксировано

Трёхсеточная Айтен-проверка остатка ε_res = c/c_eig − 1 на полной сетке gb ∈ {0.2, 0.4, 0.8}.
Сетки h: c1 = 6.25e-5, c2 = 3.125e-5, c3 = 1.5625e-5. c_R — трёхточечная экстраполяция
Айтена по (c1, c2, c3); при нулевом знаменателе c_R := c3 (правило заморожено в prereg).

| gb | c1 (6.25e-5) | c2 (3.125e-5) | c3 (1.5625e-5) | c_eig | c_R (Aitken) | O1 % | O2 dev % |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.2 | 2.534922940311424e-07 | 2.591377070170662e-07 | 2.6022585053953085e-07 | 2.596499299515834e-07 | 2.6048566759335566e-07 | 0.4199 | 0.3219 |
| 0.4 | 2.551031081629165e-07 | 2.550891353418601e-07 | 2.5714251695270667e-07 | 2.570560610586918e-07 | 2.5510301372350873e-07 | 0.8050 | 0.7598 |
| 0.8 | 2.546259354463941e-07 | 2.553339034043009e-07 | 2.540655681020768e-07 | 2.54241587395713e-07 | 2.548795496763223e-07 | 0.4967 | 0.2509 |

Пороги: O1 = |c3 − c2|/c2 ≤ 1.5%, O2 = |c_R − c_eig|/c_eig ≤ 1.0%. На всех трёх gb оба
критерия выполнены; closure_supported=true.

ε_res(c_R) = c_R/c_eig − 1: +0.3219% (gb=0.2), −0.7598% (gb=0.4), +0.2509% (gb=0.8) —
знакопеременный остаток |ε_res| ≤ 0.76% на всей сетке gb.

## Источники чисел (не пересказ письма)

| gb | c1 | c2 | c3 | c_eig | вердикты O1/O2 |
|---:|---|---|---|---|---|
| 0.2 | sources/dq7o_atlas_summary.json per_gb.0.2.c.6.25e-05 | sources/dq7o_h03125_result.json c | sources/dq7s_points.jsonl {gb:0.2,h:1.5625e-05} | sources/dq7p_recon_2166.json 0.2.c_eig | sources/dq7s_verdicts.json gb_results[gb=0.2] |
| 0.4 | sources/dq7o_atlas_summary.json per_gb.0.4.c.6.25e-05 | sources/dq7q_points.jsonl {gb:0.4,h:3.125e-05} | sources/dq7r_points.jsonl {gb:0.4,h:1.5625e-05} | sources/dq7p_recon_2166.json 0.4.c_eig | sources/dq7r_verdicts.json gb_results[gb=0.4] |
| 0.8 | sources/dq7o_atlas_summary.json per_gb.0.8.c.6.25e-05 | sources/dq7q_points.jsonl {gb:0.8,h:3.125e-05} | sources/dq7r_points.jsonl {gb:0.8,h:1.5625e-05} | sources/dq7p_recon_2166.json 0.8.c_eig | sources/dq7r_verdicts.json gb_results[gb=0.8] |

Замороженные якоря сверены с prereg: gb=0.2 — sources/dq7s_predictions.json
frozen_anchors.0.2; gb=0.4/0.8 — sources/dq7r_predictions.json frozen_anchors.0.4/0.8.
Драйверы точек c3: sources/dq7s_run_dq7s.py (gb=0.2) и sources/dq7r_run_dq7r_ck.py
(gb=0.4/0.8); обе схемы заявлены численно идентичными D-Q7q.

## Проверки сборки

python3 results/experiments/EXP-2026-4111/build_synthesis.py печатает
checks.anchors_match_predictions=true, checks.verdicts_recomputed_match=true,
checks.points_unique=true; summary: all_O1_pass=true, all_O2_pass=true,
closure_supported=true.

## Что это не доказывает

- Одна точка на gb. На каждом gb измерена ровно одна новая сетка c3; таблица
  закрывает трёхточечную Айтен-проверку, но не даёт независимой оценки за пределами
  gb ∈ {0.2, 0.4, 0.8}.
- c1 — самый слабый якорь. Для gb=0.2 значение c1(6.25e-5) взято из агрегата
  D-Q7o, где на этой сетке sponge-сходимость была не у всех прогонов (selection bias
  раскрыт в predictions_dq7s.json anchor_caveats); для gb=0.4/0.8 тот же источник,
  но без задокументированного отбора на этих колонках.
- c2 post-hoc происхождение раскрыто. c2(3.125e-5) при gb=0.2 получен
  post-hoc уточнением D-Q7o после заморозки вердиктов (h03125_result.json,
  posthoc: true); при gb=0.4/0.8 c2 — штатная точка D-Q7q.
- Не доказывает универсальность ε_res. Вывод ограничен тремя значениями gb,
  одним p=0.01, δ=0.001, umax=1.5 и стенками [log 0.4, log 6]; расширение сетки gb,
  p или стенок — вне этой задачи.
- c_eig — спектральная референс-точка, а не независимый эксперимент: она
  вычислена в D-Q7p из moment-условий и служит целью замыкания, а не проверяемой
  гипотезой.

## Ограничения среды

Прогонов в этой задаче нет: это синтез уже сданных результатов. Исходные прогоны
имели собственные ограничения (инциденты WSL/reaper для D-Q7s, post-hoc c2,
selection bias c1), они перенесены сюда как ограничения данных, а не как новые
дефекты.
