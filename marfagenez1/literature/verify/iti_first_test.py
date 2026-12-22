#!/usr/bin/env python3
# First ITI screening test (docs/LIT-ITI-FIRST-TEST.md).
# I(X_t; X_{t+1}) on per-cell trace series vs shuffled and AR(1) surrogates.
import json
from collections import defaultdict
import numpy as np

def load_series(path, field="memory_level"):
    d = json.load(open(path)); fr = d["frames"]
    series = defaultdict(dict)
    for f in fr:
        seen = set()
        for s in f["samples"]:
            c = s["cell"]
            if c in seen: continue
            seen.add(c)
            series[c][f["step"]] = s.get(field)
    out = {}
    for c, v in series.items():
        steps = sorted(v)
        if len(steps) >= 50 and all(v[s] is not None for s in steps):
            out[c] = np.array([v[s] for s in steps])
    return out

def discretize(x, nb=6):
    qs = np.quantile(x, np.linspace(0, 1, nb+1))
    qs[0] -= 1e-9; qs[-1] += 1e-9
    return np.digitize(x, qs[1:-1])

def mi_xy(x, y):
    xy = np.stack([x, y], 1)
    n = len(x)
    keys, cnt = np.unique(xy, axis=0, return_counts=True)
    px = np.bincount(x) / n; py = np.bincount(y) / n
    mi = 0.0
    for (a, b), c in zip(map(tuple, keys), cnt):
        p = c / n
        mi += p * np.log2(p / (px[a] * py[b]))
    return mi

def mi_series(x, nb=6):
    d = discretize(x, nb)
    return mi_xy(d[:-1], d[1:])

def ar1_surrogate(x, rng):
    xm = x[:-1]; ym = x[1:]
    A = np.vstack([np.ones(len(xm)), xm]).T
    coef, _, _, _ = np.linalg.lstsq(A, ym, rcond=None)
    resid = ym - A @ coef
    sig = resid.std()
    n = len(x); out = np.zeros(n); out[0] = x[0]
    for t in range(1, n):
        out[t] = coef[0] + coef[1] * out[t-1] + rng.normal(0, sig)
    return out

rng = np.random.default_rng(3)
for path, field in [
    ("results/random/trace-random-1794419397.json", "memory_level"),
    ("results/remember/trace-remember-1794419397.json", "memory_level"),
    ("results/oscillation/trace-sighted-1794434501.json", "memory_level"),
    ("results/oscillation/trace-sighted-1794434501.json", "energy"),
]:
    S = load_series(path, field)
    if not S:
        print(path, field, "no series"); continue
    mis = [mi_series(v) for v in S.values()]
    real = float(np.mean(mis))
    keys = list(S)[:10]
    sh, ar = [], []
    for c in keys:
        v = S[c]
        sh.append(mi_series(rng.permutation(v)))
        ar.append(mi_series(ar1_surrogate(v, rng)))
    print(f"{path.split(chr(47))[-2]}/{path.split(chr(47))[-1][:22]} {field}: "
          f"cells={len(S)} I_real={real:.4f} I_shuf={np.mean(sh):.4f} "
          f"I_ar1={np.mean(ar):.4f}")
