#!/usr/bin/env python3
"""checks/flux_membership.py — сколько членства в терминале держится работой, а сколько — следом.

## Вопрос (цикл 1215)

Метка класса исхода (`alive_set` в `consumption_outcomes.py`, `held > EPS` в мире) считает ПРИСУТСТВИЕ
молекулы. Разовый запуск реакции оставляет молекулу навсегда, поэтому присутствие может считать след.
Dittrich & Speroni di Fenizio 2007 (`10.1007/s11538-006-9130-8`) называют членство по потоку
mass-maintaining (Definition 6) и дают контрпример: комбинаторно самоподдерживающееся множество в
проточном реакторе не является mass-maintaining.

## Что считается

Для терминального состояния `S` (все порядки, по одной реакции за шаг) молекула `m` считается
ПРОИЗВОДИМОЙ, если есть реакция с `m` в выходах, применимая при `S`. Иначе `m` — СЛЕД: она присутствует,
но ни одна разрешённая реакция её уже не производит. Доли считаются по парам (терминал, молекула) и по
терминалам. Это комбинаторное необходимое условие Definition 6; полный потоковый тест решает `M v >= 0`.

Запуск: python3 checks/flux_membership.py [--selftest] [--fixture] [--family N]
"""

from __future__ import annotations

import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

import inhibition_fixpoints as F  # noqa: E402

SEED = 20261225


def trace_split(net: dict) -> dict:
    """Сколько молекул в терминалах производятся, а сколько висят следом."""
    terms = F.terminals(net)
    food = set(net["food"])
    pairs = trace = 0
    terms_with_trace = 0
    per_mol: dict[str, int] = {}
    for s in terms:
        has = False
        for m in sorted(s):
            if m in food:
                continue
            pairs += 1
            produced = any(m in r["outputs"] and F.applicable(r, s) for r in net["reactions"])
            if not produced:
                trace += 1
                has = True
                per_mol[m] = per_mol.get(m, 0) + 1
        if has:
            terms_with_trace += 1
    return {"terminals": len(terms), "pairs": pairs, "trace": trace,
            "terms_with_trace": terms_with_trace, "per_mol": per_mol}


def fixture_with_bypass(bypass: dict | None) -> dict:
    """Фикстура 2038: две линии взаимно запрещают друг друга; `bypass` — добавка (цикл 1214)."""
    mols = ["f", "a", "b", "c", "d"]
    reactions = [
        {"name": "r1", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": ["b"]},
        {"name": "r2", "inputs": ["f"], "outputs": ["b"], "catalysts": ["f"], "inhibitors": ["a"]},
    ]
    if bypass is not None:
        reactions.append(bypass)
    return {"food": ["f"], "molecules": mols, "reactions": reactions}


def arms() -> list[tuple[str, dict | None]]:
    return [
        ("без добавки", None),
        ("обход a без своего ингибитора",
         {"name": "r3", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": []}),
        ("обход a со своим мёртвым ингибитором d",
         {"name": "r3", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": ["d"]}),
        ("обход нового продукта c",
         {"name": "r3", "inputs": ["f"], "outputs": ["c"], "catalysts": ["f"], "inhibitors": []}),
    ]


def family(seeds: int, trials: int, food_n: int = 1, cats_n: int = 1, inh: int = 1) -> list[dict]:
    """Случайные скелеты с живыми ингибиторами: доля терминалов, несущих след."""
    rows = []
    for si in range(seeds):
        rng = random.Random(SEED + 7919 * si)
        for _ in range(trials):
            net = F.make_skeleton(rng, food_n, cats_n)
            net, _, _ = F.add_live_inhibitors(net, rng, inh)
            rows.append(trace_split(net))
    return rows

def net040(k: int, rng: random.Random) -> dict:
    """Трёхлинейный скелет с попарным запретом плюс `k` добавок — дискретный аналог FINDING-2040."""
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
    return {"food": ["f"], "molecules": mols, "reactions": reactions}


def family040(seeds: int, trials: int, ks: tuple = (0, 1, 2, 3)) -> list[dict]:
    """Доля терминалов со следом и доля следа среди пар против числа добавок."""
    rows = []
    for k in ks:
        nets = terms = twt = pairs = trace = 0
        for si in range(seeds):
            rng = random.Random(SEED + 104729 * si + 31 * k)
            for _ in range(trials):
                got = trace_split(net040(k, rng))
                nets += 1
                terms += got["terminals"]
                twt += got["terms_with_trace"]
                pairs += got["pairs"]
                trace += got["trace"]
        rows.append({"k": k, "nets": nets, "terminals": terms, "terms_with_trace": twt,
                     "pairs": pairs, "trace": trace})
    return rows

def selftest() -> int:
    ok = 0
    chain = {"food": ["f"], "molecules": ["f", "a"], "reactions": [
        {"name": "r1", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": []}]}
    got = trace_split(chain)
    print("SELFTEST 1 цепочка:", got)
    ok += 1 if got["trace"] == 0 and got["terminals"] == 1 else 0
    byp = {"name": "r3", "inputs": ["f"], "outputs": ["a"], "catalysts": ["f"], "inhibitors": []}
    got2 = trace_split(fixture_with_bypass(byp))
    print("SELFTEST 2 фикстура с обходом:", got2)
    ok += 1 if got2["trace"] >= 1 and got2["terms_with_trace"] >= 1 else 0
    got3 = trace_split(fixture_with_bypass(None))
    print("SELFTEST 3 фикстура без добавки:", got3)
    ok += 1 if got3["trace"] == 0 else 0
    print(f"SELFTEST: {ok}/3")
    return 0 if ok == 3 else 1


def main(argv: list[str]) -> int:
    if "--selftest" in argv:
        return selftest()
    if "--fixture" in argv or not argv:
        print("FIXTURE: сколько членства в терминале держится работой (фикстура 2038)")
        for label, bypass in arms():
            got = trace_split(fixture_with_bypass(bypass))
            terms = got["terminals"]
            pairs = got["pairs"]
            tr = got["trace"]
            twt = got["terms_with_trace"]
            share = 100 * tr / pairs if pairs else 0.0
            print(f"  {label}: терминалов {terms}, пар (терминал, молекула) {pairs}, след {tr} = {share:.1f} %;"
                  f" терминалов со следом {twt}")
        print("FIXTURE: след — молекула, которую ни одна разрешённая реакция уже не производит")
    if "--family" in argv:
        seeds = 10
        trials = 20
        if "--seeds" in argv:
            seeds = int(argv[argv.index("--seeds") + 1])
        if "--trials" in argv:
            trials = int(argv[argv.index("--trials") + 1])
        rows = family(seeds, trials)
        nets = len(rows)
        with_trace = sum(1 for r in rows if r["terms_with_trace"])
        pairs = sum(r["pairs"] for r in rows)
        trace = sum(r["trace"] for r in rows)
        terms = sum(r["terminals"] for r in rows)
        twt = sum(r["terms_with_trace"] for r in rows)
        print("FAMILY: случайные скелеты с живыми ингибиторами, присутствие против работы")
        print(f"  сетей {nets}, терминалов {terms}; терминалов со следом {twt} = {100 * twt / terms:.1f} %")
        print(f"  сетей хоть с одним следом {with_trace} = {100 * with_trace / nets:.1f} %")
        print(f"  пар (терминал, молекула) {pairs}, из них след {trace} = {100 * trace / pairs:.1f} %")
    if "--e040" in argv:
        seeds = 10
        trials = 20
        if "--seeds" in argv:
            seeds = int(argv[argv.index("--seeds") + 1])
        if "--trials" in argv:
            trials = int(argv[argv.index("--trials") + 1])
        print("E040: трёхлинейный скелет с запретами плюс k добавок; присутствие против работы")
        for row in family040(seeds, trials):
            nets = row["nets"]
            terms = row["terminals"]
            twt = row["terms_with_trace"]
            pairs = row["pairs"]
            trace = row["trace"]
            s1 = 100 * twt / terms if terms else 0.0
            s2 = 100 * trace / pairs if pairs else 0.0
            print(f"  добавок {row['k']}: сетей {nets}, терминалов {terms}, со следом {twt} = {s1:.1f} %;"
                  f" пар {pairs}, след {trace} = {s2:.1f} %")
        print("E040: след — линия, сработавшая до появления своего ингибитора")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
