#!/usr/bin/env python3
"""EXP-2026-4203: держится ли размер линии наследственностью формы (эффект матрицы).

Модель объявлена в prereg.json ДО счёта:

    x' = x_seed + s * (x_parent - x_seed) + eps,   eps ~ N(0, sigma)

    s = 1  форма наследуется: потомок продолжает размер родителя (эффект матрицы)
    s = 0  наследственности формы нет: размер потомка не зависит от родителя

Отбора нет вовсе: каждая особь оставляет ровно одного потомка, никто не гибнет.
Меряется две величины:

    корреляция размеров родитель-потомок      (есть ли наследственность вообще)
    наклон log(ст.отклонение) от log(поколение)  (копит ли линия разброс)

При s = 1 разброс обязан расти как случайное блуждание: std ~ sigma * sqrt(t),
то есть наклон 0.5. При s = 0 разброс обязан стоять: наклон 0.
"""
from __future__ import annotations

import json
import math
import pathlib
import random

HERE = pathlib.Path(__file__).resolve().parent


def correlation(left: list[float], right: list[float]) -> float:
    n = len(left)
    mean_l = sum(left) / n
    mean_r = sum(right) / n
    cov = sum((a - mean_l) * (b - mean_r) for a, b in zip(left, right))
    var_l = sum((a - mean_l) ** 2 for a in left)
    var_r = sum((b - mean_r) ** 2 for b in right)
    if var_l <= 0 or var_r <= 0:
        return 0.0
    return cov / math.sqrt(var_l * var_r)


def stdev(values: list[float]) -> float:
    n = len(values)
    mean = sum(values) / n
    return math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1))


def slope(points: list[tuple[float, float]]) -> float:
    n = len(points)
    mean_x = sum(x for x, _ in points) / n
    mean_y = sum(y for _, y in points) / n
    num = sum((x - mean_x) * (y - mean_y) for x, y in points)
    den = sum((x - mean_x) ** 2 for x, _ in points)
    return num / den


def run_line(strength: float, params: dict, rng: random.Random) -> dict:
    individuals = int(params["individuals"])
    generations = int(params["generations"])
    seed_size = float(params["seed_size"])
    sigma = float(params["sigma"])
    window = params["slope_window"]

    sizes = [seed_size + rng.gauss(0.0, sigma) for _ in range(individuals)]
    parents = list(sizes)
    offspring = [
        seed_size + strength * (parent - seed_size) + rng.gauss(0.0, sigma)
        for parent in parents
    ]
    heredity = correlation(parents, offspring)

    sizes = offspring
    spread = []
    for generation in range(1, generations + 1):
        sizes = [seed_size + strength * (x - seed_size) + rng.gauss(0.0, sigma) for x in sizes]
        spread.append((generation, stdev(sizes)))

    windowed = [(math.log(g), math.log(s)) for g, s in spread
                if window[0] <= g <= window[1] and s > 0]
    return {
        "correlation_parent_offspring": round(heredity, 6),
        "slope_log_spread": round(slope(windowed), 6),
        "spread_first": round(spread[0][1], 6),
        "spread_last": round(spread[-1][1], 6),
        "median_last": round(sorted(sizes)[len(sizes) // 2], 6),
    }


def main() -> int:
    prereg = json.loads((HERE / "prereg.json").read_text(encoding="utf-8"))
    params = prereg["parameters"]
    rng = random.Random(int(params["seed_rng"]))
    strengths = params["inherit_strength"]

    with_matrix = run_line(float(strengths["with_matrix"]), params, rng)
    without_matrix = run_line(float(strengths["without_matrix"]), params, rng)

    summary = {
        "experiment_id": prereg["experiment_id"],
        "claim": prereg["claim_under_test"],
        "measure": "heredity_and_spread_growth",
        "parameters": {"individuals": params["individuals"],
                       "generations": params["generations"],
                       "sigma": params["sigma"],
                       "seed_rng": params["seed_rng"],
                       "slope_window": params["slope_window"]},
        "correlation_with_matrix": with_matrix["correlation_parent_offspring"],
        "correlation_without_matrix": without_matrix["correlation_parent_offspring"],
        "slope_with_matrix": with_matrix["slope_log_spread"],
        "slope_without_matrix": without_matrix["slope_log_spread"],
        "spread_with_matrix": [with_matrix["spread_first"], with_matrix["spread_last"]],
        "spread_without_matrix": [without_matrix["spread_first"], without_matrix["spread_last"]],
        "median_last_with_matrix": with_matrix["median_last"],
        "median_last_without_matrix": without_matrix["median_last"],
    }
    (HERE / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    print(f"корреляция родитель-потомок: с эффектом {summary['correlation_with_matrix']}, "
          f"без {summary['correlation_without_matrix']}")
    print(f"наклон log(разброс) от log(поколение): с эффектом {summary['slope_with_matrix']}, "
          f"без {summary['slope_without_matrix']}")
    print(f"разброс в конце: с эффектом {summary['spread_with_matrix'][1]}, "
          f"без {summary['spread_without_matrix'][1]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
