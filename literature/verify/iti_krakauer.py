#!/usr/bin/env python3
# ITI per Krakauer, Flack & Bertschinger 2020 (L-017, PMC7244620).
# Three forms on binarized series:
#   A*  = I(S_{n+1}; S_n)            organismal individuality
#   A   = I(S_{n+1}; S_n | E_n)      colonial individuality
#   nC  = I(S_{n+1}; E_n | S_n)      environmental determination
# S = cell state (binarized at median), E = environment field (binarized).
import json, sys
import numpy as np
from collections import defaultdict

def load(path):
    d = json.load(open(path))
    frames = d["frames"]
    env = {f["step"]: f["field"] for f in frames}
    cells = defaultdict(dict)
    for f in frames:
        for s in f["samples"]:
            cells[s["cell"]][f["step"]] = s
    return env, cells

def binarize(x):
    med = np.median(x)
    return (x > med).astype(int)

def mi3(a, b, c=None):
    # MI between a and b, optionally conditioned on c (all int arrays, same len)
    n = len(a)
    if c is None:
        keys, cnt = np.unique(np.stack([a, b], 1), axis=0, return_counts=True)
        pa = np.bincount(a, minlength=2) / n
        pb = np.bincount(b, minlength=2) / n
        out = 0.0
        for (i, j), k in zip(map(tuple, keys), cnt):
            if k:
                out += (k / n) * np.log2((k / n) / (pa[i] * pb[j]))
        return float(out)
    out = 0.0
    for cv in np.unique(c):
        m = c == cv
        if m.sum() < 8:
            continue
        out += (m.sum() / n) * mi3(a[m], b[m])
    return out

def measures(S, E):
    s0, s1, e0 = S[:-1], S[1:], E[:-1]
    Astar = mi3(s1, s0)
    A = mi3(s1, s0, e0)
    nC = mi3(s1, e0, s0)
    return Astar, A, nC

def cell_series(path, field_name, env_comp=0):
    env, cells = load(path)
    out = []
    for cid, series in cells.items():
        steps = sorted(series)
        if len(steps) < 60:
            continue
        vals = np.array([series[s].get(field_name, np.nan) for s in steps], float)
        es = np.array([env[s][env_comp] if s in env else np.nan for s in steps], float)
        ok = np.isfinite(vals) & np.isfinite(es)
        if ok.sum() < 60:
            continue
        S = binarize(vals[ok]); E = binarize(es[ok])
        if S.std() == 0 or E.std() == 0:
            continue
        out.append((cid, S, E))
    return out

def surrogates(path, field_name, env_comp=0, nsurr=5, seed=11):
    rng = np.random.default_rng(seed)
    series = cell_series(path, field_name, env_comp)
    if not series:
        return None
    real = np.array([[measures(S, E)[0], measures(S, E)[1], measures(S, E)[2]]
                     for _, S, E in series])
    shuf = np.zeros((nsurr, len(series), 3))
    roll = np.zeros((nsurr, len(series), 3))
    for i, (_, S, E) in enumerate(series):
        for r in range(nsurr):
            shuf[r, i] = measures(rng.permutation(S), E)
            shift = int(rng.integers(1, len(S)))
            roll[r, i] = measures(np.roll(S, shift), E)
    return real, shuf, roll, len(series)

def run(path, field_name, env_comp=0, top=8):
    env, cells = load(path)
    rows = []
    for cid, series in cells.items():
        steps = sorted(series)
        if len(steps) < 60:
            continue
        vals = np.array([series[s].get(field_name, np.nan) for s in steps], float)
        es = np.array([env[s][env_comp] if s in env else np.nan for s in steps], float)
        ok = np.isfinite(vals) & np.isfinite(es)
        if ok.sum() < 60:
            continue
        S = binarize(vals[ok])
        E = binarize(es[ok])
        if S.std() == 0 or E.std() == 0:
            continue
        Astar, A, nC = measures(S, E)
        rows.append((cid, Astar, A, nC))
    rows.sort(key=lambda r: -r[1])
    print("%s field=%s env=field[%d]: %d cells" % (path, field_name, env_comp, len(rows)))
    for cid, As, A, nC in rows[:top]:
        print("  cell %3d: A*=%.4f A=%.4f nC=%.4f  A*/nC=%.2f" % (cid, As, A, nC, As / max(nC, 1e-9)))
    if rows:
        a = np.array([[r[1], r[2], r[3]] for r in rows])
        print("  median: A*=%.4f A=%.4f nC=%.4f" % tuple(np.median(a, axis=0)))
    return rows

if __name__ == "__main__":
    paths = sys.argv[1:] or [
        "results/oscillation/trace-sighted-1794434501.json",
        "results/random/trace-random-1794419397.json",
        "results/remember/trace-remember-1794419397.json",
    ]
    for p in paths:
        for fld in ("memory_level", "energy"):
            try:
                res = surrogates(p, fld)
                if res:
                    real, shuf, roll, nc = res
                    print("%s %s: cells=%d" % (p.split("/")[-2], fld, nc))
                    print("  real  med A*=%.4f A=%.4f nC=%.4f" % tuple(np.median(real, 0)))
                    print("  shuf  med A*=%.4f A=%.4f nC=%.4f" % tuple(np.median(shuf.reshape(-1,3), 0)))
                    print("  roll  med A*=%.4f A=%.4f nC=%.4f" % tuple(np.median(roll.reshape(-1,3), 0)))
                    # fraction of cells where real A* exceeds all shuffles
                    exc = np.mean([np.all(real[i,0] > shuf[:,i,0]) for i in range(nc)])
                    print("  frac cells A*_real > all 5 shuffles: %.2f" % exc)
            except Exception as e:
                print(p, fld, "ERR", e)
