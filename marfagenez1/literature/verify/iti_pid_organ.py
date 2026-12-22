#!/usr/bin/env python3
# Organism-level BROJA PID for L-017 (extends lit-107 cell-level iti_pid.py).
# Sources: (S_t, E_t); target S_{t+1}.
# S = joint_q 4-state (q_skin,q_core binarized); E = binarized income.
# Atoms (bivariate lattice, dit-verified node map from lit-107):
#   syn = ((0,1),), uS = ((0,),), uE = ((1,),), red = ((0,),(1),)
# Null: circular shift of E.
import json, sys
import numpy as np
sys.path.insert(0, "/tmp/ditpkg")
from collections import Counter
from dit import Distribution
from dit.pid import PID_BROJA

MIN_STEPS = 60
NSHIFT = 6

def load(path):
    d = json.load(open(path))
    cells = {}
    for f in d["frames"]:
        for s in f["samples"]:
            cells.setdefault(s["org"], {})[f["step"]] = s
    return cells

def binarize(x):
    med = np.median(x)
    for op in ("gt", "ge"):
        b = (x > med).astype(int) if op == "gt" else (x >= med).astype(int)
        if b.std() > 0:
            return b
    return b

def series_for(series):
    steps = []
    for s in sorted(series):
        if not series[s].get("alive", True):
            break
        steps.append(s)
    if len(steps) < MIN_STEPS:
        return None
    q1 = np.array([series[s].get("q_skin", np.nan) for s in steps], float)
    q2 = np.array([series[s].get("q_core", np.nan) for s in steps], float)
    inc = np.array([series[s].get("income", np.nan) for s in steps], float)
    ok = np.isfinite(q1) & np.isfinite(q2) & np.isfinite(inc)
    if ok.sum() < MIN_STEPS:
        return None
    S = binarize(q1[ok]) * 2 + binarize(q2[ok])
    E = binarize(inc[ok])
    if len(np.unique(S)) < 2 or E.std() == 0:
        return None
    return S, E

def pid_values(S, E):
    a, b, c = S[:-1], E[:-1], S[1:]
    cnt = Counter(zip(a.tolist(), b.tolist(), c.tolist()))
    tot = sum(cnt.values())
    if tot < 30:
        return None
    d = Distribution([list(k) for k in cnt], [v / tot for v in cnt.values()])
    try:
        pid = PID_BROJA(d, sources=[(0,), (1,)], target=(2,), method="admui")
    except Exception:
        return None
    out = {}
    for name, node in [("syn", ((0, 1),)), ("uS", ((0,),)), ("uE", ((1,),)), ("red", ((0,), (1,)))]:
        try:
            out[name] = float(pid.get_pi(node))
        except Exception:
            out[name] = float("nan")
    return out

def scan(path, rng):
    cells = load(path)
    rows, nulls = [], []
    for oid, series in cells.items():
        se = series_for(series)
        if se is None:
            continue
        S, E = se
        v = pid_values(S, E)
        if v is None or not np.isfinite(v["syn"]):
            continue
        rows.append(v)
        sh = []
        for _ in range(NSHIFT):
            k = int(rng.integers(1, len(E)))
            vn = pid_values(S, np.roll(E, k))
            if vn is not None and np.isfinite(vn["syn"]):
                sh.append(vn)
        if len(sh) >= 3:
            nulls.append(sh)
    if len(rows) < 3:
        return {"error": "too few orgs", "n": len(rows)}
    keys = ["syn", "uS", "uE", "red"]
    med = {k: float(np.nanmedian([r[k] for r in rows])) for k in keys}
    nul = {k: float(np.nanmedian([n[k] for sh in nulls for n in sh])) for k in keys} if nulls else {k: float("nan") for k in keys}
    m = min(len(rows), len(nulls))
    exc_syn = float(np.mean([rows[i]["syn"] > max(n["syn"] for n in nulls[i]) for i in range(m)])) if nulls else float("nan")
    exc_red = float(np.mean([rows[i]["red"] > max(n["red"] for n in nulls[i]) for i in range(m)])) if nulls else float("nan")
    return {"orgs": len(rows), "pid_med": med, "pid_null_med": nul,
            "frac_syn_gt_null": exc_syn, "frac_red_gt_null": exc_red}

if __name__ == "__main__":
    rng = np.random.default_rng(11)
    res = {}
    for p in sys.argv[1:]:
        r = scan(p, rng)
        res[p] = r
        print("==", p)
        for k, v in r.items():
            print("  %-22s %s" % (k, v))
    json.dump(res, open("literature/verify/iti_pid_organ_results.json", "w"), indent=1)
    print("saved literature/verify/iti_pid_organ_results.json")
