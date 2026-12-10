#!/usr/bin/env python3
"""tools/slack_margin.py — кандидат в запас организации, который НЕ прошёл проверку (цикл 1199).

## Зачем

Печатаемый `min_slack` в `checks/closed_raf_organization.py` — масштаб свидетеля `v_i = (b+1)^(cn−i)`, а
не запас: инертная молекула `zz` в `food` (химия не меняется) удваивает число (`docs/FINDING-2039.md` §1).
Замена — величина `t*`, определённая так:

    t* = max t  при  net_m ≥ t для каждой РЕАКТИВНОЙ молекулы m,
                    v ≥ 0,  Σ по столбцам реакций = 1,

где `net_m` — суммарное производство минус потребление по столбцам: реакции набора, притоки еды
(`in_f: +1` на `f`) и стоки (`out_m: −1` на `m`), то есть среда описана явно.

## На чём стоит

* **Гордан 1873** (Math. Ann. 6:23–28, DOI 10.1007/BF01442864): ровно одно из двух — либо `∃v ≥ 0: S·v > 0`,
  либо `∃y ≥ 0, y ≠ 0: Sᵀy ≤ 0`. Вторая ветвь именно `≤ 0`, не `= 0`: на 400 случайных целочисленных
  матрицах пара с `= 0` нарушена 277 раз, с `≤ 0` — ни разу, а у `S = [−1]` есть `t* = 0` и нет `y` с
  `Sᵀy = 0` (разбор `sceptic`, цикл 1199).
* **Goberna, Jeyakumar, Li, Vicente-Pérez 2022** (EJOR, DOI 10.1016/j.ejor.2021.04.035) — имя величины:
  радиус робастной допустимости по правой части. Это тот же класс, но не «равно их числу»
  (нормировки разные, разбор `scout`, цикл 1199).
* **Hoffman 1952** — только про форму «невязка ↔ расстояние», якорем нашей величины не служит.

Первая попытка (цикл 1198) дала `t* = 0` на всех шести сетях, и это было верно: в матрице не было столбцов
притока еды, поэтому у потребляемых молекул `net < 0` по построению. Ошибка нашлась по формулировке Гордана,
а не по числам.

## Границы

Статика: ни времени, ни концентраций, поток без термодинамики (в отличие от MDF, Noor et al. 2014, где
максимизируется движущая сила). Считается для конкретного набора реакций (замкнутого `RAF`).

Запуск: python3 tools/slack_margin.py [--selftest]
"""

from __future__ import annotations

import copy
import itertools
import json
import pathlib
import sys

import numpy as np
from scipy.optimize import linprog

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))
import organization as org            # noqa: E402
import closed_raf_organization as cra  # noqa: E402


def nets() -> dict:
    chem = json.loads((ROOT / "lab/chemoton-knockout.json").read_text(encoding="utf-8"))["networks"]
    return {
        "rafNet": org.RAFNET,
        "rafNoCatalyst": org.RAFNO_CATALYST,
        "unionNet": org.UNIONNET,
        "paperS3": cra.PAPER_S3,
        "base": chem["base"],
        "redundant": chem["redundant"],
    }


def margin(net: dict, names) -> float | None:
    """`t*`: максимальное равномерное производство на единицу суммарного потока реакций."""
    chosen = [r for r in net["reactions"] if r["name"] in set(names)]
    if not chosen:
        return None
    reactive = sorted({m for r in chosen for m in list(r["inputs"]) + list(r["outputs"])})
    if not reactive:
        return None
    cols = []                                  # (name, {mol: coeff})
    for r in chosen:
        col = {}
        for m in r["inputs"]:
            col[m] = col.get(m, 0.0) - 1.0
        for m in r["outputs"]:
            col[m] = col.get(m, 0.0) + 1.0
        cols.append((r["name"], col))
    n_react = len(cols)
    for f in net["food"]:
        if f in reactive:                      # приток еды: среда подвозит
            cols.append((f"in_{f}", {f: 1.0}))
    for m in reactive:                         # сток: избыток уходит
        cols.append((f"out_{m}", {m: -1.0}))
    n = len(cols)
    c = np.zeros(n + 1)
    c[-1] = -1.0                               # максимизируем t
    A, b = [], []
    for m in reactive:
        row = np.zeros(n + 1)
        for j, (_, col) in enumerate(cols):
            row[j] = col.get(m, 0.0)
        row[-1] = 1.0                          # t − net_m ≤ 0
        A.append(row)
        b.append(0.0)
    A_eq = [np.append(np.ones(n), 0.0)]   # нормировка по ВСЕМ столбцам: приток и сток тоже
    b_eq = [1.0]
    res = linprog(c, A_ub=np.array(A), b_ub=np.array(b), A_eq=np.array(A_eq), b_eq=np.array(b_eq),
                  bounds=[(0, None)] * (n + 1), method="highs")
    if not res.success:
        return None    # несовместность или неограниченность — дефект постановки, а не «запас 0»
    return round(float(res.x[-1]), 10)


def best(net: dict) -> tuple:
    names = [r["name"] for r in net["reactions"]]
    out = (tuple(), -1.0)
    for k in range(1, len(names) + 1):
        for comb in itertools.combinations(names, k):
            if not cra.closed_raf(net, comb):
                continue
            mg = margin(net, comb)
            if mg is not None and mg > out[1]:
                out = (comb, mg)
    return out


def with_inert(net: dict) -> dict:
    c = copy.deepcopy(net)
    c["food"] = list(net["food"]) + ["zz"]
    c["molecules"] = list(net["molecules"]) + ["zz"]
    return c


def selftest() -> int:
    bad = []
    all_nets = nets()
    for name, net in all_nets.items():
        comb, mg = best(net)
        if not comb:
            continue
        if mg <= 0:
            bad.append(f"S1 {name}: ожидался положительный запас, получено {mg}")
        inert = best(with_inert(net))[1]
        if abs(inert - mg) > 1e-9:
            bad.append(f"S2 {name}: инертная молекула сдвинула запас {mg} → {inert}")
        if mg > 1.0 + 1e-9:
            bad.append(f"S3 {name}: запас больше 1 ({mg}) — нормировка врёт")
    zero = {"food": ["f"], "molecules": ["f", "a"],
            "reactions": [{"name": "r1", "inputs": ["f"], "outputs": ["a"],
                           "catalysts": ["f"], "inhibitors": []}]}
    # «a» производится, но не потребляется, «f» только потребляется: притока еды хватает, запас > 0
    if margin(zero, ["r1"]) <= 0:
        bad.append(f"S4 расходующая сеть обязана иметь положительный запас при притоке, дала "
                   f"{margin(zero, ['r1'])}")
    if bad:
        print("SLACK_MARGIN_SELFTEST_FAILED")
        for x in bad:
            print("  " + x)
        return 1
    print("slack_margin selftest passed")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    print("SLACK_MARGIN: t* — равномерное производство на единицу потока реакций (с притоком еды и стоком)")
    for name, net in nets().items():
        comb, mg = best(net)
        if not comb:
            print(f"  {name}: замкнутых RAF нет")
            continue
        inert = best(with_inert(net))[1]
        print(f"  {name}: t* = {mg:.4f} | набор {list(comb)} | с инертной молекулой {inert:.4f}")
    print("SLACK_MARGIN: t* > 0 по Гордану (10.1007/BF01442864); t* = 0 имеет сертификат-свидетеля; "
          "имя величины — радиус робастной допустимости (10.1016/j.ejor.2021.04.035)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
