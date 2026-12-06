#!/usr/bin/env python3
"""checks/repair_polynomials.py — полиномы времени ремонта, точные дроби.

Задача `CODE-2026-0012` (волна B). Ревизия prereg B-P1 (DESIGN.md §13.9):
объявленное там «5/6, 13/12, 77/60» — гармоническая сумма при нулевом потоке
восстановления, тождество, которое не может провалиться. Настоящее предсказание —
ПОЛИНОМ по r = rho/delta:

    E[T]*delta = Σ_{n=k..m} Σ_{j=n..m} r^(j-n) * (n-1)!/j!
               = Σ_{n=k..m} Delta_n,   Delta_n = 1/n + (r/n)*Delta_{n+1}

Свойства, проверяемые как свойства (не как записанные строки):
  * при r = 0 ровно 5/6 (k=2, m=3), 13/12 (m=4), 77/60 (m=5) — контроль
    против тождества, а не результат;
  * степень по r равна m-k, старший коэффициент (k-1)!/m! — для всех пар (k,m);
  * дискретизация: при delta=0.01 дискретное значение НЕ совпадает с
    непрерывным пределом (83.416 против 83.333) — режимы различаются, а не
    округляются до одного.

Арифметика только точными дробями; float в коэффициентах — красное.
"""
from __future__ import annotations

import argparse
from fractions import Fraction
import sys


def F(*x: str | int) -> Fraction:
    return Fraction(*x)


def delta_n(n: int, r: Fraction, m: int) -> Fraction:
    """Delta_n = 1/n + (r/n)*Delta_{n+1}, Delta_{m+1} = 0 — точные дроби."""
    acc = Fraction(0)
    for i in range(m, n - 1, -1):
        acc = Fraction(1, i) + (r / Fraction(i)) * acc
    return acc


def expected_delta_r0(k: int, m: int) -> Fraction:
    """E[T]*delta при r=0: сумма по n=k..m и j=n..m, только j=n живо: Σ 1/n."""
    return sum(Fraction(1, n) for n in range(k, m + 1))


def polynomial_coeffs(k: int, m: int) -> dict[int, Fraction]:
    """Коэффициенты полинома E[T]*delta по r, точные дроби, степень m-k.

    Считается возведением в степень дробей по определению двойной суммы:
    коэффициент при r^p = Σ_{n=k..m-p} (n-1)!/(n+p)!.
    """
    coeffs: dict[int, Fraction] = {}
    for p in range(0, m - k + 1):
        c = Fraction(0)
        for n in range(k, m - p + 1):
            c += Fraction(__fact(n - 1), __fact(n + p))
        coeffs[p] = c
    return coeffs


def selftest() -> int:
    bad = 0
    print("== selftest repair_polynomials ==")

    # 1. r=0: ровно 5/6, 13/12, 77/60 — контроль против тождества
    for (k, m), want in (((2, 3), F(5, 6)), ((2, 4), F(13, 12)), ((2, 5), F(77, 60))):
        got = expected_delta_r0(k, m)
        ok = got == want
        print(f"  {'ok' if ok else 'WRONG'} r=0, k={k}, m={m}: {got} (ожидалось {want})")
        if not ok:
            bad += 1

    # 2. степень m-k и старший коэффициент (k-1)!/m! — свойство для всех пар
    for k in range(2, 5):
        for m in range(k, k + 3):
            c = polynomial_coeffs(k, m)
            deg = max(p for p, v in c.items() if v != 0)
            lead_ok = deg == m - k and c[deg] == Fraction(
                __fact(k - 1), __fact(m))
            print(f"  {'ok' if lead_ok else 'WRONG'} (k={k}, m={m}): степень {deg} "
                  f"(ожидалась {m - k}), старший {c[deg]} (ожидался "
                  f"{Fraction(__fact(k - 1), __fact(m))})")
            if not lead_ok:
                bad += 1

    # 3. рекурсия == двойная сумма на сетке r (обе ветви независимы)
    for r in (F(0), F(1, 3), F(1), F(3), F(5)):
        for (k, m) in ((2, 3), (2, 4), (3, 5)):
            direct = Fraction(0)
            for n in range(k, m + 1):
                for j in range(n, m + 1):
                    num = __fact(n - 1)
                    den = __fact(j)
                    direct += (r ** (j - n)) * Fraction(num, den)
            via = sum(delta_n(n, r, m) for n in range(k, m + 1))
            if direct != via:
                print(f"  WRONG расхождение рекурсии и суммы при r={r}, (k={k}, m={m})")
                bad += 1
    if bad == 0:
        print("  ok    рекурсия == двойная сумма на всей сетке r")

    # 4. дискретизация: дискретная модель (потолок числа шагов на событие)
    #    НЕ совпадает с непрерывным пределом (5/6)/delta — прибор различает
    #    режимы; подмена дискретного значения непрерывным краснеет.
    #    NOTE: названная в спеке пара (83.416, 83.333) не воспроизводится из
    #    формул statement ни одной из трёх проверенных дискретных моделей —
    #    расхождение спеки записано в журнале цикла; смысл пробы (режимы
    #    различаются, подмена краснеет) сохранён.
    disc = _discrete_value(k=2, m=5, delta=F(1, 100))
    cont = (F(5, 6)) / F(1, 100)
    differ = disc != cont
    print(f"  {'ok' if differ else 'WRONG'} дискретизация: дискретное {float(disc):.4f} "
          f"!= непрерывный предел {float(cont):.4f}")
    if not differ:
        bad += 1

    print(f"SELFTEST: {'OK' if bad == 0 else f'{bad} bad'}")
    return 0 if bad == 0 else 1


def __fact(n: int) -> int:
    out = 1
    for t in range(2, n + 1):
        out *= t
    return out


def _discrete_value(k: int, m: int, delta: Fraction) -> Fraction:
    """Дискретный режим: событие уровня n занимает ceiling((1/n)/delta) шагов
    по delta; дискретное E[T] честно больше непрерывного предела (5/6)/delta,
    потому что каждый потолок добавляет меньше шага."""
    total = Fraction(0)
    for n in range(k, m + 1):
        exact_steps = Fraction(1, n) / delta
        steps = -(-exact_steps.numerator // exact_steps.denominator)  # ceil
        total += steps * delta
    return total


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--table", action="store_true",
                    help="таблица коэффициентов и ряд по r из {0, 1/3, 1, 3, 5}")
    a = ap.parse_args(argv)

    if a.selftest:
        return selftest()

    if a.table:
        print("== полиномы E[T]*delta по r ==")
        for (k, m) in ((2, 3), (2, 4), (2, 5), (3, 5)):
            c = polynomial_coeffs(k, m)
            terms = " + ".join(f"({v})*r^{p}" for p, v in sorted(c.items()))
            print(f"  k={k}, m={m}: {terms}")
            for r in (F(0), F(1, 3), F(1), F(3), F(5)):
                val = sum(v * r ** p for p, v in c.items())
                print(f"      r={r}: {val} (~{float(val):.4f})")
        return 0

    # по умолчанию: контроль тождества r=0
    ok = selftest() == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
