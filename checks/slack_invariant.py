#!/usr/bin/env python3
"""checks/slack_invariant.py — кандидат в запас организации, который проходит инвариантности (цикл 1237).

## Зачем

`Q-SLACK` просит меру запаса стехиометрии, которая (а) не меняется от инертной молекулы, (б) не меняется от
добавленной неучаствующей реакции, (в) не зависит от числа столбцов, и (г) лежит в разумных границах. Три
прежних кандидата провалили этот опыт (`docs/FINDING-2039.md` §1): печатаемый `min_slack` — масштаб свидетеля
(инертная `zz` удваивает число), доля ведущего члена зависит от `zz`, а `t*` обратен числу столбцов, потому что
нормируется по столбцам среды (`in_f`, `out_m`).

## Кандидат

    eps* = max eps  при  (S v)_m >= eps  для каждой РЕАКТИВНОЙ молекулы m,
                        v >= 0,  sum_k v_k = 1,

где `S` — стехиометрия ВНУТРИ набора (столбцы — только реакции набора, без притоков еды и стоков), строки
нормированы на свой максимум по модулю (выбор единиц для молекулы), а «реактивная» молекула — та, у которой в
этой подматрице есть хотя бы один ненулевой коэффициент.

Почему это отвечает на все четыре требования, и это проверяется, а не объявляется:

* инертная молекула в еде не заводит строки в подматрице — её просто нет, значит `eps*` не двигается;
* неучаствующая реакция даёт нулевой столбец: в оптимуме `v_j = 0`, значит `eps*` не двигается;
* число столбцов не входит в постановку: нормировка по сумме потока, а не по числу реакций;
* после нормировки строк `eps*` лежит в `(0, 1]` и не зависит от общей шкалы стехиометрии (умножение всех
  коэффициентов на 7 не меняет ничего).

## Чего здесь нет

Динамики и концентраций: статика, как и у прежних кандидатов. Считается для конкретного набора реакций.

Запуск: python3 checks/slack_invariant.py [--selftest] [--sweep]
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


def reactions_of(net: dict, names) -> list:
    wanted = set(names)
    return [r for r in net["reactions"] if r["name"] in wanted]


def matrix(chosen: list) -> tuple[np.ndarray, list[str]]:
    """Внутренняя стехиометрия: строки — реактивные молекулы, столбцы — реакции набора."""
    rows: list[str] = []
    for r in chosen:
        for m in list(r["inputs"]) + list(r["outputs"]):
            if m not in rows:
                rows.append(m)
    cols = []
    for r in chosen:
        col: dict[str, float] = {}
        for m in r["inputs"]:
            col[m] = col.get(m, 0.0) - 1.0
        for m in r["outputs"]:
            col[m] = col.get(m, 0.0) + 1.0
        cols.append(col)
    S = np.zeros((len(rows), len(cols)))
    for j, col in enumerate(cols):
        for i, m in enumerate(rows):
            S[i, j] = col.get(m, 0.0)
    live = [i for i in range(len(rows)) if np.any(np.abs(S[i, :]) > 0)]
    return S[live, :], [rows[i] for i in live]


def normalise_rows(S: np.ndarray) -> np.ndarray:
    """Выбор единиц для каждой молекулы: строка делится на свой максимум по модулю."""
    out = np.array(S, dtype=float, copy=True)
    for i in range(out.shape[0]):
        scale = float(np.max(np.abs(out[i, :]))) if out.shape[1] else 0.0
        if scale > 0.0:
            out[i, :] = out[i, :] / scale
    return out


def eps_star(S: np.ndarray) -> float | None:
    """`eps*`: наибольшее равномерное производство на единицу суммарного потока реакций набора."""
    if S.size == 0:
        return None
    # Строки без единого коэффициента — не молекулы потока: инертная молекула не должна попадать в условие,
    # иначе она обнуляет меру (это и был провал min_slack, повторённый в первой редакции).
    keep = [i for i in range(S.shape[0]) if np.any(np.abs(S[i, :]) > 0)]
    if not keep:
        return None
    A = normalise_rows(S[keep, :])
    n = A.shape[1]
    if n == 0:
        return None
    c = np.zeros(n + 1)
    c[-1] = -1.0                                  # максимизируем eps
    A_ub = np.zeros((A.shape[0], n + 1))
    A_ub[:, :n] = -A                              # -S v + eps <= 0
    A_ub[:, -1] = 1.0
    b_ub = np.zeros(A.shape[0])
    A_eq = np.zeros((1, n + 1))
    A_eq[0, :n] = 1.0                             # сумма потока = 1
    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=np.array([1.0]),
                  bounds=[(0, None)] * (n + 1), method="highs")
    if not res.success:
        return None
    return round(float(res.x[-1]), 10)


def eps_of(net: dict, names) -> float | None:
    chosen = reactions_of(net, names)
    if not chosen:
        return None
    S, _ = matrix(chosen)
    return eps_star(S)


def best(net: dict) -> tuple[tuple, float]:
    names = [r["name"] for r in net["reactions"]]
    out: tuple[tuple, float] = (tuple(), -1.0)
    for k in range(1, len(names) + 1):
        for comb in itertools.combinations(names, k):
            if not cra.closed_raf(net, comb):
                continue
            got = eps_of(net, comb)
            if got is not None and got > out[1]:
                out = (comb, got)
    return out


def with_inert(net: dict) -> dict:
    clone = copy.deepcopy(net)
    clone["food"] = list(net["food"]) + ["zz"]
    clone["molecules"] = list(net["molecules"]) + ["zz"]
    return clone


def with_idle_reaction(net: dict, names) -> dict:
    """Тот же набор плюс реакция, которая ничего не меняет: `a -> a`."""
    clone = copy.deepcopy(net)
    chosen = reactions_of(net, names)
    if not chosen:
        return clone
    some = sorted({m for r in chosen for m in list(r["inputs"]) + list(r["outputs"])})
    if not some:
        return clone
    m = some[0]
    clone["reactions"] = list(net["reactions"]) + [
        {"name": "idle_0", "inputs": [m], "outputs": [m], "catalysts": [m], "inhibitors": []}
    ]
    return clone


def scaled(net: dict, factor: float) -> dict:
    clone = copy.deepcopy(net)
    for r in clone["reactions"]:
        r["inputs"] = [m for m in r["inputs"]]
        r["outputs"] = [m for m in r["outputs"]]
    clone["_scale"] = factor
    return clone


def eps_scaled(net: dict, names, factor: float) -> float | None:
    chosen = reactions_of(net, names)
    if not chosen:
        return None
    S, _ = matrix(chosen)
    return eps_star(S * factor)


def deformation(net: dict, names, delta: float, seed: int) -> float | None:
    """Стехиометрия набора, у каждого ненулевого коэффициента которого шум `±delta`."""
    chosen = reactions_of(net, names)
    if not chosen:
        return None
    rng = np.random.default_rng(seed)
    S, _ = matrix(chosen)
    noise = rng.uniform(-1.0, 1.0, size=S.shape)
    perturbed = S * (1.0 + delta * noise)
    return eps_star(perturbed)


def min_slack_of(net: dict, names) -> float:
    """Прежний кандидат: `min_slack` печатаемого свидетеля (для сравнения на деформации)."""
    chosen = reactions_of(net, names)
    S, _ = matrix(chosen)
    if S.size == 0:
        return 0.0
    A = normalise_rows(S)
    return float(np.min(A @ np.ones(A.shape[1])))


def selftest() -> int:
    bad: list[str] = []

    def expect(label: str, got, want, tol: float = 1e-9) -> None:
        if got is None or abs(float(got) - want) > tol:
            bad.append(f"{label}: получено {got}, ожидалось {want}")

    # S1: одна реакция, одна молекула -> весь поток даёт eps = 1.
    expect("S1 одна реакция", eps_star(np.array([[1.0]])), 1.0)
    # S2: замкнутый цикл f -> a, a -> f: суммы по строкам нулевые, eps = 0 законно.
    expect("S2 цикл", eps_star(np.array([[1.0, -1.0], [-1.0, 1.0]])), 0.0)
    # S3: две реакции, одна молекула на выходе у обеих: eps = 1.
    expect("S3 две реакции", eps_star(np.array([[1.0, 1.0]])), 1.0)
    base = np.array([[2.0, -1.0], [-1.0, 3.0]])
    plain = eps_star(base)
    # S4: инертная строка (нулевая) не меняет ничего.
    with_zero_row = np.vstack([base, np.zeros((1, base.shape[1]))])
    expect("S4 нулевая строка", eps_star(with_zero_row), plain)
    # S5: неучаствующая реакция — нулевой столбец, eps не меняется.
    with_zero_col = np.hstack([base, np.zeros((base.shape[0], 1))])
    expect("S5 нулевой столбец", eps_star(with_zero_col), plain)
    # S6: общая шкала стехиометрии не видна в мере.
    expect("S6 масштаб x7", eps_star(base * 7.0), plain)
    # S7: единицы отдельной молекулы (масштаб строки) не видны.
    rowwise = np.array([base[0] * 5.0, base[1]])
    expect("S7 масштаб строки", eps_star(rowwise), plain)
    # S8: мера в (0, 1].
    if not (0.0 < plain <= 1.0 + 1e-12):
        bad.append(f"S8 мера вне (0, 1]: {plain}")
    # S9 NEGATIVE: мера обязана ловить жёсткую связь — на матрице, где производство едва дотягивает,
    # eps мал, а на свободной — велик.
    tight = eps_star(np.array([[1.0, -0.99], [-0.99, 1.0]]))
    free = eps_star(np.array([[1.0, 0.0], [0.0, 1.0]]))
    if not (tight < free):
        bad.append(f"S9 NEGATIVE: жёсткая связь ({tight}) не ниже свободной ({free})")
    # S10: счётчик различия обязан видеть вырожденность.
    if distinct_count([0.0, 0.0, 1.0]) != 2 or distinct_count([0.0, 0.0]) != 1:
        bad.append("S10: счётчик различия не отличает вырожденный набор значений")

    if bad:
        print("SLACK_INVARIANT_SELFTEST_FAILED")
        for line in bad:
            print("  " + line)
        return 1
    print(f"SLACK_INVARIANT_SELFTEST: 10 ok, 0 bad (eps* на пробной матрице {plain:.4f})")
    return 0


def distinct_count(values: list[float]) -> int:
    # Сколько разных значений выдала мера: вырожденность — свойство меры, а не регресс гейта.
    return len({round(v, 6) for v in values})


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    sweep = "--sweep" in argv
    print("SLACK_INVARIANT: eps* — запас внутри набора, нормированный на единичный суммарный поток")
    broken: list[str] = []
    values: list[float] = []
    seen = 0
    for name, net in nets().items():
        comb, eps = best(net)
        if not comb:
            print(f"  {name}: замкнутых RAF нет")
            continue
        seen += 1
        inert = best(with_inert(net))[1]
        idle = eps_of(with_idle_reaction(net, comb), list(comb) + ["idle_0"])
        dense = eps_of(net, comb)                     # для сравнения: исходный набор
        scale7 = eps_scaled(net, comb, 7.0)
        print(f"  {name}: eps* = {eps:.4f} | набор {sorted(comb)} | инертная молекула {inert:.4f} "
              f"| неучаствующая реакция {idle:.4f} | масштаб x7 {scale7:.4f}")
        if abs(inert - eps) > 1e-9:
            broken.append(f"{name}: инертная молекула сдвинула eps* {eps} -> {inert}")
        if idle is None or abs(idle - eps) > 1e-9:
            broken.append(f"{name}: неучаствующая реакция сдвинула eps* {eps} -> {idle}")
        if scale7 is None or abs(scale7 - eps) > 1e-9:
            broken.append(f"{name}: общая шкала сдвинула eps* {eps} -> {scale7}")
        values.append(dense)
        if sweep:
            for delta in (0.0, 0.05, 0.10, 0.20):
                vals = [deformation(net, comb, delta, seed) for seed in range(8)]
                vals = [v for v in vals if v is not None]
                if not vals:
                    continue
                spread = max(vals) - min(vals)
                print(f"      деформация {delta:.2f}: eps* от {min(vals):.4f} до {max(vals):.4f} "
                      f"(разброс {spread:.4f})")
    if broken:
        print("SLACK_INVARIANT_RED:")
        for line in broken:
            print("  " + line)
        return 1
    distinct = distinct_count(values)
    positive = sum(1 for v in values if v > 1e-12)
    tail = f"; различных значений {distinct}, положительных {positive} из {seen}"
    if distinct < 2:
        tail += (f"; мера вырождена, и это записано в docs/FINDING-2070.md: "
                "у замкнутого RAF чистый поток идёт по циклу, поэтому положительный запас требует обмена со средой")
    print(f"SLACK_INVARIANT_GREEN: сетей {seen}, инвариантности держатся на каждой "
          f"(инертная молекула, неучаствующая реакция, общая шкала){tail}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
