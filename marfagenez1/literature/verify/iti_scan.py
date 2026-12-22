#!/usr/bin/env python3
# Systematic ITI scan (L-017 / Krakauer et al. 2020 measures) over all
# results/**/trace-*.json. Extends iti_krakauer.py with:
#   - per-cell series truncated at first dead sample
#   - circular-shift null on E (preserves S,E marginals+autocorr,
#     breaks only the S-E-S-prime alignment)
#   - batch over all traces, aggregated per directory
# Fields scanned: energy, damage, memory_level.
# Env: field[0] (global resource level) -- same convention as iti_krakauer.
import json, glob, os
import numpy as np

MIN_STEPS = 40
NSHIFT = 8
FIELDS = ["energy", "damage", "memory_level"]

def load(path):
    d = json.load(open(path))
    frames = d["frames"]
    env = {f["step"]: f["field"] for f in frames}
    cells = {}
    for f in frames:
        for s in f["samples"]:
            cells.setdefault(s["cell"], {})[f["step"]] = s
    return env, cells

def mi3(a, b, c=None):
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
    return (mi3(S[1:], S[:-1]),
            mi3(S[1:], S[:-1], E[:-1]),
            mi3(S[1:], E[:-1], S[:-1]))

def binarize(x):
    med = np.median(x)
    for op in ("gt", "ge"):
        b = (x > med).astype(int) if op == "gt" else (x >= med).astype(int)
        if b.std() > 0:
            return b
    return b

def cell_series(env, series, field_name, env_mode="local", env_comp=0):
    steps = []
    for s in sorted(series):
        smp = series[s]
        if not smp.get("alive", True):
            break
        steps.append(s)
    if len(steps) < MIN_STEPS:
        return None
    vals = np.array([series[s].get(field_name, np.nan) for s in steps], float)
    es = []
    for s in steps:
        smp = series[s]
        fld = env.get(s)
        if env_mode == "local":
            mc = smp.get("memory_cell")
            es.append(fld[mc] if fld is not None and isinstance(mc, int) and 0 <= mc < len(fld) else np.nan)
        else:
            es.append(fld[env_comp] if fld is not None and len(fld) > env_comp else np.nan)
    es = np.array(es, float)
    ok = np.isfinite(vals) & np.isfinite(es)
    if ok.sum() < MIN_STEPS:
        return None
    S = binarize(vals[ok]); E = binarize(es[ok])
    if S.std() == 0 or E.std() == 0:
        return None
    return S, E

def scan_trace(path, rng, env_mode="local", env_comp=0):
    env, cells = load(path)
    out = {}
    for fld in FIELDS:
        rows = []
        nulls = []
        for cid, series in cells.items():
            se = cell_series(env, series, fld, env_mode, env_comp)
            if se is None:
                continue
            S, E = se
            Astar, A, nC = measures(S, E)
            rows.append((Astar, A, nC))
            sh = []
            for _ in range(NSHIFT):
                k = int(rng.integers(1, len(S)))
                sh.append(mi3(np.roll(S, k)[1:], np.roll(S, k)[:-1]))
            nulls.append(sh)
        if not rows:
            continue
        r = np.array(rows)
        exc = np.mean([np.all(r[i,0] > nulls[i]) for i in range(len(rows))])
        out[fld] = {
            "cells": len(rows),
            "Astar_med": float(np.median(r[:,0])),
            "A_med": float(np.median(r[:,1])),
            "nC_med": float(np.median(r[:,2])),
            "frac_Astar_gt_null": float(exc),
        }
    return out

EMODE = os.environ.get("ITI_ENV", "local")
ECOMP = int(os.environ.get("ITI_COMP", "0"))

def main():
    rng = np.random.default_rng(7)
    paths = sorted(glob.glob("results/**/trace-*.json", recursive=True))
    results = {}
    for p in paths:
        try:
            r = scan_trace(p, rng, env_mode=EMODE, env_comp=ECOMP)
        except Exception as e:
            r = {"error": str(e)}
        results[p] = r
        tag = p.split("/")[1] if "/" in p else p
        summ = " ".join("%s:A*=%.3f,A=%.3f,nC=%.3f,x%.2f" % (
            f, v["Astar_med"], v["A_med"], v["nC_med"], v["frac_Astar_gt_null"])
            for f, v in r.items() if "Astar_med" in v)
        print("%-55s %s" % (p, summ if summ else "no-data"))
    out = "literature/verify/iti_scan_results_%s.json" % EMODE
    json.dump(results, open(out,"w"), indent=1)
    print("saved", out)

if __name__ == "__main__":
    main()
