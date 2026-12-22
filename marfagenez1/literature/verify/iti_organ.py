#!/usr/bin/env python3
# Organ-level ITI (L-017, docs/LIT-P5-CANDIDATES.md B.2 candidate 1):
# gated Organism traces from core/examples/organ_iti_trace.rs.
# Per organism: S fields q_skin/q_core/energy (+joint 3-bit state),
# E = income (local environment). Alive-truncated series.
# Nulls: circular shift of S for A*, circular shift of E for A/nC,
# AR(1) surrogate on raw univariate series (nonliving control, B.4).
import json, glob, sys
import numpy as np

MIN_STEPS = 100
NSHIFT = 8
UNI = ["q_skin", "q_core", "energy"]

def load(path):
    d = json.load(open(path))
    cells = {}
    for f in d["frames"]:
        for s in f["samples"]:
            cells.setdefault(s["org"], {})[f["step"]] = s
    return cells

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
    return (mi(S[1:], S[:-1]),
            mi(S[1:], S[:-1], E[:-1]),
            mi(S[1:], E[:-1], S[:-1]))

def binarize(x):
    med = np.median(x)
    for op in ("gt", "ge"):
        b = (x > med).astype(int) if op == "gt" else (x >= med).astype(int)
        if b.std() > 0:
            return b
    return b

def joint_state(vals):
    bits = []
    for j in range(vals.shape[1]):
        bits.append(binarize(vals[:, j]))
    return bits[0] * 4 + bits[1] * 2 + bits[2]

def ar1_surrogate(x, rng):
    x = np.asarray(x, float)
    n = len(x)
    if n < 30 or np.std(x) == 0:
        return None
    rho = float(np.corrcoef(x[:-1], x[1:])[0, 1])
    rho = min(max(rho, -0.95), 0.95)
    mu = float(np.mean(x)); sd = float(np.std(x))
    eps = rng.normal(0, sd * np.sqrt(max(1e-9, 1 - rho * rho)), n)
    y = np.empty(n); y[0] = mu + rng.normal(0, sd)
    for t in range(1, n):
        y[t] = mu + rho * (y[t - 1] - mu) + eps[t]
    return y

def series_for(series, field):
    steps = []
    for s in sorted(series):
        if not series[s].get("alive", True):
            break
        steps.append(s)
    if len(steps) < MIN_STEPS:
        return None
    if field == "joint":
        raw = np.array([[series[s].get(k, np.nan) for k in UNI] for s in steps], float)
    elif field == "joint_q":
        raw = np.array([[series[s].get(k, np.nan) for k in UNI[:2]] for s in steps], float)
    else:
        raw = np.array([series[s].get(field, np.nan) for s in steps], float)
    inc = np.array([series[s].get("income", np.nan) for s in steps], float)
    ok = np.isfinite(raw.reshape(len(raw), -1)).all(axis=1) & np.isfinite(inc)
    if ok.sum() < MIN_STEPS:
        return None
    rawj = raw[ok] if field != "joint" else None
    if field == "joint":
        S = joint_state(raw[ok])
    elif field == "joint_q":
        b0 = binarize(raw[ok][:,0]); b1 = binarize(raw[ok][:,1])
        S = b0 * 2 + b1
    else:
        S = binarize(raw[ok])
    E = binarize(inc[ok])
    if len(np.unique(S)) < 2 or E.std() == 0:
        return None
    return S, E, rawj

def scan(path, rng):
    cells = load(path)
    out = {}
    for fld in UNI + ["joint", "joint_q"]:
        rows = []
        nullS_all = []
        nullE_all = []
        nullAR_all = []
        for oid, series in cells.items():
            se = series_for(series, fld)
            if se is None:
                continue
            S, E, rawj = se
            Astar, A, nC = measures(S, E)
            idx = len(rows)
            rows.append((Astar, A, nC))
            shS, shE = [], []
            for _ in range(NSHIFT):
                kS = int(rng.integers(1, len(S)))
                Ss = np.roll(S, kS)
                shS.append(mi(Ss[1:], Ss[:-1]))
                kE = int(rng.integers(1, len(E)))
                Es = np.roll(E, kE)
                vn = measures(S, Es)
                shE.append((vn[1], vn[2]))
            nullS_all.append(shS); nullE_all.append(shE)
            ars = []
            if rawj is not None:
                for _ in range(NSHIFT):
                    ys = ar1_surrogate(rawj, rng)
                    if ys is not None:
                        Sb = binarize(ys)
                        if Sb.std() > 0:
                            ars.append(mi(Sb[1:], Sb[:-1]))
            nullAR_all.append(ars)
        if len(rows) < 5:
            continue
        r = np.array(rows)
        excS = float(np.mean([np.all(r[i,0] > nullS_all[i]) for i in range(len(rows))]))
        excA = float(np.mean([np.all(r[i,1] > [x[0] for x in nullE_all[i]]) for i in range(len(rows))]))
        excAR = float("nan")
        tot = 0; cnt = 0
        for i in range(len(rows)):
            seg = nullAR_all[i]
            if seg:
                tot += 1
                if r[i,0] > float(np.median(seg)):
                    cnt += 1
        if tot:
            excAR = cnt / tot
        out[fld] = {
            "orgs": len(rows),
            "Astar_med": float(np.median(r[:,0])),
            "A_med": float(np.median(r[:,1])),
            "nC_med": float(np.median(r[:,2])),
            "frac_Astar_gt_null": excS,
            "frac_A_gt_null": excA,
            "frac_Astar_gt_AR1med": excAR,
        }
    return out

def main():
    rng = np.random.default_rng(3)
    paths = sys.argv[1:] or sorted(glob.glob("results/organ-iti/trace-organ-*.json"))
    results = {}
    for p in paths:
        try:
            r = scan(p, rng)
        except Exception as e:
            r = {"error": str(e)}
        results[p] = r
        print("==", p)
        for f, v in r.items():
            if "Astar_med" in v:
                print("  %-7s orgs=%2d A*=%.4f A=%.4f nC=%.4f | fracA*>%.2f fracA>%.2f fracAR>%.2f" % (
                    f, v["orgs"], v["Astar_med"], v["A_med"], v["nC_med"],
                    v["frac_Astar_gt_null"], v["frac_A_gt_null"], v["frac_Astar_gt_AR1med"]))
            else:
                print("  %-7s %s" % (f, v))
    json.dump(results, open("literature/verify/iti_organ_results.json","w"), indent=1)
    print("saved literature/verify/iti_organ_results.json")

if __name__ == "__main__":
    main()
