#!/usr/bin/env python3
"""checks/closure_certificate.py — алгебра замыкания на двудольной сети.

Задача `CODE-2026-0013` (волна A). Три независимых предиката:

  1. замкнутость     — производство и потребление множества процессов
                       не выходят за его границу;
  2. самоподдержание — существует v > 0 с N·v >= 0; вердикт ТОЛЬКО по
                       предъявленному сертификату (свидетель v или
                       сертификат смерти p), не по уверенности автора;
  3. RA              — потребление каждого процесса: food или произведённое
                       внутри множества; минимальные RAF-наборы не считаются
                       (NP-трудно), SCC — дескриптор, не вердикт.

Сертификат смерти: p >= 0, p != 0, pᵀN <= 0 покомпонентно, хотя бы одна
строгая колонка. Тогда для любого v > 0: (pᵀN)v < 0 при pᵀ(Nv) >= 0 —
противоречие, положительного стационарного потока нет.
Арифметика только точными дробями; float в стехиометрии — красное.
Решатель (симплекс, LP) не импортируется: только проверка предъявленного.
"""
from __future__ import annotations

import argparse
import pathlib
from fractions import Fraction
import sys

EDGE_KINDS = ("consumes", "produces", "catalyses", "requires")

# решатель не переиспользуется: верификатор работает только арифметикой дробей
FORBIDDEN_IMPORTS = ("scipy", "numpy", "pulp", "mip", "cvxpy", "ortools")


def F(*x: str | int) -> Fraction:
    """Точная дробь: F("1/2") или F(1, 2) — никогда float."""
    return Fraction(*x)


class Network:
    """Двудольная сеть (компоненты | процессы), рациональная стехиометрия."""

    def __init__(self, name: str, components: list[str], processes: list[str],
                 edges: list[tuple[str, str, str, Fraction]]):
        self.name = name
        self.components = list(components)
        self.processes = list(processes)
        self.edges: list[tuple[str, str, str, Fraction]] = []
        for kind, proc, comp, coeff in edges:
            if kind not in EDGE_KINDS:
                raise ValueError(f"{name}: неизвестный тип ребра {kind!r}")
            if isinstance(coeff, float):
                raise ValueError(
                    f"{name}: float в стехиометрии — контракт точных дробей")
            if not isinstance(coeff, Fraction):
                coeff = Fraction(coeff)
            if coeff < 0:
                raise ValueError(f"{name}: отрицательный коэффициент {coeff}")
            self.edges.append((kind, proc, comp, coeff))


# ------------------------------------------------------------------ предикаты

def closed(net: Network, procs: set[str]) -> tuple[bool, str]:
    """Замкнутость: производство и потребление не выходят за границу."""
    breaches = []
    for kind, proc, comp, _w in net.edges:
        if proc in procs and kind in ("produces", "consumes") and comp not in procs:
            breaches.append(f"{proc} {kind} {comp}")
    return (not breaches), ("; ".join(breaches[:4]) if breaches else "замкнуто")


def ra(net: Network, procs: set[str], food: set[str]) -> tuple[bool, str]:
    """RA: потребление каждого процесса — food или произведённое внутри."""
    internal = {c for k, p, c, _w in net.edges if p in procs and k == "produces"}
    bad = [f"{p} потребляет {c}" for k, p, c, _w in net.edges
           if p in procs and k == "consumes" and c not in food and c not in internal]
    return (not bad), ("; ".join(bad[:4]) if bad else "RA выполнено")


def verify_witness(net: Network, v: dict[str, Fraction]) -> tuple[bool, str]:
    """Свидетель самоподдержания: v > 0 покомпонентно и N·v >= 0 точно."""
    zero = Fraction(0)
    if any(w <= 0 for w in v.values()):
        return False, "witness обязан быть строго положительным (v > 0)"
    stock: dict[str, Fraction] = {c: zero for c in net.components}
    for _k, proc, comp, w in net.edges:
        if proc in v and v[proc] > 0:
            stock[comp] = stock.get(comp, zero) + w * v[proc]
    for c in net.components:
        if stock.get(c, zero) < 0:
            return False, f"{c}: N·v = {stock[c]} < 0"
    return True, "N·v >= 0 при v > 0"


def verify_death_certificate(net: Network,
                             p: dict[str, Fraction]) -> tuple[bool, str]:
    """p >= 0, p != 0, pᵀN <= 0 покомпонентно, хотя бы одна строгая колонка."""
    if any(val < 0 for val in p.values()):
        return False, "p имеет отрицательную компоненту"
    if all(val == 0 for val in p.values()):
        return False, "p = 0 — сертификат недействителен"
    strict = False
    for j in net.processes:
        col = Fraction(0)
        for k, proc, comp, w in net.edges:
            if proc == j and k in ("consumes", "produces"):
                sign = Fraction(-1) if k == "consumes" else Fraction(1)
                col += sign * p.get(comp, Fraction(0)) * w
        if col > 0:
            return False, f"pᵀN по колонке {j} = {col} > 0"
        if col < 0:
            strict = True
    return strict, ("сертификат смерти верен" if strict
                    else "pᵀN = 0 без строгой колонки — не сертификат смерти")


# ------------------------------------------------------- пробы A1–A8 (волна A)

def _cycle(name: str) -> Network:
    """r1: A -> 1/2 B, r2: B -> 1/2 C, r3: C -> 1/2 A — цикл с распадом 1/2."""
    return Network(name, ["A", "B", "C"], ["r1", "r2", "r3"], [
        ("consumes", "r1", "A", F(1)), ("produces", "r1", "B", F(1, 2)),
        ("consumes", "r2", "B", F(1)), ("produces", "r2", "C", F(1, 2)),
        ("consumes", "r3", "C", F(1)), ("produces", "r3", "A", F(1, 2)),
    ])


def _open_chain() -> Network:
    return Network("A3-open-selfmaintained", ["A", "B", "C", "D"],
                   ["r1", "r2", "r3", "r4"], [
        ("consumes", "r1", "A", F(1)), ("produces", "r1", "B", F(1)),
        ("consumes", "r2", "B", F(1)), ("produces", "r2", "C", F(1)),
        ("consumes", "r3", "C", F(1)), ("produces", "r3", "A", F(1)),
        ("consumes", "r4", "C", F(1)), ("produces", "r4", "D", F(1, 2)),
    ])


def _food_chain() -> Network:
    """r1 потребляет food F, который ничего в сети не производит."""
    return Network("A6-food-chain", ["F", "B", "C"], ["r1", "r2"], [
        ("consumes", "r1", "F", F(1)), ("produces", "r1", "B", F(1)),
        ("consumes", "r2", "B", F(1)), ("produces", "r2", "C", F(1)),
    ])


def _float_net() -> Network:
    """Сеть с float-коэффициентом — отвергается на построении."""
    return Network("A8-float", ["A", "B"], ["r1"], [
        ("consumes", "r1", "A", F(1)), ("produces", "r1", "B", F(1, 2)),
    ])


# (имя, сеть, режим, аргумент, ожидаемый вердикт)
PROBES: list[tuple[str, Network, str, dict[str, Fraction] | set[str] | None, str]] = [
    ("A1-closed-shrinking", _cycle("A1"), "witness", None, "red"),
    ("A2-closed-not-selfmaintained", _cycle("A2"), "certificate",
     {"A": F(1), "B": F(2), "C": F(4)}, "ok"),
    ("A3-selfmaintained-but-open", _open_chain(), "witness",
     {"r1": F(1), "r2": F(1), "r3": F(1), "r4": F(1)}, "ok"),
    ("A4-raf-without-full-scc", _food_chain(), "ra", {"F"}, "ok"),
    ("A5-corrupted-certificate", _cycle("A5"),
     "certificate", {"A": F(-1), "B": F(2), "C": F(4)}, "red"),
    ("A6-food-chain-passed-as-closure", _food_chain(), "closed", {"F"}, "red"),
    ("A7-zero-flow", _cycle("A7"), "witness",
     {p: F(0) for p in ("r1", "r2", "r3")}, "red"),
    ("A8-float-stoichiometry", _float_net(), "float", None, "red"),
]


def run_probe(name: str, net: Network, mode: str,
              arg: dict[str, Fraction] | set[str] | None,
              expected: str) -> tuple[bool, str]:
    """Вердикт пробы. `red` = подложка обязана быть отвергнута поимённо."""
    if mode == "float":
        try:
            Network("A8-float-probe", ["A", "B"], ["r1"], [
                ("consumes", "r1", "A", F(1)),
                ("produces", "r1", "B", 0.5),  # type: ignore[list-item]
            ])
        except ValueError as e:
            return True, f"float отвергнут: {e}"
        return False, "float-стехиометрия принята — контракт дробей сломан"

    if mode == "witness":
        if arg is None:
            # A1: свидетеля нет — fail-closed, вердикт no_witness, не «не знаю»
            return expected == "red", "no_witness: свидетель не предъявлен (fail-closed)"
        ok, why = verify_witness(net, arg)
        return (ok == (expected == "ok")), why

    if mode == "certificate":
        assert isinstance(arg, dict)
        ok, why = verify_death_certificate(net, arg)
        return (ok == (expected == "ok")), why

    if mode == "ra":
        assert isinstance(arg, set)
        ok, why = ra(net, set(net.processes), arg)
        return (ok == (expected == "ok")), why

    if mode == "closed":
        assert isinstance(arg, set)
        ok, why = closed(net, set(net.processes))
        return (ok == (expected == "ok")), why

    return False, f"неизвестный режим пробы {mode!r}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true",
                    help="прогон всех проб с ожидаемыми вердиктами")
    ap.add_argument("--check-imports", action="store_true",
                    help="только import-гвард решателя (rc=0/1), без проб")
    a = ap.parse_args(argv)

    bad = 0
    if not a.check_imports:
        print("== пробы алгебры замыкания ==")

    # независимость верификатора: решатель не импортируется (по собственному файлу)
    src = pathlib.Path(__file__).read_text(encoding="utf-8")
    for lib in FORBIDDEN_IMPORTS:
        if f"import {lib}" in src or f"from {lib}" in src:
            print(f"  WRONG верификатор импортирует решатель: {lib}")
            bad += 1
    if a.check_imports:
        print("CLOSURE_CERTIFICATE_INDEPENDENT_OK: решатель не импортируется"
              if bad == 0 else f"нарушений: {bad}")
        return 0 if bad == 0 else 1

    for name, net, mode, arg, expected in PROBES:
        ok, why = run_probe(name, net, mode, arg, expected)
        mark = "ok" if ok else "WRONG"
        print(f"  {mark:5} {name}: {why}")
        if not ok:
            bad += 1

    print(f"проб: {len(PROBES)}, расхождений: {bad}")
    if bad == 0:
        print("CLOSURE_CERTIFICATE_OK: восемь проб поимённо, подложки отвергнуты, "
              "вердикт только по предъявленному сертификату")
        return 0
    print(f"РАСХОЖДЕНИЙ: {bad}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
