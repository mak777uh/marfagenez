"""CWREP: the k-out-of-m repair chain, exactly, and the repair polynomial of the review.

The chain (E[T]*delta, delta = 1 by rescaling time).
  states: n = k .. m modules intact.
  n -> n-1 at rate n (one of the n intact modules fails),
  n -> n+1 at rate u(n)   (a repair succeeds),
  n = k-1 is absorbing: fewer than k modules is the death set.
Two repair mechanisms:
  independent  u(n) = r for n < m, u(m) = 0   (repair rate does not depend on load)
  competing    u(n) = r * (1 - n/m) for n < m, u(m) = 0
               (one repair capacity is shared with maintaining the n modules that
                are still there: the more there is to hold, the less is left to
                repair)
The formula under test (external review, verified in
docs/audit/2026-12-04-CLOSURE-TOPOLOGY-REVIEW.md §2.2):

  E[T]*delta = sum_{n=k}^{m} sum_{j=n}^{m} r^(j-n) * (n-1)! / j!

Everything here is exact rational arithmetic; the only place a float appears is
the Monte-Carlo sampler in `simulate`, which exists to check the sampler, not the
formula.

Scope. A structural/kinetic statement about a repair chain with independent
failures. It says nothing about which (k, m) the real organism has, and the
competing mode is *one* specified mechanism, not a law: its deviation from the
polynomial is a property of that mechanism.
"""

from fractions import Fraction
from math import factorial, log

ZERO = Fraction(0)
ONE = Fraction(1)


def frac(value):
    if isinstance(value, Fraction):
        return value
    if isinstance(value, int):
        return Fraction(value)
    return Fraction(value)


def frac_str(value):
    value = frac(value)
    return str(value.numerator) if value.denominator == 1 else "%d/%d" % (
        value.numerator, value.denominator)


def solve_square(rows, rhs):
    """Exact Gaussian elimination; returns a list of Fractions or None."""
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


def up_rate(n, m, r, mode):
    """Repair rate out of state n."""
    if n >= m:
        return ZERO
    r = frac(r)
    if mode == "independent":
        return r
    if mode == "competing":
        return r * (ONE - Fraction(n, m))
    raise ValueError("unknown mode %r" % (mode,))


def expected_time(k, m, r, mode="independent"):
    """Exact E[T] (with delta = 1) starting from m intact modules."""
    states = list(range(k, m + 1))
    index = {n: i for i, n in enumerate(states)}
    size = len(states)
    A = [[ZERO] * size for _ in range(size)]
    b = [ONE] * size
    for n in states:
        i = index[n]
        u = up_rate(n, m, r, mode)
        A[i][i] = frac(n) + u
        if n - 1 >= k:
            A[i][index[n - 1]] -= frac(n)
        if u != 0 and n + 1 <= m:
            A[i][index[n + 1]] -= u
    solution = solve_square(A, b)
    if solution is None:
        raise ValueError("singular system for k=%r m=%r r=%r" % (k, m, r))
    return solution[index[m]]


def repair_polynomial(k, m, r):
    """The formula of the review: sum_{n=k}^{m} sum_{j=n}^{m} r^(j-n) (n-1)!/j!."""
    r = frac(r)
    total = ZERO
    for n in range(k, m + 1):
        for j in range(n, m + 1):
            total += r ** (j - n) * Fraction(factorial(n - 1), factorial(j))
    return total


def harmonic_limit(m, k=2):
    """r = 0: sum_{n=k}^{m} 1/n."""
    return sum((Fraction(1, n) for n in range(k, m + 1)), ZERO)


def slope_at_zero(k, m):
    """d/dr at r = 0: sum_{n=k}^{m-1} 1/(n(n+1))."""
    return sum((Fraction(1, n * (n + 1)) for n in range(k, m)), ZERO)


def hitting_probability(start, goal, k, m, r, mode):
    """P(reach `goal` before absorption at k-1), exact.

    goal > start is an upward hit, goal < start a downward hit.
    """
    if goal < k:
        raise ValueError("goal inside the absorbing set")
    if goal == start:
        return ONE
    lo, hi = k, m
    states = list(range(lo, hi + 1))
    index = {n: i for i, n in enumerate(states)}
    size = len(states)
    A = [[ZERO] * size for _ in range(size)]
    b = [ZERO] * size
    for n in states:
        i = index[n]
        if n == goal:
            A[i][i] = ONE
            b[i] = ONE
            continue
        u = up_rate(n, m, r, mode)
        A[i][i] = frac(n) + u
        if n - 1 >= k:
            A[i][index[n - 1]] -= frac(n)
        if u != 0 and n + 1 <= m:
            A[i][index[n + 1]] -= u
        # at n == m with u == 0 the walk can only go down: that is already in
        # the row above, nothing else to add.
    solution = solve_square(A, b)
    if solution is None:
        raise ValueError("singular hitting system")
    return solution[index[start]]


def two_thresholds(k_self, k_func, m, r, mode="independent"):
    """k_func / k_self split: functional death is reversible, organismic is not."""
    if not (k_self < k_func <= m):
        raise ValueError("need k_self < k_func <= m")
    p_functional_failure = hitting_probability(m, k_func - 1, k_self, m, r, mode)
    p_return_after_functional = hitting_probability(k_func - 1, k_func, k_self, m, r, mode)
    return {
        "k_self": k_self,
        "k_func": k_func,
        "m": m,
        "p_reach_functional_failure": frac_str(p_functional_failure),
        "p_return_after_functional_failure": frac_str(p_return_after_functional),
        "p_return_after_organismic_failure": "0",
        "absorbing_set": "n < %d" % k_self,
        "note": "организмическая смерть — поглощающее множество по построению: "
                "из n < k_self новых модулей не появляется, поэтому возврат "
                "невозможен; функциональная смерть возвратима, если k_self < k_func",
    }


# --------------------------------------------------------------------------
# Monte-Carlo sampler: checks the sampler, not the formula
# --------------------------------------------------------------------------

class Lcg(object):
    """Deterministic 63-bit LCG; no dependency on the Python RNG implementation."""

    def __init__(self, seed):
        self.state = (seed * 6364136223846793005 + 1442695040888963407) & ((1 << 63) - 1)

    def next_float(self):
        self.state = (self.state * 6364136223846793005 + 1442695040888963407) & ((1 << 63) - 1)
        return (self.state >> 11) / float(1 << 52)

    def exponential(self, rate):
        u = self.next_float()
        if u <= 0.0:
            u = 1e-18
        return -log(u) / rate


def simulate(k, m, r, seed, paths, mode="independent"):
    """Gillespie sampler of the same chain; returns mean, sd and a 99% interval."""
    r = float(r)
    rng = Lcg(seed)
    times = []
    for _ in range(paths):
        n = m
        t = 0.0
        while n >= k:
            u = r if mode == "independent" else r * (1.0 - n / m)
            if n >= m:
                u = 0.0
            total = n + u
            if total <= 0.0:
                break
            t += rng.exponential(total)
            if rng.next_float() < n / total:
                n -= 1
            else:
                n += 1
        times.append(t)
    mean = sum(times) / len(times)
    var = sum((x - mean) ** 2 for x in times) / (len(times) - 1)
    sd = var ** 0.5
    half = 2.576 * sd / (len(times) ** 0.5)
    return {
        "paths": paths,
        "mean": mean,
        "sd": sd,
        "ci99_low": mean - half,
        "ci99_high": mean + half,
        "seed": seed,
    }
