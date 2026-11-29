#!/usr/bin/env python3
# L-026 follow-up: pool-sharing topology sweep for SEALED gated chains.
# lit-108 showed: shared pool (F,U) -> 6 orgs, closed lattice,
# two incomparable orgs sharing food {E,F,U}; separate pools -> 24 orgs,
# no pattern. This script sweeps the four (F,U) sharing combos plus a
# 3-chain variant, to map exactly which sharing topology produces the
# L-026 "parallel organizations + shared food set" pattern.
# Same RS/lattice semantics as cot_lattice_twochain.py (lit-108).
from itertools import combinations

def powerset(s):
    s = list(s)
    for r in range(len(s)+1):
        for c in combinations(s, r):
            yield frozenset(c)

class RS:
    def __init__(self, species, reactions, persistent=frozenset()):
        self.M = frozenset(species); self.P = frozenset(persistent)
        self.R = [(frozenset(a), frozenset(b), frozenset(c)) for a, b, c in reactions]
    def applicable(self, S):
        return [r for r in self.R if r[0] <= S and r[2] <= S]
    def closed(self, S):
        return all(b <= S for a, b, c in self.applicable(S))
    def self_maintaining(self, S):
        used = set(); prod = set()
        for a, b, c in self.applicable(S):
            used |= a; prod |= b
        return (used - self.P) <= prod
    def orgs(self):
        return [S for S in powerset(self.M) if S and self.closed(S) and self.self_maintaining(S)]

def lattice(orgs):
    O = set(orgs)
    joins, meets = [], []
    for a in O:
        for b in O:
            u, i = a | b, a & b
            if u not in O: joins.append((a, b, u))
            if i and i not in O: meets.append((a, b, i))
    ji = [o for o in O if not any(p < o for p in O)]
    return joins, meets, ji

def sealed_chain(sk, co, food, energy):
    # food -> E conversion; repair needs E + energy carrier, catalysts:
    # skin self-repairs (cat=sk), core repair gated by skin (cat=sk)
    return [
        (frozenset([food]), frozenset(["E"]), frozenset()),
        (frozenset(["E", energy]), frozenset([sk]), frozenset([sk])),
        (frozenset(["E", energy]), frozenset([co]), frozenset([sk])),
        (frozenset([sk]), frozenset(), frozenset()),
        (frozenset([co]), frozenset(), frozenset()),
        (frozenset(["E"]), frozenset(), frozenset()),
    ]

def report(name, rs):
    orgs = sorted(rs.orgs(), key=lambda s: (len(s), sorted(s)))
    j, m, ji = lattice(orgs)
    # count incomparable org pairs sharing >=1 non-persistent species
    shared_pairs = 0
    for a, b in combinations(orgs, 2):
        if not (a <= b or b <= a) and (a & b):
            shared_pairs += 1
    print("%-46s orgs=%2d joinV=%d meetV=%d incompShared=%d ji=%d" % (
        name, len(orgs), len(j), len(m), shared_pairs, len(ji)))
    for o in orgs:
        print("      ", sorted(o))
    return orgs

E = "E"
# ---- 2 chains, four (F,U) sharing combos ----
for fshare, ushare, tag in [
    (True, True, "F+U shared"),
    (True, False, "F shared, U separate"),
    (False, True, "F separate, U shared"),
    (False, False, "F+U separate"),
]:
    if fshare and ushare:
        FA = FB = "F"; UA = UB = "U"
        species = ["F", "U", "E", "SkA", "CoA", "SkB", "CoB"]
        pers = frozenset(["F", "U"])
    elif fshare:
        FA = FB = "F"; UA, UB = "UA", "UB"
        species = ["F", "UA", "UB", "E", "SkA", "CoA", "SkB", "CoB"]
        pers = frozenset(["F", "UA", "UB"])
    elif ushare:
        FA, FB = "FA", "FB"; UA = UB = "U"
        species = ["FA", "FB", "U", "E", "SkA", "CoA", "SkB", "CoB"]
        pers = frozenset(["FA", "FB", "U"])
    else:
        FA, FB = "FA", "FB"; UA, UB = "UA", "UB"
        species = ["FA", "FB", "UA", "UB", "E", "SkA", "CoA", "SkB", "CoB"]
        pers = frozenset(["FA", "FB", "UA", "UB"])
    rs = RS(species,
            sealed_chain("SkA", "CoA", FA, UA) + sealed_chain("SkB", "CoB", FB, UB),
            persistent=pers)
    print("== 2 sealed chains, " + tag)
    report("", rs)
    print()

# ---- 3 chains, fully shared pool ----
species = ["F", "U", "E", "SkA", "CoA", "SkB", "CoB", "SkC", "CoC"]
rs = RS(species,
        sealed_chain("SkA", "CoA", "F", "U")
        + sealed_chain("SkB", "CoB", "F", "U")
        + sealed_chain("SkC", "CoC", "F", "U"),
        persistent=frozenset(["F", "U"]))
print("== 3 sealed chains, F+U shared")
report("", rs)
