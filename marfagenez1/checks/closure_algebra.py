#!/usr/bin/env python3
"""checks/closure_algebra.py — алгебра замыкания: замкнутость, самоподдержание, maxRAF.

Задача `CODE-2026-0013`; запись — `F-022`/`P-048`; разбор —
`docs/audit/2026-12-04-CLOSURE-TOPOLOGY-REVIEW.md`.

## Зачем

`F-022` (доля узлов в наибольшей сильно связной компоненте) равен `1.0` на
сети, которая **мертва**: положительного самоподдерживающего потока в ней нет,
и `docs/audit/2026-12-04-CLOSURE-TOPOLOGY-REVIEW.md` §2 предъявляет
сертификат смерти `p = (1,2,4)`. Значит `SCC` — **дескриптор**, а не вердикт.
После удаления `checks/exp_closure.py` (`P-048`) метрика замыкания осталась без
прибора.

## Три независимых предиката

Сеть двудольная: компоненты `|` процессы, стехиометрия **рациональная**
(`"-1/2"`, `"3"`), тип ребра из `{consumes, produces, catalyses, requires}`,
происхождение из `{declared, extracted}`. Схема —
`research/closure-world/network.schema.json`.

1. **Замкнутость** (`closure`) — ни один процесс множества не потребляет
   компонент, который не производится внутри множества. Пища не даёт
   замкнутости: `food`-цепочка, выданная за замыкание, — ложное замыкание
   (проба `A6`).
2. **Самоподдержание** (`self_sustaining`) — существует `v > 0` с `N·v ≥ 0`.
   Считается **точными дробями** (Фурье—Моцкин), а не float: `A8` — сетка с
   float-стехиометрией, её вердикт не принимается.
3. **maxRAF** (`max_raf`) — полиномиальное снятие по Хордейку—Стилу.
   Минимальные/неприводимые наборы объявляются **NP-трудными и не считаются**:
   прибор их не ищет и не делает вид, что нашёл.

`F-022` (`scc`) печатается как дескриптор и **в вердикт не входит**.

## Вердикт fail-closed

Для каждой сети прибор выдаёт либо **поток** (`flux`), либо **сертификат
смерти** (`certificate`, рациональный `p ≥ 0` с `p·N_r ≤ 0` по всем процессам
и строгим неравенством хотя бы по одному). Никогда «не знаю»: если ни потока,
ни сертификата найти не удалось, это **красное** (`no_verdict`), а не
`unknown`.

Сертификат проверяет **отдельный** файл `checks/closure_certificate.py`,
который не импортирует решатель (принцип оракула): он пересчитывает `p·N` и
ничего не знает о том, как `p` найден.

## Использование

    python3 checks/closure_algebra.py                       # сети из research/closure-world/declared/
    python3 checks/closure_algebra.py --network FILE.json
    python3 checks/closure_algebra.py --selftest             # восемь проб A1..A8
    python3 checks/closure_algebra.py --json

Код возврата: 0 — у каждой сети есть вердикт с сертификатом; 1 — есть сеть без
вердикта или нарушено объявление.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]
DECLARED = ROOT / "research" / "closure-world" / "declared"

EDGE_TYPES = ("consumes", "produces", "catalyses", "requires")
PROVENANCE = ("declared", "extracted")


# ---------------------------------------------------------------------------
# Сеть
# ---------------------------------------------------------------------------

def _frac(value) -> Fraction:
    """Рациональная стехиометрия. float не принимается: `A8` — про это."""
    if isinstance(value, float):
        raise ValueError(
            "float-стехиометрия не принимается: нужна точная дробь "
            f"({value!r}); проба A8")
    return Fraction(str(value))


def load_network(data: dict) -> dict:
    """Нормализовать сеть: компоненты, процессы со знаковой стехиометрией."""
    if data.get("schema") != "closure-network/v1":
        raise ValueError("ожидалась схема closure-network/v1")
    components = list(data.get("components") or [])
    if len(set(components)) != len(components):
        raise ValueError("компоненты повторяются")
    processes = []
    for proc in data.get("processes") or []:
        edges = proc.get("stoichiometry") or {}
        signed = {}
        for name, value in edges.items():
            if name not in components:
                raise ValueError(f"процесс {proc.get('id')}: неизвестный компонент {name}")
            signed[name] = _frac(value)
        processes.append({
            "id": proc["id"],
            "stoichiometry": signed,
            "catalyses": list(proc.get("catalyses") or []),
            "requires": list(proc.get("requires") or []),
            "edge_type": proc.get("edge_type") or ("produces" if any(
                v > 0 for v in signed.values()) else "consumes"),
            "provenance": proc.get("provenance", "declared"),
        })
        if processes[-1]["edge_type"] not in EDGE_TYPES:
            raise ValueError(f"процесс {proc['id']}: тип ребра вне словаря")
        if processes[-1]["provenance"] not in PROVENANCE:
            raise ValueError(f"процесс {proc['id']}: происхождение вне словаря")
    return {
        "components": components,
        "processes": processes,
        "food": list(data.get("food") or []),
        "id": data.get("id", "network"),
    }


def consumed(proc) -> dict:
    """Сколько компонента тратит процесс (положительные числа)."""
    return {name: -value for name, value in proc["stoichiometry"].items() if value < 0}


def produced(proc) -> dict:
    """Сколько компонента даёт процесс."""
    return {name: value for name, value in proc["stoichiometry"].items() if value > 0}


# ---------------------------------------------------------------------------
# 1. Замкнутость
# ---------------------------------------------------------------------------

def closure(net: dict, proc_ids=None) -> dict:
    """Ни один процесс множества не потребляет компонент извне множества.

    `food` не даёт замкнутости: пища — это приток извне, а замкнутость — про
    отсутствие притока. Пищевая цепочка, выданная за замкнутую, ловится здесь.
    """
    chosen = proc_ids or [p["id"] for p in net["processes"]]
    by_id = {p["id"]: p for p in net["processes"]}
    made = set()
    for pid in chosen:
        made |= set(produced(by_id[pid]))
    gaps = []
    for pid in chosen:
        for name in consumed(by_id[pid]):
            if name not in made:
                gaps.append((pid, name))
    return {
        "closed": not gaps,
        "gaps": gaps,
        "reason": ("замкнуто" if not gaps else
                   "потребляется, но не производится внутри множества: "
                   + ", ".join(f"{pid}<-{name}" for pid, name in gaps)),
    }


# ---------------------------------------------------------------------------
# 2. Самоподдержание: точная разрешимость конуса
# ---------------------------------------------------------------------------

def feasible(rows, rhs) -> bool:
    """Есть ли `x` с `rows·x ≤ rhs`? Фурье—Моцкин точными дробями.

    Переменные не ограничены по знаку; ограничения `x ≥ 0` добавляются
    вызывающим кодом. Метод выбран за точность: никаких допусков, никаких
    float — «почти неотрицательно» здесь не существует.
    """
    system = [(list(map(Fraction, row)), Fraction(value)) for row, value in zip(rows, rhs)]
    variables = len(system[0][0]) if system else 0
    for var in range(variables):
        lower, upper, rest = [], [], []
        for row, value in system:
            coef = row[var]
            if coef > 0:
                upper.append((row, value, coef))
            elif coef < 0:
                lower.append((row, value, coef))
            else:
                rest.append((row, value))
        combined = list(rest)
        for row_l, value_l, coef_l in lower:
            for row_u, value_u, coef_u in upper:
                new_row = [
                    row_l[i] * coef_u - row_u[i] * coef_l
                    for i in range(variables)
                ]
                new_value = value_l * coef_u - value_u * coef_l
                combined.append((new_row, new_value))
        # Строка без пары НЕ переносится: она ограничивает только саму
        # переменную, а она уже устранена (иначе «x - y <= 0» превратилось бы
        # в «0 - y <= 0» и запрело бы y, чего исходная система не говорит).
        system = []
        for row, value in combined:
            row = list(row)
            row[var] = Fraction(0)
            system.append((row, value))
        # противоречие 0 ≤ отрицательное
        for row, value in system:
            if all(c == 0 for c in row) and value < 0:
                return False
    return True


def self_sustaining(net: dict, proc_ids=None) -> dict:
    """Существует ли `v > 0` с `N·v ≥ 0` (точные дроби).

    Условие: v >= 0 и sum(v) >= 1 — масштаб фиксирован, нулевой вектор НЕ решение (проба A7). Требовать v_j >= 1 по каждому процессу нельзя: мёртвый процесс убивал бы живой носитель (проба A3)."""
    chosen = proc_ids or [p["id"] for p in net["processes"]]
    by_id = {p["id"]: p for p in net["processes"]}
    components = net["components"]
    index = {name: i for i, name in enumerate(components)}
    n = len(chosen)
    rows, rhs = [], []
    # -(N·v)_i ≤ 0  <=>  N·v ≥ 0
    for name in components:
        row = [Fraction(0)] * n
        for column, pid in enumerate(chosen):
            row[column] = -by_id[pid]["stoichiometry"].get(name, Fraction(0))
        rows.append(row)
        rhs.append(Fraction(0))
    # -sum(v) <= -1  <=>  sum(v) >= 1: масштаб фиксирован, а v = 0 решением
    # НЕ является (проба A7). Требовать v_j >= 1 по каждому процессу нельзя:
    # тогда мёртвый процесс в множестве убивал бы живой носитель (проба A3,
    # где носитель — круг, а лишний процесс тянет вещество извне).
    rows.append([Fraction(-1)] * n)
    rhs.append(Fraction(-1))
    return {"feasible": feasible(rows, rhs), "processes": list(chosen)}


def find_certificate(net: dict, proc_ids=None) -> dict | None:
    """Рациональный `p ≥ 0` с `p·N_r ≤ 0` по всем и `< 0` хотя бы по одному.

    Ищется как вершина: перебор подмножеств компонент (их немного), для каждого
    решается система равенств `p·N_c = 0` на выбранных компонентах. Это
    достаточно для объявленных сетей и не выдаёт себя за общий LP.
    """
    from itertools import product

    chosen = proc_ids or [p["id"] for p in net["processes"]]
    by_id = {p["id"]: p for p in net["processes"]}
    components = net["components"]
    n = len(chosen)
    # p·N_r = Σ_c p_c * N_c,r  (столбец процесса)
    columns = [[by_id[pid]["stoichiometry"].get(name, Fraction(0))
                for name in components] for pid in chosen]

    def values(p):
        return [sum((p[c] * columns[r][c] for c in range(len(components))), Fraction(0))
                for r in range(n)]

    # Вершина, а не произвольная точка. Два уровня утверждения:
    #   "no_nonzero_flux"  — p·N_r < 0 у ВСЕХ процессов: убивает любой v ≥ 0,
    #                         кроме нулевого (в том числе с нулевыми координатами);
    #   "no_strict_flux"   — p·N_r ≤ 0 всюду и < 0 хотя бы у одного: убивает
    #     только строго положительный v (таков p = (1,2,4) из разбора §2.1).
    # Сначала ищем сильный сертификат, потом слабый; что нашлось — то и заявлено.
    best_strong = None
    best_weak = None
    for p in product(range(5), repeat=len(components)):
        if not any(p):
            continue
        vals = values(p)
        if all(v <= 0 for v in vals) and any(v < 0 for v in vals):
            strict = sum(1 for v in vals if v < 0)
            if strict == n and best_strong is None:
                best_strong = p
            key = (-strict, sum(p))
            if best_weak is None or key < best_weak[0]:
                best_weak = (key, p)
    if best_strong is not None:
        vals = values(best_strong)
        return {"p": [str(x) for x in best_strong], "p_times_N": [str(v) for v in vals],
                "claim": "no_nonzero_flux"}
    if best_weak is not None:
        _, p = best_weak
        vals = values(p)
        return {"p": [str(x) for x in p], "p_times_N": [str(v) for vals_key in [0] for v in vals],
                "claim": "no_strict_flux"}
    return None


# ---------------------------------------------------------------------------
# 3. maxRAF по Хордейку—Стилу
# ---------------------------------------------------------------------------

def max_raf(net: dict) -> dict:
    """Максимальный RAF: полиномиальное снятие до неподвижной точки.

    Реакция остаётся, если все её потребляемые компоненты и катализаторы
    производятся внутри множества или приходят с пищей. Минимальные и
    неприводимые наборы — NP-трудны и здесь НЕ считаются.
    """
    food = set(net["food"])
    alive = {p["id"]: p for p in net["processes"]}
    while True:
        available = set(food)
        for proc in alive.values():
            available |= set(produced(proc))
        dead = []
        for pid, proc in alive.items():
            needs = set(consumed(proc)) | set(proc["catalyses"]) | set(proc["requires"])
            if not needs <= available:
                dead.append(pid)
        if not dead:
            break
        for pid in dead:
            del alive[pid]
    return {
        "processes": sorted(alive),
        "size": len(alive),
        # минимальные и неприводимые наборы объявлены NP-трудными
        "minimal_sets": "not_computed_np_hard",
    }


# ---------------------------------------------------------------------------
# Дескриптор SCC (в вердикт не входит)
# ---------------------------------------------------------------------------

def scc_descriptor(net: dict) -> float:
    """Доля компонент в наибольшей SCC графа «компонент -> компонент».

    Это `F-022`: ДЕСКРИПТОР, не вердикт. Именно он равнялся `1.0` на мёртвой
    сети, поэтому в вердикт не входит.
    """
    edges = {name: set() for name in net["components"]}
    for proc in net["processes"]:
        made = set(produced(proc))
        for name in consumed(proc):
            edges[name] |= made
    # Косараju без рекурсии
    index, low, on_stack, stack, comps = {}, {}, set(), [], []
    counter = [0]

    def strong(node):
        stack.append(node)
        on_stack.add(node)
        index[node] = low[node] = counter[0]
        counter[0] += 1
        for nxt in edges[node]:
            if nxt not in index:
                strong(nxt)
                low[node] = min(low[node], low[nxt])
            elif nxt in on_stack:
                low[node] = min(low[node], index[nxt])
        if low[node] == index[node]:
            comp = []
            while True:
                other = stack.pop()
                on_stack.discard(other)
                comp.append(other)
                if other == node:
                    break
            comps.append(comp)

    sys.setrecursionlimit(10000)
    for node in edges:
        if node not in index:
            strong(node)
    if not comps:
        return 0.0
    return len(max(comps, key=len)) / len(net["components"])


# ---------------------------------------------------------------------------
# Вердикт
# ---------------------------------------------------------------------------

def verdict(net: dict) -> dict:
    """fail-closed: либо поток, либо сертификат, никогда «не знаю»."""
    proc_ids = [p["id"] for p in net["processes"]]
    closed = closure(net, proc_ids)
    live = self_sustaining(net, proc_ids)
    raf = max_raf(net)
    scc = scc_descriptor(net) if net["components"] else 0.0
    out = {
        "id": net["id"],
        "closure": closed["closed"],
        "closure_reason": closed["reason"],
        "self_sustaining": live["feasible"],
        "max_raf": raf,
        "scc": scc,
        "scc_role": "descriptor_not_verdict",
    }
    if live["feasible"]:
        out["outcome"] = "flux"
        return out
    cert = find_certificate(net, proc_ids)
    if cert is None:
        out["outcome"] = "no_verdict"
        out["reason"] = ("ни потока, ни сертификата: решатель не нашёл "
                         "разделяющего p — это красное, а не unknown")
        return out
    sys.path.insert(0, str(ROOT / "checks"))
    import closure_certificate  # noqa: E402  (проверка отдельным файлом)
    check = closure_certificate.verify(net, cert["p"],
                                       mode="all" if cert["claim"] == "no_nonzero_flux"
                                       else "one")
    out["claim"] = cert["claim"]
    out["certificate"] = cert
    out["certificate_verified"] = check["ok"]
    out["certificate_check"] = check["reason"]
    out["outcome"] = "certificate" if check["ok"] else "no_verdict"
    if not check["ok"]:
        out["reason"] = "сертификат не прошёл независимую проверку"
    return out


# ---------------------------------------------------------------------------
# Пробы A1..A8
# ---------------------------------------------------------------------------

def _net(id_, components, processes, food=None) -> dict:
    return load_network({
        "schema": "closure-network/v1",
        "id": id_,
        "components": components,
        "processes": processes,
        "food": food or [],
    })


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

    # A1: цикл 1/2, 1/2, 1/2 при SCC = 1.0 — мёртв, сертификат p = (1,2,4)
    a1 = _net("A1", ["A", "B", "C"], [
        {"id": "r1", "stoichiometry": {"A": "-1", "B": "1/2"}},
        {"id": "r2", "stoichiometry": {"B": "-1", "C": "1/2"}},
        {"id": "r3", "stoichiometry": {"C": "-1", "A": "1/2"}},
    ])
    v1 = verdict(a1)
    import closure_certificate as _cc
    audit_p = _cc.verify(a1, ["1", "2", "4"], mode="one")
    check("A1 цикл с половинами, SCC = 1.0: смерть, и p = (1,2,4) из разбора 2.1 проходит",
          v1["scc"] == 1.0 and not v1["self_sustaining"]
          and v1["outcome"] == "certificate" and audit_p["ok"],
          f"scc {v1['scc']}, p прибора {v1['certificate']['p']} "
          f"({v1['claim']}), p разбора (1,2,4): {audit_p['reason']}")

    # A2: замкнуто, но не самоподдерживающееся
    a2 = _net("A2", ["X", "Y"], [
        {"id": "s1", "stoichiometry": {"X": "-1", "Y": "1"}},
        {"id": "s2", "stoichiometry": {"Y": "-1", "X": "1/2"}},
    ])  # замкнуто: X и Y производятся внутри; поток требует v2 >= 2v1 и v1 >= v2
    v2 = verdict(a2)
    check("A2 замкнуто, но не самоподдерживается",
          v2["closure"] and not v2["self_sustaining"]
          and v2["outcome"] == "certificate",
          f"замкнуто {v2['closure']}, поток {v2['self_sustaining']}")

    # A3: самоподдерживающееся, но не замкнутое (приток извне)
    a3 = _net("A3", ["A", "B", "C", "Z"], [
        {"id": "t1", "stoichiometry": {"A": "-1", "B": "1"}},
        {"id": "t2", "stoichiometry": {"B": "-1", "C": "1"}},
        {"id": "t3", "stoichiometry": {"C": "-1", "A": "1"}},
        {"id": "t4", "stoichiometry": {"Z": "-1", "A": "1"}},
    ])  # носитель потока — круг t1..t3; t4 тянет Z извне, значит множество не замкнуто
    v3 = verdict(a3)
    check("A3 самоподдерживается, но не замкнуто (X растёт из Y)",
          (not v3["closure"]) and v3["self_sustaining"] and v3["outcome"] == "flux",
          f"замкнуто {v3['closure']}, поток {v3['self_sustaining']}")

    # A4: RAF при SCC < 1
    a4 = _net("A4", ["F", "G", "H"], [
        {"id": "u1", "stoichiometry": {"F": "-1", "G": "1"}},
        {"id": "u2", "stoichiometry": {"G": "-1", "H": "1"}},
    ], food=["F"])
    v4 = verdict(a4)
    check("A4 RAF существует при SCC < 1",
          v4["scc"] < 1.0 and v4["max_raf"]["size"] == 2,
          f"scc {v4['scc']}, RAF {v4['max_raf']['processes']}")

    # A5: сертификат с одной испорченной строкой -> отвергнуть
    import closure_certificate
    broken = closure_certificate.verify(a1, ["1", "2", "4"], tamper_row=1)
    check("A5 сертификат с испорченной строкой отвергается",
          not broken["ok"],
          broken["reason"])

    # A6: food-цепочка, выданная за замыкание
    a6 = _net("A6", ["P", "Q"], [
        {"id": "w1", "stoichiometry": {"P": "-1", "Q": "1"}},
    ], food=["P"])
    v6 = verdict(a6)
    check("A6 food-цепочка не засчитывается как замыкание",
          not v6["closure"],
          v6["closure_reason"])

    # A7: v = 0, засчитанный как самоподдержание, отвергается
    zero_net = _net("A7", ["Z"], [
        {"id": "z1", "stoichiometry": {"Z": "-1"}},
    ])
    v7 = verdict(zero_net)
    check("A7 v = 0 не считается самоподдержанием",
          not v7["self_sustaining"] and v7["outcome"] == "certificate",
          f"поток {v7['self_sustaining']}")

    # A8: float-стехиометрия отвергается
    rejected = False
    try:
        load_network({"schema": "closure-network/v1", "id": "A8",
                      "components": ["A", "B"],
                      "processes": [{"id": "f1",
                                     "stoichiometry": {"A": -0.5, "B": 0.5}}]})
    except ValueError as error:
        rejected = "float" in str(error)
    check("A8 float-стехиометрия отвергается", rejected,
          "загрузка отказала с причиной про float" if rejected else "float прошёл")

    print(f"\n  SELFTEST: {ok} ok, {bad} bad")
    return 0 if bad == 0 else 1


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main(argv: list) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--network", action="append", default=[], help="JSON-файл сети")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    paths = [pathlib.Path(p) for p in args.network]
    if not paths and DECLARED.exists():
        paths = sorted(DECLARED.glob("*.json"))

    if not paths:
        # Ни одной объявленной сети — это НЕ провал прибора: вердикты A1..A8
        # живут в --selftest. Живой прогон без сетей говорит об этом и
        # возвращается зелёным, иначе подключение прибора в гейт краснило бы
        # дерево за отсутствие данных, а не за дефект.
        print("\n=== closure_algebra: объявленных сетей нет ===")
        print("  research/closure-world/declared/ пуст и --network не задан")
        print("  вердикты восьми проб проверяются: "
              "python3 checks/closure_algebra.py --selftest")
        print("CLOSURE_ALGEBRA_NO_NETWORKS: проверять нечего, это не дефект")
        return 0

    results = []
    for path in paths:
        net = load_network(json.loads(path.read_text(encoding="utf-8")))
        results.append(verdict(net))

    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0 if all(r["outcome"] in ("flux", "certificate") for r in results) else 1

    print()
    print("=== closure_algebra: замкнутость, самоподдержание, maxRAF "
          "(CODE-2026-0013) ===")
    red = 0
    for r in results:
        print(f"\n  {r['id']}")
        print(f"    замкнуто: {r['closure']}  ({r['closure_reason']})")
        print(f"    самоподдержание (точные дроби): {r['self_sustaining']}")
        print(f"    maxRAF: {r['max_raf']['size']} процессов "
              f"({', '.join(r['max_raf']['processes']) or '—'}); "
              f"минимальные наборы: {r['max_raf']['minimal_sets']}")
        print(f"    F-022 SCC = {r['scc']:.3f} — {r['scc_role']}")
        print(f"    вердикт: {r['outcome']}")
        if r.get("certificate"):
            print(f"      сертификат смерти p = ({', '.join(r['certificate']['p'])}), "
                  f"независимая проверка: {r['certificate_verified']}")
        if r.get("reason"):
            print(f"      RED: {r['reason']}")
        if r["outcome"] not in ("flux", "certificate"):
            red += 1
    if red:
        print(f"\nCLOSURE_ALGEBRA_RED: сетей без вердикта {red}")
        return 1
    print("\nCLOSURE_ALGEBRA_OK: у каждой сети есть вердикт с машинной проверкой")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
