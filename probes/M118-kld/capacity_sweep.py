#!/usr/bin/env python3
"""M-118-P2 — пробник: существует ли вообще живой диссипативный режим, или координата
энергии в `Life` не имеет возвращающей силы.

ПРЕДСКАЗАНИЕ ЗАПИСАНО ДО ПРОГОНА (правило проекта: поправка после счёта — подгонка).

  Q1 (есть ли внутреннее равновесие). В движке доход не зависит от энергии, а сток —
  константа `maintenance`, поэтому баланс линеен по `E` и возвращающей силы в нём нет.
  Предсказание: при ЛЮБОМ потолке энергия — аккумулятор без равновесия. Точнее: наклон
  энергии во второй половине траектории НЕ затухает к нулю, а равен чистому балансу;
  внутреннего устойчивого `E* < cap` не существует. Тогда ответ на P2 из probes/M118-kld
  («есть ли сток, когда потолок не мешает») — «мерить нечего, пока в модели нет
  отрицательной обратной связи по энергии», а не «нужен ещё один прогон».

  Q2 (время смерти — арифметика). Если диссипации как механизма нет, смерть при
  `maintenance > доход` наступает за время, обратное избытку стока: `1/T` линейно по
  `maintenance` с ОДНИМ наклоном на весь свип, а свободный член равен скорости притока
  (в единицах 1/энергия). Предсказание: остатки линейной подгонки малы, наклон один.

ЗАПУСК (пишет только в /tmp, дерево артефактов не трогает):
    python3 probes/M118-kld/capacity_sweep.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, "core", "target", "release", "trace")
TMP = "/tmp/m118cap"
STEPS = 600
EVERY = 5


def run(capacity: float, maintenance: float, seed: int, steps: int = STEPS) -> dict:
    path = os.path.join(TMP, f"c{capacity}-m{maintenance}-s{seed}.json")
    cmd = [BIN, "--policy", "remember", "--n", "1", "--cells", "8",
           "--steps", str(steps), "--every", str(EVERY), "--seed", str(seed),
           "--maintenance", str(maintenance), "--income", "2.4",
           "--capacity", str(capacity), "--field", "uniform",
           "--rich", "2.4", "--poor", "1.6", "--out", path]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def energies(trace: dict) -> list[tuple[int, float, bool]]:
    """[(t, energy, alive)] по слоту 0."""
    out = []
    for frame in trace.get("frames", []):
        for sample in frame.get("samples", []):
            if sample.get("slot") == 0:
                out.append((int(frame.get("t", len(out))), float(sample["energy"]),
                            bool(sample.get("alive"))))
                break
    return out


def slope_per_step(points: list[tuple[float, float]], every: int) -> float:
    """Наклон в энергии за ШАГ. Раньше я считал наклон по индексу кадра и получил
    9.0029 «на шаг» при записи каждые 5 шагов — в пять раз больше правды (моя ошибка,
    поймана прямым чтением энергии на шагах 1..8: доход 1.87, а не 9)."""
    return slope(points) / every


def slope(points: list[tuple[float, float]]) -> float:
    n = len(points)
    if n < 2:
        return float("nan")
    mx = sum(x for x, _ in points) / n
    my = sum(y for _, y in points) / n
    num = sum((x - mx) * (y - my) for x, y in points)
    den = sum((x - mx) ** 2 for x, _ in points)
    return num / den if den else float("nan")


def main() -> int:
    if not os.path.exists(BIN):
        print(f"нет бинаря {BIN}: сначала cargo build --release --bins", file=sys.stderr)
        return 2
    os.makedirs(TMP, exist_ok=True)

    print("# M-118-P2: потолок поднят — есть ли внутреннее равновесие")
    print("# поле uniform --rich 2.4 --poor 1.6, income 2.4, seeds 1..3, 600 шагов, запись каждые 5")
    print()
    print("| maintenance | capacity | живых | E_конечная | доля кадров в потолке | наклон 2-й половины, E/шаг |")
    print("|---|---|---|---|---|---|")

    rows_a = []
    for maintenance in (0.0, 0.6, 1.2):
        for capacity in (10.0, 50.0, 200.0, 2000.0):
            alive_counts, finals, capped, slopes = [], [], [], []
            for seed in (1, 2, 3):
                trace = run(capacity, maintenance, seed)
                series = energies(trace)
                alive = [e for _, e, a in series if a]
                alive_counts.append(len(alive))
                finals.append(alive[-1] if alive else 0.0)
                capped.append(sum(1 for e in alive if e >= 0.99 * capacity) / len(alive) if alive else 0.0)
                half = len(alive) // 2
                ts = [i for i, (_, _, a) in enumerate(series) if a][:len(alive)]
                slopes.append(slope_per_step(list(zip(ts[half:], alive[half:])), EVERY))
            rows_a.append((maintenance, capacity, min(alive_counts),
                           sum(finals) / 3, sum(capped) / 3, sum(slopes) / 3))
            print(f"| {maintenance:.1f} | {capacity:.0f} | {min(alive_counts)} | "
                  f"{sum(finals)/3:.2f} | {sum(capped)/3:.0%} | {sum(slopes)/3:+.4f} |")

    print()
    print("# Q1: наклон во второй половине при поднятом потолке")
    for maintenance, capacity, alive, final, capped, sl in rows_a:
        if capacity >= 200.0 and maintenance <= 0.6:
            verdict = "равновесия нет (наклон не затухает)" if abs(sl) > 1e-3 else "наклон ~ 0"
            print(f"  m={maintenance:.1f} cap={capacity:.0f}: наклон {sl:+.4f} E/шаг, "
                  f"в потолке {capped:.0%} -> {verdict}")

    print()
    print("# Q2 вынесен в probes/M118-kld/death_time.py: здесь он считался по индексу кадра,")
    print("# то есть в 5 раз мельче шага, и его числа были неверны (моя ошибка 04.12).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
