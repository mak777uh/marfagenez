#!/usr/bin/env python3
"""checks/repair_polynomials.py — полиномы ремонта точными дробями и проба дискретизации.

Задача `CODE-2026-0012`; запись — `P-110`; предрегистрация, которую это
ревизует — `research/closure-world/DESIGN.md` §13.9 (`B-P1`).

## Что объявлено в предреге и что здесь с этим делается

`DESIGN.md` §13.9 (`B-P1`) объявляет как **предсказание**:

    E[T_fail] * delta_R = 5/6 (m=3), 13/12 (m=4), 77/60 (m=5)     при k = 2

Это в точности `sum_{j=k}^{m} 1/j` при `k = 2`, то есть предел **выключенной**
петли «ремонт чинит ремонт» (`rho = 0`). Предсказание, которое не может
провалиться, — не проверка замыкания, а запись арифметики модели. Прибор
печатает вместо тождества **форму зависимости**:

    E[T_fail]*delta_R = sum_{n=k}^{m} sum_{j=n}^{m} r^(j-n) * (n-1)!/j!,
    r = rho/delta_R,

через рекурсию `Delta_n = 1/n + (r/n)*Delta_{n+1}`, `Delta_{m+1} = 0`, где
`E[T]*delta_R = sum_{n=k}^{m} Delta_n`.

## Что прибор обязан доказать числом

1. **`r = 0` даёт ровно `5/6`, `13/12`, `77/60`** для `k = 2`, `m = 3..5` — это
   КОНТРОЛЬ реализации, а не результат: при выключенной петле сумма
   гармоническая и провалиться не может.
2. **Степень по `r` равна `m - k`, старший коэффициент `(k-1)!/m!`** — как
   свойство для всех пар `(k, m)`, а не как записанная строка.
3. **Замкнутая сумма совпадает с решением линейной системы**
   `n*Delta_n - r*Delta_{n+1} = 1`, `Delta_{m+1} = 0`, которое считается
   независимо (исключение Гаусса точными дробями): сумма и система — два
   разных счёта одного и того же.
4. **Проба дискретизации**: точное дискретное значение при `delta_R = 0.01`
   НЕ совпадает с непрерывным пределом. Прибор считает и печатает оба: если
   он округлит их до одного, «верное число по неверной причине» пройдёт
   незамеченным (урок `D-Q6`).

## Чего прибор НЕ делает

* Не выдаёт пару из `DESIGN.md` §13.9 (`83.416` против `83.333`) за
  воспроизведённую: там названа пара чисел, но не назван ни переход, ни
  параметры цепи, поэтому пара помечается `not_reproducible_from_tree`, а
  прибор печатает СВОЮ пару с объявленными правилами шага.
* Не считает минимальные/неприводимые наборы: это другая задача
  (`CODE-2026-0013`).

## Использование

    python3 checks/repair_polynomials.py
    python3 checks/repair_polynomials.py --selftest
    python3 checks/repair_polynomials.py --table
    python3 checks/repair_polynomials.py --k 2 --m 5 --r 3
    python3 checks/repair_polynomials.py --json

Код возврата: 0 — все пробы прошли; 1 — контроль не сошёлся.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from fractions import Fraction

#: Шаг дискретизации из `DESIGN.md` §13.9.
DELTA_R = Fraction(1, 100)

#: Пары (k, m), на которых проверяется функция коэффициентов.
PAIRS = tuple((k, m) for k in (2, 3, 4) for m in range(k, k + 3))

#: Ряд по r для печати.
R_SERIES = (Fraction(0), Fraction(1, 3), Fraction(1), Fraction(3), Fraction(5))

#: Контроль реализации: значения при r = 0, то есть `sum_{j=k}^{m} 1/j`.
RHO_ZERO = {
    (2, 3): Fraction(5, 6),
    (2, 4): Fraction(13, 12),
    (2, 5): Fraction(77, 60),
    (3, 4): Fraction(1, 3) + Fraction(1, 4),
    (3, 5): Fraction(1, 3) + Fraction(1, 4) + Fraction(1, 5),
    (3, 6): Fraction(1, 3) + Fraction(1, 4) + Fraction(1, 5) + Fraction(1, 6),
}

#: Пара из `DESIGN.md` §13.9 — названа в предреге, но без правил шага.
DESIGN_PAIR = {"discrete": 83.416, "continuous": 83.333}


# ---------------------------------------------------------------------------
# Замкнутая форма
# ---------------------------------------------------------------------------

def deltas(k: int, m: int) -> dict:
    """`Delta_n` для `n = k..m` как полиномы по `r` (списки коэффициентов).

    Рекурсия `Delta_n = 1/n + (r/n)*Delta_{n+1}` идёт сверху вниз от
    `Delta_{m+1} = 0`. `Delta_n` — вклад состояния `n` в сумму; сама
    `E[T]*delta_R` есть СУММА `Delta_n` по `n = k..m` (иначе при `r = 0`
    вышло бы `1/k`, а не `sum 1/j`).
    """
    if not (1 <= k <= m):
        raise ValueError(f"нужно 1 <= k <= m, получено k={k}, m={m}")
    out = {}
    delta = [Fraction(0)]  # Delta_{m+1}
    for n in range(m, k - 1, -1):
        # Delta_n = 1/n + (r/n)*Delta_{n+1}
        shifted = [Fraction(0)] + [c / n for c in delta]
        delta = [Fraction(1, n)] + [Fraction(0)] * (len(shifted) - 1)
        for power, c in enumerate(shifted):
            if power < len(delta):
                delta[power] += c
            else:
                delta.append(c)
        while len(delta) > 1 and delta[-1] == 0:
            delta.pop()
        out[n] = list(delta)
    return out


def _add(a: list, b: list) -> list:
    size = max(len(a), len(b))
    total = [Fraction(0)] * size
    for index, value in enumerate(a):
        total[index] += value
    for index, value in enumerate(b):
        total[index] += value
    while len(total) > 1 and total[-1] == 0:
        total.pop()
    return total


def coefficients(k: int, m: int) -> list:
    """Коэффициенты `E[T]*delta_R` по `r`: сумма `Delta_n` по `n = k..m`."""
    table_n = deltas(k, m)
    total = [Fraction(0)]
    for n in range(k, m + 1):
        total = _add(total, table_n[n])
    return total


def evaluate(k: int, m: int, r: Fraction) -> Fraction:
    """Значение полинома в точке, точными дробями."""
    total = Fraction(0)
    for power, c in enumerate(coefficients(k, m)):
        total += c * r ** power
    return total


def closed_sum(k: int, m: int, r: Fraction) -> Fraction:
    """Тот же полином прямой двойной суммой — второй счёт, не рекурсия."""
    total = Fraction(0)
    for n in range(k, m + 1):
        for j in range(n, m + 1):
            total += r ** (j - n) * Fraction(math.factorial(n - 1), math.factorial(j))
    return total


# ---------------------------------------------------------------------------
# Независимый счёт: решение линейной системы
# ---------------------------------------------------------------------------

def solve_deltas(k: int, m: int, r: Fraction) -> dict:
    """`Delta_n` из системы `n*Delta_n - r*Delta_{n+1} = 1`, `Delta_{m+1} = 0`.

    Исключение Гаусса точными дробями — общий код, а не подстановка: иначе это
    был бы тот же счёт, что рекурсия.
    """
    size = m - k + 2
    rows = []
    for index, n in enumerate(range(k, m + 1)):
        row = [Fraction(0)] * size
        row[index] = Fraction(n)
        if index + 1 < size - 1:
            row[index + 1] = -r
        row[-1] = Fraction(1)
        rows.append(row)
    last = [Fraction(0)] * size          # Delta_{m+1} = 0
    last[size - 2] = Fraction(1)
    rows.append(last)

    for col in range(size - 1):
        pivot = None
        for row in range(col, size):
            if rows[row][col] != 0:
                pivot = row
                break
        if pivot is None:
            continue
        rows[col], rows[pivot] = rows[pivot], rows[col]
        scale = rows[col][col]
        rows[col] = [value / scale for value in rows[col]]
        for row in range(size):
            if row != col and rows[row][col] != 0:
                factor = rows[row][col]
                rows[row] = [a - factor * b for a, b in zip(rows[row], rows[col])]
    return {n: rows[n - k][-1] for n in range(k, m + 1)}


# ---------------------------------------------------------------------------
# Дискретизация: шаг против предела
# ---------------------------------------------------------------------------

def discrete_rho_zero(k: int, m: int, delta: Fraction) -> Fraction:
    """Точное дискретное `E[T]*delta` при `rho = 0`, шаг `delta`.

    Правило шага объявлено здесь: за шаг длины `delta` каждый из `n` модулей
    отказывает независимо, поэтому вероятность «ни один не отказал» равна
    `(1-delta)^n`, а ожидание до первого отказа — `1/(1-(1-delta)^n)` шагов.
    Гибель — уход ниже `k`, значит шаги складываются:

        E[T]*delta = sum_{n=k}^{m} delta / (1 - (1-delta)^n).
    """
    total = Fraction(0)
    for n in range(k, m + 1):
        total += delta / (1 - (1 - delta) ** n)
    return total


def continuous_rho_zero(k: int, m: int) -> Fraction:
    """Непрерывный предел того же: `sum_{n=k}^{m} 1/n`."""
    total = Fraction(0)
    for n in range(k, m + 1):
        total += Fraction(1, n)
    return total


# ---------------------------------------------------------------------------
# Пробы
# ---------------------------------------------------------------------------

def checks() -> dict:
    """Все проверки: r=0, степень, старший коэффициент, система, дискретизация."""
    failures: list = []

    rho_zero = {}
    for (k, m), expected in sorted(RHO_ZERO.items()):
        got = evaluate(k, m, Fraction(0))
        rho_zero[f"k={k},m={m}"] = {"expected": str(expected), "got": str(got),
                                    "ok": got == expected}
        if got != expected:
            failures.append(f"r=0: k={k}, m={m}: получено {got}, объявлено {expected}")

    shape = {}
    for k, m in PAIRS:
        coeffs = coefficients(k, m)
        degree = len(coeffs) - 1
        leading = coeffs[-1]
        expected_leading = Fraction(math.factorial(k - 1), math.factorial(m))
        ok = degree == m - k and leading == expected_leading
        shape[f"k={k},m={m}"] = {"degree": degree, "expected_degree": m - k,
                                 "leading": str(leading),
                                 "expected_leading": str(expected_leading), "ok": ok}
        if not ok:
            failures.append(
                f"форма: k={k}, m={m}: степень {degree} вместо {m - k}, "
                f"старший {leading} вместо {expected_leading}")

    agreement = {}
    for k, m in PAIRS:
        for r in R_SERIES:
            a = evaluate(k, m, r)
            b = closed_sum(k, m, r)
            c = sum(solve_deltas(k, m, r).values(), Fraction(0))
            ok = a == b == c
            if not ok:
                failures.append(
                    f"счета разошлись: k={k}, m={m}, r={r}: рекурсия {a}, "
                    f"сумма {b}, система {c}")
            agreement[f"k={k},m={m},r={r}"] = {"recursion": str(a), "sum": str(b),
                                               "system": str(c), "ok": ok}

    delta = DELTA_R
    discrete = discrete_rho_zero(2, 3, delta)
    continuous = continuous_rho_zero(2, 3)
    discretization = {
        "delta": str(delta),
        "k": 2, "m": 3,
        "discrete_edelta": str(discrete),
        "continuous_edelta": str(continuous),
        "discrete_et": float(discrete / delta),
        "continuous_et": float(continuous / delta),
        "difference_edelta": str(discrete - continuous),
        "ok": discrete != continuous,
        "design_pair": DESIGN_PAIR,
        "design_pair_status": "not_reproducible_from_tree",
    }
    if discrete == continuous:
        failures.append("дискретизация: дискретное совпало с непрерывным — "
                        "прибор не различает режимы")

    return {"failures": failures, "rho_zero": rho_zero, "shape": shape,
            "agreement": agreement, "discretization": discretization}


def table(k: int, m: int) -> str:
    """Таблица коэффициентов и ряд по r."""
    coeffs = coefficients(k, m)
    lines = [f"  k={k}, m={m}: степень {len(coeffs) - 1} (объявлено {m - k}), "
             f"старший {coeffs[-1]} (объявлено (k-1)!/m! = "
             f"{Fraction(math.factorial(k - 1), math.factorial(m))})"]
    terms = " + ".join(f"{c}*r^{p}" if p else str(c) for p, c in enumerate(coeffs))
    lines.append(f"    E[T]*delta_R = {terms}")
    lines.append("    r: " + "  ".join(f"{r} -> {evaluate(k, m, r)}" for r in R_SERIES))
    return "\n".join(lines)


def report(data: dict, verbose: bool = True) -> int:
    print()
    print("=== repair_polynomials: полиномы ремонта точными дробями "
          "(CODE-2026-0012) ===")
    print("  формула: E[T]*delta_R = sum_{n=k}^{m} sum_{j=n}^{m} "
          "r^(j-n)*(n-1)!/j!,  r = rho/delta_R")
    if verbose:
        for k, m in ((2, 3), (2, 4), (2, 5)):
            print(table(k, m))
    z = data["rho_zero"]
    print(f"\n  контроль r = 0: {sum(1 for v in z.values() if v['ok'])} из {len(z)} пар")
    for name, row in sorted(z.items()):
        if not row["ok"]:
            print(f"    RED {name}: получено {row['got']}, объявлено {row['expected']}")
    sh = data["shape"]
    print(f"  форма (степень m-k, старший (k-1)!/m!): "
          f"{sum(1 for v in sh.values() if v['ok'])} из {len(sh)} пар")
    ag = data["agreement"]
    print(f"  счета совпали (рекурсия = сумма = решение системы): "
          f"{sum(1 for v in ag.values() if v['ok'])} из {len(ag)} точек")
    d = data["discretization"]
    print("\n  проба дискретизации (правило шага объявлено в docstring):")
    print(f"    delta_R = {d['delta']}, k = {d['k']}, m = {d['m']}")
    print(f"    дискретное  E[T]*delta_R = {d['discrete_edelta']}  ->  "
          f"E[T] = {d['discrete_et']:.3f}")
    print(f"    непрерывное E[T]*delta_R = {d['continuous_edelta']}  ->  "
          f"E[T] = {d['continuous_et']:.3f}")
    print(f"    разница {d['difference_edelta']}: прибор различает режимы, "
          "а не округляет их")
    print(f"    пара из DESIGN.md §13.9 ({d['design_pair']['discrete']} против "
          f"{d['design_pair']['continuous']}): {d['design_pair_status']}")
    if data["failures"]:
        print(f"\nREPAIR_POLYNOMIALS_RED: провалов {len(data['failures'])}")
        for failure in data["failures"]:
            print(f"  - {failure}")
        return 1
    print("\nREPAIR_POLYNOMIALS_OK: r = 0 воспроизводит контроль, форма и счета "
          "подтверждены, дискретное отличено от непрерывного")
    return 0


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------

def selftest() -> int:
    ok = bad = 0

    def check(name, condition, detail=""):
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  проба ok — {name}" + (f"\n         {detail}" if detail else ""))
        else:
            bad += 1
            print(f"  ПРОВАЛ — {name}" + (f"\n         {detail}" if detail else ""))

    vals = {m: evaluate(2, m, Fraction(0)) for m in (3, 4, 5)}
    check("selftest_rho_zero_exact: k=2, m=3..5 даёт 5/6, 13/12, 77/60",
          (vals[3], vals[4], vals[5])
          == (Fraction(5, 6), Fraction(13, 12), Fraction(77, 60)),
          f"{vals[3]}, {vals[4]}, {vals[5]}")

    shape_ok = all(
        len(coefficients(k, m)) - 1 == m - k
        and coefficients(k, m)[-1] == Fraction(math.factorial(k - 1), math.factorial(m))
        for k, m in PAIRS)
    check("selftest_leading_coefficient: степень m-k и старший (k-1)!/m! "
          "на всех парах", shape_ok, f"пар {len(PAIRS)}")

    agree = all(evaluate(k, m, r) == closed_sum(k, m, r)
                == sum(solve_deltas(k, m, r).values(), Fraction(0))
                for k, m in PAIRS for r in R_SERIES)
    check("selftest_three_sums_agree: рекурсия = двойная сумма = решение системы",
          agree, f"точек {len(PAIRS) * len(R_SERIES)}")

    delta = DELTA_R
    discrete = discrete_rho_zero(2, 3, delta)
    continuous = continuous_rho_zero(2, 3)
    check("selftest_discretization_red: подмена дискретного непрерывным краснеет",
          discrete != continuous and abs(float(discrete - continuous)) > 1e-4,
          f"дискретное {float(discrete):.6f} против непрерывного "
          f"{float(continuous):.6f}")

    wrong = all(coefficients(k, m)[-1]
                == Fraction(math.factorial(k - 1), math.factorial(m + 1))
                for k, m in PAIRS)
    check("selftest_wrong_leading_is_visible: (k-1)!/(m+1)! не проходит проверку",
          not wrong, "подмена знаменателя замечена")

    data = checks()
    check("selftest_checks_clean: полный прогон проверок без провалов",
          not data["failures"], f"провалов {len(data['failures'])}")

    print(f"\n  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--table", action="store_true", help="таблица коэффициентов")
    ap.add_argument("--k", type=int, default=2)
    ap.add_argument("--m", type=int, default=5)
    ap.add_argument("--r", default=None, help="значение r (дробь: 0, 1/3, 3, 5)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--value", action="store_true",
                    help="напечатать РОВНО одно число E[T]*delta_R при заданных k, m, r — "
                         "машинная форма для checks/prereg_cells.py --verify (правило R7: "
                         "команда контроля обязана печатать одно число, иначе не объявлено, "
                         "какое из чисел контроль)")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.value:
        # Ровно одна строка stdout и ничего больше: это контракт R7.
        r_value = Fraction(args.r) if args.r is not None else Fraction(0)
        print(evaluate(args.k, args.m, r_value))
        return 0

    if args.r is not None:
        r = Fraction(args.r)
        print(table(args.k, args.m))
        print(f"  при r = {r}: E[T]*delta_R = {evaluate(args.k, args.m, r)}")
        return 0

    data = checks()
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
        return 1 if data["failures"] else 0
    return report(data, verbose=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
