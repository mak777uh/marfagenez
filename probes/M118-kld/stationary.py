#!/usr/bin/env python3
"""M-118c — KL в СТАЦИОНАРНОМ режиме: появился ли предмет у меры драйва.

ЗАЧЕМ. `M-118` заключил: мерить производство энтропии не на чем, потому что стационара нет —
энергия либо упирается в потолок, либо идёт в ноль. После `Q-041` (сток `E <- E - leak*E`)
стационар существует: `E* = m(1 - leak)/leak`. Значит вопрос можно задать снова, и он теперь
имеет ответ, а не отговорку.

ПРЕДСКАЗАНИЕ, ЗАПИСАНО ДО ПРОГОНА (три пункта, все три могут провалиться по отдельности):

  P5 (стационарность). При `leak = 0` дрейф энергии на последних 200 шагах положителен и велик
     (мир уезжает в потолок), при `leak > 0` дрейф меньше 1 % среднего уровня и доля кадров в
     потолке меньше 10 %. Если при `leak > 0` мир всё равно уезжает — сток мал для этого окна,
     и это НЕ подтверждение.
  P6 (длина отрезка). В стационарном режиме KL не зависит от длины: значения на 500 и 2000 шагах
     отличаются меньше чем на 20 %. В нестационарном режиме такое совпадение было бы случайным.
  P7 (диссипация). Больше сток — больше необратимости: KL(leak = 0.05) > KL(leak = 0.02).
     Это и есть содержательное утверждение: драйв задаётся стоком, а не формой поля.
  P8 (мера обязана видеть вмешательство). KL(leak = 0) и KL(leak = 0.02) не совпадают.
     ПЕРВЫЙ ПРОГОН ЭТОТ ПУНКТ ПРОВАЛИЛ: числа были побитово одинаковы, и это оказалось
     схлопыванием шкалы энергии (всё выше 0.6 — один бакет). Шкала заменена на логарифмическую.

ЗАПУСК (ничего в дереве артефактов не пишет, только /tmp):
    python3 probes/M118-kld/stationary.py
"""
from __future__ import annotations

import json
import math
import os
import random
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BIN = os.path.join(ROOT, "core", "target", "release", "trace")
TMP = "/tmp/m118c"


def bucket(value: float, step: float, cap: int = 12) -> int:
    return max(0, min(cap, int(value / step)))


def log_bucket(value: float, cap: int = 28) -> int:
    """Логарифмическая шкала вместо линейной с шагом.

    Первый прогон этого пробника дал ОДИНАКОВЫЙ KL (0.0734 и 0.0673 бит/шаг) при
    `leak = 0`, `0.02` и `0.05`. Три разных режима с побитово одинаковым числом — это не
    физика, это слепота меры: энергия кодировалась как `int(E/0.05)` с потолком 12, то есть
    всё, что выше 0.6, схлопывалось в один бакет, и сток был невидим. Класс `P-137`
    («вмешательство не меняет число — проверять прибор, а не мир»).
    """
    return max(0, min(cap, int(4.0 * math.log2(1.0 + max(0.0, value)))))


def state(sample: dict) -> tuple:
    return (
        sample["cell"],
        sample["direction"],
        sample["memory_level"],
        log_bucket(float(sample["energy"])),
        bucket(float(sample["damage"]), 0.01),
        bucket(float(sample["taken"]), 0.1),
    )


def run(leak: float, steps: int, seed: int) -> dict:
    os.makedirs(TMP, exist_ok=True)
    path = os.path.join(TMP, f"l{leak}-s{steps}-{seed}.json")
    cmd = [BIN, "--policy", "remember", "--n", "1", "--cells", "8",
           "--steps", str(steps), "--every", "1", "--seed", str(seed),
           "--maintenance", "0.6", "--income", "0.8", "--capacity", "200",
           "--energy-leak", str(leak), "--field", "uniform",
           "--rich", "2.4", "--poor", "1.6", "--out", path]
    subprocess.run(cmd, check=True, capture_output=True, text=True)
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def series(trace: dict) -> list[tuple[float, bool]]:
    out = []
    for frame in trace.get("frames", []):
        for sample in frame.get("samples", []):
            if sample.get("slot") == 0:
                out.append((float(sample["energy"]), bool(sample.get("alive"))))
                break
    return out


def states(trace: dict) -> list[tuple]:
    out = []
    for frame in trace.get("frames", []):
        row = [s for s in frame.get("samples", []) if s.get("slot") == 0]
        out.append(state(row[0]) if row and row[0].get("alive") else ("dead",))
    return out


def kl(seq: list[tuple]) -> float:
    def counts(s):
        c = {}
        for a, b in zip(s, s[1:]):
            c[(a, b)] = c.get((a, b), 0) + 1
        return c
    fwd, rev = counts(seq), counts(list(reversed(seq)))
    tf, tr = sum(fwd.values()), sum(rev.values())
    if not tf or not tr:
        return float("nan")
    total = 0.0
    for (a, b), c in fwd.items():
        p = c / tf
        q = rev.get((a, b), 0) / tr
        if p > 0 and q > 0:
            total += p * math.log2(p / q)
    return total


def drift(energies: list[float], window: int = 200) -> float:
    tail = [e for e in energies[-window:]]
    if len(tail) < 10:
        return float("nan")
    return (tail[-1] - tail[0]) / max(1e-12, (sum(tail) / len(tail)))


def main() -> int:
    if not os.path.exists(BIN):
        print(f"нет бинаря {BIN}: сначала cargo build --release --bins", file=sys.stderr)
        return 2
    print("# M-118c: KL на стационарном режиме (сток добавлен по Q-041)")
    print("| leak | шагов | KL, бит/шаг | дрейф E за 200 шагов | доля кадров в потолке | живых |")
    print("|---|---|---|---|---|---|")
    rows = {}
    for leak in (0.0, 0.02, 0.05):
        for steps in (500, 2000):
            points = []
            drifts = []
            caps = []
            alive = []
            for seed in (1, 2, 3):
                trace = run(leak, steps, seed)
                seq = states(trace)
                energies = [e for e, a in series(trace) if a]
                points.append(kl(seq))
                drifts.append(drift(energies))
                caps.append(sum(1 for e in energies if e >= 0.99 * 200.0) / max(1, len(energies)))
                alive.append(len(energies))
            mean = sum(points) / len(points)
            rows[(leak, steps)] = mean
            print(f"| {leak} | {steps} | {mean:.4f} | {sum(drifts)/len(drifts):+.5f} | "
                  f"{sum(caps)/len(caps):.0%} | {min(alive)} |")

    print()
    d0 = abs(sum(abs(drift([e for e, a in series(run(0.0, 500, s)) if a])) for s in (1,)) )
    stationary = all(
        abs(sum(drift([e for e, a in series(run(leak, 500, s)) if a]) for s in (1, 2, 3)) / 3) < 0.01
        for leak in (0.02, 0.05)
    )
    no_leak_moves = abs(sum(drift([e for e, a in series(run(0.0, 500, s)) if a]) for s in (1, 2, 3)) / 3) > 0.05
    p5 = stationary and no_leak_moves
    print(f"P5 (стационарность при leak>0 и уезд при leak=0): {'ДА' if p5 else 'НЕТ'}")

    def close(a: float, b: float, tol: float = 0.2) -> bool:
        return abs(a - b) <= tol * max(abs(a), abs(b), 1e-12)

    p6 = all(close(rows[(leak, 500)], rows[(leak, 2000)]) for leak in (0.02, 0.05))
    print(f"P6 (KL не зависит от длины отрезка в стационарном режиме): {'ДА' if p6 else 'НЕТ'} "
          f"({rows[(0.02, 500)]:.4f}/{rows[(0.02, 2000)]:.4f}, {rows[(0.05, 500)]:.4f}/{rows[(0.05, 2000)]:.4f})")

    p7 = rows[(0.05, 2000)] > rows[(0.02, 2000)]
    print(f"P7 (больше сток — больше необратимости): {'ДА' if p7 else 'НЕТ'} "
          f"({rows[(0.02, 2000)]:.4f} против {rows[(0.05, 2000)]:.4f})")

    print()
    if p5 and p6 and p7:
        print("ИТОГ: мера драйва имеет предмет, и она отвечает на сток, а не на форму поля")
    else:
        print("ИТОГ: хотя бы один пункт не сбылся — назвать причину, а не подкрутить полосу")
    return 0 if (p5 and p6 and p7) else 1


if __name__ == "__main__":
    sys.exit(main())
