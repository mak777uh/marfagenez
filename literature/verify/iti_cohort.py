#!/usr/bin/env python3
# Cohort-level ITI (L-017): is a fixed GROUP of organisms an individual?
# Sharper than spatial patches (lit-113/114): cohort = K organism slots
# with stable identity, S = joint K-bit energy state, E = mean field
# over occupied cells. Nulls: circular shift of S and E.
# Control: pseudo-cohorts drawn from all slots incl. short-lived.
import json, sys
import numpy as np

MIN_STEPS = 200
NSHIFT = 8
K = 4          # cohort size -> 16 joint states
NCOHORT = 20   # cohorts sampled

def load(path):
    d = json.load(open(path))
    frames = d["frames"]
    F = len(frames[0].get("field", []))
    # per-slot series
    slots = {}
    fields = []
    for f in frames:
        fields.append(np.array(f.get("field", []), float))
        for s in f["samples"]:
            slots.setdefault(s["slot"], {})[f["step"]] = s
    return F, fields, slots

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

def build(path):
    d = json.load(open(path))
    frames = d["frames"]
    F = len(frames[0].get("field", []))
    steps = [f["step"] for f in frames]
    step_idx = {s: i for i, s in enumerate(steps)}
    slots = {}
    for i, f in enumerate(frames):
        for s in f["samples"]:
            slots.setdefault(s["slot"], {})[i] = s
    return F, frames, slots, step_idx

def cohort_SE(frames, slots, members, F):
    T = len(frames)
    S_list = []
    E_list = []
    for t in range(T):
        bits = []
        occ_cells = []
        taken_vals = []
        dead = False
        for m in members:
            s = slots.get(m, {}).get(t)
            if s is None or not s.get("alive", True):
                dead = True
                break
            bits.append(s.get("energy", np.nan))
            c = s.get("cell")
            if isinstance(c, int) and 0 <= c < F:
                occ_cells.append(c)
            taken_vals.append(s.get("taken", np.nan))
        if dead:
            break
        if not occ_cells:
            continue
        S_list.append(bits)
        # E = mean field over cells the cohort currently occupies:
        # varies with movement even on a static field. `taken` is the
        # fallback when the field readout is unavailable.
        fld = frames[t].get("field", [])
        if occ_cells and fld:
            E_list.append(float(np.mean([fld[c] for c in occ_cells])))
        else:
            tv = [v for v in taken_vals if np.isfinite(v)]
            E_list.append(np.mean(tv) if tv else np.nan)
    if len(S_list) < MIN_STEPS:
        return None
    arr = np.array(S_list, float)
    E = np.array(E_list, float)
    ok = np.isfinite(arr).all(axis=1) & np.isfinite(E)
    if ok.sum() < MIN_STEPS:
        return None
    arr = arr[ok]; E = E[ok]
    bits = [binarize(arr[:, j]) for j in range(arr.shape[1])]
    S = np.zeros(len(arr), int)
    for j, b in enumerate(bits):
        S += b * (1 << j)
    Eb = binarize(E)
    if len(np.unique(S)) < 2 or Eb.std() == 0:
        return None
    return S, Eb

def scan(path, rng):
    F, frames, slots, _ = build(path)
    # slot survival: alive at last frame
    last = len(frames) - 1
    survivors = [m for m, ser in slots.items() if ser.get(last, {}).get("alive", True)]
    print("  slots=%d survivors_at_end=%d" % (len(slots), len(survivors)))
    pool_long = [m for m in survivors]
    pool_all = list(slots.keys())
    rows = {"long": [], "all": []}
    for tag, pool in [("long", pool_long), ("all", pool_all)]:
        if len(pool) < K:
            continue
        # cohorts must be DIVERSE: clones (identical cell type ->
        # identical dynamics) make joint S degenerate (lit-115 debug:
        # slots 0-3 gave unique S = 2). Split pool by mean-energy
        # signature into K bands, draw one member per band.
        def mean_en(m):
            ser = slots[m]
            vals = [ser[t].get("energy", np.nan) for t in sorted(ser)]
            vals = [v for v in vals if np.isfinite(v)]
            return float(np.mean(vals)) if vals else 0.0
        order = sorted(pool, key=mean_en)
        bands = [order[i::K] for i in range(K)]
        for _ in range(NCOHORT):
            members = [list(rng.choice(b, size=1, replace=False))[0]
                       for b in bands if len(b)]
            if len(members) < 2:
                continue
            se = cohort_SE(frames, slots, members, F)
            if se is None:
                continue
            S, E = se
            Astar, A, nC = measures(S, E)
            nullS = []
            for _ in range(NSHIFT):
                k = int(rng.integers(1, len(S)))
                Ss = np.roll(S, k)
                nullS.append(mi(Ss[1:], Ss[:-1]))
            nullE = []
            for _ in range(NSHIFT):
                k = int(rng.integers(1, len(E)))
                Es = np.roll(E, k)
                nullE.append((mi(S[1:], S[:-1], Es[:-1]), mi(S[1:], Es[:-1], S[:-1])))
            rows[tag].append({
                "Astar": Astar, "A": A, "nC": nC,
                "excS": int(Astar > max(nullS)),
                "excA": int(A > max(x[0] for x in nullE)),
                "excnC": int(nC > max(x[1] for x in nullE)),
                "T": len(S)})
    for tag, rr in rows.items():
        if not rr:
            print("  %s: no cohorts" % tag)
            continue
        am = np.mean([r["Astar"] for r in rr])
        nm = np.mean([r["nC"] for r in rr])
        aA = np.mean([r["A"] for r in rr])
        eS = np.mean([r["excS"] for r in rr])
        eA = np.mean([r["excA"] for r in rr])
        eN = np.mean([r["excnC"] for r in rr])
        print("  %-4s cohorts=%2d meanA*=%.3f meanA=%.3f meanNC=%.4f | excS=%.2f excA=%.2f excNC=%.2f" % (
            tag, len(rr), am, aA, nm, eS, eA, eN))
    return rows

if __name__ == "__main__":
    rng = np.random.default_rng(9)
    for p in sys.argv[1:]:
        print("==", p)
        scan(p, rng)
