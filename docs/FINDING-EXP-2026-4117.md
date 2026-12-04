# FINDING — EXP-2026-4117 (DQ7V): пол решателя floor(Pe, N) для коллокации DQ7

**Статус:** COMPLETE — scientific_outcome=**inconclusive** (governed verdicts v3). Ответ на вопрос задачи: **пол растёт с Pe — на ~11–12 порядков там, где он вообще измерим**, но измерим он только в части сетки: при Pe≥50 и N=32 и при Pe=100 на всех N≤128 principal собственное значение дискретной задачи **комплексно** — floor как вещественная величина не существует, ячейки NOT-MEASURED (5 из 15 > порога 3 → inconclusive по exclusion_rules).
**Дизайн:** docs/designs/EXP-DQ7V-F1.json (experiment-spec/v2, spec_check PASS 16/16, sha f7cb10b2…)
**Prereg:** lab/workcells/experiments/results/DQ7V/predictions_dq7v.json v3 (sha256 7586980a14b410cd706876dbab7ea5c0a0a693d840cf767d184156bd693154c6, frozen_before_runs)
**Controls:** lab/workcells/experiments/results/DQ7V/controls.json v3
**Движок:** lab/workcells/experiments/results/DQ7V/dq7v.py v3 (sha256 151d9c2575b208788ac31ec795a24efc44f133c623d2df8d2e3c080c9b5d3146, ~1.4 CPU-с)
**Задача:** EXP-2026-4117 v2, lease LEASE-ca8455c24255 epoch 1, agent exper-2
**Кампания:** CAMP-DQ7-2026-12

## Вопрос (один)

Какова измеренная нижняя граница различимой ошибки (пол) чебышёвской
коллокации DQ7 как функция числа Пекле Pe и числа узлов N, и растёт ли пол с Pe?

**Ответ: ДА — но только в measured-области.** На evaluable N (64, 128):
floor(75)/floor(10) = 3.3e11 / 1.2e11 ≥ 100 — дискриминирующее предсказание
подтверждено с запасом ~9 порядков. N=32 not_evaluable (Pe75_N32 NM).
Пол **не N-не зависим** и, что важнее, **имеет границу существования**:
при Pe≥50 & N=32 и Pe=100 & N≤128 дискретный principal комплексен
(im_over_re 0.08–0.36) — коллокация не производит вещественного λ₁,
«пол» там не определён. Это и есть результат для P-101: контроль на
c_eig в NM-области не может опираться на этот решатель.

## Прибор

Уравнение собственных значений убитого BM с дрейфом
`D·φ'' + μ·φ' + λ·φ = 0`, φ=0 на [ln0.4, ln6]; D=var_eff(0.4)/2=5.2479e-5,
L=ln15. Ось Pe задаётся μ=2D·Pe/L при фиксированном D. Точный референс
λ₁=(D/L²)(π²+Pe²) (Medium.bm_principality/bm_spectrum, supported).

**Principal candidate = наименьшее Re(λ)>0 среди ВСЕХ собственных значений;
measured только при |Im/Re|≤1e-8, иначе NOT-MEASURED** — семантика
exclusion_rules замороженного дизайна.

## Три версии движка — полная история disclosed

1. **v1** (defect): выбор λ_num = min real-part включая комплексные пары →
   5 ячеек Pe≥50 давали фиктивно огромный floor. Прогон disclosed,
   артефакты сохранены.
2. **v2** (defect, найден independent review round 1): фильтр |Im|≤1e-8
   ДО выбора + hardcode im_over_re=0 → exclusion_rules дизайна стали
   недостижимы; «floor» Pe=100,N=128=6.77 был **ошибкой идентификации
   моды** (наименьшее вещественное собственное значение вместо
   principal-кандидата). Прогон disclosed
   (`dq7v_points_v2_disclosed.jsonl`), governed заменён на v3.
3. **v3** (текущая): консервативное правило ревьюера — complex principal
   → NOT-MEASURED. Prereg v3 заморожен до governed-прогона; smoke v3
   disclosed в prereg.

## Таблица floor(Pe, N) — главный результат (verdicts_dq7v.json)

| Pe \ N | 32 | 64 | 128 |
|--------|----|----|-----|
| 10  | 4.8e-14 ✓ | 8.8e-13 ✓ | 2.4e-12 ✓ |
| 25  | 2.6e-08 ✓ | 5.4e-08 ✓ | 9.8e-09 ✓ |
| 50  | **NM** (im/re 0.18) | 9.9e-02 ✓ | 9.0e-02 ✓ |
| 75  | **NM** (im/re 0.28) | 2.9e-01 ✓ | 3.0e-01 ✓ |
| 100 | **NM** (0.36) | **NM** (0.10) | **NM** (0.08) |

✓ = measured (floor_rel); NM = principal комплексен → floor не определён.
Полные lambda_re/lambda_im/cond_M — в verdicts_dq7v.json floor_table.

## N-зависимость и alpha (только measured)

- floor(128)/floor(32): Pe10 ≈ 51 (вне полосы [0.3,3]), Pe25 ≈ 0.37 (в
  полосе); Pe50/75/100 — not_evaluable (N=32 NM).
- O1 floor(75)/floor(10): N=64 → 3.28e11 PASS, N=128 → 1.25e11 PASS,
  N=32 not_evaluable.
- alpha (log-log, measured-ячейки): N=32 n=2 → not estimable;
  N=64/128 n=4 → fit + OLS/bootstrap(1000,seed7) CI в verdicts.

## Контроли (все PASS)

- **fires**: manufactured err на 15 ячейках — measured: ≤max(100·floor,1e-12);
  NM: 0<err≤1e-12 ✓
- **silent**: (Pe=50,N=64) воспроизведён bitwise ✓
- **sham**: Dirichlet/Neumann manufactured err при N=64 — factor 13.7–42.7 >2 ✓
- **specific**: N=8 при Pe=10 — NM (complex principal, im/re≈0.32, само по
  себе находка: даже Pe=10 требует N≥16); измеримый leg err(16)/err(32)=
  2.4e6 ≥4 PASS; N=8-leg репортится not_evaluable ✓
- **governance**: cardinality/engine/sha256-manifest — PASS;
  prereg-consistency — PASS (все measured в factor-3, все NM воспроизведены)

## Вывод для P-101 (правило допуска)

Допуск k·floor(Pe,N) применим **только в measured-области** таблицы:

- Pe≤25, N≤128: floor ≤ 5.4e-8 — допуски серии (0.5–1%) имеют запас ≥7
  порядков.
- Pe=50–75, N=64–128: floor ~0.09–0.30 — контроль с допуском <10%
  неразличим; нужно N≫128 или допуск ~единицы.
- Pe≥50, N=32 и Pe=100, N≤128: **пол не существует** (complex principal)
  — c_eig-контроль на этом решателе в этой области не определён;
  рекомендация: другой решатель/постановка или N≫128 с перемеркой.
- k=100 над floor_rel для measured-ячеек (запас на воспроизводимость).

## Limitations

- Pe-ось при фиксированном D (gb=0.4); обобщение на другие gb не заявляется.
- «floor» определён только для measured-ячеек; NM-ячейки — это не «пол
  большой», а отсутствие вещественного principal — терминология разделена.
- Manufactured BVP и eigen-ветви — разные объекты ошибки.
- Smoke-test при разработке disclosed в prereg v3 (floor-предсказания
  откалиброваны на нём, factor 3); все три версии движка и прогонов
  disclosed, governed — v3.
- Independent review: round 1 CHANGES_REQUESTED (артефакт-provenance,
  NM-semantics, manifest-checks) — все пункты закрыты в v3; round 2 —
  см. review.json.
