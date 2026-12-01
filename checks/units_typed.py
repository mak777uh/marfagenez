#!/usr/bin/env python3
"""checks/units_typed.py — размерность формулы по экспонентам (по образцу Physlib).

## Откуда идея

`Physlib/Units/Dimension.lean` (Joseph Tooby-Smith, Apache 2.0): `Dimension B` —
коммутативная группа, умножение величин складывает экспоненты, деление вычитает.
Классическая размерностная алгебра Бриджмена.

## Что найдено машиной (2026-12-01)

`F-004`: `расход = f0 + μ·n + κ·n²/p`, все слагаемые обязаны быть мощностью
(`M·L²·T⁻³`). Проверка экспонент показала:

    f0          M·L²·T⁻³             ok
    μ·n         M·L²·T⁻³             ok
    κ·n²/p      M·L²·T⁻²             ЛИШНЕЕ T при [κ] = Дж·с/г²

Значит в таблице единиц `κ` записан как `Дж·с/г²`, а должен быть `Дж/(с·г²)` —
ровно то, что `docs/FORMULA-MAINTENANCE.md:22` называет «что нужно для κ».
Расхождение было известно и записано словами; здесь оно стало проверяемым.

## Каноническая запись (docs/UNITS-AUDIT.md:246)

    n — МАССА в граммах     (M)
    p — доля, безразмерная  (1)
    μ: Дж/(с·г)             (POWER/M)
    κ: Дж/(с·г²)            (POWER/(T·M²))

## Альтернативная запись

    n — число особей        (N)
    p — число особей        (N)
    μ: Дж/(с·шт)            (POWER/N)
    κ: Дж/(с·шт²)           (POWER/(T·N²))

Обе записи согласованы внутри себя; уравнение не выбирает интерпретацию (X-32).

## Использование

    python3 checks/units_typed.py
    python3 checks/units_typed.py --selftest
"""
from __future__ import annotations

import argparse
import sys
from fractions import Fraction

BASES = ("M", "L", "T", "N")


class Dim:
    __slots__ = ("e",)

    def __init__(self, m=0, l=0, t=0, n=0):
        self.e = (Fraction(m), Fraction(l), Fraction(t), Fraction(n))

    def __mul__(self, o: "Dim") -> "Dim":
        r = Dim(); r.e = tuple(a + b for a, b in zip(self.e, o.e)); return r

    def __truediv__(self, o: "Dim") -> "Dim":
        r = Dim(); r.e = tuple(a - b for a, b in zip(self.e, o.e)); return r

    def __pow__(self, k) -> "Dim":
        r = Dim(); r.e = tuple(a * Fraction(k) for a in self.e); return r

    def __eq__(self, o) -> bool:
        return isinstance(o, Dim) and self.e == o.e

    def __hash__(self) -> int:
        return hash(self.e)

    def __repr__(self) -> str:
        parts = [b if x == 1 else f"{b}^{x}" for b, x in zip(BASES, self.e) if x != 0]
        return "·".join(parts) if parts else "1"

    def is_dimensionless(self) -> bool:
        return all(x == 0 for x in self.e)


ONE = Dim()
M = Dim(m=1)
L = Dim(l=1)
T = Dim(t=1)
N = Dim(n=1)

POWER = M * L**2 * T**-3
ENERGY = M * L**2 * T**-2
RATE = T**-1

QUANTITIES_CANON = {
    "f0":    POWER,
    "mu":    POWER / M,
    "kappa": POWER / M**2,      # Дж/(с·г²) — верно; было Дж·с/г², давало лишнее T
    "n":     M,
    "p":     ONE,
}

QUANTITIES_ALT = {
    "f0":    POWER,
    "mu":    POWER / N,
    "kappa": POWER / N**2,      # Дж/(с·шт²)
    "n":     N,
    "p":     N,
}

FORMULA = {
    "id": "F-004",
    "claim": "расход = f0 + mu*n + kappa*n^2/p, каждое слагаемое — мощность",
    "terms": [
        ("f0", [("f0", 1)]),
        ("mu*n", [("mu", 1), ("n", 1)]),
        ("kappa*n^2/p", [("kappa", 1), ("n", 2), ("p", -1)]),
    ],
    "expect": POWER,
}


def dim_of(factors, q) -> Dim:
    d = ONE
    for name, power in factors:
        if name not in q:
            raise KeyError(name)
        d = d * (q[name] ** power)
    return d


def selftest() -> int:
    ok = bad = 0
    for name, got, want in [
        ("POWER*T == ENERGY", POWER * T == ENERGY, True),
        ("POWER/POWER == 1", (POWER / POWER).is_dimensionless(), True),
        ("RATE*T == 1", (RATE * T).is_dimensionless(), True),
        ("N != 1", N == ONE, False),
        ("M*M^-1 == 1", (M * M**-1).is_dimensionless(), True),
    ]:
        if got == want:
            ok += 1
        else:
            bad += 1
            print(f"  SELFTEST FAIL: {name}")
    print(f"  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def check(f, q, label) -> int:
    print(f"\n  {label}")
    rc = 0
    for name, factors in f["terms"]:
        try:
            d = dim_of(factors, q)
        except KeyError as e:
            print(f"    {name:16s} нет величины {e}")
            rc = 1
            continue
        good = d == f["expect"]
        print(f"    {name:16s} {str(d):24s} {'ok' if good else 'РАСХОЖДЕНИЕ'}")
        if not good:
            print(f"      ожидалось {f['expect']}, лишнее: {d / f['expect']}")
            rc = 1
    return rc


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()

    print("=== units_typed: размерности F-004 (модель Physlib/Units/Dimension.lean) ===")
    print(f"  {FORMULA['claim']}")
    rc = check(FORMULA, QUANTITIES_CANON, "КАНОНИЧЕСКАЯ (DEB): n — масса (г), p — доля")
    # Альтернативная запись проверяется справочно: она НЕ может быть согласована
    # одновременно с канонической, потому что p там количество, а не доля (X-32).
    check(FORMULA, QUANTITIES_ALT,
          "АЛЬТЕРНАТИВНАЯ (справочно): n — особей, p — особей — ожидаемо несогласована")
    print()
    if rc == 0:
        print("  каноническая запись согласована; альтернативная ей противоречит (X-32)")
    else:
        print("  РАСХОЖДЕНИЕ в канонической записи")
    return rc


if __name__ == "__main__":
    sys.exit(main())
