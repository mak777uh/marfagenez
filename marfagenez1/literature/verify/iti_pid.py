#!/usr/bin/env python3
# PID (BROJA) decomposition for L-017 on the traces where ITI is defined.
# Sources: (S_t, E_t) binarized; target: S_{t+1}.
# Atoms: redundancy {0:1}, unique-S {0}, unique-E {1}, synergy {0}{1}.
# Null: circular shift of E (breaks E alignment with S and S_next).
# Requires dit (installed to /tmp/ditpkg via pip --target).
import json, glob, os, sys
import numpy as np

sys.path.insert(0, "/tmp/ditpkg")
from collections import Counter
from dit import Distribution
from dit.pid import PID_BROJA

MIN_STEPS = 40
NSHIFT = 6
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

def binarize(x):
    med = np.median(x)
    for op in ("gt", "ge"):
        b = (x > med).astype(int) if op == "gt" else (x >= med).astype(int)
        if b.std() > 0:
            return b
    return b

def cell_series(env, series, field_name):
    steps = []
    for s in sorted(series):
        if not series[s].get("alive", True):
            break
        steps.append(s)
    if len(steps) < MIN_STEPS:
        return None
    vals = np.array([series[s].get(field_name, np.nan) for s in steps], float)
    es = []
    for s in steps:
        smp = series[s]; mc = smp.get("memory_cell"); fld = env.get(s)
        es.append(fld[mc] if fld is not None and isinstance(mc, int) and 0 <= mc < len(fld) else np.nan)
    es = np.array(es, float)
    ok = np.isfinite(vals) & np.isfinite(es)
    if ok.sum() < MIN_STEPS:
        return None
    S = binarize(vals[ok]); E = binarize(es[ok])
    if S.std() == 0 or E.std() == 0:
        return None
    return S, E

def pid_atoms(S, E):
    # triples (S_t, E_t, S_{t+1})
    a, b, c = S[:-1], E[:-1], S[1:]
    cnt = Counter(zip(a.tolist(), b.tolist(), c.tolist()))
    tot = sum(cnt.values())
    if tot < 30:
        return None
    d = Distribution([list(k) for k in cnt], [v / tot for v in cnt.values()])
    try:
        pid = PID_BROJA(d, sources=[(0,), (1,)], target=(2,), method="admui")
        pi = pid.get_pi((0, 1)) if hasattr(pid, "get_pi") else None
        # collect atoms via to_string parse is fragile; use get_pi per node
        atoms = {}
        for node in pid.lattice if hasattr(pid, "lattice") else []:
            pass
        return pid
    except Exception:
        return None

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
    # bivariate lattice atoms for sources {(0,),(1,)} -> target (2,):
    #   synergy = ((0,1),) [joint-only info, verified vs XOR test],
    #   unique-S = ((0,),), unique-E = ((1,),),
    #   redundancy = ((0,),(1),) [shared info, verified vs copy test]
    out = {}
    for name, node in [("syn", ((0, 1),)), ("uS", ((0,),)), ("uE", ((1,),)), ("red", ((0,), (1,)))]:
        try:
            out[name] = float(pid.get_pi(node))
        except Exception:
            out[name] = float("nan")
    return out

def scan(path, rng):
    env, cells = load(path)
    out = {}
    for fld in FIELDS:
        rows, nulls = [], []
        for cid, series in cells.items():
            se = cell_series(env, series, fld)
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
            continue
        keys = ["syn", "uS", "uE", "red"]
        med = {k: float(np.nanmedian([r[k] for r in rows])) for k in keys}
        nul = {k: float(np.nanmedian([n[k] for sh in nulls for n in sh])) for k in keys}
        exc_syn = float(np.mean([r["syn"] > max(n["syn"] for n in nulls[i]) for i, r in enumerate(rows) if i < len(nulls)])) if nulls else float("nan")
        exc_red = float(np.mean([r["red"] > max(n["red"] for n in nulls[i]) for i, r in enumerate(rows) if i < len(nulls)])) if nulls else float("nan")
        out[fld] = {"cells": len(rows), "pid_med": med, "pid_null_med": nul, "frac_syn_gt_null": exc_syn, "frac_red_gt_null": exc_red}
    return out

def main():
    rng = np.random.default_rng(11)
    paths = sorted(glob.glob("results/**/trace-*.json", recursive=True))
    results = {}
    for p in paths:
        try:
            r = scan(p, rng)
        except Exception as e:
            r = {"error": str(e)}
        if r:
            results[p] = r
            print("==", p)
            for f, v in r.items():
                if "pid_med" in v:
                    m, n = v["pid_med"], v["pid_null_med"]
                    print("  %-13s cells=%2d  syn=%.3f(uS %.3f uE %.3f red %.3f) | null syn=%.3f | frac>%.2f" % (
                        f, v["cells"], m["syn"], m["uS"], m["uE"], m["red"], n["syn"], v["frac_syn_gt_null"]))
                else:
                    print("  %-13s %s" % (f, v))
    json.dump(results, open("literature/verify/iti_pid_results.json", "w"), indent=1)
    print("saved literature/verify/iti_pid_results.json")

if __name__ == "__main__":
    main()
