#!/usr/bin/env python3
# Simplified COT organization-lattice check for docs/LIT-P5-CANDIDATES.md (A.4).
# Set-level closure + self-maintenance on catalytic flow encodings.
# CAVEAT: no stoichiometric flux/mass-maintenance test; catalysts enable,
# persistent species exempt from production requirement.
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

F, E, U, A1, A2 = "F", "E", "U", "A1", "A2"

# Variant C: autocatalytic repair — each part catalyzes its own repair
rsC = RS([F, E, U, A1, A2], [
    (frozenset([F]), frozenset([E]), frozenset()),
    (frozenset([E, U]), frozenset([A1]), frozenset([A1])),
    (frozenset([E, U]), frozenset([A2]), frozenset([A2])),
    (frozenset([A1]), frozenset(), frozenset()),
    (frozenset([A2]), frozenset(), frozenset()),
    (frozenset([E]), frozenset(), frozenset()),
], persistent=frozenset([F, U]))
print("C (autocatalytic parts):")
for o in sorted(rsC.orgs(), key=len): print("  ", sorted(o))

# Variant D: real gating — skin repair ungated, core repair cat=skin (organ.rs)
SK, CO = "Sk", "Co"
rsD = RS([F, E, U, SK, CO], [
    (frozenset([F]), frozenset([E]), frozenset()),
    (frozenset([E, U]), frozenset([SK]), frozenset()),
    (frozenset([E, U]), frozenset([CO]), frozenset([SK])),
    (frozenset([SK]), frozenset(), frozenset()),
    (frozenset([CO]), frozenset(), frozenset()),
    (frozenset([E]), frozenset(), frozenset()),
], persistent=frozenset([F, U]))
print("D (skin->core gate, as in organ.rs):")
for o in sorted(rsD.orgs(), key=len): print("  ", sorted(o))

# Variant B: two parallel parts, ungated repairs (all repairs fire when E+U present)
rsB = RS([F, E, U, A1, A2], [
    (frozenset([F]), frozenset([E]), frozenset()),
    (frozenset([E, U]), frozenset([A1]), frozenset()),
    (frozenset([E, U]), frozenset([A2]), frozenset()),
    (frozenset([A1]), frozenset(), frozenset()),
    (frozenset([A2]), frozenset(), frozenset()),
    (frozenset([E]), frozenset(), frozenset()),
], persistent=frozenset([F, U]))
print("B (parallel ungated parts):")
for o in sorted(rsB.orgs(), key=len): print("  ", sorted(o))
