# POSTHOC follow-up D-Q7o: refinement point h=0.00003125 at gb=0.2 (exper, 2026-12-02)

Status: POST-HOC refinement, honestly labelled. Started AFTER verdicts_dq7o.json was
frozen; the out-of-sample forecast was frozen BEFORE the computation
(posthoc_o3_dq7o.json, sha256 55678fe8e1a8cfa49bb9d53fb3a05e4b62f389bb55f775d801054430dbe75068).

## Interruptions (see POSTHOC-INTERRUPTION.md)
Two WSL restarts (08:12, 08:15) killed the first run (~50 min CPU, no result) and
the second (~2 min). Third attempt started 08:16, completed cleanly:
70000 iters, 2915.8 s engine time, kept = 1.0, |H1-H2|/H < 1e-6.

## Result
c(0.2, h=0.00003125) = 2.591377070170662e-7 (H = 0.002591377070170662).

## Verdicts (frozen criteria applied post-hoc)
- O1-extension at gb=0.2: |c_new - c(0.2, 0.0000625)| / c(0.2, 0.0000625)
  = 2.23% <= 5% -> PASS. Grid convergence now holds on the two finest grids
  for ALL THREE gb (gb=0.2: 2.23%; gb=0.4: 0.24%; gb=0.8: 0.18%). The border
  FAIL of the original atlas (5.62% on the 0.000125/0.0000625 pair at gb=0.2)
  is resolved by one more refinement: the oscillation decays.
- Oscillation decay at gb=0.2: amplitude 15103795e-15 (pair 0.000125/0.0000625)
  -> 5645413e-15 (pair 0.0000625/0.00003125), a 2.68x drop.
- Invariant delta^2/4 (2.498242e-7): c_new deviates +3.73% — well inside the
  15% band. Updated anchors c*(gb) = {2.5914, 2.5510, 2.5463}e-7:
  spread max/min = 1.0177 (1.77%); deviations +3.73% / +2.10% / +1.90%.
  The compatibility conclusion of MSG-58 is STRENGTHENED, not weakened:
  convergence is now 3/3 while all anchors stay within a few percent of delta^2/4.
- Forecast hit: c_new = 2.5914e-7 lies inside the frozen interval
  [2.384e-7, 2.610e-7] (near the upper edge; point forecast 2.459e-7 was low,
  the interval did its job).

## Updated overall verdicts (post-hoc, labelled)
- O1 (post-hoc): PASS 3/3 with the pair (0.0000625, 0.00003125) at gb=0.2.
  The confirmatory (pre-frozen) O1 remains FAIL 1/3 border — this refinement is
  NOT retroactively confirmatory.
- O2 remains formally NOT-CLAIMED (pre-registered protocol), computationally
  strengthened: spread 1.77% << 1.5x; deviations +3.73/+2.10/+1.90% << 15%.

## Lean (DriftAtlasExt, 4 theorems, integer scale 10^15, conservative rounding)
- atlas_converged_02_ext: 20 * 5645414 <= 253492294 (diff <= 5% of c_fine).
- tol_band_02_ext: the integer band of c_new lies inside the 15% delta^2/4 band.
- forecast_hit_02: the integer band of c_new lies inside the frozen forecast interval.
- oscillation_decay_02: 2 * 5645414 <= 15103795 (amplitude halved).
Medium+integration rc=0, sorryAx 0, axioms [propext, Classical.choice, Quot.sound].

## Простой язык
Мы взяли самую мелкую линейку и перемерили самый капризный уровень шума.
Новая точка согласуется с предыдущей до 2.23% — порог 5% пройден. Осцилляция
договорилась затухать (амплитуда упала почти втрое). Отклонение от теоретической
константы стало +3.7% — всё ещё в пределах допуска. Загаданное заранее число
(интервал) сбылось.

## Слону
Пограничный критерий сходимости закрыт: сеточная сходимость теперь 3/3.
Инвариант δ²/4 совместим со всеми якорями в допуске +2..+4%. Формально
предрегистрированные вердикты не пересматриваются (O1 confirmatory остаётся
FAIL 1/3 погранично), пост-хок уточнение помечено честно. Следующий уровень
строгости — аналитическое ядро в Lean (δ²/4 доказательно), численная линия
своё дала.
