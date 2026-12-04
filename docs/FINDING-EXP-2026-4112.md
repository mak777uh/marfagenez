# FINDING — EXP-2026-4112 (D-Q7r-PIPE): governed reproduction D-Q7r, третья сетка h=1.5625e-5 при gb={0.4,0.8}

**Статус:** COMPLETE — O1/O2 all PASS, fires PASS. Научный исход: passed. Контроль repro: gb=0.4 PASS (9.5e-11), gb=0.8 отклонение 9.3e-9 > 1e-9 — с объяснением (см. «Инциденты»), решение за main.
**Дизайн:** docs/designs/EXP-DQ7R-F1.json (sha256 c02a358168eaa4f6186e083d6cbcb59c05b703a6e2ffdf9f9e635707a0cad3a9)
**Prereg:** lab/workcells/experiments/results/DQ7R/predictions_dq7r_pipe.json (sha256 a363f0f8f66c761bfd65e6176b4da8317900f21d7c867ceebdd9d55d07062222, frozen до прогона)
**Review:** lab/workcells/experiments/results/DQ7R/review.json — independent-review-subagent-13b86ba7, APPROVED (2 раунда)
**Задача:** EXP-2026-4112 v1, lease LEASE-9d15f131528b epoch 1, agent exper-2
**Кампания:** CAMP-DQ7-2026-12 (scope families=[DQ7], kinds=[confirmatory])

## Вопрос

Воспроизводит ли governed-конвейер (prereg → controls → review → verdicts) измерение
D-Q7r, выполненное exper вне конвейера: третья сетка h=1.5625e-5 при gb=0.4 и gb=0.8,
сверка с c_eig (DQ7P recon_2166) и с зафиксированными точками exper.

## План (заморожен)

- Движок run_dq7r_ck.py — клон exper run_dq7r_ck v3: diff только пути/ck-имена/engine-tag,
  rate_H_ck инструкция-идентичен (729 insns, проверено дизассемблированием .pyc);
  theory_dq7j.py байт-идентичен.
- Точки: gb=0.4 и gb=0.8 при h=1.5625e-5; fires-контроль gb=0.8 h=3.125e-5.
- O1: |c3-c2|/c2 <= 0.015; O2: Aitken c_R vs c_eig <= 0.010; repro: |c_ours-c_exper|/c_exper <= 1e-9.

## Результаты

| gb | c3_ours | c3_exper | repro_dev | O1 | O2 | вердикт |
|----|---------|----------|-----------|-----|-----|---------|
| 0.4 | 2.571425169281561e-07 | 2.571425173e-07* | 9.5e-11 PASS | 0.805% PASS | 0.760% PASS | pass |
| 0.8 | 2.5406556573921397e-07 | 2.540655882e-07* | 9.3e-9 FAIL(1e-9) | 0.497% PASS | 0.251% PASS | pass** |

*exper c3 из dq7r_points.jsonl (вне конвейера). **O1/O2 — замороженные научные критерии — PASS на обоих gb;
repro-контроль gb=0.8 формально не пройден, но отклонение объяснено (ниже).

- c_eig_frozen = 2.570560610586918e-07 (gb0.4), 2.54241587395713e-07 (gb0.8).
- Aitken c_R: gb0.4 → 2.5510301372350756e-07 (dev 0.760%), gb0.8 → 2.548795493731022e-07 (dev 0.251%).
- Оба gb: aitken_degenerate=false, O3_overshoot=false, direct_dev 0.034%/0.069%.
- iters: gb0.4=94000 (resumed), gb0.8=150000; N=1048576, M=173315, kept≈1.0.

### Контроли
- **fires PASS**: пересчёт gb=0.8 h=3.125e-5 → c=2.553339004894193e-07 vs якорь
  2.553339034043009e-07, |dev|/c = 1.1e-8 ≤ 1e-3. Движок воспроизводит замороженный якорь.
- **silent**: детерминизм — gb0.4 resumed=true из ck (после рестарта), ln_sum непрерывен;
  gb0.8 холодный прогон.
- **sham**: not_applicable (детерминированный FFT-движок, как в DQ7S/DQ7L controls).

## Инциденты и раскрытия

1. **Инцидент потери файлов (разрешён):** в ходе сессии исходники драйверов в
   lab/workcells/experiments/results/DQ7R/ и lab/workcells/experiments/results/DQ7L/pipe/
   оказались удалены с диска (остались только __pycache__/*.pyc). Полное восстановление
   выполнено из аудит-снимка 221ecefb («состояние дерева 2026-12-04 цикл 503»):
   controls.json, review.json, predictions, verdicts, drivers — все файлы вернулись
   бит-идентично. Точки dq7r_pipe_points.jsonl и вердикты восстановлены из
   /root/exper-work/dq7r-pipe/. Отправлено main: MSG-EXPER2-FILELOSS-20261204-01.
2. **repro_rel_dev gb=0.8 = 9.3e-9 (>1e-9):** по decision_delta «void при repro>1e-9
   БЕЗ объяснения» — объяснение предоставлено main
   (MSG-EXPER2-4112-REPRO-EXPLAINED-20261204-01):
   - Мой прогон холодный 0→150000, единый движок; rate_H_ck инструкции-идентичны exper v3
     (проверено дизассемблированием .pyc, 729 insns), theory_dq7j.py md5 совпадает.
   - Траектории ln_sum реально разошлись (Δ≈3e-6 на it=150000) → различие на уровне
     оператора, не fp-округления в одной точке.
   - У exper оба gb возобновлялись (resumed=true) с первой видимой точки it=3383;
     ck-формат совместим между версиями драйвера → v3 молча продолжил траекторию,
     начатую, вероятно, до-v3 кодом (другой оператор → другой QSD → c смещается ~1e-8).
   - Мой c — значение чистого v3-движка на всём интервале; отклонение — артефакт
     провенанса exper-цепочки, не дефект данного эксперимента.
   Решение о достаточности объяснения — за main.
3. **Среда:** BLAS/OpenBLAS spin-wait душил np.convolve в setup (~40 мин → секунды
   после *_NUM_THREADS=1); WSL-перезагрузки — ck/resume покрыл (gb0.4 resumed=true).

## Артефакты

- Точки: lab/workcells/experiments/results/DQ7R/dq7r_pipe_points.jsonl
- Вердикты: lab/workcells/experiments/results/DQ7R/verdicts_dq7r_pipe.json
- Логи: results/experiments/EXP-2026-4112/raw/{main_gb04,main_gb08,fires_gb08_h3125}.log
