#!/usr/bin/env python3
"""checks/closure_certificate.py — независимый верификатор сертификата смерти.

Задача `CODE-2026-0013`; разбор — `docs/audit/2026-12-04-CLOSURE-TOPOLOGY-REVIEW.md` §2.

## Правило (принцип оракула)

Сертификат смерти сети — рациональный вектор `p ≥ 0` такой, что

    p · N_r  ≤  0   для каждого процесса r,
    p · N_r  <  0   хотя бы для одного процесса,

где `N_r` — столбец стехиометрии процесса (положительное — произведено).
Тогда положительного `v` с `N·v ≥ 0` не существует: если бы было,
`Σ_r v_r (p·N_r) = p·(N·v) ≥ 0`, но сумма строго отрицательна, потому что все
слагаемые неположительны и хотя бы одно строго отрицательно.

**Этот файл НЕ импортирует решатель** (`checks/closure_algebra.py`) и не знает,
как `p` найден: он только пересчитывает `p·N`. Свойство «не импортирует»
проверяется пробой `--selftest` (по тексту файла), а не обещанием.

## Как это ловит подлог

* `A5` — строка сертификата испорчена (`tamper_row`): проверка краснеет и
  называет процесс, у которого `p·N > 0`.
* Сертификат с `p < 0` отвергается: отрицательный `p` доказывает не то.
* Сертификат без строгого неравенства отвергается: он доказывает лишь
  неотрицательность, а не отсутствие потока.

## Использование

    python3 checks/closure_certificate.py NETWORK.json --p 1,2,4
    python3 checks/closure_certificate.py --selftest
    python3 checks/closure_certificate.py --check-imports

Код возврата: 0 — сертификат верен; 1 — неверен (с названием причины).
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _fraction(value) -> Fraction:
    """Рациональная запись. float не принимается: он не доказывает неравенств."""
    if isinstance(value, float):
        raise ValueError("float в сертификате не принимается: нужна точная дробь")
    return Fraction(str(value))


def verify(network: dict, p, tamper_row: int | None = None,
           mode: str = "all") -> dict:
    """Пересчитать `p·N` по сети. Ничего не решать.

    `network` — уже нормализованная сеть или её сырой `closure-network/v1`.
    `tamper_row` — подложенный дефект: одна строка сертификата портится.
    """
    processes = network["processes"]
    components = network["components"]
    vector = [_fraction(v) for v in p]
    if len(vector) != len(components):
        return {"ok": False,
                "reason": f"сертификат длины {len(vector)}, компонент {len(components)}"}
    if any(v < 0 for v in vector):
        return {"ok": False, "reason": "p < 0: отрицательный сертификат ничего не доказывает"}
    if all(v == 0 for v in vector):
        return {"ok": False, "reason": "p = 0: нулевой сертификат ничего не доказывает"}
    if mode not in ("all", "one"):
        return {"ok": False, "reason": "неизвестный режим: " + repr(mode)}

    products = []
    for index, proc in enumerate(processes):
        total = Fraction(0)
        for column, name in enumerate(components):
            total += vector[column] * Fraction(str(proc["stoichiometry"].get(name, 0)))
        if tamper_row is not None and index == tamper_row:
            total += Fraction(1, 3)          # подложенная порча строки
        products.append(total)

    positive = [proc["id"] for proc, value in zip(processes, products) if value > 0]
    strict = [proc["id"] for proc, value in zip(processes, products) if value < 0]
    if positive:
        return {"ok": False,
                "reason": ("p·N > 0 у процессов " + ", ".join(positive)
                           + ": сертификат не доказывает отсутствие потока"),
                "p_times_N": {proc["id"]: str(value)
                              for proc, value in zip(processes, products)}}
    if mode == "all" and strict and len(strict) != len(processes):
        return {"ok": False,
                "reason": ("утверждается отсутствие любого ненулевого потока "
                            "(v >= 0, v != 0), а строгих неравенств "
                            + str(len(strict)) + " из " + str(len(processes))
                            + ": в процессах без строгого неравенства "
                              "остаётся возможен поток с v_r = 0"),
                "p_times_N": {proc["id"]: str(value)
                              for proc, value in zip(processes, products)}}
    if not strict:
        return {"ok": False,
                "reason": "нет строгого неравенства: доказана только неотрицательность",
                "p_times_N": {proc["id"]: str(value)
                              for proc, value in zip(processes, products)}}
    return {"ok": True, "mode": mode,
            "reason": (f"p·N ≤ 0 по всем {len(processes)} процессам, строго < 0 у "
                       f"{len(strict)}: {', '.join(strict)}"),
            "p_times_N": {proc["id"]: str(value)
                          for proc, value in zip(processes, products)}}


def imports_solver(path: pathlib.Path | None = None) -> bool:
    """Импортирует ли верификатор решатель (по тексту файла, не по обещанию)."""
    source = (path or pathlib.Path(__file__)).read_text(encoding="utf-8")
    body = "\n".join(line for line in source.splitlines()
                     if not line.strip().startswith("#"))
    # упоминание в docstring/комментарии не считается импортом
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith(("import ", "from ")) and "closure_algebra" in stripped:
            return True
    return False


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------

def _demo() -> dict:
    """Сеть `A1` из `closure_algebra.selftest`: цикл 1/2 — мёртвая сеть."""
    return {
        "components": ["A", "B", "C"],
        "processes": [
            {"id": "r1", "stoichiometry": {"A": Fraction(-1), "B": Fraction(1, 2)}},
            {"id": "r2", "stoichiometry": {"B": Fraction(-1), "C": Fraction(1, 2)}},
            {"id": "r3", "stoichiometry": {"C": Fraction(-1), "A": Fraction(1, 2)}},
        ],
    }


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

    net = _demo()

    good = verify(net, ["1", "1", "1"])
    check("сертификат (1,1,1) со строгими неравенствами везде принимается",
          good["ok"] and good.get("mode") == "all", good["reason"])
    audit = verify(net, ["1", "2", "4"], mode="one")
    check("p = (1,2,4) из разбора 2.1 принимается в режиме 'нет v > 0'",
          audit["ok"], audit["reason"])
    strong_needed = verify(net, ["1", "2", "4"], mode="all")
    check("тот же p в режиме 'нет v >= 0' отвергнут: равенства оставляют "
          "нулевые координаты", not strong_needed["ok"], strong_needed["reason"])

    tampered = verify(net, ["1", "2", "4"], tamper_row=1)
    check("испорченная строка отвергается и названа", not tampered["ok"],
          tampered["reason"])

    negative = verify(net, ["-1", "0", "0"])
    check("p < 0 отвергается", not negative["ok"], negative["reason"])

    zeros = verify(net, ["0", "0", "0"])
    check("p = 0 отвергается", not zeros["ok"], zeros["reason"])

    weak = verify({"components": ["A", "B"], "processes": [
        {"id": "q1", "stoichiometry": {"B": Fraction(1)}},
    ]}, ["1", "0"])
    check("без строгого неравенства отвергается", not weak["ok"], weak["reason"])

    no_solver = not imports_solver()
    check("верификатор не импортирует решатель", no_solver,
          "импортов closure_algebra в файле нет")

    print(f"\n  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("network", nargs="?", help="JSON сети (closure-network/v1)")
    ap.add_argument("--p", help="сертификат через запятую: 1,2,4")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--check-imports", action="store_true")
    ap.add_argument("--tamper-row", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()
    if args.check_imports:
        bad = imports_solver()
        print("CLOSURE_CERTIFICATE_IMPORTS_SOLVER" if bad
              else "CLOSURE_CERTIFICATE_INDEPENDENT: решатель не импортирован")
        return 1 if bad else 0
    if not args.network or not args.p:
        ap.error("нужны NETWORK и --p, либо --selftest")

    data = json.loads(pathlib.Path(args.network).read_text(encoding="utf-8"))
    result = verify(data, [item.strip() for item in args.p.split(",")],
                    tamper_row=args.tamper_row)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"{'CERTIFICATE_OK' if result['ok'] else 'CERTIFICATE_RED'}: {result['reason']}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
