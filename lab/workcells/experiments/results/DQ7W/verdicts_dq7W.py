# verdicts_dq7W.py — analysis engine for EXP-2026-4118 (DQ7W).
# Reads frozen predictions_dq7W.json + dq7w_points.jsonl, evaluates O1 + controls.
# Deterministic: all quantities recomputed from the frozen inputs.
import json, math, os, sys, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
PTS = os.path.join(HERE, "dq7w_points.jsonl")
PRED_PATH = os.path.join(HERE, "predictions_dq7W.json")
RECON = "/root/marfagenez/lab/workcells/experiments/results/DQ7P/recon_2166.json"
OUT = os.path.join(HERE, "verdicts_dq7W.json")
P = 0.01
A_W = math.log(0.4); B_W = math.log(6.0); L0 = B_W - A_W

def fd_c(gb, n, recon):
    r = recon[str(gb)]
    mu, var = r["mu_eff"], r["var_eff"]
    D = var / 2.0
    dx = L0 / (n + 1)
    kap = 4.0 / dx**2 * math.sin(math.pi / (2.0 * (n + 1))) ** 2
    lam = mu * mu / (4 * D) + D * kap
    return P * P * lam

def fd_c_pert(gb, n, recon, rel):
    r = recon[str(gb)]
    mu, var = r["mu_eff"], r["var_eff"]
    D = var / 2.0
    dx = L0 / (n + 1)
    kap = 4.0 / dx**2 * math.sin(math.pi / (2.0 * (n + 1))) ** 2
    lam = mu * mu / (4 * D) + D * kap * (1 + rel)
    return P * P * lam

def c_sham(gb, recon):
    r = recon[str(gb)]
    D = r["var_eff"] / 2.0
    return P * P * (r["mu_eff"] ** 2 / (4 * D))

def main():
    pred = json.load(open(PRED_PATH))
    recon = json.load(open(RECON))
    rows = [json.loads(l) for l in open(PTS) if l.strip()] if os.path.exists(PTS) else []
    pts = [r for r in rows if r.get("kind") == "point"]
    res = {"experiment": "EXP-2026-4118", "engine": "verdicts_dq7W.py",
           "pred_sha256": hashlib.sha256(open(PRED_PATH, "rb").read()).hexdigest(),
           "n_points": len(pts), "rows": []}
    tol = pred["tolerances"]["rel_dev_max"]
    need_nonzero = pred["tolerances"]["require_nonzero_dev"]
    ok_o1 = True
    bad_integrity = False
    devs = {}
    for want in pred["rows"]:
        gb, n, label = want["gb"], want["n_fd"], want["label"]
        got = [p for p in pts if p["gb"] == gb and p["n"] == n]
        row = {"label": label, "gb": gb, "n": n, "expected": want}
        if len(got) != 1:
            row["status"] = "MISSING" if not got else "DUP"
            ok_o1 = False; bad_integrity = True
            res["rows"].append(row); continue
        p = got[0]
        if p.get("engine") != "run_dq7w_fd1":
            row["status"] = "WRONG_ENGINE"; ok_o1 = False; bad_integrity = True
            res["rows"].append(row); continue
        # silent: recompute bitwise
        c_re = fd_c(gb, n, recon)
        row["silent_bitwise"] = (c_re == p["c_indep"])
        # integrity: c_indep and rel_dev internally consistent vs accepted
        acc = pred["accepted"]["c_eig_gb04"]["value"]
        dev = (p["c_indep"] - acc) / acc
        row["c_indep"] = p["c_indep"]; row["rel_dev"] = dev
        devs[n] = dev
        within = abs(dev) <= tol and (dev != 0 or not need_nonzero)
        row["within_tol"] = within
        ok_o1 = ok_o1 and within and row["silent_bitwise"]
        row["status"] = "OK" if within else "OUT_OF_TOL"
        res["rows"].append(row)
    # controls
    ctl = {}
    if devs:
        ns = sorted(devs)
        # fires: perturbed wall term must shift >1e-6 (evaluate on governed n's)
        fires_ok = True; fires_detail = {}
        for want in pred["rows"]:
            gb, n = want["gb"], want["n_fd"]
            base = fd_c(gb, n, recon); pert = fd_c_pert(gb, n, recon, 1e-3)
            s = abs(pert - base) / base
            fires_detail[str(n)] = s
            fires_ok = fires_ok and (s > 1e-6)
        ctl["fires"] = {"pass": fires_ok, "shifts": fires_detail}
        # sham: no wall term -> dev vs accepted must exceed 1%
        gb = pred["rows"][0]["gb"]
        acc = pred["accepted"]["c_eig_gb04"]["value"]
        sham_dev = abs(c_sham(gb, recon) - acc) / acc
        ctl["sham"] = {"pass": sham_dev > 0.01, "dev": sham_dev}
        # specific: finer n -> smaller |dev|
        if len(ns) >= 2:
            ctl["specific"] = {"pass": abs(devs[ns[-1]]) < abs(devs[ns[0]]),
                               "devs": {str(k): devs[k] for k in ns}}
    if bad_integrity or not res["rows"]:
        res["O1_replication"] = "INCOMPLETE"
    else:
        res["O1_replication"] = "PASS" if ok_o1 and all(r.get("status") == "OK" for r in res["rows"]) else "FAIL"
    res["controls"] = ctl
    all_ctl = all(c.get("pass") for c in ctl.values()) if ctl else False
    if res["O1_replication"] == "PASS" and not all_ctl:
        res["verdict"] = "VOID"
    elif res["O1_replication"] == "PASS":
        res["verdict"] = "PASS"
    elif res["O1_replication"] == "FAIL":
        res["verdict"] = "FAIL"
    else:
        res["verdict"] = "INCONCLUSIVE"
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps({"verdict": res["verdict"], "O1": res["O1_replication"],
                      "ctl": {k: v.get("pass") for k, v in ctl.items()}}, indent=1))

if __name__ == "__main__":
    main()
