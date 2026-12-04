#!/usr/bin/env python3
"""M-118 — пробник: есть ли у трасс временная асимметрия (драйв) или это бухгалтерия.

ПРЕДСКАЗАНИЕ ЗАПИСАНО ДО ПЕРВОГО ПРОГОНА (правило проекта: поправка после счёта — подгонка).

  P1. При maintenance=0 и income>0 цикл обратим по построению: переработка spent->ready
      ничего не стоит, необратимых потерь нет. Предсказание: оценочная KL(вперёд||назад)
      на дискретной траектории состояния НЕ отличима от нуля в пределах блочного
      бутстрепа — то есть «круговорот» держится на бухгалтерии, а не на диссипации.
  P2. При maintenance>0 появляется необратимый сток; предсказание: KL растёт с
      maintenance и это видно за пределами того же доверительного интервала.
  P3. Если P1 ложно (KL заметно больше нуля уже при maintenance=0), значит асимметрия
      берётся не из диссипации, и вопрос остаётся открытым — это исход «не решено»,
      а не подтверждение.

МЕРА. Состояние организма на шаге t: (cell, direction, memory_level, bucket(energy),
bucket(damage), bucket(taken)). Траектория x_0..x_T по одному слоту. Считаем
T[i][j] — переходы вперёд, R[i][j] — переходы обращённой последовательности.
KL = sum_ij p_ij * log2(p_ij / q_ij) по ячейкам с обоими счётчиками > 0, где
p = T/сумма, q = R/сумма. Это оценка скорости производства энтропии в битах на шаг.

Доверительный интервал — блочный бутстреп по блокам длины L=8 (внутри блока порядок
сохраняется, иначе бутстреп убивает ровно тот сигнал, который мерим).

ЗАПУСК (не пишет в дерево артефактов, только в /tmp):
    python3 probes/M118-kld/probe.py --seeds 5 --steps 400
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import random
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, "core", "target", "release", "trace")
MIN_STEPS = 500


def bucket(value: float, step: float, cap: int = 12) -> int:
    return max(0, min(cap, int(value / step)))


ABLATION = "full"


def state_of(sample: dict) -> tuple:
    if ABLATION == "energy":
        return (bucket(float(sample["energy"]), 0.05),
                bucket(float(sample["damage"]), 0.01))
    if ABLATION == "energy_wide":
        return (bucket(float(sample["energy"]), 0.5),
                bucket(float(sample["damage"]), 0.05))
    return (
        sample["cell"],
        sample["direction"],
        sample["memory_level"],
        bucket(float(sample["energy"]), 0.05),
        bucket(float(sample["damage"]), 0.01),
        bucket(float(sample["taken"]), 0.1),
    )


def sequences(trace: dict, slot: int = 0) -> list[tuple]:
    seq = []
    for frame in trace.get("frames", []):
        for sample in frame.get("samples", []):
            if sample.get("slot") == slot and sample.get("alive"):
                seq.append(state_of(sample))
                break
        else:
            seq.append(("dead",))
    return seq


def transitions(seq: list[tuple]) -> dict:
    counts = collections.Counter()
    for a, b in zip(seq, seq[1:]):
        counts[(a, b)] += 1
    return counts


def kl_bits(forward: dict, reverse: dict) -> float:
    tf = sum(forward.values())
    tr = sum(reverse.values())
    if not tf or not tr:
        return float("nan")
    total = 0.0
    for (a, b), c in forward.items():
        p = c / tf
        q = reverse.get((a, b), 0) / tr
        if p > 0 and q > 0:
            total += p * math.log2(p / q)
    return total


def measure(seq: list[tuple]) -> float:
    return kl_bits(transitions(seq), transitions(list(reversed(seq))))


def bootstrap(seq: list[tuple], blocks: int = 8, draws: int = 40, seed: int = 0) -> tuple[float, float, float]:
    rng = random.Random(seed)
    size = max(2, len(seq) // blocks)
    chunks = [seq[i * size:(i + 1) * size] for i in range(blocks) if seq[i * size:(i + 1) * size]]
    if len(chunks) < 2:
        point = measure(seq)
        return point, point, point
    values = []
    for _ in range(draws):
        sample = []
        for _ in range(len(chunks)):
            sample.extend(rng.choice(chunks))
        values.append(measure(sample))
    values.sort()
    point = measure(seq)
    return point, values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]


def run_trace(steps: int, every: int, seed: int, maintenance: float, income: float,
              policy: str, out: str, field: str = "alternating",
              rich: float | None = None, poor: float | None = None) -> dict:
    cmd = [BIN, "--policy", policy, "--steps", str(steps), "--every", str(every),
           "--n", "1", "--cells", "8", "--seed", str(seed),
           "--maintenance", str(maintenance), "--income", str(income),
           "--field", field, "--out", out]
    if rich is not None and poor is not None:
        cmd += ["--rich", str(rich), "--poor", str(poor)]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    with open(out, encoding="utf-8") as handle:
        return json.load(handle)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--seeds", type=int, default=5)
    ap.add_argument("--steps", type=int, default=400)
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--policy", default="remember")
    ap.add_argument("--tmp", default="/tmp/m118")
    ap.add_argument("--field", default="alternating")
    ap.add_argument("--ablation", default="full", choices=["full", "energy", "energy_wide"])
    ap.add_argument("--rich", type=float, default=None)
    ap.add_argument("--poor", type=float, default=None)
    args = ap.parse_args(argv)
    global ABLATION
    ABLATION = args.ablation
    os.makedirs(args.tmp, exist_ok=True)
    if not os.path.exists(BIN):
        print(f"нет бинаря {BIN}: сначала cargo build --release --bins", file=sys.stderr)
        return 2

    regimes = [("conservative", 0.0, 0.8), ("dissipative", 0.6, 0.8)]
    print(f"# M-118 пробник: policy={args.policy} steps={args.steps} every={args.every} seeds={args.seeds}")
    print("# состояние: (cell, direction, memory_level, E/0.5, damage/0.05, taken/0.2)")
    rows = []
    for name, maintenance, income in regimes:
        points, lows, highs = [], [], []
        alive_min = 0
        for seed in range(1, args.seeds + 1):
            path = os.path.join(args.tmp, f"{name}-{seed}.json")
            trace = run_trace(args.steps, args.every, seed, maintenance, income, args.policy, path, args.field, args.rich, args.poor)
            seq = sequences(trace)
            point, low, high = bootstrap(seq, seed=seed)
            alive = sum(1 for state in seq if state != ("dead",))
            alive_min = min(alive_min, alive) if points else alive
            points.append(point)
            lows.append(low)
            highs.append(high)
            print(f"  {name} seed={seed}: KL={point:.4f} бит/шаг  CI95=[{low:.4f}, {high:.4f}]  шагов={len(seq)}")
        mean = sum(points) / len(points)
        lo = sum(lows) / len(lows)
        hi = sum(highs) / len(highs)
        rows.append({"regime": name, "maintenance": maintenance, "income": income,
                     "kl_mean": mean, "ci_low": lo, "ci_high": hi, "per_seed": points,
                     "alive": alive_min})
        print(f"  {name}: среднее KL={mean:.4f}  усреднённый CI95=[{lo:.4f}, {hi:.4f}]")

    print()
    cons, diss = rows[0], rows[1]
    # P1 не может быть истинной по построению: ноль обязан лежать ВНУТРИ интервала.
    # Прежняя формулировка (abs(mean) <= ci_high) истинна всегда — это класс P-137/P-148.
    measurable = cons["alive"] >= MIN_STEPS and diss["alive"] >= MIN_STEPS
    p1 = cons["ci_low"] <= 0.0 <= cons["ci_high"]
    p2 = measurable and diss["kl_mean"] > cons["ci_high"]
    if not measurable:
        print(f"НЕ ИЗМЕРИМО: живых шагов {cons['alive']} (консервативный) / "
              f"{diss['alive']} (диссипативный) при пороге {MIN_STEPS} — мера на таком "
              f"отрезке не определена, это НЕ ноль и НЕ результат")
    print(f"P1 (консервативный режим не отличим от нуля): {'ДА' if p1 else 'НЕТ'}"
          f"  (KL={cons['kl_mean']:.4f}, верх CI={cons['ci_high']:.4f})")
    print(f"P2 (диссипативный режим выше консервативного CI): {'ДА' if p2 else 'НЕТ'}"
          f"  (KL={diss['kl_mean']:.4f} против {cons['ci_high']:.4f})")
    verdict = "P1_and_P2" if (p1 and p2) else ("P1_only" if p1 else "OPEN")
    print(f"ВЕРДИКТ ПРОБНИКА: {verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
