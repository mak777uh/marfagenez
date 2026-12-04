#!/usr/bin/env python3
"""M-118-P2, часть Q2 — время смерти как арифметика стока (шаг 1, без индексов кадров).

ПРЕДСКАЗАНИЕ ЗАПИСАНО ДО ПРОГОНА, и константы берутся НЕ из той области, где идёт проверка:
  шаг 1. Доход и цена стока измеряются в безопасной области (m = 0 и m = 1) по приросту
          энергии за шаг:  income_eff = dE/dt|m=0,  drain = income_eff - dE/dt|m=1.
  шаг 2. Предсказание: смерть — это просто пересечение нуля в линейном балансе, поэтому
          T_death(m) = E(шаг 1) / (drain*m - income_eff)  для m > income_eff/drain.
          Внутреннего равновесия при этом не существует ни при каком потолке: баланс линеен
          по E, возвращающей силы нет.
  шаг 3. Проверка: отношение «предсказано / наблюдено» обязано быть близко к 1 и не иметь
          тренда по m. Если тренд есть — модель стока названа неверно (тогда «не подтверждено»).

ПРЕДЫДУЩИЙ ПРОГОН ЭТОГО ЖЕ ВОПРОСА БЫЛ НЕВЕРЕН, И ЭТО ЗАПИСАНО: я считал наклон по
индексу кадра при --every 5 и получил доход 9.0 «на шаг» (впятеро больше правды) и цену
стока 5.0*m вместо 1.0*m. Поймано прямым чтением энергии на шагах 1..8.

ЗАПУСК: python3 probes/M118-kld/death_time.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, "core", "target", "release", "trace")
TMP = "/tmp/m118death"
CAP = 2000.0


def run(maintenance: float, seed: int = 1, steps: int = 200) -> list[tuple[int, float, bool]]:
    path = os.path.join(TMP, f"m{maintenance}-s{seed}.json")
    os.makedirs(TMP, exist_ok=True)
    subprocess.run([BIN, "--policy", "remember", "--n", "1", "--cells", "8",
                    "--steps", str(steps), "--every", "1", "--seed", str(seed),
                    "--maintenance", str(maintenance), "--income", "2.4",
                    "--capacity", str(CAP), "--field", "uniform",
                    "--rich", "2.4", "--poor", "1.6", "--out", path],
                   check=True, capture_output=True, text=True)
    with open(path, encoding="utf-8") as handle:
        trace = json.load(handle)
    rows = []
    for frame in trace.get("frames", []):
        for sample in frame.get("samples", []):
            if sample.get("slot") == 0:
                rows.append((int(frame.get("step", len(rows))), float(sample["energy"]),
                             bool(sample.get("alive"))))
                break
    return rows


def per_step(rows: list[tuple[int, float, bool]], lo: int = 20, hi: int = 150) -> float:
    """Средний прирост энергии за шаг на живом отрезке [lo, hi]."""
    live = [(t, e) for t, e, a in rows if a and lo <= t <= hi]
    if len(live) < 10:
        return float("nan")
    (t0, e0), (t1, e1) = live[0], live[-1]
    return (e1 - e0) / (t1 - t0)


def main() -> int:
    if not os.path.exists(BIN):
        print(f"нет бинаря {BIN}", file=sys.stderr)
        return 2

    income = per_step(run(0.0))
    at_one = per_step(run(1.0))
    drain = income - at_one
    print(f"# шаг 1: income_eff = {income:.4f} E/шаг, dE/dt при m=1 = {at_one:.4f}, "
          f"цена стока = {drain:.4f} E/шаг на единицу maintenance")
    threshold = income / drain
    print(f"# порог по стоку: m* = {threshold:.4f}")

    print()
    print("| maintenance | excess = drain*m - income | предсказано, шагов | наблюдено | пред/набл |")
    print("|---|---|---|---|---|")
    ratios = []
    for maintenance in (1.9, 2.0, 2.2, 2.6, 3.0):
        excess = drain * maintenance - income
        seeds = []
        for seed in (1, 2, 3):
            rows = run(maintenance, seed, steps=120)
            dead = next((t for t, _, a in rows if not a), None)
            e1 = next(e for t, e, _ in rows if t == 1)
            seeds.append((dead, e1))
        died = [(d, e) for d, e in seeds if d is not None]
        if not died:
            print(f"| {maintenance:.1f} | {excess:+.3f} | — | не умер за 120 | — |")
            continue
        median = sorted(d for d, _ in died)[len(died) // 2]
        e1 = sum(e for _, e in died) / len(died)
        predicted = e1 / excess if excess > 0 else float("inf")
        ratio = predicted / median if median else float("inf")
        ratios.append((maintenance, ratio))
        print(f"| {maintenance:.1f} | {excess:+.3f} | {predicted:.1f} | {median} | {ratio:.2f} |")

    if not ratios:
        return 2
    values = [r for _, r in ratios]
    mean = sum(values) / len(values)
    spread = max(values) - min(values)
    trend = ratios[-1][1] - ratios[0][1]
    ok = abs(mean - 1.0) <= 0.25 and spread <= 0.5 and abs(trend) <= 0.3
    print()
    print(f"# отношение пред/набл: среднее {mean:.2f}, разброс {spread:.2f}, тренд {trend:+.2f}")
    print("# Q2: " + ("ПОДТВЕРЖДЕНО — смерть есть пересечение нуля линейного баланса, "
                      "внутреннего равновесия нет"
                      if ok else "НЕ ПОДТВЕРЖДЕНО — модель стока названа неверно"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
