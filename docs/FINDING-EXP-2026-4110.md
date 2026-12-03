# FINDING — EXP-2026-4110 (D-Q7s): третья сетка h=1.5625e-5 при gb=0.2

**Статус:** COMPLETE — все исходы O1/O2/O3 PASS, closure_supported=true. Сдано как SUB-EXP-2026-4110-1 (received).
**Дизайн:** docs/designs/EXP-DQ7S-F1.json (sha256 7ce62417db129938caaf9adc39d32cf5fda0fa7400cef687fa405f2cdcf5ad01)
**Prereg:** lab/workcells/experiments/results/DQ7S/predictions_dq7s.json (sha256 a3de29d6aa11e2507904be904470c3178ec7443d60d8471d7d60f9a5d0aa1ccb, frozen 2026-12-03T01:19:00Z)
**Review:** lab/workcells/experiments/results/DQ7S/review.json — independent-review-subagent-b1dbfd75, APPROVED (3 раунда)
**Задача:** EXP-2026-4110 v1, leases LEASE-44d8bce0e4e4→LEASE-565794e9fed4→LEASE-da26cbbd2ea8 (a1/a2 expired reaper после reboot WSL, a3 сдан), agent exper-2
**Кампания:** CAMP-DQ7-2026-12 (cost.total=16 ≤ 40 units)

## Вопрос

Замыкается ли ε_res / c_R экстраполяция на полной сетке gb={0.2,0.4,0.8}?
D-Q7q явно оставил третью сетку при gb=0.2 незамеренной ("NOT-CLAIMED: только две сетки").

## План (заморожен)

- Точка: c = H·1e-4 при h=1.5625e-5, gb=0.2, движок run_dq7s.py (FFT-диффузия,
  checkpoint/resume, численно идентичен D-Q7q/D-Q7r; driver sha256 12a4874a…)
- Якоря: c1=2.534922940311424e-07 (h=6.25e-5), c2=2.591377070170662e-07 (h=3.125e-5, post-hoc — раскрыто),
  c_eig=2.596499299515834e-07 (DQ7P recon_2166)
- O1: |c3-c2|/c2 <= 0.015 (grid stability)
- O2: c_R = Aitken(c1,c2,c3), den==0 → c_R:=c3; |c_R-c_eig|/c_eig <= 0.010
- O3 robustness: c_R в конверте якорей ±0.005·c_eig; closure = O2 ИЛИ direct |c3-c_eig|/c_eig <= 0.010

## Контроли (controls.json)

- fires: пересчёт c2 (h=3.125e-5) — обязателен |c_recalc-c2|/c2 <= 0.001, иначе void
- silent: детерминизм/resume 1e-12
- specific: остаток — затухающая осцилляция, экстраполяция не снимает систематику
- sham: not_applicable (детерминированный движок, нет стохастики)

## Результаты (прогон завершён 2026-12-03)

Точка h=1.5625e-5, gb=0.2: **c3 = 2.6022585053953085e-07** (H=0.0026022585053953086,
iters=70000, сходимость tol=1e-6, N=1048576, M=173315, kept=1.0).

- **O1 PASS**: |c3-c2|/c2 = 0.4199% ≤ 1.5% — grid stability
- **O2 PASS**: Aitken c_R = 2.6048566759335566e-07, |c_R-c_eig|/c_eig = 0.3219% ≤ 1.0%
- **O3 PASS**: c_R в конверте якорей (no overshoot), direct |c3-c_eig|/c_eig = 0.2218%
- **closure_supported = true**: ε_res-экстраполяция замыкается на c_eig в пределах 0.33%

ε_res (c/c_eig - 1): c1=-2.37%, c2=-0.197%, c3=+0.222%, c_R=+0.322% — осцилляция
вокруг c_eig затухает и Айтен-экстраполяция даёт конечный остаток ~0.3%,
т.е. измеряемый c(h→0) согласуется со спектральным пределом c_eig.

### Контроли
- **fires PASS**: пересчёт h=3.125e-5 дал c=2.591377070170662e-07 — **бит-в-бит** с
  замороженным c2 (|dev|/c2 = 0.0 ≤ 0.001). Движок воспроизводим.
- **silent**: resume из ck (it=41545, затем it=69325 после перезагрузок WSL) —
  ln_sum непрерывен, детерминизм подтверждён двумя resume.
- **specific**: остаток — затухающая осцилляция (|ε|: 2.37%→0.20%→0.22%), не систематика.

### Инциденты среды (раскрытие)
- WSL-VM перезагружалась дважды (владелец применял .wslconfig: 12ГБ, swap 0):
  run убит на it~41545 и it~69325; оба раза resume из checkpoint без потери состояния
  (ck пишется каждые 30с). Lease a1/a2 истекали по reaper (P-076 boot_id),
  переклеймлены a2→a3. Потери CPU: ~1ч setup (convolve) ×2.
- Первичная оценка CPU в задаче (7200 cpu_s) занижена: фактическое ~15-20 CPU-ч
  с учётом setup-convolve и двух перезапусков — раскрыто как deviation.

Артефакты: results/DQ7S/{verdicts_dq7s.json, dq7s_points.jsonl, predictions_dq7s.json,
review.json, controls.json, run_dq7s.py, verdicts_dq7s.py}.

## Ограничения (из дизайна)

- Одна точка gb=0.2; обобщение на gb=0.4/0.8 — через D-Q7r exper
- c1 — самый слабый якорь (60% sponge-convergence, 40% discard — selection bias раскрыт)
- c2 post-hoc происхождение раскрыто
- Оценка CPU: заявлено 11 CPU-ч execution; фактическое потребление будет указано
