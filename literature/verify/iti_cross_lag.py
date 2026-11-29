#!/usr/bin/env python3
# Cross-organism predictability (L-026 in sim, lit-117):
# with a SHARED income pool (common food source), do contours stay
# sealed? Test: I(S_B'; S_A_t | S_B_t, E_t) -- does A's state add
# unique information about B's future beyond B's own state and the
# shared environment? Sealed prediction (lit-108/115): ~0.
# Compare --pool shared vs independent traces; shift-null on S_A.
import json, sys
import numpy as np
from collections import Counter

MIN_STEPS = 80
NSHIFT = 6

def load(path):
    d = json.load(open(path))
    cells = {}
    for f in d["frames"]:
        for s in f["samples"]:
            cells.setdefault(s["org"], {})[f["step"]] = s
    return cells

def binarize(x):
    x = np.asarray(x, float)
    if x.std() == 0:
        return np.zeros(len(x), int)
    med = np.median(x)
    for op in ("gt", "ge"):
        b = (x > med).astype(int) if op == "gt" else (x >= med).astype(int)
        if b.std() > 0:
            return b
    return b

def series(SA, SB, E, steps):
    # joint 4-state per organism: q_skin,q_core bins
    out = []
    for t in steps:
        if not (SA.get(t, {}).get("alive", True) and SB.get(t, {}).get("alive", True)):
            break
        a, b, e = SA[t], SB[t], E[t]
        out.append((a, b, e))
    if len(out) < MIN_STEPS:
        return None
    return out

def cmi_lagged(rows, shift=0):
    return _cmi_impl(rows, shift)

def _cmi_impl(rows, shift=0):
    # rows: list of (Sa_t, Sb_t, Sb_{t+1}, E_t); compute
    # I(Sb'; Sa | Sb, E) with Sa circularly shifted by `shift` steps
    # within each organism-pair series (approximation: shift index).
    n = len(rows)
    # build shifted Sa
    def joint_counts(idxs):
        c = Counter()
        for i in idxs:
            c[rows[i]] += 1
        return c
    # I(Sbnext ; Sa | Sb,Elag) where Elag = (E_{t-1},E_t) joint:
    # conditioning on income HISTORY tests whether cross-predictability
    # is just the lagged shared driver (lit-119 hypothesis).
    from collections import defaultdict
    # group by (Sb,E)
    groups = defaultdict(list)
    for i, (sa, sb, sbn, e) in enumerate(rows):
        groups[(sb, e)].append((sa, sbn))
    total = 0.0
    for (sb, e), items in groups.items():
        if len(items) < 10:
            continue
        w = len(items) / n
        # H(Sbn | Sb,E) within group ~ marginal of sbn
        c_sbn = Counter(x[1] for x in items)
        # H(Sbn | Sb,E,Sa): group by sa
        c_joint = Counter((x[0], x[1]) for x in items)
        c_sa = Counter(x[0] for x in items)
        h_cond = 0.0
        for (sa, sbn), k in c_joint.items():
            p = k / len(items)
            h_cond -= p * np.log2(p / (c_sa[sa] / len(items)))
        h_marg = 0.0
        for sbn, k in c_sbn.items():
            p = k / len(items)
            h_marg -= p * np.log2(p)
        total += w * (h_marg - h_cond)
    return float(total)

def pair_rows(cells, a, b):
    # align steps; E = shared income (same for all orgs in shared pool)
    steps = sorted(set(cells[a]) & set(cells[b]))
    rows = []
    prev_alive = True
    for i, t in enumerate(steps):
        sa, sb = cells[a][t], cells[b][t]
        if not (sa.get("alive", True) and sb.get("alive", True)):
            break
        # states
        def st(s):
            return (binarize(np.array([s["q_skin"]]))[0],
                    binarize(np.array([s["q_core"]]))[0])
        # per-organism binarization needs global median -- approximate
        # with fixed 0.5 threshold? q ranges 0..1, median ~0.5-0.8.
        # Use raw quantized values instead: round to 2 decimals -> too many.
        # Simplest robust: binarize per series below.
        rows.append((sa, sb, sa.get("income", np.nan)))
    return rows

def pair_cmi(cells, a, b, rng):
    steps = sorted(set(cells[a]) & set(cells[b]))
    seq = []
    for t in steps:
        sa, sb = cells[a][t], cells[b][t]
        if not (sa.get("alive", True) and sb.get("alive", True)):
            break
        seq.append((sa, sb))
    if len(seq) < MIN_STEPS:
        return None
    # discretize each field per-organism by its own median
    def col(get):
        return np.array([get(s) for pair in seq for s in pair], float)
    # simpler: build per-org series then binarize
    def organ_series(idx):
        qs = np.array([p[idx]["q_skin"] for p in seq])
        qc = np.array([p[idx]["q_core"] for p in seq])
        return binarize(qs) * 2 + binarize(qc)
    Sa = organ_series(0); Sb = organ_series(1)
    E = binarize(np.array([p[0].get("income", np.nan) for p in seq], float))
    inc = np.array([p[0].get("income", np.nan) for p in seq], float)
    ok = np.isfinite(inc)
    if ok.sum() < MIN_STEPS:
        return None
    Sa, Sb, E = Sa[ok], Sb[ok], E[ok]
    E2 = binarize(np.array([p[0].get("income", np.nan) for p in seq], float))
    # joint lagged env: (E_{t-1}, E_t) as 2-bit -> index 0..3
    Elag = np.zeros(len(E2), int)
    Elag[1:] = E2[:-1] * 2 + E2[1:]
    rows = [(int(Sa[i]), int(Sb[i]), int(Sb[i+1]), int(Elag[i+1])) for i in range(len(Sa)-1)]
    if len(rows) < MIN_STEPS:
        return None
    real = cmi_lagged(rows)
    nulls = []
    for _ in range(NSHIFT):
        k = int(rng.integers(1, len(rows)))
        rr = [(r[0], r[1], r[2], r[3]) for r in rows]
        # shift Sa within rows
        sa_sh = [rows[(i - k) % len(rows)][0] for i in range(len(rows))]
        rr = [(sa_sh[i], rows[i][1], rows[i][2], rows[i][3]) for i in range(len(rows))]
        nulls.append(cmi_lagged(rr))
    return real, float(np.median(nulls)) if nulls else float("nan")

def scan(path, rng):
    cells = load(path)
    orgs = sorted(cells)
    vals = []
    pairs = [(a, b) for i, a in enumerate(orgs) for b in orgs[i+1:i+6]]
    for a, b in pairs[:60]:
        r = pair_cmi(cells, a, b, rng)
        if r is not None:
            vals.append(r)
    if not vals:
        print("  no pairs")
        return
    real = np.array([v[0] for v in vals])
    nul = np.array([v[1] for v in vals])
    exc = float(np.mean(real > nul))
    print("  pairs=%d meanCrossCMI=%.4f nullMed=%.4f frac>nul=%.2f max=%.4f" % (
        len(vals), real.mean(), np.median(nul), exc, real.max()))

if __name__ == "__main__":
    rng = np.random.default_rng(21)
    for p in sys.argv[1:]:
        print("==", p)
        scan(p, rng)
