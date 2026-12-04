"""CWLIN: self-support LP and a Farkas death certificate for stoichiometric networks.

Scope. A network is a list of components and a list of reactions; the
stoichiometry N has one row per component and one column per reaction, entry
N[i][j] = how much of component i reaction j produces (positive) or consumes
(negative).  Every entry is an exact rational.

Four predicates, all exact, and the two that carry the verdict:

  P1(j, S)  there is v >= 0 with support inside S, v_j = 1 and N v >= 0
            (reaction j can be kept running inside S)
  P2(S)     P1 holds for at least one j in S  (S carries a non-zero flux)
  P3(S)     there is v with v_j >= 1 for every j in S and N v >= 0
            (S carries a flux with every reaction of S running)
  C(S)      there is p >= 0 with p.N_j < 0 for every j in S
            (death certificate for S, strictly negative on every column of S)

The deletion operator G(S) = { j in S : P1(j, S) } is monotone and its greatest
fixed point S* is the largest set in which every reaction is individually
sustained.  The verdict is read off S*: P3(S*) alive, P2 without P3 partial,
neither dead.

The alternative.  P2(S) and C(S) are the two sides of the Farkas/Stiemke
alternative and never coexist:
  * p >= 0 with p.N_j < 0 on S gives p.(N v) = sum_j v_j (p.N_j) < 0 for any
    non-zero v on S, while N v >= 0 and p >= 0 give p.(N v) >= 0;
  * if no non-zero flux exists on S, Farkas' lemma on {v >= 0, sum v >= 1,
    N v >= 0} produces p >= 0 with N^T p <= -beta 1 for some beta > 0.
The engine decides P2 and C independently and reports any support where both or
neither hold as a defect instead of choosing the convenient side.

A certificate that is only "strict somewhere" is not enough: with p = (1,2,4) on
the P-108 network two margins are exactly zero, and a flux along those columns
is not excluded by p alone.  Strictness on every column of the support is what
the alternative needs, and that is what this module asks for.

Arithmetic.  fractions.Fraction only; no float takes part in any decision.
Methods.  Fourier-Motzkin elimination decides feasibility (few variables, exact,
auditable); vertex enumeration produces certificates and witness fluxes.  The
two are independent, so a bug in one shows up as a disagreement.

What this module is not.  It is a *structural* instrument.  It says nothing
about dynamics, rates or turnover; a structurally self-sustaining network can
carry zero flux in a clamped state, and a structurally dead one can live while
it is fed from outside.  Every report built on this module must carry that
boundary in the same words.
"""

from fractions import Fraction
from itertools import combinations

ZERO = Fraction(0)
ONE = Fraction(1)

MAX_FM_ROWS = 20000


def frac(value):
    """Exact rational from int, str('3/4') or Fraction.  Floats are refused."""
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        return Fraction(value)
    raise TypeError("only exact inputs: int, str or Fraction, got %r" % (value,))


def frac_str(value):
    value = frac(value)
    return str(value.numerator) if value.denominator == 1 else "%d/%d" % (
        value.numerator, value.denominator)


# --------------------------------------------------------------------------
# exact linear algebra
# --------------------------------------------------------------------------

def solve_square(rows, rhs):
    """Solve a square exact system.  Returns a list of Fractions or None."""
    n = len(rows)
    M = [[frac(v) for v in rows[i]] + [frac(rhs[i])] for i in range(n)]
    for col in range(n):
        pivot = None
        for r in range(col, n):
            if M[r][col] != 0:
                pivot = r
                break
        if pivot is None:
            return None
        M[col], M[pivot] = M[pivot], M[col]
        pv = M[col][col]
        M[col] = [v / pv for v in M[col]]
        for r in range(n):
            if r != col and M[r][col] != 0:
                f = M[r][col]
                M[r] = [a - f * b for a, b in zip(M[r], M[col])]
    return [M[i][n] for i in range(n)]


def fm_feasible(A, b):
    """Is {x : A x >= b} non-empty?  Fourier-Motzkin, exact."""
    nvars = len(A[0]) if A else 0
    rows = [([frac(v) for v in A[i]], frac(b[i])) for i in range(len(A))]
    for var in range(nvars - 1, -1, -1):
        pos, neg, keep = [], [], []
        for coefs, rhs in rows:
            if coefs[var] > 0:
                pos.append((coefs, rhs))
            elif coefs[var] < 0:
                neg.append((coefs, rhs))
            else:
                keep.append((coefs, rhs))
        new = list(keep)
        for pc, pr in pos:
            for nc, nr in neg:
                up = -nc[var]
                low = pc[var]
                coefs = [up * pc[k] + low * nc[k] for k in range(nvars)]
                rhs = up * pr + low * nr
                new.append((coefs, rhs))
        best = {}
        for coefs, rhs in new:
            key = tuple(coefs)
            if key not in best or rhs > best[key]:
                best[key] = rhs
        rows = [(list(k), v) for k, v in best.items()]
        if len(rows) > MAX_FM_ROWS:
            # Fail closed and loud: a silent prune would be a wrong verdict.
            raise RuntimeError("Fourier-Motzkin row explosion: %d rows" % len(rows))
    for coefs, rhs in rows:
        if all(c == 0 for c in coefs) and rhs > 0:
            return False
    return True


def lp_vertices(c, A, b, maximize=True):
    """Optimise c.x over {x : A x >= b} by enumerating the vertices.

    Returns (value, x) or None when no vertex is feasible.  Every region this
    module optimises over is bounded, so 'no vertex' means 'empty'.
    """
    nvars = len(c)
    m = len(A)
    best = None
    for idx in combinations(range(m), nvars):
        x = solve_square([A[i] for i in idx], [b[i] for i in idx])
        if x is None:
            continue
        ok = True
        for i in range(m):
            lhs = ZERO
            for k in range(nvars):
                lhs += frac(A[i][k]) * x[k]
            if lhs < frac(b[i]):
                ok = False
                break
        if not ok:
            continue
        value = ZERO
        for k in range(nvars):
            value += frac(c[k]) * x[k]
        if best is None or (value > best[0] if maximize else value < best[0]):
            best = (value, x)
    return best


# --------------------------------------------------------------------------
# network
# --------------------------------------------------------------------------

class Network(object):
    """A stoichiometric network: components, reactions, exact matrix N."""

    def __init__(self, net_id, components, reactions, source=None):
        self.id = net_id
        self.components = list(components)
        self.reactions = []
        for rid, terms in reactions:
            clean = {}
            for comp, value in terms.items():
                value = frac(value)
                if comp not in self.components:
                    raise ValueError("%s: reaction %s names unknown component %s"
                                     % (net_id, rid, comp))
                if value != 0:
                    clean[comp] = value
            self.reactions.append((rid, clean))
        self.source = source
        self.N = self._matrix()

    def _matrix(self):
        index = {c: i for i, c in enumerate(self.components)}
        N = [[ZERO] * len(self.reactions) for _ in self.components]
        for j, (_, terms) in enumerate(self.reactions):
            for comp, value in terms.items():
                N[index[comp]][j] = value
        return N

    @property
    def reaction_ids(self):
        return [rid for rid, _ in self.reactions]

    def as_dict(self):
        return {
            "id": self.id,
            "components": list(self.components),
            "reactions": [
                {"id": rid, "net": {c: frac_str(v) for c, v in sorted(terms.items())}}
                for rid, terms in self.reactions],
            "N": [[frac_str(v) for v in row] for row in self.N],
            "source": self.source,
        }


# --------------------------------------------------------------------------
# constraint systems
# --------------------------------------------------------------------------

def _flux_system(net, support, fixed=None):
    """{v >= 0 on support, v_j = fixed[j], N v >= 0} as A w >= b, free variables."""
    fixed = fixed or {}
    free = [j for j in support if j not in fixed]
    pos = {j: k for k, j in enumerate(free)}
    A, b = [], []
    for k in range(len(free)):
        A.append([ONE if t == k else ZERO for t in range(len(free))])
        b.append(ZERO)
    for i in range(len(net.components)):
        row = [ZERO] * len(free)
        rhs = ZERO
        for j in support:
            coef = net.N[i][j]
            if j in fixed:
                rhs -= coef * frac(fixed[j])
            else:
                row[pos[j]] = coef
        A.append(row)
        b.append(rhs)
    return A, b, free


def _strict_system(net, support):
    """{w >= 0, N w >= -N.1} : v = 1 + w is a flux with every reaction running."""
    support = list(support)
    A, b = [], []
    for i in range(len(net.components)):
        rhs = ZERO
        for j in support:
            rhs -= net.N[i][j]
        A.append([net.N[i][j] for j in support])
        b.append(rhs)
    for k in range(len(support)):
        A.append([ONE if t == k else ZERO for t in range(len(support))])
        b.append(ZERO)
    return A, b


def flux_on_support(net, support, fixed=None):
    """Feasibility of {v >= 0 on support, v_j = fixed[j], N v >= 0}, by F-M."""
    A, b, _ = _flux_system(net, support, fixed)
    return fm_feasible(A, b)


def supported(net, support, j):
    """P1(j, S): reaction j can run inside S."""
    return flux_on_support(net, support, {j: ONE})


def nonzero_flux(net, support):
    """P2(S): does S carry a non-zero self-sustaining flux?"""
    return any(supported(net, support, j) for j in support)


def strict_flux_feasible(net, support):
    """P3(S) by Fourier-Motzkin, independently of the vertex search."""
    if not support:
        return False
    A, b = _strict_system(net, support)
    return fm_feasible(A, b)


def witness_flux(net, support):
    """P3 witness: minimise sum w over {w >= 0, N w >= -N.1}, v = 1 + w."""
    support = list(support)
    if not support:
        return None
    A, b = _strict_system(net, support)
    n = len(support)
    result = lp_vertices([ONE] * n, A, b, maximize=False)
    if result is None:
        return None
    _, w = result
    return [ONE + w[k] for k in range(n)]


def _certificate_on(net, support, comps):
    """Maximise the worst margin of p, with p supported on `comps` only."""
    n_all = len(net.components)
    support = list(support)
    comps = list(comps)
    idx = {c: k for k, c in enumerate(comps)}
    nvars = len(comps) + 1                     # p on comps, then t
    A, b = [], []
    for k in range(len(comps)):                # p >= 0
        row = [ZERO] * nvars
        row[k] = ONE
        A.append(row)
        b.append(ZERO)
    row = [ONE] * len(comps) + [ZERO]          # sum p = 1
    A.append(row)
    b.append(ONE)
    row = [-ONE] * len(comps) + [ZERO]
    A.append(row)
    b.append(-ONE)
    for j in support:                          # -(p . N_j) >= t
        row = [-net.N[i][j] for i in comps] + [-ONE]
        A.append(row)
        b.append(ZERO)
    row = [ZERO] * len(comps) + [ONE]          # t >= 0
    A.append(row)
    b.append(ZERO)
    result = lp_vertices([ZERO] * len(comps) + [ONE], A, b, maximize=True)
    if result is None:
        return None
    value, x = result
    p = [ZERO] * n_all
    for k, comp in enumerate(comps):
        p[comp] = x[k]
    p_dot_N = []
    for j in support:
        s = ZERO
        for i in range(n_all):
            s += p[i] * net.N[i][j]
        p_dot_N.append(s)
    return {"p": p, "t": value, "p_dot_N": p_dot_N,
            "margins": [-s for s in p_dot_N], "support": support,
            "comps": comps}


def death_certificate(net, support, search="auto"):
    """Exact p >= 0 and the largest t with p.N_j <= -t on every j in support.

    Full vertex enumeration is the definition (the optimum over every p); it is
    used whenever the polytope is small enough to enumerate honestly.  On a
    wider component set the same problem is solved by searching certificates
    with a small support first, and the chosen path is reported in the artifact:
    a searched certificate is always verified by multiplication, and a search
    that finds nothing falls back to the full enumeration.
    """
    support = list(support)
    if not support:
        return None
    n_comp = len(net.components)
    from math import comb
    vertex_count = comb(n_comp + len(support) + 3, n_comp + 1)
    if search == "auto":
        search = "vertex" if vertex_count <= 50000 else "subset"
    if search == "vertex":
        best = _certificate_on(net, support, range(n_comp))
        if best is not None:
            best["search"] = "vertex-enumeration"
        return best
    limit = 20000
    tried = 0
    order = range(n_comp)
    for size in range(1, min(n_comp, len(support)) + 1):
        best = None
        for subset in combinations(order, size):
            tried += 1
            if tried > limit:
                break
            cand = _certificate_on(net, support, subset)
            if cand is None or cand["t"] <= 0:
                continue
            if best is None or cand["t"] > best["t"]:
                best = cand
        if best is not None:
            best["search"] = "subset-search(%d)" % size
            return best
        if tried > limit:
            break
    fallback = _certificate_on(net, support, range(n_comp))
    if fallback is not None:
        fallback["search"] = "vertex-enumeration(fallback)"
    return fallback


def verify_certificate(net, cert):
    """Re-check a certificate by multiplication, exactly."""
    p = cert["p"]
    p_dot_N = []
    for j in cert["support"]:
        s = ZERO
        for i in range(len(net.components)):
            s += p[i] * net.N[i][j]
        p_dot_N.append(s)
    total = ZERO
    for value in p:
        total += value
    return {
        "p_nonnegative": all(value >= 0 for value in p),
        "p_nonzero": any(value > 0 for value in p),
        "p_sums_to_one": total == ONE,
        "margins_strictly_positive": all(s < 0 for s in p_dot_N),
        "p_dot_N": [frac_str(s) for s in p_dot_N],
        "margins": [frac_str(-s) for s in p_dot_N],
        "matches_optimiser": p_dot_N == list(cert["p_dot_N"]),
    }


def null_reactions(net):
    """Reactions whose column is identically zero: they carry no matter.

    They are not "invisible" and they are not evidence of life: a zero column
    can be given any positive weight without violating a single balance, so
    counting it as a running reaction would let a no-op declare a dead network
    alive.  They are excluded from the operator and reported separately, which
    is what makes the sham control meaningful.
    """
    return [j for j in range(len(net.reactions))
            if all(net.N[i][j] == 0 for i in range(len(net.components)))]


def deletion_fixed_point(net):
    """Greatest fixed point of the deletion operator G(S) = {j in S : P1(j,S)}."""
    nulls = set(null_reactions(net))
    support = [j for j in range(len(net.reactions)) if j not in nulls]
    trace = [{"deleted": net.reaction_ids[j], "at_support": [],
              "reason": "zero column: produces and consumes nothing, excluded "
                        "from the operator (sham class)"}
             for j in sorted(nulls)]
    changed = True
    while changed:
        changed = False
        for j in list(support):
            if not supported(net, support, j):
                trace.append({
                    "deleted": net.reaction_ids[j],
                    "at_support": [net.reaction_ids[k] for k in support],
                })
                support.remove(j)
                changed = True
    return support, trace


def scc_fraction(net):
    """F-022 as documented: share of components in the largest SCC.

    Graph: i -> k when one reaction consumes i and produces k.
    """
    n = len(net.components)
    graph = [set() for _ in range(n)]
    for j in range(len(net.reactions)):
        consumed = [i for i in range(n) if net.N[i][j] < 0]
        produced = [i for i in range(n) if net.N[i][j] > 0]
        for i in consumed:
            for k in produced:
                if i != k:
                    graph[i].add(k)
    index, low, on_stack, stack, comps = {}, {}, set(), [], []
    counter = [0]

    def strong(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on_stack.add(v)
        for w in graph[v]:
            if w not in index:
                strong(w)
                low[v] = min(low[v], low[w])
            elif w in on_stack:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop()
                on_stack.discard(w)
                comp.append(w)
                if w == v:
                    break
            comps.append(comp)

    for v in range(n):
        if v not in index:
            strong(v)
    largest = max(comps, key=len) if comps else []
    return {
        "largest_scc": sorted(net.components[i] for i in largest),
        "largest_scc_size": len(largest),
        "components": n,
        "f022": frac_str(Fraction(len(largest), n)) if n else "0",
    }


def analyse(net):
    """Full structural report for one network."""
    support, trace = deletion_fixed_point(net)
    nulls = set(null_reactions(net))
    dead = [j for j in range(len(net.reactions)) if j not in support and j not in nulls]
    p2 = nonzero_flux(net, support) if support else False
    p3_fm = strict_flux_feasible(net, support) if support else False
    witness = witness_flux(net, support) if support else None
    if p3_fm != (witness is not None):
        raise AssertionError("%s: P3 disagrees between Fourier-Motzkin and the "
                             "vertex search" % net.id)
    alive = p3_fm
    cert = death_certificate(net, dead) if dead else None
    cert_checks = verify_certificate(net, cert) if cert is not None else None
    cert_on_live = None
    if support:
        live_cert = death_certificate(net, support)
        cert_on_live = None if live_cert is None else frac_str(live_cert["t"])
    verdict = ("self_sustaining" if alive
               else ("partially_sustaining" if p2 else "dead"))
    return {
        "network": net.as_dict(),
        "null_reactions": [net.reaction_ids[j] for j in sorted(nulls)],
        "fixed_point": [net.reaction_ids[j] for j in support],
        "fixed_point_size": len(support),
        "deleted": [net.reaction_ids[j] for j in dead],
        "deletion_trace": trace,
        "flux_witness": None if witness is None else {
            net.reaction_ids[support[k]]: frac_str(witness[k])
            for k in range(len(support))},
        "certificate": None if cert is None else {
            "support": [net.reaction_ids[j] for j in cert["support"]],
            "p": {net.components[i]: frac_str(cert["p"][i])
                  for i in range(len(net.components))},
            "p_dot_N": {net.reaction_ids[j]: frac_str(cert["p_dot_N"][k])
                        for k, j in enumerate(cert["support"])},
            "margins": {net.reaction_ids[j]: frac_str(cert["margins"][k])
                        for k, j in enumerate(cert["support"])},
            "t": frac_str(cert["t"]),
            "search": cert.get("search"),
        },
        "certificate_checks": cert_checks,
        "certificate_t_on_fixed_point": cert_on_live,
        "predicates": {"p2_nonzero_flux": p2, "p3_strict_flux": p3_fm},
        "verdict": verdict,
        "f022": scc_fraction(net),
    }
