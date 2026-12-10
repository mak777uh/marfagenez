#!/usr/bin/env python3
"""tools/two_level_check.py — `F3` на нашем материале, а не на одном примере.

## Что считается

Два оператора замыкания на одном и том же наборе реакций:

* **предел одноуровневой итерации** (`given_limit`): реакция срабатывает, если её входы
  И её катализаторы уже в наборе. Катализатор, которого не было, появиться не может.
* **`supp` замкнутого RAF** (`closure_supp`): катализ в замыкании не участвует — по
  определению §3, RAF-набор требует катализатор **внутри** `supp(R')`, а замыкание
  считается по food и входам.

Печатается, у каких сетей первое строго меньше второго. Утверждение, которое это
проверяет, — `F3` из `docs/audit/2026-12-10-COGNITION-FIRST.md` §3.1, доказанное в
`laws/Medium/ClosureTwoLevel.lean` (`Medium.no_number_of_iterations`).

## Границы

Это не измерение мира и не «отбор против обучения»: сравниваются два оператора на
фикстурах. Слабое место названо в отчёте: у `unionNet` food пуст, поэтому
`given = {}` — самый слабый из случаев.

Запуск: python3 tools/two_level_check.py [--selftest]
"""

from __future__ import annotations

import itertools
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "checks"))

import organization as org             # noqa: E402
import closed_raf_organization as cra   # noqa: E402


def nets() -> dict:
    return {
        "rafNet": org.RAFNET,
        "rafNoCatalyst": org.RAFNO_CATALYST,
        "unionNet": org.UNIONNET,
        "paperS3": cra.PAPER_S3,
    }


def given_limit(net: dict) -> set:
    """Предел итерации «входы и катализаторы уже в наборе»."""
    s = set(net["food"])
    changed = True
    while changed:
        changed = False
        for r in net["reactions"]:
            if not set(r["inputs"]) <= s:
                continue
            if not set(r.get("catalysts") or []) <= s:
                continue
            new = set(r["outputs"]) - s
            if new:
                s |= new
                changed = True
    return s


def best_closed_raf(net: dict):
    """Замкнутый RAF с наибольшим выигрышем над пределом одноуровневой итерации."""
    g = given_limit(net)
    names = [r["name"] for r in net["reactions"]]
    best = None
    for k in range(1, len(names) + 1):
        for comb in itertools.combinations(names, k):
            if not cra.closed_raf(net, comb):
                continue
            clo = set(cra.closure_supp(net, comb))
            extra = clo - g
            if best is None or len(extra) > len(best[1]):
                best = (comb, extra, clo, g)
    return best


def selftest() -> int:
    bad = []
    for name, net in nets().items():
        g = given_limit(net)
        # предел обязан быть неподвижной точкой: ещё один проход ничего не меняет
        s = set(g)
        for r in net["reactions"]:
            if set(r["inputs"]) <= s and set(r.get("catalysts") or []) <= s:
                s |= set(r["outputs"])
        if s != g:
            bad.append(f"{name}: предел не неподвижен")
        if not set(net["food"]) <= g:
            bad.append(f"{name}: food вне предела")
    if bad:
        print("TWO_LEVEL_SELFTEST_FAILED")
        for b in bad:
            print("  " + b)
        return 1
    print("two_level_check selftest passed")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    print("F3-CHECK: предел одноуровневой итерации против supp замкнутого RAF")
    strict = 0
    all_nets = nets()
    for name, net in all_nets.items():
        best = best_closed_raf(net)
        if best is None:
            print(f"  {name}: замкнутых RAF нет")
            continue
        comb, extra, clo, g = best
        if extra:
            strict += 1
        shown = sorted(extra) if extra else "нет"
        print(f"  {name}: given={sorted(g)} | RAF({list(comb)})={sorted(clo)} | сверх given: {shown}")
    print(f"F3-CHECK: сетей, где supp замкнутого RAF строго шире предела одноуровневой "
          f"итерации: {strict} из {len(all_nets)}")
    # Инвариант, а не украшение: выигрыш обязан быть на КАЖДОЙ фикстуре. Если одна перестала его
    # показывать — сломана фикстура или оператор, и молчаливое «3 из 4» это скрыло бы.
    if strict != len(all_nets):
        print(f"TWO_LEVEL_RED: выигрыш не на всех сетях: {strict} из {len(all_nets)}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
