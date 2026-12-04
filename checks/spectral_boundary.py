#!/usr/bin/env python3
"""checks/spectral_boundary.py — прибор спектральной границы поддержания.

Задача `CODE-2026-0014`; разбор — `docs/audit/2026-12-04-SPECTRAL-BOUNDARY-REVIEW.md`.

## Что объявлено (сеть)

Циклическая сеть из `n` компонент: компонент `j` получает `a[j-1] * v[j-1]` от
предшественника и теряет `d[j] * v[j]`, индексы по кругу. Матрица (Метцлер):

    M[j][j]   = -d[j]                 (потеря)
    M[j][j-1] =  a[j-1]               (приток от предшественника по кругу)

Уравнение на собственное значение по строке `j` даёт `(L + d[j]) v[j] = a[j-1] v[j-1]`;
перемножение по кругу — `П(L + d[j]) = П a[j]`, то есть тождество

    det(xI - M) = П_j (x + d[j]) - П_j a[j]        (любое n, точные дроби)

Прибор не верит этому тождеству на слово: он считает `det(xI - M)` **вторым,
независимым** способом — точным определителем по подмножествам строк/столбцов на
полиномах с дробными коэффициентами — и сверяет с произведением. Расхождение
означает, что сеть не чисто циклическая (см. `not_applicable`).

## Что считается вердиктом

Вердикт — по **спектральной абсциссе** `ro = max Re L` (Перронов корень
неразложимой матрицы Метцлера), и только по ней:

    Пa > Пd  <->  ro > 0   ->  sustains
    Пa = Пd  <->  ro = 0   ->  boundary   (ровно на границе, трансверсально)
    Пa < Пd  <->  ro < 0   ->  dies

Граница `Пa = Пd` верна при **любых положительных** `d`, не только при равных.
Почему найденный корень — именно `max Re`: `ro` — простое вещественное
собственное значение и `ro > min_j M[j][j] = -max_j d[j]`; на интервале
`(-max d, +inf)` все множители `(x + d[j])` положительны, значит
`p(x) = П(x+d[j]) - Пa` строго возрастает, `p(-max d + 0) = -Пa < 0`, и корень там
ровно один. Он и есть `ro`. Корень ищется **точной рациональной бисекцией** с
сертификатом `p(lo) < 0 < p(hi)`; ширина печатается.

## Что НЕ вердикт (и прибор печатает это с явной пометкой)

- `det M`: `det M = (-1)^n (Пd - Пa)`, знак зависит от чётности `n`.
  `n=4, d=(2,1,4,1), a=(1,1,1,3)` -> `det = +5` при `ro = -0.307234` (гибнет);
  `n=3, d=(1,2,4), a=(3,3,3)` -> `det = +19` при `ro = +0.900034` (растёт).
  Один знак — разные исходы. Ноль `det` при этом информативен: `det = 0 <-> Пa = Пd`.
- `max|L|`: `n=3, a=(0.5,0.5,0.5), d=1` -> `ro = -0.5`, а `max|L| = 1.322876`.
- Вне чисто циклической структуры (есть само-производство `b[j] > 0` на диагонали)
  критерия `Пa = Пd` нет: вердикт — `not_applicable`, а не число.

## Два вердикта рядом, без выбора «правильного»

Прибор печатает **два** вердикта одной пары строк и не решает, какой верен:
спектральный (`Пa = Пd`) и аддитивный — наш закон поддержания
`income - maintenance >= dr * rc` (`docs/FINDING-176.md:15`,
`laws/Medium/DeathLaw.lean:67-68`, `checks/paper_numbers.py:82`). Это разные
вопросы: спектральный — про знак `max Re L` сети, аддитивный — про пошаговый
баланс узла. В аддитивном по умолчанию **объявлено** `income := a[j]`,
`maintenance := d[j]` (поузловое чтение той же сети); `dr` и `rc` задаются
флагами, без них аддитивного числа не печатается вовсе (никаких молчаливых
значений по умолчанию).

## Запуск

    python3 checks/spectral_boundary.py
    python3 checks/spectral_boundary.py --table
    python3 checks/spectral_boundary.py --a 4,1 --d 2 --dr 1 --rc 1/2
    python3 checks/spectral_boundary.py --a 1,1,1 --d 2,2,2 --self-production 6/5
    python3 checks/spectral_boundary.py --selftest
    python3 checks/spectral_boundary.py --selftest --plant maxabs      # обязан покраснеть
    python3 checks/spectral_boundary.py --selftest --plant detsign     # обязан покраснеть
    python3 checks/spectral_boundary.py --selftest --plant equald      # обязан покраснеть
    python3 checks/spectral_boundary.py --selftest --plant ignore-self # обязан покраснеть
"""
from __future__ import annotations

import argparse
import sys
from fractions import Fraction as F
from functools import reduce

TOL = F(1, 10 ** 13)
F0 = F(0)
F1 = F(1)


# --------------------------------------------------------------------------- полиномы
# Полином — список коэффициентов по возрастанию степени, коэффициенты — точные дроби.


def _trim(p: list[F]) -> list[F]:
    q = list(p)
    while len(q) > 1 and q[-1] == 0:
        q.pop()
    return q


def poly_add(u: list[F], v: list[F]) -> list[F]:
    out = [F0] * max(len(u), len(v))
    for i, c in enumerate(u):
        out[i] += c
    for i, c in enumerate(v):
        out[i] += c
    return _trim(out)


def poly_mul(u: list[F], v: list[F]) -> list[F]:
    out = [F0] * (len(u) + len(v) - 1)
    for i, cu in enumerate(u):
        if cu:
            for j, cv in enumerate(v):
                out[i + j] += cu * cv
    return _trim(out)


def poly_eval(p: list[F], x: F) -> F:
    acc = F0
    for c in reversed(p):
        acc = acc * x + c
    return acc


def poly_repr(p: list[F]) -> str:
    out = ""
    for i in range(len(p) - 1, -1, -1):
        c = p[i]
        if c == 0:
            continue
        neg = c < 0
        mag = -c if neg else c
        head = ("-" if neg else "") if not out else (" - " if neg else " + ")
        if i == 0:
            body = str(mag)
        elif i == 1:
            body = "x" if mag == 1 else str(mag) + "x"
        else:
            body = "x^" + str(i) if mag == 1 else str(mag) + "x^" + str(i)
        out += head + body
    return out or "0"


def poly_det(matrix: list[list[list[F]]]) -> list[F]:
    """Точный определитель матрицы полиномов (ДП по подмножествам столбцов).

    Независимая от тождества `det(xI - M) = П(x+d) - Пa` дорога: знаковое
    разложение по перестановкам считается по маскам, `O(2^n n^2)`, без факториала.
    """
    n = len(matrix)
    if n == 0:
        return [F1]
    dp: dict[int, list[F]] = {0: [F1]}
    full = (1 << n) - 1
    for mask in range(full + 1):
        cur = dp.get(mask)
        if cur is None:
            continue
        row = bin(mask).count("1")
        if row == n:
            continue
        for col in range(n):
            if mask >> col & 1:
                continue
            higher = bin(mask >> (col + 1)).count("1")
            term = poly_mul(cur, matrix[row][col])
            if higher % 2:
                term = [-c for c in term]
            key = mask | (1 << col)
            dp[key] = poly_add(dp[key], term) if key in dp else term
    return dp[full]


def numeric_roots(coeffs: list[float]) -> list[complex]:
    """Корни многочлена (по возрастанию степеней), Durand-Kerner, без numpy.

    Нужны только для справки (`max|L|` и численная перепроверка `max Re`); вердикт
    от них не зависит и считается точными дробями.
    """
    n = len(coeffs) - 1
    if n < 1:
        return []
    lead = coeffs[n]
    mon = [c / lead for c in coeffs]

    def pv(z: complex) -> complex:
        acc = 0j
        for c in reversed(mon):
            acc = acc * z + c
        return acc

    roots = [(0.4 + 0.9j) ** k for k in range(n)]
    for _ in range(800):
        new = []
        for i, z in enumerate(roots):
            num = pv(z)
            den = 1 + 0j
            for j, w in enumerate(roots):
                if i != j:
                    den *= z - w
            new.append(z - num / (den if den != 0 else 1e-12 + 0j))
        done = max(abs(new[i] - roots[i]) for i in range(n)) < 1e-16
        roots = new
        if done:
            break
    return roots


# --------------------------------------------------------------------------- сеть


def parse_frac(tok: str) -> F:
    return F(tok.strip())


def parse_list(text: str, n: int | None = None) -> list[F]:
    vals = [parse_frac(t) for t in text.replace(";", ",").split(",") if t.strip()]
    if n is not None and len(vals) == 1:
        vals = vals * n
    return vals


class Cycle:
    """Объявленная сеть: `a` (притоки), `d` (потери), `b` (само-производство)."""

    def __init__(self, a, d, self_production=None):
        self.a = [F(x) for x in a]
        self.d = [F(x) for x in d]
        n = len(self.a)
        if n != len(self.d):
            raise ValueError("a и d разной длины")
        if n < 2:
            raise ValueError("нужно n >= 2")
        self.b = [F0] * n if self_production is None else [F(x) for x in self_production]
        if len(self.b) != n:
            raise ValueError("b не той длины")
        if any(x <= 0 for x in self.a):
            raise ValueError("требуется a[j] > 0")
        if any(x <= 0 for x in self.d):
            raise ValueError("требуется d[j] > 0")
        if any(x < 0 for x in self.b):
            raise ValueError("требуется b[j] >= 0")
        self.n = n

    @property
    def cyclic(self) -> bool:
        return all(x == 0 for x in self.b)

    def __str__(self) -> str:
        s = "n=%d  d=(%s)  a=(%s)" % (
            self.n,
            ", ".join(str(x) for x in self.d),
            ", ".join(str(x) for x in self.a),
        )
        if not self.cyclic:
            s += "  b=(%s)" % ", ".join(str(x) for x in self.b)
        return s


def matrix_poly(net: Cycle) -> list[list[list[F]]]:
    """`xI - M` как матрица полиномов."""
    n = net.n
    rows = []
    for j in range(n):
        row = []
        for col in range(n):
            if col == j:
                row.append([net.d[j] - net.b[j], F1])          # x + d[j] - b[j]
            elif col == (j - 1) % n:
                row.append([-net.a[(j - 1) % n]])              # -a[j-1]
            else:
                row.append([F0])
        rows.append(row)
    return rows


def char_poly_product(net: Cycle) -> list[F]:
    """`П(x + d[j]) - Пa` — тождество для чисто циклической сети."""
    p = [F1]
    for dj in net.d:
        p = poly_mul(p, [dj, F1])
    p[0] -= reduce(lambda x, y: x * y, net.a, F1)
    return _trim(p)


def perron_bracket(p: list[F], net: Cycle) -> tuple[F, F]:
    """Точный отрезок `[lo, hi]` с `p(lo) < 0 < p(hi)` вокруг Перронова корня."""
    prod_a = reduce(lambda x, y: x * y, net.a, F1)
    prod_d = reduce(lambda x, y: x * y, net.d, F1)
    if prod_a == prod_d:
        if poly_eval(p, F0) != 0:
            raise AssertionError("p(0) != 0 при Пa = Пd")
        return F0, F0
    if prod_a > prod_d:                                    # корень > 0
        lo, hi = F0, F1
        while poly_eval(p, hi) <= 0:
            hi *= 2
    else:                                                  # корень в (-max d, 0)
        hi = F0
        if poly_eval(p, hi) <= 0:
            raise AssertionError("p(0) не положителен при Пa < Пd")
        step = F(1, 2)
        lo = -max(net.d) + step
        while poly_eval(p, lo) >= 0:
            step /= 2
            lo = -max(net.d) + step
    while hi - lo > TOL:
        mid = (lo + hi) / 2
        if poly_eval(p, mid) > 0:
            hi = mid
        else:
            lo = mid
    return lo, hi


# --------------------------------------------------------------------------- измерение


def measure(net: Cycle) -> dict:
    """Всё, что прибор знает о сети; вердикт считается отдельно, из этих чисел."""
    n = net.n
    prod_a = reduce(lambda x, y: x * y, net.a, F1)
    prod_d = reduce(lambda x, y: x * y, net.d, F1)
    p_prod = char_poly_product(net)
    p_det = poly_det(matrix_poly(net))
    identity = p_prod == p_det
    det_m = ((-1) ** n) * p_det[0]                          # det M = (-1)^n * p(0)
    roots = numeric_roots([float(c) for c in p_det])
    max_re = max((r.real for r in roots), default=float("nan"))
    max_abs = max((abs(r) for r in roots), default=float("nan"))
    rho_lo = rho_hi = None
    if identity:
        rho_lo, rho_hi = perron_bracket(p_prod, net)
    rho = None if rho_lo is None else float((rho_lo + rho_hi) / 2)
    return {
        "net": net,
        "n": n,
        "a": net.a,
        "d": net.d,
        "b": net.b,
        "cyclic": net.cyclic,
        "prod_a": prod_a,
        "prod_d": prod_d,
        "diff": prod_a - prod_d,
        "identity": identity,
        "p_prod": p_prod,
        "p_det": p_det,
        "det": det_m,
        "roots": roots,
        "max_re": max_re,
        "max_abs": max_abs,
        "rho_lo": rho_lo,
        "rho_hi": rho_hi,
        "rho": rho,
    }




def cross_check(m: dict) -> list[tuple[str, bool, str]]:
    """Внутренние сверки: два независимых пути обязаны сойтись."""
    out = []
    net = m["net"]
    out.append((
        "тождество det(xI-M) = П(x+d) - Пa",
        m["identity"] if m["cyclic"] else (not m["identity"]),
        "совпало" if m["identity"] else "разошлось (сеть не чисто циклическая)",
    ))
    out.append((
        "p(0) = Пd - Пa",
        poly_eval(m["p_prod"], F0) == m["prod_d"] - m["prod_a"],
        "точно",
    ))
    if m["cyclic"]:
        out.append((
            "det M = (-1)^n (Пd - Пa)",
            m["det"] == ((-1) ** m["n"]) * (m["prod_d"] - m["prod_a"]),
            "точно",
        ))
        lo, hi = m["rho_lo"], m["rho_hi"]
        sign_rho = 0 if lo == hi == F0 else (1 if lo > 0 else -1)
        sign_diff = 0 if m["diff"] == 0 else (1 if m["diff"] > 0 else -1)
        out.append((
            "знак ro = знак (Пa - Пd)",
            sign_rho == sign_diff,
            "ro %s" % ("= 0" if sign_rho == 0 else ("> 0" if sign_rho > 0 else "< 0")),
        ))
        out.append((
            "точный ro vs max Re из корней det(xI-M)",
            abs(m["rho"] - m["max_re"]) <= 1e-6,
            "|%.12f - %.12f| <= 1e-6" % (m["rho"], m["max_re"]),
        ))
        resid = max(abs(sum(c * r ** i for i, c in enumerate(m["p_prod"]))) for r in m["roots"])
        out.append((
            "корни det(xI-M) обнуляют П(x+d) - Пa",
            resid <= 1e-9,
            "невязка %.2e" % resid,
        ))
    return out


# --------------------------------------------------------------------------- вердикты
# `IMPL` — то, что прибор печатает как спектральный вердикт. `--plant` подменяет
# его на наивный прибор: так проверяется, что пробы краснеют поимённо.

VERDICT_TEXT = {
    "sustains": "sustains (ro > 0, растёт)",
    "boundary": "boundary (ro = 0, ровно на границе)",
    "dies": "dies (ro < 0, гибнет)",
    "not_applicable": "not_applicable (критерий Пa = Пd объявлен неприменимым)",
}


def verdict_correct(m: dict) -> str:
    """Вердикт по спектральной абсциссе. Точные дроби, никакого det и max|L|."""
    if not m["cyclic"] or not m["identity"]:
        return "not_applicable"
    if m["prod_a"] > m["prod_d"]:
        return "sustains"
    if m["prod_a"] == m["prod_d"]:
        return "boundary"
    return "dies"


def verdict_maxabs(m: dict) -> str:
    """ПОДЛОЖЕННЫЙ ДЕФЕКТ: судит по max|L| вместо max Re."""
    if not m["cyclic"]:
        return "not_applicable"
    return "sustains" if m["max_abs"] > 0 else "dies"


def verdict_equald(m: dict) -> str:
    """ПОДЛОЖЕННЫЙ ДЕФЕКТ: формула только для равных d, среднее вместо произведения."""
    if not m["cyclic"]:
        return "not_applicable"
    n = m["n"]
    mean_d = sum(m["d"], F0) / n
    rho = float(m["prod_a"]) ** (1.0 / n) - float(mean_d)
    if rho > 1e-12:
        return "sustains"
    if rho < -1e-12:
        return "dies"
    return "boundary"


def verdict_detsign(m: dict) -> str:
    """ПОДЛОЖЕННЫЙ ДЕФЕКТ: вердикт по знаку det M (зависит от чётности n)."""
    if not m["cyclic"]:
        return "not_applicable"
    if m["det"] > 0:
        return "sustains"
    if m["det"] < 0:
        return "dies"
    return "boundary"


def verdict_ignore_self(m: dict) -> str:
    """ПОДЛОЖЕННЫЙ ДЕФЕКТ: не замечает само-производство и печатает число."""
    if m["prod_a"] > m["prod_d"]:
        return "sustains"
    if m["prod_a"] == m["prod_d"]:
        return "boundary"
    return "dies"


DEFECTS = {
    "maxabs": verdict_maxabs,
    "equald": verdict_equald,
    "detsign": verdict_detsign,
    "ignore-self": verdict_ignore_self,
}

IMPL = verdict_correct


# --------------------------------------------------------------- аддитивный вердикт


def additive(income: F, maintenance: F, dr: F, rc: F) -> dict:
    """Наш закон поддержания: `income - maintenance >= dr * rc`, точные дроби."""
    surplus = F(income) - F(maintenance)
    need = F(dr) * F(rc)
    ok = surplus >= need
    return {
        "income": F(income),
        "maintenance": F(maintenance),
        "surplus": surplus,
        "dr": F(dr),
        "rc": F(rc),
        "need": need,
        "sustains": ok,
        "text": "поддержание" if ok else "не поддержание",
    }


def additive_network(net: Cycle, dr: F, rc: F) -> tuple[dict, list[dict]]:
    """Поузловое чтение той же сети: income := a[j], maintenance := d[j]."""
    rows = [additive(net.a[j], net.d[j], dr, rc) for j in range(net.n)]
    k = sum(1 for r in rows if r["sustains"])
    if k == net.n:
        summary = "поддержание (все %d из %d узлов)" % (k, net.n)
    elif k == 0:
        summary = "не поддержание (0 из %d узлов)" % net.n
    else:
        summary = "частично: %d из %d узлов" % (k, net.n)
    return {"summary": summary, "sustains": k == net.n, "rows": rows,
            "dr": F(dr), "rc": F(rc), "need": F(dr) * F(rc)}, rows


# --------------------------------------------------------------------------- печать


def rho_line(m: dict) -> str:
    if m["rho_lo"] is None:
        return "ro: критерием Пa = Пd не определён (сеть не чисто циклическая)"
    lo, hi = m["rho_lo"], m["rho_hi"]
    if lo == hi == F0:
        return "ro = max Re L (Перрон) = %+.6f   [точно: ro = 0]" % m["rho"]
    if lo == hi:
        return "ro = max Re L (Перрон) = %+.6f   [точно: %s]" % (m["rho"], lo)
    return "ro = max Re L (Перрон) = %+.6f   [точно в [%.12f, %.12f], ширина %.1e]" % (
        m["rho"], float(lo), float(hi), float(hi - lo))


def block(m: dict, verdict: str, add: dict | None) -> None:
    net = m["net"]
    print("сеть %s" % net)
    print("  Пa = %s   Пd = %s   Пa - Пd = %s" % (m["prod_a"], m["prod_d"], m["diff"]))
    print("  граница Пa = Пd : %s" % ("ДА, точно дробями" if m["diff"] == 0 else "нет (точно дробями)"))
    print("  det(xI - M) = %s" % poly_repr(m["p_det"]))
    print("  тождество det(xI - M) = П(x+d) - Пa : %s"
          % ("выполнено" if m["identity"] else "НАРУШЕНО"))
    print("  " + rho_line(m))
    print("  справка (НЕ вердикт): max|L| = %.6f   det M = %s   max Re из корней = %.6f"
          % (m["max_abs"], m["det"], m["max_re"]))
    print("  СПЕКТРАЛЬНЫЙ вердикт : %s" % VERDICT_TEXT[verdict])
    if add is None:
        print("  АДДИТИВНЫЙ   вердикт : не задано (нужны --dr и --rc: income - maintenance >= dr*rc)")
    else:
        print("  АДДИТИВНЫЙ   вердикт : %s   (income - maintenance >= dr*rc, dr*rc = %s)"
              % (add["summary"], add["need"]))
        for j, row in enumerate(add["rows"]):
            print("      узел %d: income=%s maintenance=%s -> income-maintenance=%s %s %s"
                  % (j + 1, row["income"], row["maintenance"], row["surplus"],
                     ">=" if row["sustains"] else "<", row["need"]))
    print("  (прибор не выбирает между вердиктами: спектральный — про знак max Re L сети,")
    print("   аддитивный — про пошаговый баланс узла; это разные вопросы)")
    print()


TABLE_HEAD = ("сеть", "Пa", "Пd", "ro = max Re", "det", "max|L|", "спектральный", "аддитивный")


def table(rows: list[tuple[dict, str, dict | None]]) -> None:
    cells = [TABLE_HEAD]
    for m, verdict, add in rows:
        net = m["net"]
        label = "n=%d d=(%s) a=(%s)" % (
            m["n"], ", ".join(str(x) for x in m["d"]), ", ".join(str(x) for x in m["a"]))
        if not m["cyclic"]:
            label += " b=(%s)" % ", ".join(str(x) for x in m["b"])
        cells.append((
            label,
            str(m["prod_a"]),
            str(m["prod_d"]),
            "-" if m["rho"] is None else "%+.6f" % m["rho"],
            str(m["det"]),
            "%.6f" % m["max_abs"],
            verdict,
            "не задано" if add is None else add["summary"],
        ))
    widths = [max(len(r[i]) for r in cells) for i in range(len(TABLE_HEAD))]
    for r in cells:
        print("  ".join(c.ljust(widths[i]) for i, c in enumerate(r)).rstrip())
    print()


# --------------------------------------------------------------------------- батарея


def battery() -> list[dict]:
    """Объявленные прогоны: случаи разбора `2026-12-04-SPECTRAL-BOUNDARY-REVIEW.md`."""
    return [
        {"a": "4,1", "d": "2,2"},
        {"a": "2,2", "d": "2,2"},
        {"a": "4,9/10", "d": "2,2"},
        {"a": "4,11/10", "d": "2,2"},
        {"a": "0.5,0.5,0.5", "d": "1,1,1"},
        {"a": "3,3,3", "d": "1,2,4"},
        {"a": "1,1,1,3", "d": "2,1,4,1"},
        {"a": "2,2,2,2", "d": "2,1,4,1"},
        {"a": "1/4,16", "d": "1,4"},
        {"a": "1,4", "d": "1,4"},
        {"a": "4,1", "d": "1,4"},
        {"a": "1,1,1", "d": "2,2,2", "b": "6/5,0,0"},
    ]


def net_from_spec(spec: dict) -> Cycle:
    a = parse_list(spec["a"])
    return Cycle(a, parse_list(spec["d"], len(a)),
                 parse_list(spec["b"], len(a)) if spec.get("b") else None)


# --------------------------------------------------------------------------- пробы


def _close(x: float, y: float, tol: float) -> bool:
    return abs(x - y) <= tol


def probe_a(impl) -> tuple[bool, str]:
    """(a) подмена на max|L|: n=3, a=(0.5,0.5,0.5), d=1."""
    m = measure(Cycle([F(1, 2)] * 3, [F1] * 3))
    v = impl(m)
    facts = (_close(m["rho"], -0.5, 1e-9) and _close(m["max_abs"], 1.3228756, 1e-6)
             and m["diff"] < 0)
    right = v == "dies"
    naive = verdict_maxabs(m)
    red = naive != v
    ok = facts and right and red
    return ok, ("max Re = %+.6f, max|L| = %.6f; истина = dies, прибор по max|L| = %s%s"
                % (m["rho"], m["max_abs"], naive,
                   "" if red else " [НЕ РАЗОШЁЛСЯ — дефект не пойман]"))


def probe_b(impl) -> tuple[bool, str]:
    """(b) d1 != d2: граница всё равно Пa = Пd, три точки при d=(1,4)."""
    pts = [("1/4", "16"), ("1", "4"), ("4", "1")]
    bad = []
    outs = []
    for x, y in pts:
        m = measure(Cycle([parse_frac(x), parse_frac(y)], [F1, F(4)]))
        v = impl(m)
        ok_here = (m["diff"] == 0 and v == "boundary"
                   and m["rho_lo"] == m["rho_hi"] == F0)
        naive = verdict_equald(m)
        outs.append("(%s,%s): Пa=%s Пd=%s ro=%+.6f -> %s, прибор по среднему d -> %s"
                    % (x, y, m["prod_a"], m["prod_d"], m["rho"], v, naive))
        if not ok_here:
            bad.append("(%s,%s)" % (x, y))
    red = any(verdict_equald(measure(Cycle([parse_frac(x), parse_frac(y)], [F1, F(4)]))) != "boundary"
              for x, y in pts)
    return (not bad and red), ("; ".join(outs) + ("" if red else " [наивная формула не разошлась]"))


def probe_c(impl) -> tuple[bool, str]:
    """(c) чётность n: знак det не вердикт."""
    m4 = measure(Cycle([F1, F1, F1, F(3)], [F(2), F1, F(4), F1]))
    m3 = measure(Cycle([F(3), F(3), F(3)], [F1, F(2), F(4)]))
    v4, v3 = impl(m4), impl(m3)
    ok_facts = (m4["det"] == 5 and _close(m4["rho"], -0.307234, 1e-6)
                and m3["det"] == 19 and _close(m3["rho"], 0.900034, 1e-6))
    ok_true = (v4 == "dies" and v3 == "sustains")
    d4, d3 = verdict_detsign(m4), verdict_detsign(m3)
    red = (d4, d3) == ("sustains", "sustains")
    ok = ok_facts and ok_true and red
    return ok, ("n=4: det=%s ro=%+.6f -> %s; n=3: det=%s ro=%+.6f -> %s; прибор по знаку det: "
                "%s/%s (не различает%s)"
                % (m4["det"], m4["rho"], v4, m3["det"], m3["rho"], v3, d4, d3,
                   "" if red else " — НЕ ПОЙМАН"))


def probe_d(impl) -> tuple[bool, str]:
    """(d) не-циклическая сеть (само-производство на диагонали) -> not_applicable.

    Два случая: `b = 6/5` (пример разбора: `det` меняет знак) и `b = 2`, где
    критерий цикла не просто неприменим, а даёт **неверный знак**: `Пa = 1 < Пd = 8`
    («гибнет»), а настоящий `max Re = +0.205569`.
    """
    base = measure(Cycle([F1, F1, F1], [F(2), F(2), F(2)]))
    soft = measure(Cycle([F1, F1, F1], [F(2), F(2), F(2)], [F(6, 5), F0, F0]))
    hard = measure(Cycle([F1, F1, F1], [F(2), F(2), F(2)], [F(2), F0, F0]))
    ok_struct = (soft["identity"] is False and hard["identity"] is False
                 and impl(soft) == "not_applicable" and impl(hard) == "not_applicable"
                 and impl(soft) not in ("sustains", "dies", "boundary"))
    ok_sharp = (hard["prod_a"] < hard["prod_d"] and hard["max_re"] > 0
                and base["det"] == -7 and hard["det"] == 1
                and soft["det"] != base["det"])
    naive_s = verdict_ignore_self(soft)
    naive_h = verdict_ignore_self(hard)
    ok_red = naive_s != "not_applicable" and naive_h != "not_applicable"
    return (ok_struct and ok_sharp and ok_red), (
        "b=6/5: det=%s (цикл: %s), max Re=%+.6f; b=2: det=%s, max Re=%+.6f при Пa=%s < Пd=%s;"
        " вердикт = %s/%s; прибор без учёта b дал бы %s/%s"
        % (soft["det"], base["det"], soft["max_re"], hard["det"], hard["max_re"],
           hard["prod_a"], hard["prod_d"], impl(soft), impl(hard), naive_s, naive_h))


def probe_e(impl) -> tuple[bool, str]:
    """(e) тождество det(xI - M) = П(x+d) - Пa на своём точном определителе, n=2..6."""
    specs = [
        ("2", "3", "1,4"),
        ("3", "5/2", "1,2,4"),
        ("4", "7/3", "2,1,4,1"),
        ("5", "2", "1,1,1,1,1"),
        ("6", "3/2", "1,2,3,4,5,6"),
    ]
    bad = []
    for n_s, a_s, d_s in specs:
        n = int(n_s)
        net = Cycle(parse_list(a_s, n), parse_list(d_s, n))
        m = measure(net)
        if not m["identity"] or not m["cyclic"]:
            bad.append("n=%d" % n)
    return (not bad), ("точный det(xI-M) по подмножествам == П(x+d) - Пa на n=2..6"
                       + ("" if not bad else "; РАСХОЖДЕНИЯ: " + ", ".join(bad)))


def probe_f(impl) -> tuple[bool, str]:
    """(f) два вердикта печатаются рядом, без пометки «правильный»; аддитивный точен."""
    net = Cycle([F(4), F1], [F(2), F(2)])
    m = measure(net)
    add, _ = additive_network(net, F1, F(1, 2))
    import io
    from contextlib import redirect_stdout
    buf = io.StringIO()
    with redirect_stdout(buf):
        block(m, impl(m), add)
    text = buf.getvalue()
    two = ("СПЕКТРАЛЬНЫЙ вердикт" in text) and ("АДДИТИВНЫЙ   вердикт" in text)
    no_choice = "правильн" not in text.lower()
    edge = additive(F(5, 2), F(2), F(1, 2), F1)          # 1/2 == dr*rc -> поддержание (нестрого)
    exact = edge["sustains"] and edge["surplus"] == edge["need"]
    fail = additive(F(2), F(2), F(1, 2), F1)             # 0 < 1/2 -> не поддержание
    ok = two and no_choice and exact and not fail["sustains"]
    return ok, ("две строки вердиктов: %s; слова «правильный» нет: %s; аддитивный на границе "
                "(income-maintenance = dr*rc = %s) -> %s, ниже границы -> %s"
                % (two, no_choice, edge["need"], edge["text"], fail["text"]))


PROBES = [
    ("a_maxabs_not_max_re", probe_a),
    ("b_unequal_d_boundary", probe_b),
    ("c_parity_of_det", probe_c),
    ("d_not_a_cycle", probe_d),
    ("e_charpoly_identity", probe_e),
    ("f_two_verdicts", probe_f),
]

PLANT_TARGET = {
    "maxabs": "a_maxabs_not_max_re",
    "equald": "b_unequal_d_boundary",
    "detsign": "c_parity_of_det",
    "ignore-self": "d_not_a_cycle",
}


def probe_g(_impl) -> tuple[bool, str]:
    """(g) каждый подложенный дефект обязан покраснеть поимённо в своей пробе."""
    ok = True
    parts = []
    for plant, target in PLANT_TARGET.items():
        failed = [name for name, fn in PROBES if not fn(DEFECTS[plant])[0]]
        hit = target in failed
        ok = ok and hit
        parts.append("%s -> %s (%s)" % (plant, target if hit else "НЕ ПОКРАСНЕЛ",
                                        "красных: %d" % len(failed)))
    return ok, "; ".join(parts)


def selftest() -> int:
    bad = 0
    for name, fn in PROBES + [("g_planted_defects_redden", probe_g)]:
        ok, msg = fn(IMPL)
        print("  %s %s: %s" % ("OK  " if ok else "FAIL", name, msg))
        bad += 0 if ok else 1
    print()
    print("selftest: %s" % ("OK" if bad == 0 else "FAIL (%d)" % bad))
    return 0 if bad == 0 else 1


# --------------------------------------------------------------------------- CLI


def main(argv: list[str]) -> int:
    global IMPL
    ap = argparse.ArgumentParser(add_help=True, description="спектральная граница поддержания")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--plant", choices=sorted(DEFECTS), default=None,
                    help="подложить наивный прибор вместо спектрального вердикта")
    ap.add_argument("--a", default=None, help="притоки через запятую: 4,1")
    ap.add_argument("--d", default=None, help="потери через запятую: 2 (одно значение = всем)")
    ap.add_argument("--self-production", dest="b", default=None,
                    help="само-производство на диагонали: 6/5,0,0")
    ap.add_argument("--income", default=None)
    ap.add_argument("--maintenance", default=None)
    ap.add_argument("--dr", default=None, help="damage rate; без --dr и --rc аддитивного числа нет")
    ap.add_argument("--rc", default=None, help="repair cost")
    ap.add_argument("--table", action="store_true")
    args = ap.parse_args(argv[1:])

    if args.plant:
        IMPL = DEFECTS[args.plant]

    if args.selftest:
        return selftest()

    dr = parse_frac(args.dr) if args.dr is not None else None
    rc = parse_frac(args.rc) if args.rc is not None else None

    specs = [{"a": args.a, "d": args.d, "b": args.b}] if args.a and args.d else battery()

    rows = []
    problems = 0
    for spec in specs:
        net = net_from_spec(spec)
        m = measure(net)
        checks = cross_check(m)
        failed = [c for c in checks if not c[1]]
        problems += len(failed)
        verdict = IMPL(m)
        if dr is not None and rc is not None:
            if args.income is not None and args.maintenance is not None:
                one = additive(parse_frac(args.income), parse_frac(args.maintenance), dr, rc)
                add = {"summary": "%s (income=%s maintenance=%s)" % (
                    one["text"], one["income"], one["maintenance"]),
                    "sustains": one["sustains"], "rows": [],
                    "need": one["need"], "dr": dr, "rc": rc}
            else:
                add, _ = additive_network(net, dr, rc)
        else:
            add = None
        rows.append((m, verdict, add))
        if not args.table:
            block(m, verdict, add)
            for name, ok, detail in checks:
                print("    %s %s: %s" % ("OK  " if ok else "FAIL", name, detail))
            print()

    if args.table:
        table(rows)

    if problems:
        print("РАСХОЖДЕНИЙ: %d — прибор несогласован" % problems)
        return 1
    if args.plant:
        print("ВНИМАНИЕ: вердикты напечатаны ПОДЛОЖЕННЫМ прибором (%s), не спектральным" % args.plant)
    print("прогонов: %d, внутренние сверки: все выполнены" % len(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
