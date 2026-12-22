#!/usr/bin/env python3
"""checks/grid_branch_coverage.py — покрытие валидационной сетки считается по ВЕТВЯМ, а не по точкам.

Задача `CODE-2026-0016`, часть 2; запись — `P-114`; разбор —
`docs/audit/2026-12-04-PAYMENT-ORDER-REVIEW.md` §4.

## Зачем

`core/src/organism.rs:499-503` объявляет: сетка «4 incomes x 4 maintenances x
4 repair costs x 4 damage rates x 3 capacities, 500 steps each» дала «zero
disagreements», и там же прямо признаётся:

    That grid stays inside the per-step branch or below the clock edge,
    which is why it could not see either limit above.

Число 768 читается как сила свидетельства, хотя сетка **по построению** не
задевает часть ветвей критерия. Это `insensitive_by_construction`, применённый
к сетке: у нас для него не было ни исхода, ни прибора.

## Что делает прибор

1. Критерий `World::sustains()` разложен на ветви (`BRANCHES`), и каждая точка
   сетки попадает ровно в одну из них — по точной арифметике:
       s = income - maintenance_cost      (пошаговый остаток)
       p = damage_rate * repair_cost      (пошаговая цена починки)
       K = ceil(1/damage_rate)            (часы урона, `docs/FINDING-150.md`)
       per_step       p <  s
       per_step_edge  p == s
       clock_edge     p >  s  и  rc == K*s
       clock          p >  s  и  rc <  K*s  и  rc <  capacity + s
       cap_edge       p >  s  и  rc == capacity + s
       death          всё остальное (платить нечем ни сейчас, ни из запаса)
2. Сетка объявляет, какие ветви она **задевает**. Прибор считает задетые ветви
   сам и сверяет: объявленная ветвь, в которую не попала ни одна точка, —
   **красное** (объявление врёт, сетка — не свидетельство).
3. Незадетые ветви печатаются как `void` с причиной. Сетка, все точки которой
   лежат в одной ветви, — `void` целиком: `void` это ВЕРДИКТ, а не «почти
   прошло». Если одна ветвь — это замысел (контроль, который обязан не
   сдвигаться), сетка объявляет `single_branch_reason`, и тогда это законный
   `void_by_design`, а не долг.
4. Сетка, у которой в дереве записаны только размерности (768 = 4*4*4*4*3), а
   не значения, обязана нести `admission` — дословную цитату признания из
   источника. Цитата ищется в файле: если её убрали, прибор краснеет
   (`обязательное признание не найдено`) — иначе он зеленел бы по отсутствию
   текста, ровно как `checks/transfer_pairs.py` зеленел бы по отсутствию кода.

## Почему `death` — тоже ветвь, а не «провал»

`docs/FINDING-148.md` показал, что граница жизни — не одно неравенство.
`death` — исход, который модель обязана давать, и сетка, все точки которой
живут, о смерти не говорит ничего.

## Использование

    python3 checks/grid_branch_coverage.py
    python3 checks/grid_branch_coverage.py --selftest
    python3 checks/grid_branch_coverage.py --strict      # однa ветвь без причины -> rc=1
    python3 checks/grid_branch_coverage.py --json

Код возврата: 0 — объявления согласованы с точками; 1 — объявление врёт,
признание из источника исчезло, или (`--strict`) сетка в одной ветви без
объявленной причины.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]

#: Полный список ветвей критерия. Порядок — порядок печати.
BRANCHES = (
    "per_step",
    "per_step_edge",
    "clock",
    "clock_edge",
    "cap_edge",
    "death",
)

#: Признание источника: сетка 768 сама говорит, какие ветви она не видит.
ADMISSION_768 = (
    "That grid stays inside the per-step branch or below the clock edge, "
    "which is why it could not see either limit above."
)

#: Объявленные валидационные сетки дерева.
#:
#: `arithmetic` — в какой арифметике сетка ЗАПУСКАЕТСЯ: `f64` для тестов
#: `core/tests/*.rs`, `exact` для того, что считается дробями. Ветви
#: считаются в арифметике сетки: равенство `dr*rc == surplus` может быть
#: точным в `f64` и ложным в рациональных числах — это не мелочь, а разные
#: ветви.
GRIDS = (
    {
        "id": "sustains_docstring_768",
        "where": "core/src/organism.rs:499-503",
        "what": "докстрока `World::sustains()`: 4x4x4x4x3, 500 шагов, старт с полным запасом",
        "arithmetic": "f64",
        "anchor": ["768 parameter combinations"],
        "cardinalities": {"incomes": 4, "maintenances": 4, "repair_costs": 4,
                          "damage_rates": 4, "capacities": 3},
        "steps": 500,
        "points": None,           # значения в дереве не записаны — только размерности
        "declared_branches": ["per_step", "clock"],
        "admission": ADMISSION_768,
        "single_branch_reason": None,
    },
    {
        "id": "capacity_does_not_rescue",
        "where": "core/tests/sustainability.rs:184-215",
        "what": "`capacity_does_not_rescue_an_unpayable_per_step_repair`",
        "arithmetic": "f64",
        "anchor": ["fn capacity_does_not_rescue_an_unpayable_per_step_repair"],
        "steps": 500,
        "axes": {
            "income": ["1.0"],
            "maintenance_cost": ["0.5"],
            "repair_cost": ["100.0"],
            "damage_rate": ["0.05"],
            "capacity": ["0.1", "0.5", "2.0", "10.0", "1000.0"],
        },
        "declared_branches": ["death"],
        "admission": None,
        "single_branch_reason": (
            "контроль: вердикт per-step теста не должен сдвигаться размером "
            "запаса — сетка обязана лежать в одной ветви, иначе контроль не контроль"
        ),
    },
    {
        "id": "surplus_above_and_hair_below",
        "where": "core/tests/sustainability.rs:124-183",
        "what": "`surplus_just_above_repair_price_survives` + `a_hair_below_the_boundary_kills`",
        "arithmetic": "f64",
        "anchor": ["fn surplus_just_above_repair_price_survives",
                   "fn a_hair_below_the_boundary_kills"],
        "steps": 200000,
        "axes": {
            "income": ["1.000001", "1.0"],
            "maintenance_cost": ["0.8", "0.8001"],
            "repair_cost": ["1.0"],
            "damage_rate": ["0.2"],
            "capacity": ["10.0"],
        },
        "declared_branches": ["per_step", "death"],
        "admission": None,
        "single_branch_reason": None,
    },
    {
        "id": "exact_repair_price",
        "where": "core/tests/sustainability.rs:264-332",
        "what": "`sustains_is_false_at_exact_repair_price_and_is_not_life_boundary`",
        "arithmetic": "f64",
        "anchor": ["fn sustains_is_false_at_exact_repair_price_and_is_not_life_boundary"],
        "steps": 34,
        "axes": {
            "income": ["1.0"],
            "maintenance_cost": ["0.6"],
            "repair_cost": ["13.333333333333334"],
            "damage_rate": ["0.03"],
            "capacity": ["10.0"],
        },
        "declared_branches": ["per_step_edge"],
        "admission": None,
        "single_branch_reason": (
            "точечная проба: она пинована ровно на равенстве dr*rc == surplus, "
            "одна ветвь — это её предмет, а не её слепота"
        ),
    },
    {
        "id": "cadence_counterexample",
        "where": "core/tests/sustainability.rs:334-403",
        "what": "`the_cadence_condition_of_finding_145_is_not_the_boundary_of_life`",
        "arithmetic": "f64",
        "anchor": ["fn the_cadence_condition_of_finding_145_is_not_the_boundary_of_life"],
        "steps": 1283,
        "axes": {
            "income": ["1.0"],
            "maintenance_cost": ["0.6"],
            "repair_cost": ["13.466666666666669"],
            "damage_rate": ["0.03"],
            "capacity": ["10.0"],
        },
        "declared_branches": ["death"],
        "admission": None,
        "single_branch_reason": (
            "точечная проба: контрпример FINDING-148 O3, одна точка, и она "
            "обязана быть death"
        ),
    },
)


# ---------------------------------------------------------------------------
# Арифметика
# ---------------------------------------------------------------------------

def normalize(text: str) -> str:
    """Текст без комментариев и переводов строк: цитата ищется в докстроке,
    которая в исходнике перенесена по ширине."""
    out = []
    for line in text.splitlines():
        cleaned = line.strip()
        while cleaned[:1] in ("/", "*"):
            cleaned = cleaned[1:].strip()
        out.append(cleaned)
    return " ".join(" ".join(out).split())


def _num(text: str, exact: bool):
    """Число из литерала: Fraction (точно) или float (как в Rust)."""
    return Fraction(text) if exact else float(text)


def damage_clock(dr):
    """`K = ceil(1/dr)` — часы урона. `None`, если урон не растёт."""
    if dr == 0:
        return None
    if isinstance(dr, Fraction):
        q = Fraction(1) / dr
        k = -((-q.numerator) // q.denominator)  # ceil для положительной дроби
        return Fraction(k)
    import math
    return float(math.ceil(1.0 / dr))


def classify(income, maintenance, rc, dr, capacity) -> str:
    """Одна точка -> одна ветвь критерия `sustains()`."""
    surplus = income - maintenance
    price = dr * rc
    clock = damage_clock(dr)
    if price == surplus:
        return "per_step_edge"
    if price < surplus:
        return "per_step"
    # price > surplus: пошаговой оплаты не хватает, дальше — отсрочка
    if clock is not None and rc == clock * surplus:
        return "clock_edge"
    if clock is not None and rc < clock * surplus and rc < capacity + surplus:
        return "clock"
    if rc == capacity + surplus:
        return "cap_edge"
    return "death"


def points_of(grid, exact: bool):
    """Точки сетки: явные или декартово произведение осей."""
    if grid.get("points"):
        return [dict(p) for p in grid["points"]]
    axes = grid.get("axes")
    if not axes:
        return None
    names = sorted(axes)
    rows = [{}]
    for name in names:
        grown = []
        for prefix in rows:
            for value in axes[name]:
                point = dict(prefix)
                point[name] = _num(value, exact)
                grown.append(point)
        rows = grown
    return rows


# ---------------------------------------------------------------------------
# Проверка одной сетки
# ---------------------------------------------------------------------------

def check_grid(grid, exact: bool) -> dict:
    """Вердикт по сетке: задетые ветви, void, расхождения объявления."""
    problems = []
    path = ROOT / grid["where"].split(":")[0]
    raw = path.read_text(encoding="utf-8") if path.exists() else ""
    text = normalize(raw)
    if not text:
        problems.append(f"файл {path.name} не найден — сетка не проверяема")
    else:
        for anchor in grid.get("anchor") or []:
            if anchor not in text:
                problems.append(f"обязательный якорь не найден в {path.name}: {anchor}")

    admission = grid.get("admission")
    if admission and text and admission not in text:
        problems.append(
            "признание источника не найдено в "
            f"{path.name} — сетка объявляет незадетые ветви словами источника, "
            "а слов больше нет"
        )

    pts = points_of(grid, exact)
    touched = set()
    labels = []
    if pts is None:
        # значений нет: ветви берутся из признания источника
        touched = set(grid.get("declared_branches") or [])
        labels = [{"point": "значения в дереве не записаны, ветви — по признанию источника",
                   "branch": None}]
    else:
        for point in pts:
            branch = classify(point["income"], point["maintenance_cost"],
                              point["repair_cost"], point["damage_rate"],
                              point["capacity"])
            touched.add(branch)
            labels.append({
                "point": ", ".join(f"{k}={v}" for k, v in sorted(point.items())),
                "branch": branch,
            })

    declared = set(grid.get("declared_branches") or [])
    lying = sorted(declared - touched)
    for branch in lying:
        problems.append(
            f"объявление врёт: сетка заявляет ветвь {branch}, "
            "а ни одна её точка туда не попала"
        )

    untouched = [b for b in BRANCHES if b not in touched]
    single = len(touched) <= 1
    reason = grid.get("single_branch_reason")
    verdict = "coverage"
    if single:
        if reason:
            verdict = "void_by_design"
        else:
            verdict = "void"
            problems.append(
                "void: все точки сетки в одной ветви ("
                f"{sorted(touched) or 'нет точек'}), остальные ветви не задеты "
                "и причины не объявлено — это не свидетельство"
            )

    return {
        "id": grid["id"],
        "where": grid["where"],
        "what": grid.get("what", ""),
        "arithmetic": grid.get("arithmetic", "exact"),
        "points": len(pts) if pts is not None else None,
        "steps": grid.get("steps"),
        "touched": sorted(touched),
        "declared": sorted(declared),
        "untouched": untouched,
        "verdict": verdict,
        "single_branch_reason": reason,
        "labels": labels,
        "problems": problems,
    }


# ---------------------------------------------------------------------------
# Печать
# ---------------------------------------------------------------------------

def print_report(results, strict: bool) -> int:
    covered = set()
    bad = 0
    total_points = 0
    voids = 0
    print()
    print("=== grid_branch_coverage: покрытие по ветвям, а не по точкам "
          "(CODE-2026-0016, часть 2) ===")
    print(f"  ветвей критерия: {len(BRANCHES)} — {', '.join(BRANCHES)}")
    print(f"  сеток объявлено: {len(results)}")
    for r in results:
        covered |= set(r["touched"])
        if r["points"]:
            total_points += r["points"]
        mark = {"coverage": "ok", "void": "VOID", "void_by_design": "void-by-design"}[r["verdict"]]
        count = "значения не записаны" if r["points"] is None else f"точек {r['points']}"
        print(f"\n  {r['id']} — {r['where']} ({count}, шагов {r['steps']})")
        print(f"    {r['what']}")
        print(f"    задето: {', '.join(r['touched']) or '—'}   [{mark}]")
        if r["untouched"]:
            print(f"    void по незадетым: {', '.join(r['untouched'])}")
            if r["untouched"] and r["verdict"] != "void_by_design":
                print("      причина: ни одна точка сетки в эту ветвь не попадает")
        if r["single_branch_reason"]:
            print(f"    одна ветвь — замысел контроля: {r['single_branch_reason']}")
        if r["verdict"] == "void":
            voids += 1
        for problem in r["problems"]:
            if problem.startswith("void:"):
                continue
            print(f"    RED: {problem}")
            bad += 1
        if r["verdict"] == "void" and strict:
            bad += 1
            print("    RED (--strict): сетка в одной ветви без объявленной причины")
    print(f"\n  точек разобрано: {total_points}")
    print(f"  ветвей задето: {len(covered)} из {len(BRANCHES)}")
    uncovered = [b for b in BRANCHES if b not in covered]
    if uncovered:
        print(f"  ветвей не задето нигде в дереве: {', '.join(uncovered)}")
    print(f"  сеток с исходом void: {voids}")
    if bad:
        print(f"\nGRID_BRANCH_COVERAGE_RED: проблем {bad}")
        return 1
    print("\nGRID_BRANCH_COVERAGE_OK: объявления согласованы с точками; "
          "незадетая ветвь названа void, а не свидетельством")
    return 0


# ---------------------------------------------------------------------------
# Selftest
# ---------------------------------------------------------------------------

def _write(tmp: pathlib.Path, rel: str, text: str) -> None:
    path = tmp / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _grid(**kw) -> dict:
    base = {
        "id": "G", "where": "src/lib.rs:1-2", "what": "проба",
        "arithmetic": "exact", "anchor": ["FN"], "steps": 1,
        "axes": None, "points": None, "declared_branches": [],
        "admission": None, "single_branch_reason": None,
    }
    base.update(kw)
    return base


def selftest() -> int:
    global ROOT
    import tempfile

    ok = bad = 0

    def check(name, condition, detail=""):
        nonlocal ok, bad
        if condition:
            ok += 1
            print(f"  проба ok — {name}" + (f"\n         {detail}" if detail else ""))
        else:
            bad += 1
            print(f"  ПРОВАЛ — {name}" + (f"\n         {detail}" if detail else ""))

    with tempfile.TemporaryDirectory() as td:
        tmp = pathlib.Path(td)
        _write(tmp, "src/lib.rs", "// FN\n")
        ROOT = tmp

        # 1. сетка в одной ветви -> void по незадетым ветвям
        r = check_grid(_grid(points=[{
            "income": Fraction(1), "maintenance_cost": Fraction("0.5"),
            "repair_cost": Fraction(1), "damage_rate": Fraction(1, 10),
            "capacity": Fraction(10),
        }] * 3, declared_branches=["per_step"]), exact=True)
        check("сетка в одной ветви -> void",
              r["verdict"] == "void" and len(r["untouched"]) == len(BRANCHES) - 1,
              f"задето {r['touched']}, void по {len(r['untouched'])} ветвям")

        # 2. объявление врёт -> красное
        r = check_grid(_grid(points=[{
            "income": Fraction(1), "maintenance_cost": Fraction("0.5"),
            "repair_cost": Fraction(1), "damage_rate": Fraction(1, 10),
            "capacity": Fraction(10),
        }], declared_branches=["per_step", "clock_edge"]), exact=True)
        check("объявленная, но незадетая ветвь -> красное",
              any("объявление врёт" in p for p in r["problems"]),
              r["problems"][0] if r["problems"] else "проблем нет")

        # 3. признание источника исчезло -> красное
        r = check_grid(_grid(declared_branches=["per_step", "clock"],
                             admission="этой цитаты в файле нет",
                             cardinalities={"a": 2}), exact=True)
        check("признание источника исчезло -> красное",
              any("признание источника не найдено" in p for p in r["problems"]),
              r["problems"][0] if r["problems"] else "проблем нет")

        # 4. одна ветвь С причиной -> void_by_design (не долг)
        r = check_grid(_grid(points=[{
            "income": Fraction(1), "maintenance_cost": Fraction("0.5"),
            "repair_cost": Fraction(100), "damage_rate": Fraction("0.05"),
            "capacity": Fraction("0.1"),
        }], declared_branches=["death"],
            single_branch_reason="контроль обязан не сдвигаться"), exact=True)
        check("одна ветвь с объявленной причиной -> void_by_design",
              r["verdict"] == "void_by_design",
              f"вердикт {r['verdict']}")

        # 5. равенство dr*rc == surplus в f64 — отдельная ветвь, в точной
        #    арифметике того же литерала её может не быть
        exact = classify(Fraction(1), Fraction("0.6"),
                         Fraction("13.333333333333334"), Fraction(3, 100), Fraction(10))
        f64 = classify(1.0, 0.6, 13.333333333333334, 0.03, 10.0)
        check("ветвь считается в арифметике сетки, а не «вообще»",
              f64 == "per_step_edge" and exact != "per_step_edge",
              f"f64 -> {f64}, точно -> {exact}")

        # 6. декартово произведение осей и границы ветвей
        grid = _grid(axes={"income": ["1.0", "2.0"], "maintenance_cost": ["0.5"],
                           "repair_cost": ["1.0"], "damage_rate": ["0.1"],
                           "capacity": ["10.0"]},
                     declared_branches=["per_step"])
        r = check_grid(grid, exact=False)
        check("оси разворачиваются в точки, ветви считаются по ним",
              r["points"] == 2 and r["touched"] == ["per_step"]
              and all(p.startswith("void:") for p in r["problems"]),
              f"точек {r['points']}, задето {r['touched']}")

    ROOT = pathlib.Path(__file__).resolve().parents[1]
    print(f"\n  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true", help="пробы прибора")
    ap.add_argument("--strict", action="store_true",
                    help="сетка в одной ветви без причины — красное")
    ap.add_argument("--json", action="store_true", help="машинный вывод")
    ap.add_argument("--grids", help="JSON-файл с объявлениями сеток вместо встроенных")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    grids = GRIDS
    if args.grids:
        grids = tuple(json.loads(pathlib.Path(args.grids).read_text(encoding="utf-8")))

    results = []
    for grid in grids:
        exact = grid.get("arithmetic", "exact") == "exact"
        results.append(check_grid(grid, exact))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2, default=str))
        return 1 if any(r["problems"] and not r["problems"][0].startswith("void:")
                        for r in results) else 0
    return print_report(results, args.strict)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
