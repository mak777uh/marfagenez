#!/usr/bin/env python3
"""checks/ra_readings.py — два прочтения RA под одним именем: считаем, где вердикты расходятся.

## Долг, который этот прибор закрывает

В дереве живут два детектора RAF, и они по-разному отвечают на вопрос «откуда может взяться
катализатор реакции»:

* `checks/raf_kauffman.py` — катализатор обязан лежать в `supp(R')`, то есть среди молекул, которые
  участвуют в реакциях набора (входы ∪ выходы). Так написан алгоритм γ (ReduceToRA) и так записано
  в `L-RAF-1`.
* `checks/organization.py` — катализатор обязан лежать в `F(R)`, то есть в замыкании food под
  реакциями набора; еда входит туда по определению.

Разница видна на минимальной сети: если реакция `∅ → a` катализируется молекулой `food` из food-множества,
то `supp = {a}` (food в реакциях не участвует) и первое прочтение говорит «не RAF», а `F(R) = {food, a}`
и второе говорит «RAF». Два вердикта об одном и том же наборе — и оба уже используются в Lean,
реестре и отчётах.

Решать, какое прочтение «настоящее», по пересказу нельзя: в цитате атома `L-095` стоит «либо в food
set F, либо произведена другой реакцией из R'», а в определении RA того же алгоритма — `supp(R')`.
Пока текст не прочитан, единственный честный шаг — **измерить**, где именно прочтения расходятся, и
держать это число под храповиком.

## Что считается

Для каждой сети перебираются все непустые подмножества реакций и сравниваются вердикты
`RAF_supp` и `RAF_foodclosure` (условие F-generated у обоих одинаковое). Печатаются расхождения
поимённо, а их число сверяется с `lab/ra-readings.json`:

* расхождений **больше** базы — красное: появилось новое место, где имя RA означает разное;
* **меньше** — тоже красное: база, которая не следует за фактом, становится ложью (тот же храповик,
  что у `gate_coverage_fresh`).

## Границы

Прибор не решает, какое прочтение верно, и не переписывает детекторы: он называет расхождение и его
цену. Пока текст Hordijk–Steel не прочитан целиком, перенос «верного» прочтения в код был бы выдачей
пересказа за источник.

## Использование

    python3 checks/ra_readings.py
    python3 checks/ra_readings.py --write-baseline
    python3 checks/ra_readings.py --selftest
"""
from __future__ import annotations

import argparse
import itertools
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))
import organization as org  # noqa: E402

BASELINE = ROOT / "lab/ra-readings.json"
NETWORKS = ROOT / "lab/chemoton-knockout.json"
MAX_REACTIONS = 8

#: Минимальный свидетель расхождения: катализатор — еда, в реакциях не участвует.
MINIMAL = {
    "molecules": ["food", "a"],
    "food": ["food"],
    "reactions": [{"name": "r1", "inputs": [], "outputs": ["a"], "catalysts": ["food"]}],
}


def supp(net: dict, names) -> set:
    """`supp(R')` — молекулы, участвующие в реакциях набора (входы ∪ выходы)."""
    out: set = set()
    chosen = set(names)
    for r in net["reactions"]:
        if r["name"] in chosen:
            out.update(r["inputs"])
            out.update(r["outputs"])
    return out


def raf_supp(net: dict, names) -> bool:
    """Прочтение `raf_kauffman`: катализатор из `supp(R')`."""
    names = set(names)
    chosen = [r for r in net["reactions"] if r["name"] in names]
    if not chosen:
        return False
    support = supp(net, names)
    ra = all(any(c in support for c in r["catalysts"]) for r in chosen)
    fr = org.closure_of_food(net, chosen, list(net["food"]))
    fgen = all(all(m in fr for m in r["inputs"]) for r in chosen)
    return ra and fgen


def raf_foodclosure(net: dict, names) -> bool:
    """Прочтение `organization.py`: катализатор из `F(R)` (замыкание еды)."""
    names = list(names)
    if not names:
        return False
    return bool(org.raf(net, names)["RAF"])


def divergences(net: dict) -> list[str]:
    """Наборы реакций, где два прочтения дают разные вердикты (поимённо)."""
    names = [r["name"] for r in net["reactions"]]
    if len(names) > MAX_REACTIONS:
        return []
    out = []
    for k in range(1, len(names) + 1):
        for subset in itertools.combinations(sorted(names), k):
            left = raf_supp(net, subset)
            right = raf_foodclosure(net, subset)
            if left != right:
                out.append(f"{'+'.join(subset)}: supp={left}, F(R)={right}")
    return out


def collect() -> dict[str, list[str]]:
    nets = {"minimal-food-catalyst": MINIMAL,
            "rafNet": org.RAFNET, "rafNoCatalyst": org.RAFNO_CATALYST,
            "unionNet": org.UNIONNET}
    try:
        data = json.loads(NETWORKS.read_text(encoding="utf-8"))
        nets.update(data["networks"])
    except (OSError, KeyError, json.JSONDecodeError):
        pass
    return {name: divergences(net) for name, net in sorted(nets.items())}


def judge(found: dict[str, list[str]], baseline: dict) -> tuple[list[str], int]:
    errors: list[str] = []
    total = sum(len(v) for v in found.values())
    base_total = int(baseline.get("divergences_total", -1))
    base_map = baseline.get("divergences") or {}
    if base_total < 0:
        errors.append("в базе нет divergences_total — сравнивать не с чем")
    elif total > base_total:
        errors.append(f"расхождений {total}, в базе {base_total}: появилось новое место, где имя RA "
                      f"означает разное — назови его и обнови базу осознанно")
    elif total < base_total:
        errors.append(f"расхождений {total}, в базе {base_total}: база отстала от факта — "
                      f"опусти её (--write-baseline), иначе она врёт")
    for name, items in found.items():
        if name not in base_map:
            errors.append(f"сеть {name} появилась в наборе после записи базы — обнови базу")
        elif len(items) != len(base_map[name]):
            errors.append(f"{name}: расхождений {len(items)}, в базе {len(base_map[name])}")
    return errors, total


def selftest() -> list[str]:
    problems: list[str] = []

    # S1: минимальный свидетель обязан расходиться — иначе прибор не видит саму разницу.
    d = divergences(MINIMAL)
    if len(d) != 1:
        problems.append(f"S1: на минимальной сети ожидалось 1 расхождение, получено {len(d)}: {d}")
    if d and "supp=False" not in d[0]:
        problems.append(f"S1b: минимальный свидетель назван неверно: {d[0]}")

    # S2 NEGATIVE: там, где еда участвует в реакции, прочтения обязаны сойтись. Если разойдутся
    # и здесь, прибор ловит не разницу прочтений, а что-то ещё.
    agree = {"molecules": ["food", "a"], "food": ["food"],
             "reactions": [{"name": "r1", "inputs": ["food"], "outputs": ["a"],
                            "catalysts": ["food"]}]}
    if divergences(agree):
        problems.append(f"S2 NEGATIVE: прочтения разошлись там, где еда участвует в реакции: "
                        f"{divergences(agree)}")

    # S3: пустой набор не RAF ни в одном прочтении (предикат не должен быть тривиально истинным).
    if raf_supp(MINIMAL, []) or raf_foodclosure(MINIMAL, []):
        problems.append("S3: пустой набор признан RAF — вердикт тривиален")

    # S4 NEGATIVE: храповик обязан краснеть в обе стороны.
    found = {"x": ["a+b: supp=True, F(R)=False"]}
    errs, _ = judge(found, {"divergences_total": 2, "divergences": {"x": ["a+b: supp=True, F(R)=False"]}})
    if not any("отстала" in e for e in errs):
        problems.append("S4 NEGATIVE: база больше факта не краснеет")
    errs, _ = judge(found, {"divergences_total": 0, "divergences": {"x": []}})
    if not any("появилось новое" in e for e in errs):
        problems.append("S4b NEGATIVE: факт больше базы не краснеет")
    return problems


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Два прочтения RA: где вердикты расходятся")
    ap.add_argument("--write-baseline", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        problems = selftest()
        for p in problems:
            print(f"РАСХОЖДЕНИЕ: {p}")
        print("ra_readings selftest %s" % ("passed" if not problems else
                                           "FAILED (%d)" % len(problems)))
        return 0 if not problems else 1

    found = collect()
    total = sum(len(v) for v in found.values())
    if args.write_baseline:
        payload = {"schema": 1, "note": "храповик: расхождения прочтений RA считаются, а не терпятся",
                   "divergences_total": total, "divergences": found}
        BASELINE.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"RA_READINGS: база записана, расхождений {total}")
        return 0

    try:
        baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"RA_READINGS_RED: база не читается: {exc}")
        return 2

    for name, items in found.items():
        print(f"  {name}: расхождений {len(items)}" + (f" — {items[0]}" if items else ""))
    errors, total = judge(found, baseline)
    print(f"RA_READINGS: расхождений прочтений {total}, в базе "
          f"{baseline.get('divergences_total')}")
    print("  граница: какое прочтение верно, прибор не решает — текст Hordijk–Steel не прочитан")
    if errors:
        print(f"RA_READINGS_RED: {len(errors)}")
        for e in errors:
            print(f"  {e}")
        return 1
    print("RA_READINGS: состав совпадает с базой; имя RA расходится ровно там, где записано")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
