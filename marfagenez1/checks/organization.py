#!/usr/bin/env python3
"""checks/organization.py — структурный детектор COT/RAF на JSON-сети (S3-мост).

## Что это

Чистый Python, без зависимостей. Читает сеть из JSON и отвечает на три вопроса
по определениям chemical organization theory — ДОСЛОВНО по документу аудита
`docs/audit/COT-2026-12-08.md` §2 (цитаты там выверены по первоисточнику,
Dittrich & Speroni di Fenizio 2007, L-042), не переизобретаются:

* `Closed` — **Definition 2**: «A set C ⊆ M is **closed**, if for all reactions
  (A → B) ∈ R, with A a multiset of elements in C (A ∈ PM(C)), B is also a
  multiset of elements in C». Здесь кратности не важны (носитель множества —
  как в `laws/Medium/Organization.lean`, `closed_support`): реакция **включена**
  (enabled), если все её входы И катализаторы лежат в C; закрытость: у каждой
  включённой реакции все выходы лежат в C. (В Lean это `closedB`, `Def 2`.)
* `SelfMaintaining` — **Definition 4**: «A set of molecules S ⊆ M is called
  **self-maintaining**, if all molecules s ∈ S that are used-up within S are
  also produced within that set S». Здесь: UsedUp(m) = m — вход какой-то
  включённой реакции; Produced(m) = m — выход какой-то включённой реакции;
  для каждого m ∈ C: UsedUp(m) → Produced(m). (В Lean — `selfMaintainingB`.)
* `Organization` — **Definition 5**: Closed ∧ SelfMaintaining. («Every
  organization is a semi-organization» — у нас это одно и то же множество.)

## RAF по Hordijk–Steel — что именно берётся

Определение — `L-095` (атом `FAST-S7ZG-01` в `literature/map/atoms.jsonl`),
Hordijk & Steel 2003/2004, «Detecting autocatalytic, self-sustaining sets in
chemical reaction systems», J. Theor. Biol. 227(4):451–461,
DOI 10.1016/j.jtbi.2003.11.020 (в базе — «verified»); формулировка
воспроизведена по вторичному источнику (PMC6315399, доступ partial — это
названо, а не скрыто). Дословно из атома:

* **(RA)** каждая реакция r ∈ R' катализируется хотя бы одной молекулой,
  которая либо в food set F, либо произведена другой реакцией из R';
* **(F-generated)** реакции R' можно упорядочить так, что каждый реагент
  каждой реакции — либо продукт более ранней реакции, либо элемент F.

Алгоритмически (как в детекции Hordijk–Steel): строим F(R) — замыкание F под
R, где на каждом шаге применяем реакцию из R, чьи **реагенты** уже лежат в
накопленном множестве (условие катализа на ГЕНЕРАЦИЮ не налагается; он
проверяется отдельно в RA). R — RAF ⇔ RA ∧ F-generated:
RA = ∀r ∈ R: catalysts(r) ∩ F(R) ≠ ∅; F-generated = ∀r ∈ R: inputs(r) ⊆ F(R).

**Внимание (цикл 1170, `docs/FINDING-2029.md`).** Это **прочтение с замыканием**, а не §3
первоисточника. Первоисточник прочитан (PDF стр. 3): «reflexively autocatalytic (RA) for Q if
for all r ∈ R0 there exists an x ∈ supp(R0) : (x, r) ∈ C», и в пересказе самих авторов — «every
reaction is catalysed by at least one molecule **involved in a reaction in R0**». `supp(R0)` —
участники реакций набора, а не замыкание еды. Поэтому `raf()` ниже берёт катализатор из `F(R)`
(на этом прочтении стоят замеры циклов 1120–1169), а §3 реализует отдельная функция
`raf_source()`. Расходятся они ровно там, где катализатор даёт еда, но в реакциях набора он не
участвует: `∅ → a` с катализатором `food` — `raf()` говорит RAF, `raf_source()` — нет.

## Сеть (формат JSON)

    {"molecules": ["food", "a", ...],
     "food":      ["food"],
     "reactions": [{"name": "raf1", "inputs": ["food"],
                    "outputs": ["a"], "catalysts": ["a"]}]}

## Негативный контроль (обязательный)

`--selftest` держит обе стороны: на `rafNet` (та же сеть, что Lean-инстансы
`laws/Medium/Organization.lean:113-166` — inflow/rafNet/rafNoInflow/rafNoCatalyst/unionNet/chainNet/foodNet и subsets) детектор обязан сказать «организация»
для `[food, a, b]` и «не организация» для `[a, b]`; на сети со СНЯТЫМ
катализатором одной реакции (`rafNoCatalyst`, Lean:131) — «не организация»
для `[food, b]`, и это краснеет ПО ИМЕНИ, если подмена не видна.

## Коды возврата

0 — зелено; 1 — красное (названо поимённо); 2 — судить нельзя (сеть не читается).
"""
from __future__ import annotations

import argparse
import json
import sys


def _enabled(net: dict, r: dict, c: frozenset) -> bool:
    """Включена ли реакция при множестве C: входы И катализаторы в C."""
    return all(m in c for m in r["inputs"]) and all(m in c for m in r["catalysts"])


def closed(net: dict, c: frozenset) -> bool:
    """Definition 2 (дословно, см. шапку): активные реакции не выносят продукт наружу."""
    return all(all(m in c for m in r["outputs"])
               for r in net["reactions"] if _enabled(net, r, c))


def _used_up(net: dict, c: frozenset, m: str) -> bool:
    return any(m in r["inputs"] for r in net["reactions"] if _enabled(net, r, c))


def _produced(net: dict, c: frozenset, m: str) -> bool:
    return any(m in r["outputs"] for r in net["reactions"] if _enabled(net, r, c))


def self_maintaining(net: dict, c: frozenset) -> bool:
    """Definition 4 (дословно, см. шапку): расходуемое внутри C производится внутри C."""
    return all(_produced(net, c, m) for m in c if _used_up(net, c, m))


def organization(net: dict, c: list[str]) -> bool:
    """Definition 5: Closed ∧ SelfMaintaining."""
    cs = frozenset(c)
    return closed(net, cs) and self_maintaining(net, cs)


def closure_of_food(net: dict, reactions: list[dict], food: list[str]) -> set:
    """F(R): замыкание food под реагентами реакций (условие катализа на
    генерацию не налагается — см. шапку, «что именно берётся»)."""
    cur = set(food)
    changed = True
    while changed:
        changed = False
        for r in reactions:
            if all(m in cur for m in r["inputs"]) and not all(m in cur for m in r["outputs"]):
                cur.update(r["outputs"])
                changed = True
    return cur


def raf(net: dict, reaction_names: list[str] | None = None) -> dict:
    """RAF в прочтении с замыканием: RA берёт катализатор из `F(R)`.

    Это **не** §3 первоисточника (там `x ∈ supp(R0)`, участники реакций набора) — см.
    `docs/FINDING-2029.md`. Имя оставлено прежним, потому что на нём стоят замеры циклов
    1120–1169 и база `lab/ra-readings.json`; ровно эту разницу считает `checks/ra_readings.py`.
    Прочтение первоисточника — `raf_source()`.
    """
    food = list(net["food"])
    reactions = net["reactions"] if reaction_names is None else \
        [r for r in net["reactions"] if r["name"] in set(reaction_names)]
    fr = closure_of_food(net, reactions, food)
    ra = all(any(k in fr for k in r["catalysts"]) for r in reactions)
    fgen = all(all(m in fr for m in r["inputs"]) for r in reactions)
    return {"RA": ra, "F_generated": fgen, "RAF": ra and fgen, "F(R)": sorted(fr)}


def raf_source(net: dict, reaction_names: list[str] | None = None) -> dict:
    """RAF дословно по §3 первоисточника: катализатор из `supp(R')` — участников реакций набора.

    Отличие от `raf()` ровно одно: RA проверяется по `supp(R')` (входы ∪ выходы реакций набора),
    а не по `F(R)` (замыканию еды). Условие F-generated у обоих одинаковое — оно про генерацию,
    не про катализ, и в §3 записано отдельно: `ρ(R0) ⊆ cl_{R0}(F)`.
    """
    food = list(net["food"])
    reactions = net["reactions"] if reaction_names is None else         [r for r in net["reactions"] if r["name"] in set(reaction_names)]
    if not reactions:
        return {"RA": False, "F_generated": False, "RAF": False, "F(R)": [], "supp": []}
    fr = closure_of_food(net, reactions, food)
    part: set = set()
    for r in reactions:
        part.update(r["inputs"])
        part.update(r["outputs"])
    ra = all(any(k in part for k in r["catalysts"]) for r in reactions)
    fgen = all(all(m in fr for m in r["inputs"]) for r in reactions)
    return {"RA": ra, "F_generated": fgen, "RAF": ra and fgen,
            "F(R)": sorted(fr), "supp": sorted(part)}


# --------------------------------------------------------------------selftest---

RAFNET = {
    "molecules": ["food", "a", "b"],
    "food": ["food"],
    "reactions": [
        {"name": "inflow", "inputs": [], "outputs": ["food"], "catalysts": []},
        {"name": "raf1", "inputs": ["food"], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "raf2", "inputs": ["a"], "outputs": ["b"], "catalysts": ["b"]},
        {"name": "raf3", "inputs": ["b"], "outputs": ["a"], "catalysts": ["a"]},
    ],
}

RAFNO_CATALYST = {
    "molecules": ["food", "a", "b"],
    "food": ["food"],
    "reactions": [
        {"name": "inflow", "inputs": [], "outputs": ["food"], "catalysts": []},
        {"name": "raf1", "inputs": ["food"], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "raf2", "inputs": ["a"], "outputs": ["b"], "catalysts": ["b"]},
        {"name": "raf3", "inputs": ["b"], "outputs": ["a"], "catalysts": []},
    ],
}

UNIONNET = {
    "molecules": ["a", "b", "c"],
    "food": [],
    "reactions": [
        {"name": "uni1", "inputs": [], "outputs": ["a"], "catalysts": ["a"]},
        {"name": "uni2", "inputs": [], "outputs": ["b"], "catalysts": ["b"]},
        {"name": "uni3", "inputs": ["a", "b"], "outputs": ["c"], "catalysts": []},
    ],
}

# Lean-вердикты (закреплены теоремами `laws/Medium/Organization.lean` — see refs).
LEAN_VERDICTS = {
    ("rafNet", "food,a,b"): {"organization": True,
                             "lean": "raf_organization (Organization.lean:585)"},
    ("rafNet", "a,b"): {"organization": False,
                        "lean": "raf_without_food_not_organization (:591)"},
    ("rafNet", "food,b"): {"organization": True,
                           "lean": "raf_food_b_organization (:596)"},
    ("rafNoCatalyst", "food,b"): {"organization": False,
                                  "lean": "raf_catalyst_dropped_rejects (:603)"},
    ("unionNet", "a"): {"organization": True,
                        "lean": "union_left_organization (:625)"},
    ("unionNet", "b"): {"organization": True,
                        "lean": "union_right_organization (:629)"},
    ("unionNet", "a,b"): {"organization": False,
                          "lean": "union_not_organization (:636)"},
}


def selftest() -> int:
    fail: list[str] = []
    # S1: rafNet [food,a,b] — организация (Lean: raf_organization)
    if not organization(RAFNET, ["food", "a", "b"]):
        fail.append("S1: rafNet [food,a,b] обязан быть организацией (Lean raf_organization)")
    # S2: rafNet [a,b] без пищи — НЕ организация (Lean: raf_without_food_not_organization)
    if organization(RAFNET, ["a", "b"]):
        fail.append("S2: rafNet [a,b] без пищи обязан НЕ быть организацией")
    # S3: unionNet [a,b] — НЕ организация (Lean: closed_not_monotone_in_set)
    if organization(UNIONNET, ["a", "b"]):
        fail.append("S3: unionNet [a,b] обязан НЕ быть организацией (замыкание не монотонно)")
    # S4 (негативный контроль, поимённо): снятый катализатор обязан отвергнуть сеть
    if organization(RAFNO_CATALYST, ["food", "b"]):
        fail.append("S4 NEGATIVE (rafNoCatalyst, C=[food,b]): катализатор raf3 снят — "
                    "детектор обязан отвергнуть организацию; отвержение не видно")
    # S5: сверка с Lean-вердиктами (одна и та же сеть в двух формализмах)
    for (net_name, c_str), want in LEAN_VERDICTS.items():
        net = {"rafNet": RAFNET, "rafNoCatalyst": RAFNO_CATALYST, "unionNet": UNIONNET}[net_name]
        got = organization(net, c_str.split(","))
        if got != want["organization"]:
            fail.append(f"S5 ({net_name}, C=[{c_str}]): детектор {got}, Lean "
                        f"{want['organization']} ({want['lean']}) — расхождение формализмов")
    # S6: RAF на rafNet-реакциях: reflexively autocatalytic + F-generated
    got = raf(RAFNET, ["raf1", "raf2", "raf3"])
    if not (got["RA"] and got["F_generated"] and got["RAF"]):
        fail.append(f"S6: {got['RAF']} на rafNet-ядре обязан быть RAF ({got})")
    # S7 (негативный, поимённо): тот же RAF-набор в сети со снятым катализатором raf3
    got = raf(RAFNO_CATALYST, ["raf1", "raf2", "raf3"])
    if got["RAF"]:
        fail.append("S7 NEGATIVE (rafNoCatalyst ядро): без катализатора raf3 "
                    "RA обязан сняться")
    if fail:
        print("organization --selftest: КРАСНОЕ:")
        for f in fail:
            print(f"  FAIL {f}")
        return 1
    print(f"organization --selftest: зелено (S1-S7, обе стороны, сверка с Lean {len(LEAN_VERDICTS)}/{len(LEAN_VERDICTS)})")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("net", nargs="?", help="JSON-файл сети")
    ap.add_argument("--set", default="", help="множество C через запятую (пусто: [])")
    ap.add_argument("--raf", action="store_true",
                    help="проверить RAF на подмножестве реакций (--reactions) или всей сети")
    ap.add_argument("--reactions", default=None, help="реакции RAF через запятую")
    ap.add_argument("--selftest", action="store_true", help="фикстуры в памяти")
    args = ap.parse_args()
    if args.selftest:
        if args.net:
            print("--selftest не сочетается с сетью")
            return 2
        return selftest()
    if not args.net:
        ap.print_help()
        return 2
    try:
        net = json.load(open(args.net, encoding="utf-8"))
    except OSError as exc:
        print(f"rc=2: сеть не читается: {exc}")
        return 2
    c = [m for m in args.set.split(",") if m]
    if args.raf:
        print(json.dumps(raf(net, args.reactions.split(",") if args.reactions else None),
                         ensure_ascii=False))
        return 0
    print(json.dumps({
        "C": c,
        "Closed": closed(net, frozenset(c)),
        "SelfMaintaining": self_maintaining(net, frozenset(c)),
        "Organization": organization(net, c),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
