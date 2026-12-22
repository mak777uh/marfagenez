#!/usr/bin/env python3
# L-026 next step: organization lattice for PARALLEL GATED CHAINS sharing
# one energy/food pool -- the real organ.rs gating semantics (skin gates
# core repair), not the autocatalytic variant C of cot_lattice.py.
# Species per chain i: Sk_i (boundary, ungated repair), Co_i (contents,
# repair gated by Sk_i). Shared: F (food), U (energy carrier, persistent),
# E (repair substrate, turns over).
# Set-level closure + self-maintenance (same caveats as cot_lattice.py).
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

def chain_reactions(prefix, sk, co, shared_food=True):
    # repair skin: needs substrate E + energy U, no catalyst
    # repair core: needs E + U, catalyst = skin (the gate)
    # decays: each part -> nothing (consumes itself)
    # E decays (turnover), F -> E conversion
    r = [
        (frozenset(["E", "U"]), frozenset([sk]), frozenset()),
        (frozenset(["E", "U"]), frozenset([co]), frozenset([sk])),
        (frozenset([sk]), frozenset(), frozenset()),
        (frozenset([co]), frozenset(), frozenset()),
        (frozenset(["E"]), frozenset(), frozenset()),
    ]
    return r

def report(name, rs):
    orgs = sorted(rs.orgs(), key=lambda s: (len(s), sorted(s)))
    print("== %s: %d species, %d organizations" % (name, len(rs.M), len(orgs)))
    for o in orgs:
        print("   ", sorted(o))
    j, m, ji = lattice(orgs)
    print("   union/intersection violations: join=%d meet=%d" % (len(j), len(m)))
    print("   join-irreducibles:", [sorted(x) for x in ji])
    print()
    return orgs

F, U, E = "F", "U", "E"
SkA, CoA, SkB, CoB = "SkA", "CoA", "SkB", "CoB"

# (a) single gated chain + shared pool (reproduces variant D expectation)
rs1 = RS([F, U, E, SkA, CoA],
         [(frozenset([F]), frozenset([E]), frozenset())] + chain_reactions("A", SkA, CoA),
         persistent=frozenset([F, U]))
report("1 gated chain, shared pool", rs1)

# (b) TWO gated chains sharing ONE pool -- the candidate for L-026
rs2 = RS([F, U, E, SkA, CoA, SkB, CoB],
         [(frozenset([F]), frozenset([E]), frozenset())]
         + chain_reactions("A", SkA, CoA) + chain_reactions("B", SkB, CoB),
         persistent=frozenset([F, U]))
report("2 gated chains, shared pool", rs2)

# (c) two chains, SEPARATE pools (UA/UB, EA/EB, FA/FB) -- control
FA, FB, UA, UB, EA, EB = "FA", "FB", "UA", "UB", "EA", "EB"
rs3 = RS([FA, FB, UA, UB, EA, EB, SkA, CoA, SkB, CoB],
         [(frozenset([FA]), frozenset([EA]), frozenset()),
          (frozenset([FB]), frozenset([EB]), frozenset()),
          (frozenset([EA, UA]), frozenset([SkA]), frozenset()),
          (frozenset([EA, UA]), frozenset([CoA]), frozenset([SkA])),
          (frozenset([SkA]), frozenset(), frozenset()),
          (frozenset([CoA]), frozenset(), frozenset()),
          (frozenset([EA]), frozenset(), frozenset()),
          (frozenset([EB, UB]), frozenset([SkB]), frozenset()),
          (frozenset([EB, UB]), frozenset([CoB]), frozenset([SkB])),
          (frozenset([SkB]), frozenset(), frozenset()),
          (frozenset([CoB]), frozenset(), frozenset()),
          (frozenset([EB]), frozenset(), frozenset())],
         persistent=frozenset([FA, FB, UA, UB]))
report("2 gated chains, separate pools", rs3)

# (d) FIX: each contour seals itself -- skin repair autocatalytic (cat=Sk_i),
# core repair gated by skin (cat=Sk_i). This is the honest encoding of
# "repair happens inside each contour": without it, ungated repairs of the
# OTHER contour are applicable inside a subset and force union.
def sealed_chain(sk, co):
    return [
        (frozenset(["E", "U"]), frozenset([sk]), frozenset([sk])),   # skin self-repair
        (frozenset(["E", "U"]), frozenset([co]), frozenset([sk])),   # core repair, gated by skin
        (frozenset([sk]), frozenset(), frozenset()),
        (frozenset([co]), frozenset(), frozenset()),
        (frozenset(["E"]), frozenset(), frozenset()),
    ]

rs4 = RS([F, U, E, SkA, CoA],
         [(frozenset([F]), frozenset([E]), frozenset())] + sealed_chain(SkA, CoA),
         persistent=frozenset([F, U]))
report("1 sealed gated chain", rs4)

rs5 = RS([F, U, E, SkA, CoA, SkB, CoB],
         [(frozenset([F]), frozenset([E]), frozenset())]
         + sealed_chain(SkA, CoA) + sealed_chain(SkB, CoB),
         persistent=frozenset([F, U]))
report("2 sealed gated chains, shared pool", rs5)

# (e) sealed chains, separate pools -- control for the shared-food pattern
rs6 = RS([FA, FB, UA, UB, EA, EB, SkA, CoA, SkB, CoB],
         [(frozenset([FA]), frozenset([EA]), frozenset()),
          (frozenset([FB]), frozenset([EB]), frozenset()),
          (frozenset([EA, UA]), frozenset([SkA]), frozenset([SkA])),
          (frozenset([EA, UA]), frozenset([CoA]), frozenset([SkA])),
          (frozenset([SkA]), frozenset(), frozenset()),
          (frozenset([CoA]), frozenset(), frozenset()),
          (frozenset([EA]), frozenset(), frozenset()),
          (frozenset([EB, UB]), frozenset([SkB]), frozenset([SkB])),
          (frozenset([EB, UB]), frozenset([CoB]), frozenset([SkB])),
          (frozenset([SkB]), frozenset(), frozenset()),
          (frozenset([CoB]), frozenset(), frozenset()),
          (frozenset([EB]), frozenset(), frozenset())],
         persistent=frozenset([FA, FB, UA, UB]))
report("2 sealed gated chains, separate pools", rs6)
