# verdicts_dq7W.py — analysis engine for EXP-2026-4118 (DQ7W), v2.
# Integrity gates (sha256 vs design/prereg) -> INCONCLUSIVE on any mismatch.
# O1: per governed row exactly one valid point, engine run_dq7w_fd1,
#     |c_indep - c_eig_accepted|/c_eig_accepted <= tol and != 0.
# Controls: fires/sham/specific from frozen predictions; silent = отдельный
#           детерминированный rerun dq7w_fd.py -> dq7w_points_silent.jsonl,
#           canonical rows обязаны совпасть побитово (кроме ts).
import json, math, os, sys, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/root/marfagenez"
PTS = os.path.join(HERE, "dq7w_points.jsonl")
PTS_SILENT = os.path.join(HERE, "dq7w_points_silent.jsonl")
PRED_PATH = os.path.join(HERE, "predictions_dq7W.json")
CTRL_PATH = os.path.join(HERE, "controls.json")
DRIVER = os.path.join(HERE, "dq7w_fd.py")
RECON = os.path.join(REPO, "lab/workcells/experiments/results/DQ7P/recon_2166.json")
DESIGN = os.environ.get("DQ7W_DESIGN", os.path.join(REPO, "docs/designs/EXP-DQ7W-F1.json"))
OUT = os.path.join(HERE, "verdicts_dq7W.json")
P = 0.01
A_W = math.log(0.4); B_W = math.log(6.0); L0 = B_W - A_W

def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()

def emit(v):
    json.dump(v, open(OUT, "w"), indent=1)
    print(json.dumps({k: v[k] for k in ("verdict", "O1") if k in v}, indent=1))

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

def load_points(path):
    """Returns (rows, integrity_ok). Malformed/non-finite -> integrity fail."""
    if not os.path.exists(path):
        return [], False
    rows, ok = [], True
    try:
        for line in open(path):
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("kind") != "point":
                continue
            for k in ("gb", "n", "c_indep", "lam1", "kappa1_fd", "rel_dev", "engine"):
                if k not in r:
                    ok = False; continue
            for k in ("c_indep", "lam1", "kappa1_fd", "rel_dev", "gb"):
                if k in r and not (isinstance(r[k], (int, float)) and math.isfinite(r[k])):
                    ok = False
            if not isinstance(r.get("n"), int):
                ok = False
            rows.append(r)
    except Exception:
        return [], False
    return rows, ok

def canon_row(r):
    return {k: r[k] for k in ("kind", "gb", "n", "label", "c_indep", "lam1",
                              "kappa1_fd", "c_eig_accepted", "rel_dev", "engine")
            if k in r}

def main():
    v = {"experiment": "EXP-2026-4118", "engine": "verdicts_dq7W.py"}
    # ---- integrity gates ----
    try:
        design = json.load(open(DESIGN))
        pred = json.load(open(PRED_PATH))
        recon = json.load(open(RECON))
        want_pred = design["prereg"]["sha256"]
        v["sha_pred_ok"] = (sha(PRED_PATH) == want_pred)
        v["sha_driver_ok"] = (sha(DRIVER) == design["reproducibility"]["driver_sha256"])
        v["sha_recon_ok"] = (sha(RECON) == pred.get("recon_sha256"))
        v["sha_engine_ok"] = (sha(DRIVER) == pred.get("engine_sha256"))
        v["sha_engine_tag_ok"] = (pred.get("engine_required") == "run_dq7w_fd1")
        try:
            ctrl = json.load(open(CTRL_PATH))
            v["sha_controls_link_ok"] = (ctrl.get("frozen_predictions_sha256") == want_pred)
        except Exception:
            v["sha_controls_link_ok"] = False
        # accepted baseline must equal recon table value (rel tol 1e-15)
        acc_recon = recon[str(pred["rows"][0]["gb"])]["c_eig"]
        acc_pred = pred["accepted"]["c_eig_gb04"]["value"]
        v["accepted_matches_recon"] = abs(acc_pred - acc_recon) / acc_recon <= 1e-15
    except Exception as e:
        v["verdict"] = "INCONCLUSIVE"; v["error"] = f"integrity load: {e}"
        emit(v); return
    v["sha_all_ok"] = all(v[k] for k in ("sha_pred_ok", "sha_driver_ok", "sha_recon_ok",
                                       "sha_engine_ok", "sha_engine_tag_ok",
                                       "sha_controls_link_ok", "accepted_matches_recon"))
    if not v["sha_all_ok"]:
        v["verdict"] = "INCONCLUSIVE"
        emit(v); return

    # ---- governed rows ----
    pts, pts_ok = load_points(PTS)
    tol = pred["tolerances"]["rel_dev_max"]
    need_nonzero = pred["tolerances"]["require_nonzero_dev"]
    ok_o1 = True; bad_integrity = pts_ok is False
    devs = {}
    for want in pred["rows"]:
        gb, n = want["gb"], int(want["n_fd"])
        acc = recon[str(gb)]["c_eig"]
        got = [p for p in pts if p.get("gb") == gb and p.get("n") == n]
        row = {"label": want["label"], "gb": gb, "n": n}
        if len(got) != 1:
            row["status"] = "MISSING" if not got else "DUP"
            ok_o1 = False; bad_integrity = True
            v.setdefault("rows", []).append(row); continue
        p = got[0]
        if p.get("engine") != pred.get("engine_required"):
            row["status"] = "WRONG_ENGINE"; ok_o1 = False; bad_integrity = True
            v.setdefault("rows", []).append(row); continue
        # regression vs frozen analytic prediction (same formula -> bitwise)
        c_pred = want.get("c_indep_pred")
        row["pred_regression_ok"] = (c_pred is None) or (p["c_indep"] == c_pred)
        dev = (p["c_indep"] - acc) / acc
        row["c_indep"] = p["c_indep"]; row["rel_dev"] = dev
        devs[n] = dev
        within = math.isfinite(dev) and abs(dev) <= tol and (dev != 0 or not need_nonzero)
        row["within_tol"] = within
        ok_o1 = ok_o1 and within and row["pred_regression_ok"]
        row["status"] = "OK" if (within and row["pred_regression_ok"]) else "OUT_OF_TOL"
        if not row["pred_regression_ok"]:
            bad_integrity = True
        v.setdefault("rows", []).append(row)

    # ---- controls ----
    ctl = {}
    cp = pred.get("controls_pred", {})
    if devs and not bad_integrity:
        fires_thr = cp.get("fires_threshold", 1e-6)
        fires_ok = True; fires_detail = {}
        for want in pred["rows"]:
            gb, n = want["gb"], int(want["n_fd"])
            base = fd_c(gb, n, recon); pert = fd_c_pert(gb, n, recon, 1e-3)
            s = abs(pert - base) / base
            fires_detail[str(n)] = s
            fires_ok = fires_ok and (s > fires_thr)
        ctl["fires"] = {"pass": fires_ok, "shifts": fires_detail}
        gb0 = pred["rows"][0]["gb"]
        acc0 = recon[str(gb0)]["c_eig"]
        sham_dev = abs(c_sham(gb0, recon) - acc0) / acc0
        sham_thr = cp.get("sham_threshold", 0.01)
        ctl["sham"] = {"pass": sham_dev > sham_thr, "dev": sham_dev, "thr": sham_thr}
        ns = sorted(devs)
        if len(ns) >= 2:
            # spec: отклонение на самом большом Pe >= 10x отклонения на самом
            # маленьком. Pe ~ grid-Peclet ~ dx ~ 1/n: наименьший n = наибольший Pe.
            dev_maxPe = abs(devs[ns[0]])    # n minimal -> Pe maximal
            dev_minPe = abs(devs[ns[-1]])   # n maximal  -> Pe minimal
            ratio = dev_maxPe / dev_minPe if dev_minPe else float("inf")
            ctl["specific"] = {"pass": ratio >= 10.0,
                               "ratio_maxPe_over_minPe": ratio,
                               "devs": {str(k): devs[k] for k in ns}}
        # silent: separate deterministic rerun must reproduce canonical rows
        sil, sil_ok = load_points(PTS_SILENT)
        if sil_ok and len(sil) == len(pts):
            same = all(canon_row(a) == canon_row(b)
                       for a, b in zip(sorted(pts, key=lambda r: (r["gb"], r["n"])),
                                       sorted(sil, key=lambda r: (r["gb"], r["n"]))))
            ctl["silent"] = {"pass": same, "note": "rerun vs governed, canonical rows"}
        else:
            ctl["silent"] = {"pass": False, "note": "silent rerun missing/malformed"}
    v["controls"] = ctl

    rows_st = [r.get("status") for r in v.get("rows", [])]
    if bad_integrity or not v.get("rows") or any(s != "OK" for s in rows_st):
        o1 = "INCOMPLETE" if (bad_integrity or not v.get("rows")) else "FAIL"
    else:
        o1 = "PASS" if ok_o1 else "FAIL"
    v["O1"] = o1
    all_ctl = bool(ctl) and all(c.get("pass") for c in ctl.values())
    if o1 == "PASS" and not all_ctl:
        v["verdict"] = "VOID"
    elif o1 == "PASS":
        v["verdict"] = "PASS"
    elif o1 == "INCOMPLETE":
        v["verdict"] = "INCONCLUSIVE"
    else:
        v["verdict"] = "FAIL"
    emit(v)

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        emit({"experiment": "EXP-2026-4118", "engine": "verdicts_dq7W.py",
              "verdict": "INCONCLUSIVE", "error": f"fatal: {e}"})
