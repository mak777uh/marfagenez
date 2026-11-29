#!/usr/bin/env python3
# Colony-level ITI (L-017 extension): does a spatial PATCH of the field
# have individuality beyond its members? Cell traces: sighted policy,
# field positions = `cell` (current position, 0..F-1), state var =
# mean memory_level of occupants. (lit-113 used memory_cell = remembered
# position; corrected here per trace.rs schema.)
# Variants:
#   patchW : window of W consecutive positions; S = W-bit joint of
#            per-position mean memory_level (bin, empty pos -> 0 bit);
#            E = mean field over window.
#   global : whole field; S = (binarized mean mem_level, binarized
#            alive fraction) 4-state; E = mean field.
# Nulls: circular shift S (A*), circular shift E (A, nC), AR(1) on
# per-position series not applicable to joint -> shift only.
import json, sys
import numpy as np

MIN_STEPS = 60
NSHIFT = 8

def load(path):
    d = json.load(open(path))
    frames = d["frames"]
    F = len(frames[0].get("field", []))
    per_step = []
    for f in frames:
        pos_ml = {}
        pos_n = {}
        pos_en = {}
        pos_dn = {}
        pos_damage = {}
        alive = 0
        tot = 0
        for s in f["samples"]:
            if not s.get("alive", True):
                continue
            alive += 1
            mc = s.get("cell")
            if isinstance(mc, int) and 0 <= mc < F:
                pos_ml[mc] = pos_ml.get(mc, 0.0) + s.get("memory_level", 0.0)
                pos_en[mc] = pos_en.get(mc, 0.0) + s.get("energy", 0.0)
                pos_damage[mc] = pos_damage.get(mc, 0.0) + s.get("damage", 0.0)
                pos_n[mc] = pos_n.get(mc, 0) + 1
        mean_ml = {p: pos_ml[p] / pos_n[p] for p in pos_ml}
        mean_en = {p: pos_en[p] / pos_n[p] for p in pos_en}
        mean_dmg = {p: pos_damage[p] / pos_n[p] for p in pos_damage}
        per_step.append((f["step"], f.get("field", []), mean_ml, mean_en, mean_dmg, alive, len(f["samples"])))
    return F, per_step

def mi(a, b, c=None):
    n = len(a)
    if c is None:
        from collections import Counter
        pa = Counter(a.tolist()); pb = Counter(b.tolist())
        cab = Counter(zip(a.tolist(), b.tolist()))
        out = 0.0
        for (i, j), k in cab.items():
            out += (k / n) * np.log2((k / n) / ((pa[i] / n) * (pb[j] / n)))
        return float(out)
    out = 0.0
    for cv in np.unique(c):
        m = c == cv
        if m.sum() < 10:
            continue
        out += (m.sum() / n) * mi(a[m], b[m])
    return out

def measures(S, E):
    return (mi(S[1:], S[:-1]), mi(S[1:], S[:-1], E[:-1]), mi(S[1:], E[:-1], S[:-1]))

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

def patch_series(F, steps, w, W):
    # positions w..w+W-1 mod F; per-position mean ml series
    T = len(steps)
    cols = []
    Es = []
    for j in range(W):
        p = (w + j) % F
        col = []
        for _, fld, ml, en, dmg, alive, ns in steps:
            col.append(ml.get(p, np.nan))
        cols.append(np.array(col, float))
    for _, fld, ml, en, dmg, alive, ns in steps:
        Es.append(np.mean([fld[(w + j) % F] for j in range(W)]) if fld else np.nan)
    Es = np.array(Es, float)
    ok = np.isfinite(np.array(cols)).all(axis=0) & np.isfinite(Es)
    # positions may be empty often -> nan; fill empty-position ml with
    # window mean? NO: keep only steps where all W positions occupied is
    # too strict. Instead: per-position series uses nan->0 handled below.
    return cols, Es

def scan_patch(path, W, rng):
    F, steps = load(path)
    results = {}
    for w in range(0, F, max(1, F // 10)):
        T = len(steps)
        cols = []
        Es = []
        oksteps = []
        for t, (st, fld, ml, en, dmg, alive, ns) in enumerate(steps):
            vals = []
            for j in range(W):
                p = (w + j) % F
                v = en.get(p)
                # empty position -> 0.0 (energy >= 0; occupied means
                # are well above 0 in these regimes).
                vals.append(0.0 if v is None else v)
            if fld:
                cols.append(vals)
                Es.append(np.mean([fld[(w + j) % F] for j in range(W)]))
                oksteps.append(t)
        if len(cols) < MIN_STEPS:
            continue
        cols = np.array(cols).T  # W x T
        Es = np.array(Es, float)
        # binarize each position column across its own series
        # constant columns are allowed: they contribute a fixed bit and
        # only shrink the effective state space. Degeneracy is caught
        # by the joint-S / E uniqueness checks below.
        bits = [binarize(cols[j]) for j in range(W)]
        S = np.zeros(len(cols[0]), int)
        for j in range(W):
            S += bits[j] * (1 << j)
        E = binarize(Es)
        if len(np.unique(S)) < 2 or E.std() == 0:
            continue
        Astar, A, nC = measures(S, E)
        shS = [mi(np.roll(S, int(rng.integers(1, len(S))))[1:], np.roll(S, int(rng.integers(1, len(S))))[:-1]) for _ in range(0)]
        nullS = []
        for _ in range(NSHIFT):
            k = int(rng.integers(1, len(S)))
            Ss = np.roll(S, k)
            nullS.append(mi(Ss[1:], Ss[:-1]))
        nullE = []
        for _ in range(NSHIFT):
            k = int(rng.integers(1, len(E)))
            Es_ = np.roll(E, k)
            nullE.append((mi(S[1:], S[:-1], Es_[:-1]), mi(S[1:], Es_[:-1], S[:-1])))
        excS = Astar > max(nullS)
        excA = A > max(x[0] for x in nullE)
        excN = nC > max(x[1] for x in nullE)
        results[w] = {"Astar": Astar, "A": A, "nC": nC,
                      "exc_S": int(excS), "exc_A": int(excA), "exc_nC": int(excN),
                      "T": len(S)}
    return results

def scan_global(path, rng):
    F, steps = load(path)
    T = len(steps)
    ml_all = []
    alive_frac = []
    Es = []
    for st, fld, ml, en, dmg, alive, ns in steps:
        if en:
            ml_all.append(np.mean(list(en.values())))
        else:
            ml_all.append(np.nan)
        alive_frac.append(alive / max(1, ns))
        Es.append(np.mean(fld) if fld else np.nan)
    ml_all = np.array(ml_all, float)
    alive_frac = np.array(alive_frac, float)
    Es = np.array(Es, float)
    ok = np.isfinite(ml_all) & np.isfinite(alive_frac) & np.isfinite(Es)
    if ok.sum() < MIN_STEPS:
        return None
    b1 = binarize(ml_all[ok]); b2 = binarize(alive_frac[ok])
    S = b1 * 2 + b2
    E = binarize(Es[ok])
    if len(np.unique(S)) < 2 or E.std() == 0:
        return None
    Astar, A, nC = measures(S, E)
    nullS = []
    for _ in range(NSHIFT):
        k = int(rng.integers(1, len(S)))
        Ss = np.roll(S, k)
        nullS.append(mi(Ss[1:], Ss[:-1]))
    nullE = []
    for _ in range(NSHIFT):
        k = int(rng.integers(1, len(E)))
        Es_ = np.roll(E, k)
        nullE.append((mi(S[1:], S[:-1], Es_[:-1]), mi(S[1:], Es_[:-1], S[:-1])))
    return {"Astar": Astar, "A": A, "nC": nC,
            "exc_S": int(Astar > max(nullS)), "exc_A": int(A > max(x[0] for x in nullE)),
            "exc_nC": int(nC > max(x[1] for x in nullE)), "T": int(ok.sum())}

if __name__ == "__main__":
    rng = np.random.default_rng(5)
    for p in sys.argv[1:]:
        print("==", p)
        g = scan_global(p, rng)
        print("  global:", g)
        for W in (3, 4):
            r = scan_patch(p, W, rng)
            if not r:
                print("  patch W=%d: no windows" % W)
                continue
            excS = np.mean([v["exc_S"] for v in r.values()])
            excA = np.mean([v["exc_A"] for v in r.values()])
            excN = np.mean([v["exc_nC"] for v in r.values()])
            am = np.mean([v["Astar"] for v in r.values()])
            nm = np.mean([v["nC"] for v in r.values()])
            print("  patch W=%d: %d windows, meanA*=%.3f meanNC=%.4f excS=%.2f excA=%.2f excNC=%.2f" % (
                W, len(r), am, nm, excS, excA, excN))
