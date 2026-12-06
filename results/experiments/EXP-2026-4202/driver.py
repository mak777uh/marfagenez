#!/usr/bin/env python3
"""EXP-2026-4202: проекция ядра выживания на ось доли дохода и расстояние между границами.

Модель (игрушечная, объявлена в prereg.json ДО счёта):

    r' = min(R, r + min(u, S) - m)          запас починки, доля дохода
    выживание на шаге: r' >= 0

Ядро выживания — наибольшее множество состояний, из которых траектория не уходит
из условия выживания никогда. Считается как наибольшая неподвижная точка:

    K_0 = {состояния, где выживание выполнено}
    K_{n+1} = {(r,u) in K_n : f(r,u) in K_n}

Полоса допуска = проекция K на ось u. Её ширина сравнивается с расстоянием между
границами выживания, посчитанным ПО ФОРМУЛЕ: u_lo = m, u_hi = 1 (верх — край
области определения доли дохода), то есть width = 1 - m.

Сетка: шаг по r и по u задан в prereg.json; переход округляется к ближайшему узлу.
Число дырок в проекции печатается отдельно: «полоса» и «два куска» — разные вещи.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


def grid(step: float, upper: float) -> list[float]:
    count = int(round(upper / step))
    return [round(index * step, 10) for index in range(count + 1)]


def nearest(nodes: list[float], value: float) -> int:
    best = 0
    for index, node in enumerate(nodes):
        if abs(node - value) < abs(nodes[best] - value):
            best = index
    return best


def viability_kernel(m: float, s: float, cap: float,
                     r_nodes: list[float], u_nodes: list[float]) -> set[tuple[int, int]]:
    kernel = {(i, j) for j in range(len(u_nodes)) for i in range(len(r_nodes))}
    changed = True
    while changed:
        changed = False
        for state in sorted(kernel):
            i, j = state
            nxt = min(cap, r_nodes[i] + min(u_nodes[j], s) - m)
            if nxt < 0:
                kernel.discard(state)
                changed = True
                continue
            successor = (nearest(r_nodes, nxt), j)
            if successor not in kernel:
                kernel.discard(state)
                changed = True
    return kernel


def projection_interval(u_nodes: list[float], kernel: set[tuple[int, int]]) -> tuple[int, int] | None:
    columns = sorted({j for _, j in kernel})
    if not columns:
        return None
    return columns[0], columns[-1]


def holes(columns: list[int]) -> int:
    return sum(1 for left, right in zip(columns, columns[1:]) if right - left > 1)


def main(argv: list[str]) -> int:
    prereg = json.loads((HERE / "prereg.json").read_text(encoding="utf-8"))
    params = prereg["parameters"]
    m, s, cap = float(params["m"]), float(params["S"]), float(params["R"])
    r_nodes = grid(float(params["grid_step_r"]), cap)
    u_nodes = grid(float(params["grid_step_u"]), 1.0)

    kernel = viability_kernel(m, s, cap, r_nodes, u_nodes)
    span = projection_interval(u_nodes, kernel)
    if span is None:
        summary = {"experiment_id": prereg["experiment_id"], "claim": prereg["claim_under_test"],
                   "kernel_states": 0, "band": None}
        print("ядро пусто: полосы нет, утверждение в этой модели не выполняется")
    else:
        columns = sorted({j for _, j in kernel})
        lo, hi = u_nodes[span[0]], u_nodes[span[1]]
        boundary_lo, boundary_hi = m, 1.0
        summary = {
            "experiment_id": prereg["experiment_id"],
            "claim": prereg["claim_under_test"],
            "measure": "projection_of_viability_kernel_on_income_share",
            "parameters": {"m": m, "S": s, "R": cap,
                           "grid_step_r": params["grid_step_r"],
                           "grid_step_u": params["grid_step_u"]},
            "kernel_states": len(kernel),
            "band_lo": lo,
            "band_hi": hi,
            "band_width": round(hi - lo, 10),
            "boundary_lo": boundary_lo,
            "boundary_hi": boundary_hi,
            "boundary_distance": round(boundary_hi - boundary_lo, 10),
            "band_holes": holes(columns),
            "grid_step_u": float(params["grid_step_u"]),
        }
        print(f"ядро: {len(kernel)} состояний; полоса [{lo}, {hi}], ширина {summary['band_width']}")
        print(f"расстояние между границами по формуле: {summary['boundary_distance']} "
              f"(u_lo = m = {boundary_lo}, u_hi = {boundary_hi})")
        print(f"дырок в проекции: {summary['band_holes']}")

    (HERE / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
