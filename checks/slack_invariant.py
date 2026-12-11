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

    def expect(label: str, got, want, tol: float = 1e-6) -> None:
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
    # S20-S21: стенд `Q-SLACK-BED` — сеть действительно замкнута, и жёсткость монотонна.
    gen_net = generated_net(3, 3, 1)
    gen_names = [r["name"] for r in gen_net["reactions"]]
    if not cra.closed_raf(gen_net, gen_names):
        bad.append("S20: сгенерированная кольцевая сеть не замкнута — стенд пуст")
    cells = [(n, pr, co) for n in (3, 4) for pr, co in ((1, 1), (2, 1), (3, 1), (3, 2), (4, 1), (1, 2))]
    empty = [(n, pr, co) for n, pr, co in cells if bed_row(n, pr, co)[1] is None]
    if empty:
        bad.append(f"S21: на стенде есть сети без замкнутого RAF: {empty}")
    # S22 NEGATIVE: стенд обязан печатать вердикт о переносе, а не молчать о нём.
    verdict = bed([])  # печатает строку вердикта
    if verdict != 0:
        bad.append("S22: стенд не собрался (rc != 0)")

    # S18-S19: разрешающая способность по оси «жёсткость связи».
    if not (eps_rel(family_matrix(0.0)) > eps_rel(family_matrix(0.5)) > eps_rel(family_matrix(1.0))):
        bad.append("S18 NEGATIVE: eps_rel не убывает по жёсткости связи на семействе")
    if abs(eps_rel(family_matrix(0.0)) - 1.0) > 1e-9:
        bad.append(f"S19: при theta = 0 ожидалась 1.0, получено {eps_rel(family_matrix(0.0))}")

    # S11-S15: eps_rel — та же четвёрка инвариантностей плюс границы и чувствительность.
    base_rel = eps_rel(base)
    expect("S11 одна реакция", eps_rel(np.array([[1.0]])), 1.0)
    expect("S12 цикл", eps_rel(np.array([[1.0, -1.0], [-1.0, 1.0]])), 0.0)
    expect("S13 нулевая строка", eps_rel(with_zero_row), base_rel)
    expect("S14 нулевой столбец", eps_rel(with_zero_col), base_rel)
    expect("S15 масштаб x7", eps_rel(base * 7.0), base_rel)
    if not (-1.0 <= base_rel <= 1.0):
        bad.append(f"S16: eps_rel вне [-1, 1]: {base_rel}")
    tight_rel = eps_rel(np.array([[1.0, -0.99], [-0.99, 1.0]]))
    free_rel = eps_rel(np.array([[1.0, 0.0], [0.0, 1.0]]))
    if not (tight_rel < free_rel):
        bad.append(f"S17 NEGATIVE: eps_rel не различает жёсткую ({tight_rel}) и свободную ({free_rel}) связь")

    # S10: счётчик различия обязан видеть вырожденность.
    if distinct_count([0.0, 0.0, 1.0]) != 2 or distinct_count([0.0, 0.0]) != 1:
        bad.append("S10: счётчик различия не отличает вырожденный набор значений")

    if bad:
        print("SLACK_INVARIANT_SELFTEST_FAILED")
        for line in bad:
            print("  " + line)
        return 1
    print(f"SLACK_INVARIANT_SELFTEST: 22 ok, 0 bad (eps* на пробной матрице {plain:.4f})")
    return 0


def imbalance_matrix(S: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Разложение стехиометрии на производство и потребление: `S = P - C`, обе матрицы неотрицательны."""
    A = normalise_rows(S)
    return np.maximum(A, 0.0), np.maximum(-A, 0.0)


def family_matrix(theta: float) -> np.ndarray:
    """Две реакции, каждая потребляет чужой продукт: `[[1, -theta], [-theta, 1]]`.

    `theta = 0` — связи нет (каждая реакция свободна), `theta = 1` — жёсткая связь (поток идёт по циклу).
    Семейство не зависит от репозиторных сетей и показывает, есть ли у меры разрешающая способность по той
    самой оси, которую `Q-SLACK` называет жёсткостью связи.
    """
    return np.array([[1.0, -theta], [-theta, 1.0]])


def eps_rel(S: np.ndarray) -> float | None:
    """`eps_rel`: наибольший равномерный ОТНОСИТЕЛЬНЫЙ избыток производства на вид.

    Условие: для каждой молекулы набора `(prot - cons) / (prot + cons) >= eps`, то есть
    `(S v)_m >= eps * sum_j |S_mj| v_j`. Величина безразмерная (отношение), поэтому не зависит ни от общей
    шкалы стехиометрии, ни от единиц отдельной молекулы; ноль означает «производство равно потреблению»
    (жёсткая связь), единица — «потребления нет вовсе» (свободная связь).
    """
    if S.size == 0:
        return None
    # Молекулы набора — те, что набор ПРОИЗВОДИТ: строка без единого положительного коэффициента это
    # ресурс из среды (еда), и включать её в меру значит мерить запас еды, а не связность набора.
    keep = [i for i in range(S.shape[0]) if np.any(S[i, :] > 0)]
    if not keep:
        return None
    A = normalise_rows(S[keep, :])
    # Неучаствующая реакция — нулевой столбец: она не часть химии набора, и без выбрасывания нормировка
    # sum v = 1 уходила бы в неё целиком, делая меру равной 1 (это и был провал первой редакции).
    cols = [j for j in range(A.shape[1]) if np.any(np.abs(A[:, j]) > 0)]
    A = A[:, cols]
    n = A.shape[1]
    if n == 0:
        return None
    A_abs = np.abs(A)                                # |S_mj| — знаменатель относительного избытка
    ones = np.ones(n)

    # Поток обязан быть положительным на КАЖДОЙ реакции: иначе оптимизатор сгоняет всё на одну реакцию,
    # виды без потока выпадают из минимума (их знаменатель равен нулю), и мера даёт 1 на любой сети.
    # Это нашёл стенд цикла 1239; семейство 2x2 дефект скрывало — там каждый вид задет обеими реакциями.
    floor = 1.0 / (100.0 * n)

    def feasible(eps: float) -> bool:
        # A v - eps * |A| v >= 0  <=>  -(A - eps*|A|) v <= 0
        M = -(A - eps * A_abs)
        res = linprog(np.zeros(n), A_ub=M, b_ub=np.zeros(A.shape[0]),
                      A_eq=ones.reshape(1, -1), b_eq=np.array([1.0]),
                      bounds=[(floor, None)] * n, method="highs")
        return bool(res.success)

    lo, hi = -1.0, 1.0
    if not feasible(lo):
        return None
    if feasible(hi):
        return 1.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if feasible(mid):
            lo = mid
        else:
            hi = mid
    return round(lo, 8)


def eps_rel_of(net: dict, names) -> float | None:
    chosen = reactions_of(net, names)
    if not chosen:
        return None
    S, _ = matrix(chosen)
    return eps_rel(S)


def generated_net(n: int, producers: int, consumers: int) -> dict:
    """Кольцевая сеть с ЗАМКНУТЫМ RAF и управляемой жёсткостью (цикл 1239, `Q-SLACK-BED`).

    Виды: еда `f` и кольцо `a1..an`. На каждый вид `a_i` приходится `producers` реакций `f -> a_i`
    (катализатор — следующий вид кольца) и `consumers` реакций `a_i -> a_{i+1}`. Все коэффициенты
    единичные: язык сетей репозитория не умеет дробную стехиометрию, поэтому жёсткость задаётся ОТНОШЕНИЕМ
    `theta = consumers / producers`, а не дробным коэффициентом. При равномерном потоке относительный
    избыток каждого вида равен `(producers - consumers) / (producers + consumers)`, то есть ровно
    `(1 - theta)/(1 + theta)` при `theta = consumers/producers` — это и проверяется прогоном.
    """
    if n < 2 or producers < 1 or consumers < 1:
        raise ValueError("нужно n >= 2, producers >= 1, consumers >= 1")
    mols = ["f"] + [f"a{i}" for i in range(1, n + 1)]
    reactions = []
    for i in range(1, n + 1):
        nxt = f"a{i % n + 1}"
        cur = f"a{i}"
        for k in range(producers):
            reactions.append({"name": f"p{i}_{k}", "inputs": ["f"], "outputs": [cur],
                              "catalysts": [nxt], "inhibitors": []})
        for k in range(consumers):
            reactions.append({"name": f"c{i}_{k}", "inputs": [cur], "outputs": [nxt],
                              "catalysts": [nxt], "inhibitors": []})
    return {"food": ["f"], "molecules": mols, "reactions": reactions}


def bed_row(n: int, producers: int, consumers: int) -> tuple[float, float | None]:
    """`(theta, eps_rel)` для сгенерированной кольцевой сети."""
    net = generated_net(n, producers, consumers)
    names = [r["name"] for r in net["reactions"]]
    theta = consumers / producers
    if cra.closed_raf(net, names):
        return theta, eps_rel_of(net, names)
    return theta, None


def distinct_count(values: list[float]) -> int:
    # Сколько разных значений выдала мера: вырожденность — свойство меры, а не регресс гейта.
    return len({round(v, 6) for v in values})


def bed(argv: list[str]) -> int:
    """Стенд `Q-SLACK-BED`: кольцевые сети с замкнутым RAF, лестница по жёсткости.

    Вердикт стенда не «формула верна», а «стенд собран и мера измерена»: цикл 1239 показал, что перенос
    `(1-theta)/(1+theta)` с семейства 2x2 на кольцо НЕ происходит, и это результат, а не поломка прибора.
    Поэтому стенд печатает обе величины и прямо говорит, подтвердился перенос или нет.
    """
    print("SLACK_BED: кольцевые сети с замкнутым RAF; theta = consumers/producers; "
          "кандидат (1-theta)/(1+theta)")
    bad: list[str] = []
    rows: list[tuple[int, int, int, float, float | None, float]] = []
    for n in (3, 4):
        for producers, consumers in ((1, 1), (2, 1), (3, 1), (3, 2), (4, 1), (1, 2)):
            theta, got = bed_row(n, producers, consumers)
            want = (1.0 - theta) / (1.0 + theta)
            rows.append((n, producers, consumers, theta, got, want))
            print(f"  n={n} p={producers} c={consumers}: theta={theta:.4f} eps_rel={got} "
                  f"| кандидат {want:.4f}")
            if got is None:
                bad.append(f"n={n} p={producers} c={consumers}: eps_rel не посчитан")
    if bad:
        print("SLACK_BED_RED:")
        for line in bad:
            print("  " + line)
        return 1
    hits = [r for r in rows if r[4] is not None and abs(r[4] - r[5]) <= 1e-6]
    thetas = sorted({round(r[3], 6) for r in rows})
    spread = max(r[4] for r in rows if r[4] is not None) - min(r[4] for r in rows if r[4] is not None)
    print(f"SLACK_BED_VERDICT: сетей {len(rows)}, точек по theta {len(thetas)}, "
          f"совпало с кандидатом {len(hits)} из {len(rows)}, разброс значений {spread:.4f}")
    if len(hits) * 2 < len(rows):
        print("SLACK_BED_TRANSFER: не подтверждён — формула (1-theta)/(1+theta) остаётся свойством семейства 2x2 "
              "(docs/FINDING-2072.md)")
    else:
        print("SLACK_BED_TRANSFER: подтверждён")
    print("SLACK_BED_GREEN: стенд собран, замкнутый RAF у каждой сети, мера измерена")
    return 0


def main(argv: list[str]) -> int:
    if "--bed" in argv:
        return bed(argv)
    if "--selftest" in argv:
        return selftest()
    sweep = "--sweep" in argv
    print("SLACK_INVARIANT: eps* — запас внутри набора, нормированный на единичный суммарный поток")
    broken: list[str] = []
    values: list[float] = []
    rel_values: list[float] = []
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
        rel = eps_rel_of(net, comb)
        rel_inert = eps_rel_of(with_inert(net), comb)
        rel_idle = eps_rel_of(with_idle_reaction(net, comb), list(comb) + ["idle_0"])
        rel_scaled = eps_rel(S * 7.0) if (S := matrix(reactions_of(net, comb))[0]) is not None else None
        print(f"  {name}: eps* = {eps:.4f} | eps_rel = {rel} | набор {sorted(comb)} "
              f"| инертная молекула {rel_inert} | неучаствующая реакция {rel_idle} | масштаб x7 {rel_scaled}")
        rel_values.append(rel)
        if rel is None:
            broken.append(f"{name}: eps_rel не посчитан")
        else:
            if rel_inert is None or abs(rel_inert - rel) > 1e-6:
                broken.append(f"{name}: инертная молекула сдвинула eps_rel {rel} -> {rel_inert}")
            if rel_idle is None or abs(rel_idle - rel) > 1e-6:
                broken.append(f"{name}: неучаствующая реакция сдвинула eps_rel {rel} -> {rel_idle}")
            if rel_scaled is None or abs(rel_scaled - rel) > 1e-6:
                broken.append(f"{name}: общая шкала сдвинула eps_rel {rel} -> {rel_scaled}")
            if not (-1.0 - 1e-9 <= rel <= 1.0 + 1e-9):
                broken.append(f"{name}: eps_rel вне [-1, 1]: {rel}")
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
    ladder = [(theta, eps_rel(family_matrix(theta))) for theta in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)]
    print("SLACK_INVARIANT_FAMILY: " + " | ".join(f"theta={th:.1f} eps_rel={v:.4f}" for th, v in ladder))
    values_ok = all(v is not None for _, v in ladder)
    if values_ok:
        drops = all(a[1] >= b[1] - 1e-9 for a, b in zip(ladder, ladder[1:]))
        if not drops:
            broken.append("семейство: eps_rel не убывает с ростом жёсткости связи")
    else:
        broken.append("семейство: eps_rel не посчитан на части лестницы")
    rel_distinct = distinct_count(rel_values)
    print(f"SLACK_INVARIANT_GREEN: сетей {seen}, инвариантности держатся на каждой "
          f"(инертная молекула, неучаствующая реакция, общая шкала){tail}")
    print(f"SLACK_INVARIANT_REL: eps_rel различных значений {rel_distinct} из {len(rel_values)} "
          f"({', '.join('%.4f' % v if v is not None else 'None' for v in rel_values)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
