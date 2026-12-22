#!/usr/bin/env python3
"""checks/consumption_outcomes.py — свобода исхода: считается по АТТРАКТОРАМ, а не по носителям.

## Вопрос, который остался открытым в 1196

`checks/inhibition_fixpoints.py` показал: ингибирование увеличивает число минимальных замкнутых множеств,
но исход процесса из food остаётся единственным **во всех** сетях. Причина названа там же: модель только
добавляет молекулы, поэтому недостижимый минимум недостижим ни при каком порядке. Значит вопрос «бывает ли
свобода исхода» проверяется моделью с РАСХОДОМ — здесь она и построена.

## Что считается

Тот же генератор сетей (импортируется из `inhibition_fixpoints`), но состояние — **счётчики**: реакция
забирает входы, добавляет выходы, катализатор не тратится (если он не вход), предел `K` на молекулу.
Переход — по одной реакции за шаг, все порядки (полный обход достижимого графа).

**Исход — аттрактор**, то есть сток компоненты сильной связности достижимого графа. Это не наше
изобретение: в асинхронных сетях аттрактор определён именно так (Griffin et al. 2018, Definition 8,
DOI `10.3389/fgene.2018.00039`; Beneš, Brim, Huvar, Pastva 2023, DOI `10.1093/bioinformatics/btad158`),
поэтому счётчик и назван чужим именем, а не своим. Терминальное состояние
для этого не годится: с притоком еды система не умирает, а ходит по циклу, и терминалов у неё нет вовсе
(первая версия прибора из-за этого печатала ноль на живой системе, цикл 1198).

Три числа печатаются отдельно, потому что они расходятся:

* `attractors` — сколько стоков; **многовариантность считается по ним**;
* `distinct unions` — сколько разных объединений носителей (это НЕ то же самое: два аттрактора с одним
  носителем склеятся);
* `union not a state` — у скольких аттракторов объединение носителей не является ни одним из его состояний
  (у циклического аттрактора `{f} ⇄ {a}` объединение `{f,a}` может не существовать ни в один момент).

Три режима на одних и тех же сетях (парный дизайн): `accumulate` (контроль, модель 1196), `consume` без
притока (система вымирает) и `consume + inflow` (`∅ → food`, метаболизм).

## Знаменатель

Доля многовариантных считается по **живым** сетям: живая — та, у которой аттрактор содержит ≥ 2 молекулы.
Печатается и число живых, и интервал Уилсона ПО ЖИВЫМ: доля от всех сетей отвечает на другой вопрос и
занижает верхнюю границу (цикл 1198, разбор `sceptic`).

## Границы

`|X| = 6`, 5 реакций, food 1 молекула, один катализатор, не больше одного живого ингибитора, `K = 2`.
Ни скоростей, ни концентраций, ни обратимости; приток еды — единственный внешний поток.

Запуск: python3 checks/consumption_outcomes.py [--selftest] [--trials N] [--seeds N]
"""

from __future__ import annotations

import math
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1] / "checks"))
import inhibition_fixpoints as inh  # noqa: E402

K = 2
TRIALS = 40
SEEDS = 3
SEED = 20261221
PS = (0.0, 0.5)


def wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    z = 1.96
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - r) / d), min(1.0, (c + r) / d))


def with_inflow(net: dict) -> dict:
    """Тот же материал плюс приток еды: среда подвозит, организация расходует."""
    out = {**net, "reactions": [dict(r) for r in net["reactions"]]}
    out["reactions"].append({"name": "inflow", "inputs": [], "outputs": list(net["food"]),
                             "catalysts": [], "inhibitors": []})
    return out


def fire(state: dict, r: dict, consume: bool, cap: int = K):
    # Стехиометрия по кратности: добавка вида `[x, x]` требует ДВЕ молекулы, и проверка «каждого входа по
    # одной» пропускала состояние с одной молекулой, после чего вычитание падало (KeyError, цикл 1202).
    need: dict = {}
    for m in r["inputs"]:
        need[m] = need.get(m, 0) + 1
    for m, cnt in need.items():
        if state.get(m, 0) < cnt:
            return None
    for c in r.get("catalysts") or []:
        if state.get(c, 0) < 1:
            return None
    for i in r.get("inhibitors") or []:
        if state.get(i, 0) > 0:
            return None
    new = dict(state)
    if consume:
        for m, cnt in need.items():
            new[m] -= cnt
            if new[m] <= 0:
                del new[m]
    for m in r["outputs"]:
        new[m] = min(cap, new.get(m, 0) + 1)
    return new


def skey(state: dict) -> tuple:
    return tuple(sorted(state.items()))


def attractors_of(net: dict, consume: bool, limit: int = 20000, kcap: int = K) -> dict:
    """Стоки компонент сильной связности достижимого графа = аттракторы."""
    start = {m: 1 for m in net["food"]}
    index: dict = {}
    low: dict = {}
    stack: list = []
    on: set = set()
    comps: list = []
    counter = [0]

    def successors(state: dict) -> list:
        out = []
        for r in net["reactions"]:
            nxt = fire(state, r, consume, kcap)
            if nxt is not None and skey(nxt) != skey(state):
                out.append(nxt)
        return out

    def strongconnect(root: dict) -> None:
        index[skey(root)] = low[skey(root)] = counter[0]
        counter[0] += 1
        stack.append(root)
        on.add(skey(root))
        work = [(root, iter(successors(root)))]
        while work:
            node, it = work[-1]
            advanced = False
            for nxt in it:
                k = skey(nxt)
                if k not in index:
                    index[k] = low[k] = counter[0]
                    counter[0] += 1
                    stack.append(nxt)
                    on.add(k)
                    work.append((nxt, iter(successors(nxt))))
                    advanced = True
                    break
                if k in on:
                    low[skey(node)] = min(low[skey(node)], index[k])
            if advanced:
                continue
            work.pop()
            if work:
                parent = skey(work[-1][0])
                low[parent] = min(low[parent], low[skey(node)])
            if low[skey(node)] == index[skey(node)]:
                comp = []
                while True:
                    w = stack.pop()
                    on.discard(skey(w))
                    comp.append(w)
                    if skey(w) == skey(node):
                        break
                comps.append(comp)

    strongconnect(start)
    comp_of = {}
    for i, comp in enumerate(comps):
        for st in comp:
            comp_of[skey(st)] = i
    sink = set(range(len(comps)))
    for i, comp in enumerate(comps):
        for st in comp:
            for nxt in successors(st):
                j = comp_of.get(skey(nxt))
                if j is not None and j != i:
                    sink.discard(i)

    unions = set()
    sats: list[list] = []
    sink_pairs: list[list] = []
    sink_flux: list[list] = []
    not_set = 0
    cyclic_attr = 0
    for i in sink:
        # Сравнивать надо НАБОРЫ МОЛЕКУЛ, а не счётчики: состояния живут с точностью до K, и сравнение
        # «индикатор из единиц» с ними завышало счётчик примерно в сто раз (разбор sceptic, цикл 1198).
        state_sets = {frozenset(st.keys()) for st in comps[i]}
        union = frozenset().union(*state_sets) if state_sets else frozenset()
        unions.add(union)
        # Цикл 1216: присутствие и работа — разные метки. Продукты линий не расходуются никем, поэтому
        # счётчик молекулы равен числу её производств (до потолка): достигнутый потолок значит, что линия
        # отработала не меньше K раз, а счётчик 1 — что она сработала один раз и была закрыта запретом.
        sat_set = set()
        for st in comps[i]:
            for mol, cnt in st.items():
                if cnt >= kcap:
                    sat_set.add(mol)
        sats.append(sorted(sat_set))
        sink_pairs.append([sorted(union), sorted(sat_set)])
        # Цикл 1216 (разбор sceptic): счётчик молекулы НЕ приписывается линии — добавки качают его сами.
        # Работа линии — её реакция срабатывает ВНУТРИ аттрактора, то есть на ребре цикла внутри СК.
        fired = set()
        for st in comps[i]:
            for rr in net["reactions"]:
                nxt = fire(st, rr, consume, kcap)
                if nxt is not None and comp_of.get(skey(nxt)) == i:
                    fired.add(rr["name"])
        sink_flux.append(sorted(fired))
        if union not in state_sets:
            not_set += 1
        if len(comps[i]) > 1:
            cyclic_attr += 1
    return {"attractors": len(sink), "unions": len(unions), "union_not_set": not_set,
            "cyclic_attractors": cyclic_attr, "saturated": sats, "sink_pairs": sink_pairs, "sink_flux": sink_flux,
            "states": len(index), "cyclic": len(index) > limit,
            "supports": sorted(sorted(u) for u in unions)}


def two_lines(k: int, rng: random.Random, inhibitors: bool = False, dup: bool = False) -> dict:
    """Скелет с гарантированной живостью плюс `k` добавок (цикл 1200, `Q-CONSUME`).

    Скелет: приток еды, две линии от одной еды, взаимное ингибирование. Живость гарантирована
    конструкцией (еда приходит всегда, линии производятся из неё), поэтому «сколько исходов» здесь
    вопрос о структуре, а не о мощности генератора. `k = 0` — это фикстура 1198 с притоком: два исхода.
    """
    mols = ["f", "a", "b"] + [f"x{i}" for i in range(k)]
    reactions = [
        {"name": "rA", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": ["b"]},
        {"name": "rB", "inputs": ["f"], "outputs": ["b"], "catalysts": ["f"], "inhibitors": ["a"]},
    ]
    for i in range(k):
        pick = rng.choice(mols)
        # dup=True — добавка требует ДВЕ молекулы одного вида (цикл 1202): только такая реакция может
        # быть немой при потолке 2 и ожить при 3, то есть проверить, не свойство ли это потолка.
        inputs = [pick, pick] if dup else [pick]
        extra = {"name": f"add{i}", "inputs": inputs, "outputs": [rng.choice(mols)],
                 "catalysts": [], "inhibitors": []}
        if rng.random() < 0.5:
            extra["catalysts"] = [rng.choice(mols)]
        if inhibitors:
            extra["inhibitors"] = [rng.choice(mols)]
        reactions.append(extra)
    return with_inflow({"food": ["f"], "molecules": mols, "reactions": reactions})


def one_line() -> dict:
    """Парный контроль: вторая линия вырезана, ингибитор с первой снят. Обязан дать ОДИН исход."""
    return with_inflow({"food": ["f"], "molecules": ["f", "a"], "reactions": [
        {"name": "rA", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": []}]})


def inflow_only() -> dict:
    """Второй контроль: линий нет вовсе, остаётся один приток. Обязан дать ОДИН исход."""
    return with_inflow({"food": ["f"], "molecules": ["f"], "reactions": []})


def dumb_share(seeds: int, trials: int, k: int) -> dict:
    """Доля добавок, не сработавших ни разу, по двум плечам (цикл 1201)."""
    out = {}
    for label, inh_flag in (("A", False), ("B", True)):
        dumb = total = 0
        for si in range(seeds):
            rng = random.Random(SEED + 9001 * si + 17 * k + (0 if not inh_flag else 3))
            for _ in range(trials):
                net = two_lines(k, rng, inhibitors=inh_flag)
                fired = fired_reactions(net)
                for r in net["reactions"]:
                    if r["name"].startswith("add"):
                        total += 1
                        if r["name"] not in fired:
                            dumb += 1
        out[label] = {"dumb": dumb, "total": total,
                      "share": 100 * dumb / total if total else 0.0}
    return out

def split_by_dumb(seeds: int, trials: int, ks: tuple = (1, 2, 3)) -> list[dict]:
    """Решающий контроль к гипотезе «разница плеч — от немых добавок» (цикл 1201).

    Гипотеза предсказывает два числа, и оба проверяемы. На сетях, где НИ ОДНА добавка не сработала ни
    разу, динамика тождественна скелету, поэтому доля с двумя исходами обязана быть ровно 100 % — если
    не 100 %, прибор расходится сам с собой (обход в `fired_reactions` и в `attractors_of` — разные).
    На сетях, где сработали ВСЕ добавки, предсказание другой стороны: свобода падает. Вся разница между
    плечами A и B объясняется первым подмножеством, если только немота — причина.
    """
    rows = []
    for k in ks:
        for label, inh_flag in (("A", False), ("B", True)):
            buckets = {"dumb": [0, 0], "live": [0, 0], "mixed": [0, 0]}
            for si in range(seeds):
                rng = random.Random(SEED + 9001 * si + 17 * k + (0 if not inh_flag else 3))
                for _ in range(trials):
                    net = two_lines(k, rng, inhibitors=inh_flag)
                    fired = fired_reactions(net)
                    adds = [r["name"] for r in net["reactions"] if r["name"].startswith("add")]
                    dumb = [a for a in adds if a not in fired]
                    if len(dumb) == len(adds):
                        bucket = "dumb"
                    elif not dumb:
                        bucket = "live"
                    else:
                        bucket = "mixed"
                    buckets[bucket][0] += 1
                    if attractors_of(net, consume=True)["attractors"] == 2:
                        buckets[bucket][1] += 1
            for bucket, (clean, two) in buckets.items():
                lo, hi = wilson(two, clean)
                rows.append({"k": k, "arm": label, "bucket": bucket, "clean": clean, "two": two,
                             "lo": lo, "hi": hi})
    return rows
def k3_artifact_check(seeds: int, trials: int, ks: tuple = (1, 2)) -> list[dict]:
    """Оживают ли «немые» добавки при потолке счётчика 3 (цикл 1202).

    Немота определена при `K = 2`: реакция, не сработавшая ни разу, не меняет динамику. Но при `K = 3` та же
    реакция может получить вход, которого при `K = 2` не хватало, — и тогда вывод 1201 («половина добавок —
    балласт») окажется свойством потолка, а не сети. Проверка идёт по двум ВИДАМ добавок, потому что только
    второй может ожить:

    * `one` — добавка с одним входом; ожить не может по построению (нехватка одной молекулы при `K = 2`
      невозможна: `K = 2 >= 1`), поэтому 0 оживших здесь — структурный факт, а не измерение;
    * `dup` — добавка требует ДВЕ молекулы одного вида; при `K = 2` она срабатывает, при `K = 1` нет, а
      вопрос «немота при `K = 2`» для неё осмыслен.

    Меряется парно, на одних и тех же сетях: доля с двумя исходами при `K = 2` и при `K = 3`, число добавок
    «немая при 2, срабатывает при 3» и число сетей, где обход при `K = 3` усечён (такие не считаются, а
    печатаются отдельно).
    """
    rows = []
    for k in ks:
        for label, inh_flag in (("A", False), ("B", True)):
            for variant, dup in (("one", False), ("dup", True)):
                n = two2 = two3 = revived = adds = truncated = 0
                for si in range(seeds):
                    rng = random.Random(SEED + 4409 * si + 23 * k + (0 if not inh_flag else 7))
                    for _ in range(trials):
                        net = two_lines(k, rng, inhibitors=inh_flag, dup=dup)
                        hi = attractors_of(net, consume=True, kcap=3, limit=400000)
                        if hi["cyclic"]:
                            truncated += 1
                            continue
                        lo = attractors_of(net, consume=True, kcap=2)
                        n += 1
                        two2 += 1 if lo["attractors"] == 2 else 0
                        two3 += 1 if hi["attractors"] == 2 else 0
                        f2 = fired_reactions(net, kcap=2, limit=100000)
                        f3 = fired_reactions(net, kcap=3, limit=400000)
                        for r in net["reactions"]:
                            if not r["name"].startswith("add"):
                                continue
                            adds += 1
                            if r["name"] not in f2 and r["name"] in f3:
                                revived += 1
                rows.append({"k": k, "arm": label, "variant": variant, "n": n, "two2": two2,
                             "two3": two3, "revived": revived, "adds": adds, "truncated": truncated})
    return rows

def ceiling_check(seeds: int, trials: int, caps: tuple = (2, 3, 4), k: int = 1) -> list[dict]:
    """Плато или параметр: как доля сетей с двумя исходами меняется с потолком счётчика (цикл 1203).

    Если доля выходит на плато, потолок — предел метрики и числа при `K = 2` можно цитировать как «сколько
    свободы есть». Если растёт линейно, потолок — параметр, и любая доля без указания `K` бессмысленна.
    Рядом печатается медиана числа достижимых состояний: рост доли может объясняться просто размером
    фазового пространства, и тогда его надо нормировать, а не толковать.
    """
    rows = []
    for label, inh_flag in (("A", False), ("B", True)):
        for variant, dup in (("one", False), ("dup", True)):
            cells = {c: {"two": 0, "n": 0, "states": [], "trunc": 0} for c in caps}
            for si in range(seeds):
                rng = random.Random(SEED + 6113 * si + 29 * k + (0 if not inh_flag else 11))
                for _ in range(trials):
                    net = two_lines(k, rng, inhibitors=inh_flag, dup=dup)
                    for c in caps:
                        got = attractors_of(net, consume=True, kcap=c, limit=600000)
                        if got["cyclic"]:
                            cells[c]["trunc"] += 1
                            continue
                        cells[c]["n"] += 1
                        cells[c]["states"].append(got["states"])
                        if got["attractors"] == 2:
                            cells[c]["two"] += 1
            for c in caps:
                cell = cells[c]
                st = sorted(cell["states"])
                med = st[len(st) // 2] if st else 0
                rows.append({"arm": label, "variant": variant, "cap": c, "n": cell["n"],
                             "two": cell["two"], "median_states": med, "trunc": cell["trunc"]})
    return rows

def outcome_label(got: dict) -> str:
    """Категориальный исход, не зависящий от счётчиков: кто победил.

    Число аттракторов зависит от потолка `K` (цикл 1204: у `dup`-добавок доля при `K = 5` возвращается к
    значению при `K = 2`), поэтому наблюдать надо НЕ число, а метку: обе линии живы (`two_lines`), одна
    (`one_line`), или исход один и линии не разошлись (`other`). Метка читается по НОСИТЕЛЯМ, а счётчики в
    неё не входят по построению.
    """
    supports = [set(s) for s in got["supports"]]
    has_a = any("a" in s for s in supports)
    has_b = any("b" in s for s in supports)
    solo = [s for s in supports if not ({"a", "b"} & s)]
    if len(supports) >= 2 and has_a and has_b:
        return "both"
    if len(supports) == 1 and (has_a or has_b) and not solo:
        return "one"
    return "other"


def label_stability(seeds: int, trials: int, caps: tuple = (2, 3, 4, 5), k: int = 1) -> list[dict]:
    """Держится ли КАТЕГОРИАЛЬНЫЙ исход, когда потолок меняется (цикл 1204).

    Вопрос не «сколько аттракторов», а «устойчива ли метка». Сеть считается устойчивой, если метка одна и та же
    на всех потолках; печатается доля устойчивых и распределение меток по потолкам.
    """
    rows = []
    for label, inh_flag in (("A", False), ("B", True)):
        for variant, dup in (("one", False), ("dup", True)):
            stable = 0
            n = 0
            per_cap = {c: {"both": 0, "one": 0, "other": 0} for c in caps}
            for si in range(seeds):
                rng = random.Random(SEED + 6113 * si + 29 * k + (0 if not inh_flag else 11))
                for _ in range(trials):
                    net = two_lines(k, rng, inhibitors=inh_flag, dup=dup)
                    labels = []
                    ok = True
                    for c in caps:
                        got = attractors_of(net, consume=True, kcap=c, limit=600000)
                        if got["cyclic"]:
                            ok = False
                            break
                        lab = outcome_label(got)
                        labels.append(lab)
                        per_cap[c][lab] += 1
                    if not ok:
                        continue
                    n += 1
                    if len(set(labels)) == 1:
                        stable += 1
            rows.append({"k": k, "arm": label, "variant": variant, "n": n, "stable": stable,
                         "per_cap": per_cap})
    return rows

def three_lines_label(got: dict) -> int:
    """Сколько линий живо, по носителям (цикл 1205): 3, 2, 1 или 0 — счётчики не входят.

    Нужно, чтобы проверить ту же устойчивость к потолку, что в 1204 у двух линий: число аттракторов ходит с
    `K`, а вот «сколько линий уцелело» может и не ходить.
    """
    alive = set()
    for s in got["supports"]:
        alive |= {x for x in s if x in ("a", "b", "c")}
    return len(alive)


def winner_label(got: dict) -> str:
    """Кто победил, если уцелела одна линия: `a`, `b` или `mixed` (цикл 1205).

    Вопрос об асимметрии скелета: линии `a` и `b` построены симметрично, и если победитель распределён
    неравномерно, значит асимметрия приходит из порядка молекул в списке или из перебора, а не из химии.
    """
    alive = set()
    for s in got["supports"]:
        alive |= {x for x in s if x in ("a", "b")}
    if alive == {"a"}:
        return "a"
    if alive == {"b"}:
        return "b"
    return "mixed"


def labels3_stability(seeds: int, trials: int, caps: tuple = (2, 3, 4, 5), k: int = 1) -> list[dict]:
    """Устойчивость метки «сколько линий живо» у трёхлинейного скелета (цикл 1205)."""
    rows = []
    for c in caps:
        rows.append({"cap": c, "n": 0, "labels": {0: 0, 1: 0, 2: 0, 3: 0}})
    stable = 0
    n = 0
    for si in range(seeds):
        rng = random.Random(SEED + 3301 * si + 53 * k)
        for _ in range(trials):
            net = three_lines(k, rng)
            got_labels = []
            ok = True
            for i, c in enumerate(caps):
                got = attractors_of(net, consume=True, kcap=c, limit=600000)
                if got["cyclic"]:
                    ok = False
                    break
                lab = three_lines_label(got)
                got_labels.append(lab)
                rows[i]["n"] += 1
                rows[i]["labels"][lab] += 1
            if not ok:
                continue
            n += 1
            if len(set(got_labels)) == 1:
                stable += 1
    return [{"cap": r["cap"], "n": r["n"], "labels": r["labels"], "stable": stable, "nets": n}
            for r in rows]


def winner_split(seeds: int, trials: int, k: int = 1, kcap: int = 3) -> dict:
    """Асимметрия победителя у двух линий при фиксированном потолке (цикл 1205)."""
    cells = {"a": 0, "b": 0, "mixed": 0}
    for si in range(seeds):
        rng = random.Random(SEED + 7001 * si + 31 * k)
        for _ in range(trials):
            got = attractors_of(two_lines(k, rng), consume=True, kcap=kcap)
            if got["cyclic"]:
                continue
            cells[winner_label(got)] += 1
    return cells

def alive_set(got: dict, lines: str = "abc") -> frozenset:
    """Какие линии живы — по носителям, без счётчиков (цикл 1206)."""
    alive = set()
    for s in got["supports"]:
        alive |= {x for x in s if x in lines}
    return frozenset(alive)


def work_set(got: dict, lines: str = "abc") -> frozenset:
    """Какие линии РАБОТАЮТ: их реакция срабатывает внутри аттрактора (цикл 1217).

    Пара к `alive_set`: та читает присутствие молекулы, эта — срабатывание реакции на ребре внутри сильной
    компоненты связности. Нужна, чтобы проверить выводы 1206 (полнота метки «сколько») без присутственной метки.
    """
    names = {f"r{ch.upper()}": ch for ch in lines}
    return frozenset({names[r] for flux in got["sink_flux"] for r in flux if r in names})
def pair_sweep(seeds: int, trials: int, ks: tuple = (1, 2, 3), kcap: int = 3,
               three: bool = True, label: str = "presence") -> dict:
    """Какие именно линии уцелевают на трёхлинейном скелете (цикл 1206).

    Метка «сколько» из 1205 не различает, КАКИЕ две линии выжили. Если пары `ab`/`ac`/`bc` распределены
    неравномерно, у скелета есть сторона, скрытая меткой; если равномерно — метка полна.
    """
    out = {}
    for k in ks:
        cells: dict = {}
        for si in range(seeds):
            rng = random.Random(SEED + 3301 * si + 53 * k)
            for _ in range(trials):
                net = three_lines(k, rng) if three else two_lines(k, rng)
                got = attractors_of(net, consume=True, kcap=kcap, limit=600000)
                if got["cyclic"]:
                    continue
                alive = work_set(got) if label == "work" else alive_set(got)
                key = "".join(sorted(alive)) or "none"
                cells[key] = cells.get(key, 0) + 1
        out[k] = cells
    return out

def flux_compare(seeds: int, trials: int, k: int = 3, ns: tuple = (3,), kcap: int = 3) -> list[dict]:
    """Присутствие против работы: класс исхода под двумя метками на одних и тех же аттракторах (цикл 1216).

    Присутствие — молекула линии входит в объединение носителей аттрактора (`alive_set`).
    Работа — реакция линии срабатывает ВНУТРИ аттрактора, то есть стоит на ребре цикла внутри сильной
    компоненты связности. Счётчик молекулы для этого не годится: разбор `sceptic` показал, что добавки
    качают его сами, и 23-34 % «насыщенных» молекул насыщены без единого срабатывания своей реакции.
    """
    rows = []
    for n in ns:
        lines = "abcd"[:n]
        names = {f"r{ch.upper()}": ch for ch in lines}
        cells = {name: {"all": 0, "partial": 0, "single": 0, "none": 0} for name in ("presence", "work")}
        move = {"down": 0, "same": 0, "up": 0}
        nets = sinks = 0
        for si in range(seeds):
            rng = random.Random(SEED + 1201 * si + 37 * n + 5)
            for _ in range(trials):
                got = attractors_of(n_lines(n, k, rng), consume=True, kcap=kcap, limit=900000)
                if got["cyclic"]:
                    continue
                nets += 1
                for (union, _), flux in zip(got["sink_pairs"], got["sink_flux"]):
                    sinks += 1
                    pres = {x for x in union if x in lines}
                    work = {names[r] for r in flux if r in names}
                    for name, alive in (("presence", pres), ("work", work)):
                        if not alive:
                            cells[name]["none"] += 1
                        elif len(alive) == n:
                            cells[name]["all"] += 1
                        elif len(alive) == 1:
                            cells[name]["single"] += 1
                        else:
                            cells[name]["partial"] += 1
                    d = len(work) - len(pres)
                    move["down" if d < 0 else ("same" if d == 0 else "up")] += 1
        rows.append({"n": n, "nets": nets, "sinks": sinks, "cells": cells, "move": move})
    return rows
def n_lines(n: int, k: int, rng: random.Random) -> dict:
    """Скелет с `n` линиями от одной еды и ПОПАРНЫМ ингибированием (цикл 1208).

    Нужен, чтобы проверить, что число линий — параметр устойчивости, а не совпадение двух скелетов:
    предсказание — доля полного коллапса падает с ростом `n`.
    """
    lines = ["abcd"[i] for i in range(n)]
    mols = ["f"] + lines + [f"x{i}" for i in range(k)]
    reactions = []
    for name in lines:
        reactions.append({"name": f"r{name.upper()}", "inputs": ["f"], "outputs": [name],
                          "catalysts": ["f"], "inhibitors": [x for x in lines if x != name]})
    for i in range(k):
        extra = {"name": f"add{i}", "inputs": [rng.choice(mols)], "outputs": [rng.choice(mols)],
                 "catalysts": [], "inhibitors": []}
        if rng.random() < 0.5:
            extra["catalysts"] = [rng.choice(mols)]
        reactions.append(extra)
    return with_inflow({"food": ["f"], "molecules": mols, "reactions": reactions})


def lines_sweep(seeds: int, trials: int, k: int = 3, ns: tuple = (2, 3, 4), kcap: int = 3) -> dict:
    """Доля полного коллапса (одна линия жива или ноль) против числа линий (цикл 1208)."""
    out = {}
    for n in ns:
        cells = {"all": 0, "partial": 0, "single": 0, "none": 0}
        for si in range(seeds):
            rng = random.Random(SEED + 1201 * si + 37 * n)
            for _ in range(trials):
                got = attractors_of(n_lines(n, k, rng), consume=True, kcap=kcap, limit=900000)
                if got["cyclic"]:
                    continue
                alive = alive_set(got, "abcd"[:n])
                if not alive:
                    cells["none"] += 1
                elif len(alive) == n:
                    cells["all"] += 1
                elif len(alive) == 1:
                    cells["single"] += 1
                else:
                    cells["partial"] += 1
        out[n] = cells
    return out

def two_lines_sweep(seeds: int, trials: int, ks: tuple = (0, 1, 2, 3),
                    inhibitors: bool = False) -> list[dict]:
    """Опыт: выживает ли свобода исхода при добавлении `k` реакций. Возвращает строки по `k`.

    `inhibitors=True` — плечо B: каждая добавка получает случайный ингибитор. Разница между плечами
    и есть ответ на вопрос, чья это свобода — структуры линий или того, что добавки молчат.
    """
    rows = []
    for k in ks:
        two = one = many = 0
        for si in range(seeds):
            rng = random.Random(SEED + 7001 * si + 31 * k + (0 if not inhibitors else 5))
            for _ in range(trials):
                got = attractors_of(two_lines(k, rng, inhibitors=inhibitors), consume=True)
                if got["attractors"] == 2:
                    two += 1
                elif got["attractors"] == 1:
                    one += 1
                else:
                    many += 1
        n = two + one + many
        lo, hi = wilson(two, n)
        rows.append({"k": k, "n": n, "two": two, "one": one, "many": many,
                     "lo": lo, "hi": hi})
    return rows

def three_lines(k: int, rng: random.Random) -> dict:
    """Тот же опыт, но линий три и ингибирование попарное (цикл 1201, проверка «чья это свобода»).

    Если доля сетей с числом исходов, равным числу линий, падает с `k` так же, как у двух линий, то дело
    в числе линий, а не в ингибировании. Добавки те же: одна молекула на вход, одна на выход.
    """
    mols = ["f", "a", "b", "c"] + [f"x{i}" for i in range(k)]
    reactions = [
        {"name": "rA", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": ["b", "c"]},
        {"name": "rB", "inputs": ["f"], "outputs": ["b"], "catalysts": ["f"], "inhibitors": ["a", "c"]},
        {"name": "rC", "inputs": ["f"], "outputs": ["c"], "catalysts": ["f"], "inhibitors": ["a", "b"]},
    ]
    for i in range(k):
        extra = {"name": f"add{i}", "inputs": [rng.choice(mols)], "outputs": [rng.choice(mols)],
                 "catalysts": [], "inhibitors": []}
        if rng.random() < 0.5:
            extra["catalysts"] = [rng.choice(mols)]
        reactions.append(extra)
    return with_inflow({"food": ["f"], "molecules": mols, "reactions": reactions})


def fired_reactions(net: dict, consume: bool = True, limit: int = 20000, kcap: int = K) -> set:
    """Какие реакции срабатывают хотя бы раз за полный обход достижимых состояний.

    Нужен для проверки гипотезы «немая добавка не участвует в гонке линий»: добавка, которая не сработала
    ни разу, физически не могла ни съесть еду, ни обойти запрет, — и её вклад в исход равен нулю по
    построению, а не по статистике.
    """
    start = {m: 1 for m in net["food"]}
    seen = {skey(start)}
    queue = [start]
    fired = set()
    while queue and len(seen) < limit:
        st = queue.pop()
        for r in net["reactions"]:
            nxt = fire(st, r, consume, kcap)
            if nxt is None:
                continue
            fired.add(r["name"])
            k = skey(nxt)
            if k not in seen:
                seen.add(k)
                queue.append(nxt)
    return fired

FIXTURE = {
    "food": ["f"],
    "molecules": ["f", "a", "b"],
    "reactions": [
        {"name": "r1", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": ["b"]},
        {"name": "r2", "inputs": ["f"], "outputs": ["b"], "catalysts": ["f"], "inhibitors": ["a"]},
    ],
}

CHAIN = {
    "food": ["f"],
    "molecules": ["f", "a"],
    "reactions": [
        {"name": "r1", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": []},
    ],
}


def selftest() -> int:
    bad = []
    got = attractors_of(FIXTURE, consume=True)
    if got["attractors"] != 2:
        bad.append(f"S1: на фикстуре с расходом ожидалось 2 аттрактора, есть {got['attractors']}")
    if got["supports"] != [["a"], ["b"]]:
        bad.append(f"S2: носители на фикстуре обязаны быть ['a'] и ['b'], есть {got['supports']}")
    acc = attractors_of(FIXTURE, consume=False)
    if acc["supports"] != [["a", "f"], ["b", "f"]]:
        bad.append(f"S3: без расхода ожидались {{f,a}} и {{f,b}}, есть {acc['supports']}")
    one = attractors_of(CHAIN, consume=True)
    if one["attractors"] != 1:
        bad.append(f"S4: на цепочке ожидался 1 аттрактор, есть {one['attractors']}")
    inf = attractors_of(with_inflow(FIXTURE), consume=True)
    if inf["attractors"] != 2:
        bad.append(f"S5: с притоком еды фикстура обязана дать 2 аттрактора, есть "
                   f"{inf['attractors']} ({inf['supports']})")
    if inf["union_not_set"] < 0:
        bad.append("S6: счётчик «объединение не набор молекул» обязан считаться")
    # S7/S8 — парные контроли семьи two_lines(k) (цикл 1200): без вырезанной линии свобода обязана
    # исчезнуть, иначе прибор мерит не ингибирование, а что-то ещё.
    solo = attractors_of(one_line(), consume=True)
    if solo["attractors"] != 1:
        bad.append(f"S7: контроль с вырезанной линией обязан дать 1 аттрактор, есть {solo['attractors']}")
    bare = attractors_of(inflow_only(), consume=True)
    if bare["attractors"] != 1:
        bad.append(f"S8: контроль без линий обязан дать 1 аттрактор, есть {bare['attractors']}")
    base = attractors_of(two_lines(0, random.Random(SEED)), consume=True)
    if base["attractors"] != 2:
        bad.append(f"S9: скелет two_lines(0) обязан дать 2 аттрактора, есть {base['attractors']}")
    if bad:
        print("CONSUMPTION_SELFTEST_FAILED")
        for b in bad:
            print("  " + b)
        return 1
    print("consumption_outcomes selftest passed")
    return 0


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    trials = TRIALS
    seeds = SEEDS
    if "--trials" in argv:
        trials = int(argv[argv.index("--trials") + 1])
    if "--seeds" in argv:
        seeds = int(argv[argv.index("--seeds") + 1])
    if "--flux" in argv:
        seeds = 20
        trials = 25
        if "--seeds" in argv:
            seeds = int(argv[argv.index("--seeds") + 1])
        if "--trials" in argv:
            trials = int(argv[argv.index("--trials") + 1])
        k = 3
        if "--k" in argv:
            k = int(argv[argv.index("--k") + 1])
        ns = (2, 3, 4)
        if "--ns" in argv:
            ns = tuple(int(x) for x in argv[argv.index("--ns") + 1].split(","))
        print("FLUX: класс исхода под меткой присутствия и под меткой работы (K = 3)")
        print(f"  добавок k = {k}, сетей {trials} на точку, seed-ов {seeds}; классы: все / частично / одна / ноль")
        for row in flux_compare(seeds, trials, k, ns):
            n = row["n"]
            sinks = row["sinks"]
            nets = row["nets"]
            print(f"  линий {n}: сетей {nets}, аттракторов {sinks}")
            for name, title in (("presence", "присутствие"), ("work", "работа      ")):
                c = row["cells"][name]
                parts = ", ".join(f"{key} {c[key]}" for key in ("all", "partial", "single", "none"))
                single = 100 * c["single"] / sinks if sinks else 0.0
                alive = 100 * c["all"] / sinks if sinks else 0.0
                print(f"    {title}: {parts} | все живы {alive:.1f} %, одиночных {single:.1f} %")
            m = row["move"]
            print(f"    сдвиг вниз {m['down']}, без сдвига {m['same']}, вверх {m['up']}")
        print("FLUX: если метка работы даёт другой класс, присутствие считало след")
        return 0
    if "--lines" in argv:
        seeds = 20 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 25 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        k = 3 if "--k" not in argv else int(argv[argv.index("--k") + 1])
        print("LINES: число линий как параметр устойчивости (K = 3)")
        print(f"  добавок k = {k}, сетей {trials} на точку, seed-ов {seeds}; классы: все живы / частично / одна / ноль")
        ns = (2, 3, 4) if "--ns" not in argv else tuple(
            int(x) for x in argv[argv.index("--ns") + 1].split(","))
        for n, cells in lines_sweep(seeds, trials, k=k, ns=ns).items():
            total = sum(cells.values())
            parts = ", ".join(f"{key} {cells[key]}" for key in ("all", "partial", "single", "none"))
            single = 100 * cells["single"] / total if total else 0.0
            print(f"  линий {n}: сетей {total}; {parts} | полный коллапс в одну {single:.1f} %")
        print("LINES: если доля «одна» падает с числом линий, устойчивость — свойство числа линий, а не скелета")
        return 0
    if "--pairs" in argv:
        seeds = 20 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 25 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        print("PAIRS: какие именно линии уцелевают на трёхлинейном скелете (K = 3)")
        print(f"  сетей {trials} на точку, seed-ов {seeds}; класс — набор живых линий из a, b, c")
        ks = (1, 2, 3) if "--ks" not in argv else tuple(
            int(x) for x in argv[argv.index("--ks") + 1].split(","))
        for name, three in (("трёхлинейный", True), ("двухлинейный", False)):
            print(f"  --- {name} скелет ---")
            for k, cells in pair_sweep(seeds, trials, ks, three=three).items():
                total = sum(cells.values())
                parts = ", ".join(f"{key} {cells[key]}" for key in sorted(cells))
                pairs = {key: cells.get(key, 0) for key in ("ab", "ac", "bc")}
                psum = sum(pairs.values())
                solo = sum(v for key, v in cells.items() if len(key) == 1)
                detail = ""
                if psum:
                    detail = " | пары: " + ", ".join(f"{key} {100 * v / psum:.1f} %" for key, v in pairs.items())
                share = 100 * solo / total if total else 0.0
                print(f"  k={k}: сетей {total}; {parts}{detail} | одиночных {solo} = {share:.1f} %")
        print("PAIRS: неравномерность пар означает сторону скелета, скрытую меткой «сколько»")
        return 0
    if "--pflux" in argv:
        seeds = 20 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 25 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        ks = (1, 2, 3) if "--ks" not in argv else tuple(
            int(x) for x in argv[argv.index("--ks") + 1].split(","))
        print("PFLUX: какие линии работают, а какие только присутствуют (трёхлинейный скелет, K = 3)")
        print(f"  сетей {trials} на точку, seed-ов {seeds}; класс — набор линий")
        pres = pair_sweep(seeds, trials, ks, three=True, label="presence")
        work = pair_sweep(seeds, trials, ks, three=True, label="work")
        for k in ks:
            for label, cells in (("присутствие", pres[k]), ("работа", work[k])):
                total = sum(cells.values())
                pairs = {key: cells.get(key, 0) for key in ("ab", "ac", "bc")}
                psum = sum(pairs.values())
                share = ", ".join(f"{key} {100 * v / psum:.1f} %" for key, v in pairs.items()) if psum else "пар нет"
                solo = sum(v for key, v in cells.items() if len(key) == 1)
                trio = cells.get("abc", 0)
                none = cells.get("none", 0)
                print(f"  k={k} {label}: сетей {total}; abc {trio}, пары {psum} ({share}), одиночных {solo}, none {none}")
        print("PFLUX: если под меткой работы пар меньше, вывод 1206 о полноте метки опирался на присутствие")
        return 0
    if "--labels3" in argv:
        seeds = 20 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 25 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        k = 1 if "--k" not in argv else int(argv[argv.index("--k") + 1])
        print("LABELS3: сколько линий живо у трёхлинейного скелета и держится ли это при смене потолка")
        print(f"  скелет three_lines(k = {k}), потолки 2..5, сетей {trials} на точку, seed-ов {seeds}")
        for row in labels3_stability(seeds, trials, k=k):
            share = 100 * row["stable"] / row["nets"] if row["nets"] else 0.0
            lab = row["labels"]
            print(f"  K={row['cap']}: сетей {row['n']}, три линии {lab[3]}, две {lab[2]}, одна {lab[1]}, ноль {lab[0]};"
                  f" метка устойчива {row['stable']} = {share:.1f} % от {row['nets']}")
        print("LABELS3: устойчивость считается по всем потолкам сразу; расхождение — свойство потолка")
        return 0
    if "--winner" in argv:
        seeds = 20 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 25 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        k = 1 if "--k" not in argv else int(argv[argv.index("--k") + 1])
        print("WINNER: асимметрия скелета — кто уцелевает, когда линия остаётся одна")
        cells = winner_split(seeds, trials, k=k)
        total = sum(cells.values())
        print(f"  двухлинейный скелет, k = {k}, K = 3, сетей {total}: победил a {cells['a']}, победил b "
              f"{cells['b']}, обе живы или иначе {cells['mixed']}")
        if cells["a"] + cells["b"]:
            share = 100 * cells["a"] / (cells["a"] + cells["b"])
            print(f"  доля a среди решённых: {share:.1f} % — при симметричном скелете ожидается около 50 %")
        print("WINNER: расхождение с 50 % означает асимметрию порядка перебора, а не химии")
        return 0
    if "--labels" in argv:
        seeds = 5 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 10 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        k = 1 if "--k" not in argv else int(argv[argv.index("--k") + 1])
        print("LABELS: держится ли исход как МЕТКА (обе линии / одна / прочее) при смене потолка")
        print(f"  скелет two_lines(k = {k}), потолки 2..5, сетей {trials} на точку, seed-ов {seeds}")
        for row in label_stability(seeds, trials, k=k):
            share = 100 * row["stable"] / row["n"] if row["n"] else 0.0
            dist = ", ".join(f"K={c}: обе {row['per_cap'][c]['both']} / одна {row['per_cap'][c]['one']} /"
                              f" прочее {row['per_cap'][c]['other']}" for c in sorted(row["per_cap"]))
            print(f"  {row['arm']} {row['variant']} k={row['k']}: сетей {row['n']}, метка устойчива "
                  f"{row['stable']} = {share:.1f} %; {dist}")
        print("LABELS: устойчивость метки — это и есть проверка, что наблюдается исход, а не потолок")
        return 0
    if "--ceiling" in argv:
        seeds = 5 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 10 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        k = 1 if "--k" not in argv else int(argv[argv.index("--k") + 1])
        caps = (2, 3, 4) if "--caps" not in argv else tuple(
            int(x) for x in argv[argv.index("--caps") + 1].split(","))
        print("CEILING: плато или параметр — доля сетей с двумя исходами против потолка счётчика")
        print(f"  скелет two_lines(k = {k}), потолки {caps}, сетей {trials} на точку, seed-ов {seeds}; рядом —"
              f" медиана достижимых состояний")
        for row in ceiling_check(seeds, trials, caps, k):
            share = 100 * row["two"] / row["n"] if row["n"] else 0.0
            print(f"  {row['arm']} {row['variant']} K={row['cap']}: сетей {row['n']}, два исхода "
                  f"{row['two']} = {share:.1f} %, медиана состояний {row['median_states']}, усечено {row['trunc']}")
        print("CEILING: если доля не выходит на плато к K = 4, числа линии цитируются только вместе с K")
        return 0
    if "--k3" in argv:
        seeds = 10 if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = 20 if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        print("K3_ARTIFACT: оживают ли немые добавки при потолке счётчика 3")
        print(f"  парно на одних сетях: доля с двумя исходами при K = 2 и при K = 3; сетей {trials} на точку,"
              f" seed-ов {seeds}; one — добавка с одним входом, dup — требует двух молекул одного вида")
        for row in k3_artifact_check(seeds, trials):
            s2 = 100 * row["two2"] / row["n"] if row["n"] else 0.0
            s3 = 100 * row["two3"] / row["n"] if row["n"] else 0.0
            share = 100 * row["revived"] / row["adds"] if row["adds"] else 0.0
            print(f"  {row['arm']} k={row['k']} {row['variant']}: сетей {row['n']}, два исхода при K=2"
                  f" {s2:.1f} %, при K=3 {s3:.1f} %; добавок {row['adds']}, немых при 2 и сработавших при 3"
                  f" {row['revived']} = {share:.1f} %; усечён обход у {row['truncated']} сетей")
        print("K3_ARTIFACT: «оживание» возможно только у dup; доля двух исходов при K = 3 и есть ответ,"
              " является ли вывод 1201 свойством потолка")
        return 0
    if "--two-lines" in argv:
        seeds = SEEDS if "--seeds" not in argv else int(argv[argv.index("--seeds") + 1])
        trials = TRIALS if "--trials" not in argv else int(argv[argv.index("--trials") + 1])
        print("TWO_LINES: выживает ли свобода исхода при добавлении реакций")
        print(f"  скелет: приток f, две линии от одной еды, взаимное ингибирование; добавок k, "
              f"счётчик ≤ {K}, сетей {trials} на точку, seed-ов {seeds}")
        for label, inh_flag in (("A добавки молчат", False), ("B добавки ингибируют", True)):
            for row in two_lines_sweep(seeds, trials, inhibitors=inh_flag):
                share = 100 * row["two"] / row["n"] if row["n"] else 0.0
                print(f"  {label} k={row['k']}: сетей {row['n']}, два исхода {row['two']} = "
                      f"{share:.1f} % [{100 * row['lo']:.1f}-{100 * row['hi']:.1f}], один исход "
                      f"{row['one']}, больше двух {row['many']}")
        print("  C три линии: сколько сетей дают ровно три исхода")
        for k in (0, 1, 2, 3):
            n = two = one = many = 0
            for si in range(seeds):
                rng = random.Random(SEED + 3301 * si + 53 * k)
                for _ in range(trials):
                    got = attractors_of(three_lines(k, rng), consume=True)
                    n += 1
                    if got["attractors"] == 3:
                        two += 1
                    elif got["attractors"] == 1:
                        one += 1
                    elif got["attractors"] > 3:
                        many += 1
            lo, hi = wilson(two, n)
            print(f"  C три линии k={k}: сетей {n}, три исхода {two} = {100 * two / n:.1f} % "
                  f"[{100 * lo:.1f}-{100 * hi:.1f}], один исход {one}, больше трёх {many}")
        print("  D доля немых добавок (не сработали ни разу)")
        for k in (1, 2, 3):
            got = dumb_share(seeds, trials, k)
            print(f"  D k={k}: A немых {got['A']['dumb']}/{got['A']['total']} = {got['A']['share']:.1f} %, "
                  f"B немых {got['B']['dumb']}/{got['B']['total']} = {got['B']['share']:.1f} %")
        print("  E контроль: сети, где все добавки немые (обязано быть 100 %) и где сработали все")
        for row in split_by_dumb(seeds, trials):
            share = 100 * row["two"] / row["clean"] if row["clean"] else 0.0
            name = {"dumb": "все немые", "live": "все сработали",
                    "mixed": "смешанные"}[row["bucket"]]
            print(f"  E {row['arm']} k={row['k']} {name}: сетей {row['clean']}, два исхода "
                  f"{row['two']} = {share:.1f} % [{100 * row['lo']:.1f}-{100 * row['hi']:.1f}]")
        print("TWO_LINES: один исход — это и есть смерть свободы исхода; контроль с вырезанной линией", 
              "обязан давать один исход (S7/S8/S9 в --selftest)")
        return 0
    print("CONSUMPTION_OUTCOMES: свобода исхода при расходе молекул")
    print(f"  молекул {inh.MOLECULES}, реакций {inh.REACTIONS}, food 1, катализатор 1, счётчик ≤ {K}, "
          f"сетей {trials} на точку, seed-ов {seeds}; доля считается по ЖИВЫМ сетям")
    for p in PS:
        rows = {m: {"live": 0, "multi": 0, "sh": []} for m in ("acc", "cons", "infl")}
        b = c = cyc = not_set = cyclic_attr = 0
        per_mode_not_set = {m: 0 for m in ("acc", "cons", "infl")}
        total = 0
        for si in range(seeds):
            rng = random.Random(SEED + si * 977)
            k = round(p * inh.REACTIONS)
            per = {m: {"live": 0, "multi": 0} for m in ("acc", "cons", "infl")}
            for _ in range(trials):
                base = inh.make_skeleton(rng, 1, 1)
                net, _, _ = inh.add_live_inhibitors(base, rng, k)
                res = {"acc": attractors_of(net, consume=False),
                       "cons": attractors_of(net, consume=True),
                       "infl": attractors_of(with_inflow(net), consume=True)}
                if any(x["cyclic"] for x in res.values()):
                    cyc += 1
                    continue
                total += 1
                not_set += sum(x["union_not_set"] for x in res.values())
                for m, x in res.items():
                    per_mode_not_set[m] += x["union_not_set"]
                cyclic_attr += sum(x["cyclic_attractors"] for x in res.values())
                for m, x in res.items():
                    if any(len(s) >= 2 for s in x["supports"]):
                        per[m]["live"] += 1
                        if x["attractors"] > 1:
                            per[m]["multi"] += 1
            for m in per:
                rows[m]["live"] += per[m]["live"]
                rows[m]["multi"] += per[m]["multi"]
                rows[m]["sh"].append(per[m]["multi"] / max(1, per[m]["live"]))
            b += per["infl"]["multi"]
            c += per["acc"]["multi"]
        parts = []
        for m, label in (("acc", "без расхода"), ("cons", "расход без притока"),
                         ("infl", "расход + приток еды")):
            live = rows[m]["live"]
            multi = rows[m]["multi"]
            lo, hi = wilson(multi, live)
            parts.append(f"{label}: живых {live}, >1 аттрактора {multi} = "
                         f"{100 * multi / live if live else 0:.1f} % [{100 * lo:.1f}-{100 * hi:.1f}]")
        print(f"  p={p:.2f}: " + "; ".join(parts) + f"; объединение не набор молекул по режимам {per_mode_not_set['acc']}/{per_mode_not_set['cons']}/{per_mode_not_set['infl']} (сумма {not_set} — это НЕ число аттракторов, а счётчик по трём режимам, цикл 1199); циклических аттракторов {cyclic_attr}; "
              f"МакНемар приток/без расхода {b}/{c}; сетей {total}, зацикливаний {cyc}")
    print("CONSUMPTION_OUTCOMES: исход — аттрактор (сток SCC), многовариантность считается по аттракторам, "
          "доля — по живым сетям")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
